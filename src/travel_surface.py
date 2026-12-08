"""Compose A2UI components for one travel chat reply from live data."""

from datetime import date, timedelta
from urllib.parse import urlencode

import live

CATALOG = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
# Replies use the basic catalog plus RouteMap, defined in web/src/travel-catalog.js.
TRAVEL_CATALOG = "https://github.com/jyje/pilot-a2ui-stacks/catalogs/travel/v1"
SURFACE_ID = "travel_reply"
MAX_CITIES = 4
FORECAST_DAYS = 16

SECTION_LABELS = {
    "route": "추천 동선",
    "weather": "날씨",
    "shopping": "쇼핑",
    "map": "지도",
    "exchange": "환율",
    "fuel": "유류비",
}


def today() -> str:
    return date.today().isoformat()


def last_forecast_day() -> str:
    return (date.today() + timedelta(days=FORECAST_DAYS - 1)).isoformat()


def bound(path: str) -> dict:
    return {"@path": path}


def map_url(query: str) -> str:
    return "https://www.google.com/maps/search/?" + urlencode(
        {"api": 1, "query": query}
    )


def route_url(points: list[tuple[float, float]]) -> str:
    names = [f"{lat},{lon}" for lat, lon in points]
    return "https://www.google.com/maps/dir/?" + urlencode(
        {
            "api": 1,
            "origin": names[0],
            "destination": names[-1],
            "waypoints": "|".join(names[1:-1]),
        }
    )


def stop_count(days: int) -> int:
    return min(10, max(5, days * 2))


def split_days(items: list, days: int) -> list[list]:
    per_day, extra = divmod(len(items), days)
    groups, offset = [], 0
    for day in range(days):
        count = per_day + (day < extra)
        groups.append(items[offset : offset + count])
        offset += count
    return groups


def weather_for(cities: list[str], day: str) -> dict[str, str]:
    forecasts = live.parallel(live.forecast, cities)
    results = {}
    for index, rows in enumerate(forecasts):
        start = next((i for i, row in enumerate(rows) if row["date"] >= day), 0)
        results[f"c{index}"] = "\n".join(
            f"{row['date'][5:]}  {row['low']:.0f}° / {row['high']:.0f}°C · {row['rain']:.1f} mm"
            for row in rows[start : start + 5]
        )
    return {"caption": f"{day}부터의 예보 · Open-Meteo", **results}


def exchange_for(day: str, base: str, target: str, amount: float) -> dict[str, str]:
    rate, published = live.exchange_rate(min(day, today()), base, target)
    return {
        "caption": f"{published} 기준환율 · Frankfurter",
        "rate": f"1 {base} → {rate:,.6g} {target}",
        "example": f"{amount:,.2f} {base} → {amount * rate:,.2f} {target}",
    }


def fuel_for(distance: float, efficiency: float, price: str) -> dict[str, str]:
    litres = distance / efficiency
    try:
        unit = float(str(price).replace(",", "") or 0)
    except ValueError:
        raise ValueError("리터당 단가는 숫자로 입력해 주세요.") from None
    if not 0 <= unit <= 1_000_000:
        raise ValueError("리터당 단가를 확인해 주세요.")
    return {
        "caption": f"{distance:g} km ÷ {efficiency:g} km/L = {litres:.2f} L",
        "cost": f"{litres * unit:,.2f}" if unit else "",
    }


def update(path: str, value: dict) -> dict:
    return {
        "version": "1.0",
        "updateDataModel": {"surfaceId": SURFACE_ID, "path": path, "value": value},
    }


def city_list(value: object) -> list[str]:
    """City names to look up. ':' is reserved for stop identifiers."""
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= MAX_CITIES
        or any(
            not isinstance(city, str) or not 0 < len(city.strip()) <= 60 or ":" in city
            for city in value
        )
    ):
        raise ValueError(f"도시를 1~{MAX_CITIES}곳 알려주세요.")
    return list(dict.fromkeys(city.strip() for city in value))


def apply_travel_action(action: dict) -> dict:
    name = action["name"]
    if action["sourceComponentId"] != name:
        raise ValueError("Invalid travel action")
    context = action["context"]
    if name == "show_weather":
        day = date.fromisoformat(context["day"]).isoformat()
        if not today() <= day <= last_forecast_day():
            raise ValueError(
                f"날짜는 {today()}부터 {last_forecast_day()}까지 선택할 수 있습니다."
            )
        return update("/weather", weather_for(city_list(context["cities"]), day))
    if name == "show_exchange":
        day = date.fromisoformat(context["day"]).isoformat()
        base, target, amount = exchange_parameters(context)
        return update("/exchange", exchange_for(day, base, target, amount))
    if name != "calculate_fuel":
        raise ValueError("Unknown travel action")
    distance, efficiency = fuel_parameters(context)
    return update("/fuel", fuel_for(distance, efficiency, context.get("price", "")))


def exchange_parameters(payload: dict) -> tuple[str, str, float]:
    base, target, amount = payload["base"], payload["target"], payload["amount"]
    if (
        base not in live.CURRENCIES
        or target not in live.CURRENCIES
        or type(amount) not in (int, float)
        or not 0 < amount <= 10_000_000
    ):
        raise ValueError("지원하는 통화와 환산 금액을 확인해 주세요.")
    return base, target, amount


def fuel_parameters(payload: dict) -> tuple[float, float]:
    distance, efficiency = payload["distance"], payload["efficiency"]
    if (
        type(distance) not in (int, float)
        or type(efficiency) not in (int, float)
        or not 5 <= distance <= 500
        or not 5 <= efficiency <= 25
    ):
        raise ValueError("유류비 계산은 5–500 km와 연비 5–25 km/L를 지원합니다.")
    return distance, efficiency


class TravelSurface:
    """Construct one catalog-validated surface and reuse its display primitives."""

    def __init__(self, cities: list[str] | None = None) -> None:
        self.components: list[dict] = []
        self.queries = cities or []
        self.cities = live.parallel(live.geocode, self.queries)

    def add(self, key: str, kind: str, **props: object) -> str:
        self.components.append({"id": key, "component": kind, **props})
        return key

    def text(self, key: str, value: str | dict, *, caption: bool = False) -> str:
        return self.add(
            key, "Text", text=value, variant="caption" if caption else "body"
        )

    def panel(self, key: str, *children: str) -> str:
        return self.add(key, "Column", children=list(children))

    def card(self, key: str, *children: str) -> str:
        return self.add(key, "Card", child=self.panel(f"{key}_content", *children))

    def tabs(self, key: str, entries: list[tuple[str, str]]) -> str:
        return self.add(
            key,
            "Tabs",
            tabs=[{"title": title, "child": child} for title, child in entries],
        )

    def button(
        self, key: str, label: str, action: dict, *, variant: str = "default"
    ) -> str:
        return self.add(
            key,
            "Button",
            child=self.text(f"{key}_label", label),
            action=action,
            variant=variant,
        )

    def link(self, key: str, label: str, url: str) -> str:
        return self.button(
            key,
            label,
            {"functionCall": {"@call": "openUrl", "args": {"url": url}}},
            variant="borderless",
        )

    def submit(self, key: str, label: str, **paths: str) -> str:
        return self.button(
            key,
            label,
            {
                "event": {
                    "name": key,
                    "context": {name: bound(path) for name, path in paths.items()},
                }
            },
            variant="primary",
        )

    def date_input(self, key: str, label: str, first: str, last: str) -> str:
        return self.add(
            key,
            "DateTimeInput",
            value=bound(f"/{key}"),
            label=label,
            min=first,
            max=last,
            enableDate=True,
        )

    def route_map(
        self, key: str, label: str, pins: list[dict], *, connect: bool = True
    ) -> str:
        return self.add(key, "RouteMap", label=label, stops=pins, connect=connect)

    def routes(self, days: int) -> str:
        found = live.parallel(
            lambda query: live.sights(query, stop_count(days)), self.queries
        )
        cities = []
        for position, (city, places) in enumerate(zip(self.cities, found, strict=True)):
            prefix = f"c{position}"
            day_lists, pins, number, previous = [], [], 0, None
            for day, group in enumerate(split_days(list(places), days), 1):
                rows = []
                for place in group:
                    number += 1
                    lat, lon = place["point"]
                    pins.append(
                        {"name": place["name"], "lat": lat, "lon": lon, "day": day}
                    )
                    hop = (
                        f"직선 {live.distance_km(previous, place['point']):.1f} km"
                        if previous
                        else "출발"
                    )
                    previous = place["point"]
                    stop = f"{prefix}_stop_{number}"
                    rows.append(
                        self.add(
                            stop,
                            "Row",
                            children=[
                                self.panel(
                                    f"{stop}_content",
                                    self.text(
                                        f"{stop}_name", f"{number}. {place['name']}"
                                    ),
                                    self.text(
                                        f"{stop}_metadata",
                                        hop,
                                        caption=True,
                                    ),
                                ),
                                self.link(
                                    f"{stop}_map",
                                    "지도 ↗",
                                    map_url(f"{lat},{lon}"),
                                ),
                            ],
                        )
                    )
                if not rows:
                    continue
                day_key = f"{prefix}_day_{day}"
                stops = self.add(f"{day_key}_stops", "List", children=rows)
                day_lists.append(
                    self.panel(
                        day_key, self.text(f"{day_key}_title", f"{day}일차"), stops
                    )
                    if days > 1
                    else stops
                )
            cities.append(
                (
                    city["name"],
                    self.panel(
                        f"{prefix}_route",
                        self.route_map(
                            f"{prefix}_route_map", f"{city['name']} 동선 지도", pins
                        ),
                        *day_lists,
                        self.link(
                            f"{prefix}_directions",
                            "전체 동선 길찾기 ↗",
                            route_url([place["point"] for place in places]),
                        ),
                    ),
                )
            )
        return cities[0][1] if len(cities) == 1 else self.tabs("route_cities", cities)

    def weather(self) -> str:
        cards = [
            self.card(
                f"c{index}_weather",
                self.text(f"c{index}_weather_name", city["name"]),
                self.text(f"c{index}_weather_value", bound(f"/weather/c{index}")),
            )
            for index, city in enumerate(self.cities)
        ]
        button = self.submit("show_weather", "날씨 적용", day="/weather_day")
        self.components[-1]["action"]["event"]["context"]["cities"] = self.queries
        return self.panel(
            "weather_panel",
            self.date_input("weather_day", "시작 날짜", today(), last_forecast_day()),
            button,
            self.text("weather_caption", bound("/weather/caption"), caption=True),
            *cards,
        )

    def shopping(self) -> str:
        found = live.parallel(live.malls, self.queries)
        cards = []
        for position, (city, places) in enumerate(zip(self.cities, found, strict=True)):
            for index, place in enumerate(places):
                key = f"c{position}_mall_{index}"
                children = []
                if place["image"]:
                    children.append(
                        self.add(
                            f"{key}_photo",
                            "Image",
                            url=place["image"],
                            description=f"{place['name']} 사진",
                            variant="largeFeature",
                            fit="contain",
                        )
                    )
                children.append(
                    self.text(f"{key}_name", f"{city['name']} · {place['name']}")
                )
                if place["note"]:
                    children.append(self.text(f"{key}_note", place["note"]))
                lat, lon = place["point"]
                children.append(
                    self.link(f"{key}_map", "지도 ↗", map_url(f"{lat},{lon}"))
                )
                if place["image"] and place["credit"]:
                    children.append(
                        self.link(f"{key}_credit", "사진 출처 ↗", place["credit"])
                    )
                cards.append(self.card(key, *children))
            if not places:
                cards.append(
                    self.text(
                        f"c{position}_mall_none",
                        f"{city['name']}: 검색된 쇼핑몰이 없습니다.",
                    )
                )
        return self.add("shopping_list", "List", children=cards)

    def world(self) -> str:
        pins = [
            {
                "name": city["name"],
                "lat": city["coordinates"][0],
                "lon": city["coordinates"][1],
                "day": 1,
            }
            for city in self.cities
        ]
        return self.route_map("world_map", "도시 위치 지도", pins, connect=False)

    def exchange(self) -> str:
        return self.panel(
            "exchange_panel",
            self.date_input("exchange_day", "조회 날짜", "2000-01-01", today()),
            self.submit(
                "show_exchange",
                "환율 조회",
                day="/exchange_day",
                base="/base",
                target="/target",
                amount="/amount",
            ),
            self.text("exchange_caption", bound("/exchange/caption"), caption=True),
            self.card(
                "exchange_card",
                self.text("exchange_rate", bound("/exchange/rate")),
                self.text("exchange_example", bound("/exchange/example")),
            ),
        )

    def fuel(self) -> str:
        return self.panel(
            "fuel_panel",
            self.add(
                "distance",
                "Slider",
                label="주행 거리 (km)",
                min=5,
                max=500,
                steps=99,
                value=bound("/distance"),
            ),
            self.add(
                "efficiency",
                "Slider",
                label="연비 (km/L)",
                min=5,
                max=25,
                steps=20,
                value=bound("/efficiency"),
            ),
            self.add(
                "price",
                "TextField",
                label="리터당 단가 (현지 통화)",
                variant="number",
                value=bound("/price"),
            ),
            self.submit(
                "calculate_fuel",
                "유류비 계산",
                distance="/distance",
                efficiency="/efficiency",
                price="/price",
            ),
            self.text("fuel_caption", bound("/fuel/caption"), caption=True),
            self.text("fuel_cost", bound("/fuel/cost")),
        )


def composition_plan(raw: dict, previous: dict | None = None) -> dict:
    """Validate the model's selections and retain only fields understood by the UI."""
    cities = city_list(raw.get("cities"))
    sections = raw.get("sections")
    if (
        not isinstance(sections, list)
        or not sections
        or any(
            not isinstance(value, str) or value not in SECTION_LABELS
            for value in sections
        )
    ):
        raise ValueError("원하는 여행 정보를 알려주세요.")

    previous = previous or {}
    days = raw.get("days", previous.get("days", 1))
    if type(days) is not int or not 1 <= days <= 5:
        raise ValueError("동선은 1~5일로 나눌 수 있습니다.")
    day = raw.get("date") or previous.get("date") or today()
    day = date.fromisoformat(day).isoformat()
    distance, efficiency = fuel_parameters(
        {
            "distance": raw.get("distance", previous.get("distance", 40)),
            "efficiency": raw.get("efficiency", previous.get("efficiency", 12)),
        }
    )
    plan = {
        "cities": cities,
        "sections": list(dict.fromkeys(sections)),
        "days": days,
        "date": day,
        "distance": distance,
        "efficiency": efficiency,
        "amount": raw.get("amount", previous.get("amount", 100)),
    }
    for key in ("base", "target"):
        if value := raw.get(key) or previous.get(key):
            plan[key] = value
    return plan


def compose_travel_messages(plan: dict) -> tuple[str, list[dict]]:
    surface = TravelSurface(plan["cities"])
    sections = plan["sections"]
    panels = {
        "route": lambda: surface.routes(plan["days"]),
        "weather": surface.weather,
        "shopping": surface.shopping,
        "map": surface.world,
        "exchange": surface.exchange,
        "fuel": surface.fuel,
    }
    surface.panel(
        "root",
        *(
            surface.card(
                f"{section}_section",
                surface.text(f"{section}_title", SECTION_LABELS[section]),
                panels[section](),
            )
            for section in sections
        ),
    )
    day = plan["date"]
    summary = " · ".join(city["name"] for city in surface.cities) + " | "
    summary += " → ".join(
        f"{plan['days']}일 동선"
        if section == "route" and plan["days"] > 1
        else SECTION_LABELS[section]
        for section in sections
    )
    data: dict = {}
    if "weather" in sections:
        shown = day if today() <= day <= last_forecast_day() else today()
        if shown != day:
            summary += f"\n{day} 예보는 아직 없어 {shown}부터 표시합니다."
        data.update(weather_day=shown, weather=weather_for(plan["cities"], shown))
    if "exchange" in sections:
        local = surface.cities[0]["currency"]
        base, target, amount = exchange_parameters(
            {
                "base": plan.get("base") or (local if local != "KRW" else "USD"),
                "target": plan.get("target") or "KRW",
                "amount": plan["amount"],
            }
        )
        shown = min(day, today())
        data.update(
            exchange_day=shown,
            exchange=exchange_for(shown, base, target, amount),
            base=base,
            target=target,
            amount=amount,
        )
    if "fuel" in sections:
        data.update(
            distance=plan["distance"],
            efficiency=plan["efficiency"],
            price="",
            fuel=fuel_for(plan["distance"], plan["efficiency"], ""),
        )
    return summary, [
        {
            "version": "1.0",
            "createSurface": {"surfaceId": SURFACE_ID, "catalogId": TRAVEL_CATALOG},
        },
        {
            "version": "1.0",
            "updateComponents": {
                "surfaceId": SURFACE_ID,
                "components": surface.components,
            },
        },
        update("/", data),
    ]
