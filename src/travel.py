"""Deterministic daily weather and exchange-rate fixtures for the travel chat."""

import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from random import Random
from uuid import uuid4

FIRST_DAY = date(2026, 11, 23)
DAYS = tuple(FIRST_DAY + timedelta(days=offset) for offset in range(14))
COUNTRIES = {
    "KR": {"name": "South Korea", "city": "Seoul", "currency": "KRW", "high": 7},
    "JP": {"name": "Japan", "city": "Tokyo", "currency": "JPY", "high": 15},
    "US": {
        "name": "United States",
        "city": "Washington, DC",
        "currency": "USD",
        "high": 11,
    },
    "GB": {"name": "United Kingdom", "city": "London", "currency": "GBP", "high": 10},
    "FR": {"name": "France", "city": "Paris", "currency": "EUR", "high": 9},
}
# Synthetic units of each currency per USD.
BASE_RATES = {
    "KRW": Decimal(1400),
    "JPY": Decimal(150),
    "USD": Decimal(1),
    "GBP": Decimal("0.79"),
    "EUR": Decimal("0.92"),
}


class TravelQueryError(ValueError):
    """A query the user can correct."""


def build_fixtures() -> tuple[dict, dict]:
    rng = Random(618)
    weather = {}
    rates = {}
    for day in DAYS:
        rates[day] = {
            currency: value
            if currency == "USD"
            else value * Decimal(rng.randint(986, 1014)) / 1000
            for currency, value in BASE_RATES.items()
        }
        for code, info in COUNTRIES.items():
            high = int(info["high"]) + rng.randint(-4, 4)
            rain = rng.randint(0, 12) if rng.randrange(3) == 0 else 0
            weather[code, day] = {
                "date": day.isoformat(),
                "high": high,
                "low": high - rng.randint(4, 9),
                "precipitation": rain,
                "condition": "Rain"
                if rain
                else rng.choice(("Clear", "Cloudy", "Partly cloudy")),
            }
    return weather, rates


WEATHER, RATES = build_fixtures()


def travel_options() -> dict:
    return {
        "countries": [
            {
                "code": code,
                "name": entry["name"],
                "city": entry["city"],
                "currency": entry["currency"],
            }
            for code, entry in COUNTRIES.items()
        ],
        "currencies": list(BASE_RATES),
        "firstDate": DAYS[0].isoformat(),
        "lastDate": DAYS[-1].isoformat(),
    }


def resolve_travel_parts(query: dict) -> list[dict]:
    """Read fixture-backed UI parts for a single country and snapshot date."""
    try:
        country = COUNTRIES[query["country"]]
        day = date.fromisoformat(query["date"])
        kind = query["kind"]
        if day not in DAYS or kind not in ("both", "weather", "currency"):
            raise ValueError
    except KeyError, TypeError, ValueError:
        raise TravelQueryError(
            f"Choose a supported country and a date from {DAYS[0]} through {DAYS[-1]}."
        ) from None

    dates = [item for item in DAYS if day - timedelta(days=6) <= item <= day]
    parts = []
    if kind in ("both", "weather"):
        parts.append(
            {
                "type": "data-weather",
                "id": "weather",
                "data": {
                    "country": country["name"],
                    "city": country["city"],
                    "rows": [WEATHER[query["country"], item] for item in dates],
                },
            }
        )
    if kind in ("both", "currency"):
        base = country["currency"]
        try:
            target = query["target"]
            amount = Decimal(str(query["amount"]))
            if (
                target not in BASE_RATES
                or not amount.is_finite()
                or not 0 < amount <= 10_000_000
            ):
                raise ValueError
        except KeyError, TypeError, ValueError, InvalidOperation:
            raise TravelQueryError(
                "Choose a listed currency and an amount between 0 and 10,000,000."
            ) from None

        history = [
            {
                "date": item.isoformat(),
                "rate": float(RATES[item][target] / RATES[item][base]),
            }
            for item in dates
        ]
        rate = RATES[day][target] / RATES[day][base]
        parts.append(
            {
                "type": "data-currency",
                "id": "currency",
                "data": {
                    "country": country["name"],
                    "base": base,
                    "target": target,
                    "amount": float(amount),
                    "converted": float(amount * rate),
                    "rows": history,
                },
            }
        )
    return parts


def interpretation_instruction(previous: dict | None) -> str:
    """Let the model pick cities and order the UI sections for one chat reply."""
    return (
        "You turn a travel chat message into exactly one JSON object. Output JSON only. "
        "Any city or town in the world is supported; data is looked up live. "
        'Normal reply: {"intent":"compose","cities":[...],"sections":[...]}. '
        "cities: 1 to 4 city names in English, such as Osaka or Paris. "
        "sections, in the order that best answers: route (itinerary, attractions), weather, "
        "shopping (malls), map (where the cities are), exchange (currency), fuel. "
        "Choose only what was asked or clearly implied. If the user only names a city or "
        "asks whether a city is possible, use route and weather. "
        "Also include every one of these values the user stated: days (1 to 5, trip length), "
        "date (ISO), base and target (currency codes), amount, distance (km), efficiency (km/L). "
        "'3일 여행', '2박 3일' and 'a 3-day trip' mean days:3, and '이틀' means days:2. "
        "A calendar date such as '12월 12일' is a date, not days. "
        "Example: '오사카는 안돼요?' returns "
        '{"intent":"compose","cities":["Osaka"],"sections":["route","weather"]}. '
        "Example: '파리 2박 3일 동선과 쇼핑몰' returns "
        '{"intent":"compose","cities":["Paris"],"sections":["route","shopping"],"days":3}. '
        'If no city is named here or earlier, return {"intent":"clarify"} with any stated '
        'values, such as {"intent":"clarify","days":3}. '
        'If the message is not about travel, return {"intent":"unsupported"}. '
        "Use the conversation to complete short replies. For a follow-up such as '지도도 추가해줘', "
        "return the full revised lists with reuse:true. "
        f"Today is {date.today().isoformat()}. Previous composition: {json.dumps(previous)}."
    )


def parse_interpretation(text: str) -> dict:
    """Read the JSON object even when the model wraps it in prose or a code fence."""
    start, end = text.find("{"), text.rfind("}")
    try:
        found = json.loads(text[start : end + 1]) if 0 <= start < end else None
    except ValueError:
        found = None
    return found if isinstance(found, dict) else {"intent": "clarify"}


def ui_message_stream(summary: str, parts: list[dict]) -> list[bytes]:
    message_id = uuid4().hex
    events = [
        {"type": "start", "messageId": message_id},
        {"type": "text-start", "id": "summary"},
        {"type": "text-delta", "id": "summary", "delta": summary},
        {"type": "text-end", "id": "summary"},
        *parts,
        {"type": "finish"},
    ]
    return [
        *(
            f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
            for event in events
        ),
        b"data: [DONE]\n\n",
    ]
