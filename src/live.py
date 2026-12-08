"""Live travel data for any city, from public APIs that need no key.

Open-Meteo (city search, forecast), Frankfurter (exchange rates), Wikipedia (places).
Only city names, coordinates and currency codes leave this machine.
"""

import functools
import itertools
import json
import math
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext

# Wikimedia allows more requests when the agent string says how to reach the operator.
USER_AGENT = os.getenv("TRAVEL_USER_AGENT") or "a2ui-travel-pilot/0.1"
CURRENCIES = {
    *[
        "AUD",
        "BRL",
        "CAD",
        "CHF",
        "CNY",
        "CZK",
        "DKK",
        "EUR",
        "GBP",
        "HKD",
        "HUF",
        "IDR",
        "ILS",
        "INR",
        "ISK",
        "JPY",
    ],
    *[
        "KRW",
        "MXN",
        "MYR",
        "NOK",
        "NZD",
        "PHP",
        "PLN",
        "RON",
        "SEK",
        "SGD",
        "THB",
        "TRY",
        "USD",
        "ZAR",
    ],
}
COUNTRY_CURRENCIES = {
    **dict.fromkeys(
        [
            "AT",
            "BE",
            "CY",
            "DE",
            "EE",
            "ES",
            "FI",
            "FR",
            "GR",
            "HR",
            "IE",
            "IT",
            "LT",
            "LU",
            "LV",
            "MT",
            "NL",
            "PT",
            "SI",
            "SK",
        ],
        "EUR",
    ),
    "AU": "AUD",
    "BR": "BRL",
    "CA": "CAD",
    "CH": "CHF",
    "CN": "CNY",
    "CZ": "CZK",
    "DK": "DKK",
    "GB": "GBP",
    "HK": "HKD",
    "HU": "HUF",
    "ID": "IDR",
    "IL": "ILS",
    "IN": "INR",
    "IS": "ISK",
    "JP": "JPY",
    "KR": "KRW",
    "MX": "MXN",
    "MY": "MYR",
    "NO": "NOK",
    "NZ": "NZD",
    "PH": "PHP",
    "PL": "PLN",
    "RO": "RON",
    "SE": "SEK",
    "SG": "SGD",
    "TH": "THB",
    "TR": "TRY",
    "US": "USD",
    "ZA": "ZAR",
}
# Each group is one search, so a single kind of place cannot crowd out the others.
SIGHT_SEARCHES = (
    "castle OR palace OR tower OR temple OR shrine OR cathedral OR pagoda OR monument",
    "museum OR aquarium OR zoo OR park OR garden OR square OR market OR bridge",
    "temple OR shrine OR zoo OR aquarium",  # only when the first two fall short
)
# Matched against the head of Wikipedia's short description, e.g. "Historic castle".
SIGHT_KINDS = re.compile(
    r"\b(castle|palace|tower|monument|temple|shrine|cathedral|basilica|church|mosque|"
    r"pagoda|museum|aquarium|zoo|park|garden|square|market|bridge|observatory|bell|"
    r"pyramid|arch|gate|pond|lake|landmark|heritage site|fortress)s?\b"
)
NOT_SIGHTS = re.compile(r"\b(office|business|industrial|station|company|school)\b")
MALL_SEARCHES = ('"shopping mall" OR "shopping center" OR "department store"',)
MALL_KINDS = re.compile(r"\b(mall|department store|shopping)\b")


class LiveDataError(ValueError):
    """A lookup failed in a way the user should hear about."""


# Wikimedia throttles bursts, so its requests go one at a time.
WIKIPEDIA_QUEUE = threading.Lock()


def read_json(request: urllib.request.Request) -> dict:
    """Send one request, waiting once if the service asks us to slow down."""
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        wait = error.headers.get("Retry-After", "5")
        if error.code != 429 or not wait.isdigit() or int(wait) > 40:
            raise
        time.sleep(int(wait))
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)


def fetch_json(url: str, params: dict) -> dict:
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT}
    )
    host = urllib.parse.urlparse(url).hostname or ""
    queue = WIKIPEDIA_QUEUE if host.endswith("wikipedia.org") else nullcontext()
    try:
        with queue:
            return read_json(request)
    except (OSError, ValueError) as error:
        raise LiveDataError(
            f"{host}에서 자료를 받지 못했습니다. 잠시 후 다시 시도해 주세요."
        ) from error


def cached(seconds: int):
    """Memoize a lookup for a while, so one reply does not repeat the same request."""

    def wrap(function):
        @functools.lru_cache(maxsize=128)
        def keyed(_window: int, *args):
            return function(*args)

        @functools.wraps(function)
        def call(*args):
            return keyed(int(time.time() // seconds), *args)

        return call

    return wrap


@cached(86_400)
def geocode(query: str) -> dict:
    found = fetch_json(
        "https://geocoding-api.open-meteo.com/v1/search",
        {"name": query, "count": 1, "language": "ko"},
    ).get("results")
    if not found:
        raise LiveDataError(f"'{query}' 도시를 찾지 못했습니다.")
    place = found[0]
    return {
        "key": query,
        "name": place["name"].removesuffix(" 시"),
        "country": place.get("country", ""),
        "currency": COUNTRY_CURRENCIES.get(place.get("country_code", ""), "USD"),
        "coordinates": (place["latitude"], place["longitude"]),
    }


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat_a, lon_a, lat_b, lon_b = map(math.radians, (*a, *b))
    h = (
        math.sin((lat_b - lat_a) / 2) ** 2
        + math.cos(lat_a) * math.cos(lat_b) * math.sin((lon_b - lon_a) / 2) ** 2
    )
    return 12_742 * math.asin(math.sqrt(h))


def search_pages(coordinates: tuple[float, float], words: str) -> list[dict]:
    """Wikipedia pages near a point, most linked-to first."""
    lat, lon = coordinates
    data = fetch_json(
        "https://en.wikipedia.org/w/api.php",
        {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "generator": "search",
            "gsrsearch": f"{words} nearcoord:12km,{lat},{lon}",
            "gsrsort": "incoming_links_desc",
            "gsrlimit": 50,
            "prop": "coordinates|description|langlinks|pageimages|pageterms",
            "colimit": 50,
            "lllang": "ko",
            "lllimit": 500,
            "piprop": "thumbnail|name",
            "pithumbsize": 640,
            "pilimit": 50,
            "wbptterms": "description",
            "uselang": "ko",
        },
    )
    pages = data.get("query", {}).get("pages", [])
    return sorted(pages, key=lambda page: page["index"])


def place_from(page: dict) -> dict:
    name = (page.get("langlinks") or [{}])[0].get("title") or page["title"]
    point = page["coordinates"][0]
    note = (page.get("terms", {}).get("description") or [""])[0]
    file = page.get("pageimage", "")
    return {
        "id": str(page["pageid"]),
        "name": re.sub(r"\s*\([^)]*\)$", "", name),
        # Descriptions without a Korean version fall back to English, so drop those.
        "note": note if re.search("[가-힣]", note) else "",
        "point": (point["lat"], point["lon"]),
        "image": page.get("thumbnail", {}).get("source", ""),
        "credit": f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(file)}"
        if file
        else "",
    }


def nearby(
    coordinates: tuple[float, float],
    searches: tuple[str, ...],
    kinds: re.Pattern,
    count: int,
) -> list[dict]:
    """Take turns between the searches until there are enough matching places.

    The first two searches always run; later ones only fill a shortfall.
    """
    groups: list[list[dict]] = []
    found: dict[str, dict] = {}
    for words in searches:
        if len(groups) >= 2 and len(found) >= count:
            break
        matches = []
        for page in search_pages(coordinates, words):
            description = page.get("description", "").lower()
            head = re.split(r" (?:in|of|on|at|located|built) ", description)[0]
            if (
                page.get("coordinates")
                and kinds.search(head)
                and not NOT_SIGHTS.search(head)
            ):
                matches.append(place_from(page))
        groups.append(matches)
        found = {}
        for turn in itertools.zip_longest(*groups):
            for place in turn:
                if place and len(found) < count:
                    found.setdefault(place["id"], place)
    return list(found.values())


def visiting_order(places: list[dict]) -> list[dict]:
    """Start at the best-known place and keep walking to the nearest one left."""
    left = list(places)
    route = [left.pop(0)] if left else []
    while left:
        nearest = min(
            left, key=lambda place: distance_km(route[-1]["point"], place["point"])
        )
        left.remove(nearest)
        route.append(nearest)
    return route


@cached(86_400)
def sights(query: str, count: int) -> tuple[dict, ...]:
    city = geocode(query)
    found = nearby(city["coordinates"], SIGHT_SEARCHES, SIGHT_KINDS, count)
    if not found:
        raise LiveDataError(f"{city['name']} 주변의 명소를 찾지 못했습니다.")
    return tuple(visiting_order(found))


@cached(86_400)
def malls(query: str) -> tuple[dict, ...]:
    city = geocode(query)
    return tuple(nearby(city["coordinates"], MALL_SEARCHES, MALL_KINDS, 3))


@cached(600)
def forecast(query: str) -> tuple[dict, ...]:
    """Today and the next 15 days, in the city's own timezone."""
    lat, lon = geocode(query)["coordinates"]
    daily = fetch_json(
        "https://api.open-meteo.com/v1/forecast",
        {
            "latitude": lat,
            "longitude": lon,
            "timezone": "auto",
            "forecast_days": 16,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        },
    )["daily"]
    return tuple(
        {"date": day, "high": high, "low": low, "rain": rain}
        for day, high, low, rain in zip(
            daily["time"],
            daily["temperature_2m_max"],
            daily["temperature_2m_min"],
            daily["precipitation_sum"],
            strict=True,
        )
        if None not in (high, low, rain)
    )


@cached(600)
def exchange_rate(day: str, base: str, target: str) -> tuple[float, str]:
    """The reference rate published on `day`, or the latest one before it."""
    if base == target:
        return 1.0, day
    data = fetch_json(
        f"https://api.frankfurter.app/{day}", {"from": base, "to": target}
    )
    return data["rates"][target], data["date"]


def parallel(function, queries: list[str]) -> list:
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(function, queries))
