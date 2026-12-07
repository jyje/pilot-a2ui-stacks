"""A2UI forms that collect the input for the next chat reply.

The sequence is: trip conditions -> composed reply with a stop picker -> confirmed itinerary.
Every submit carries its whole state in the action context, so the server stays stateless.
"""

import re
from datetime import date

import live
from travel_surface import (
    CATALOG,
    SECTION_LABELS,
    TravelSurface,
    bound,
    city_list,
    compose_travel_messages,
    composition_plan,
    last_forecast_day,
    split_days,
    stop_count,
    today,
)

FORM_SURFACE_ID = "travel_form"
MEMO_LIMIT = 200
FORM_SECTIONS = ("route", "weather", "shopping", "map", "exchange", "fuel")


def a2ui_messages(components: list[dict], data: dict) -> list[dict]:
    return [
        {
            "version": "1.0",
            "createSurface": {"surfaceId": FORM_SURFACE_ID, "catalogId": CATALOG},
        },
        {
            "version": "1.0",
            "updateComponents": {
                "surfaceId": FORM_SURFACE_ID,
                "components": components,
            },
        },
        {
            "version": "1.0",
            "updateDataModel": {
                "surfaceId": FORM_SURFACE_ID,
                "path": "/",
                "value": data,
            },
        },
    ]


def a2ui_part(part_id: str, messages: list[dict], plan: dict | None = None) -> dict:
    data = {"messages": messages} | ({"plan": plan} if plan else {})
    return {"type": "data-a2ui", "id": part_id, "data": data}


def choices(
    surface: TravelSurface, key: str, label: str, options: list[tuple[str, str]]
) -> str:
    return surface.add(
        key,
        "ChoicePicker",
        label=label,
        variant="multipleSelection",
        displayStyle="chips",
        options=[{"value": value, "label": name} for value, name in options],
        value=bound(f"/{key}"),
    )


def trip_form(stated: dict | None = None) -> dict:
    """Step 1: ask for the conditions, prefilled with whatever the user already said."""
    stated = stated or {}
    days = stated.get("days")
    day = stated.get("date")
    surface = TravelSurface()
    surface.card(
        "root",
        surface.text("form_title", "여행 조건"),
        surface.add(
            "cities",
            "TextField",
            label="도시",
            placeholder="오사카, 파리",
            value=bound("/cities"),
        ),
        surface.add(
            "days",
            "Slider",
            label="여행 기간 (일)",
            min=1,
            max=5,
            steps=4,
            value=bound("/days"),
        ),
        surface.date_input("date", "시작 날짜", today(), last_forecast_day()),
        choices(
            surface,
            "sections",
            "보고 싶은 정보",
            [(key, SECTION_LABELS[key]) for key in FORM_SECTIONS],
        ),
        surface.submit(
            "submit_trip",
            "일정 만들기",
            cities="/cities",
            days="/days",
            date="/date",
            sections="/sections",
        ),
    )
    return a2ui_part(
        "trip-form",
        a2ui_messages(
            surface.components,
            {
                "cities": "",
                "days": days if type(days) is int and 1 <= days <= 5 else 1,
                "date": day
                if isinstance(day, str) and today() <= day <= last_forecast_day()
                else today(),
                "sections": ["route", "weather"],
            },
        ),
    )


def stop_options(cities: list[str], days: int) -> list[tuple[str, str]]:
    """(stop id, label) for every recommended stop, in visiting order."""
    options = []
    for query in cities:
        name = live.geocode(query)["name"]
        options += [
            (f"{query}:{place['id']}", f"{name} · {place['name']}")
            for place in live.sights(query, stop_count(days))
        ]
    return options


def itinerary_form(plan: dict) -> dict:
    """Step 2: choose the stops to keep and leave a note."""
    options = stop_options(plan["cities"], plan["days"])
    surface = TravelSurface()
    button = surface.submit(
        "submit_itinerary", "일정 확정", stops="/stops", memo="/memo"
    )
    surface.components[-1]["action"]["event"]["context"]["days"] = plan["days"]
    surface.card(
        "root",
        surface.text("form_title", "방문지 확정"),
        choices(surface, "stops", "방문할 곳", options),
        surface.add(
            "memo",
            "TextField",
            label="메모 (선택)",
            variant="longText",
            value=bound("/memo"),
        ),
        button,
    )
    return a2ui_part(
        "itinerary-form",
        a2ui_messages(
            surface.components,
            {"stops": [value for value, _ in options], "memo": ""},
        ),
    )


def composed_reply(plan: dict) -> tuple[str, list[dict]]:
    summary, messages = compose_travel_messages(plan)
    parts = [a2ui_part("travel-surface", messages, plan)]
    if "route" in plan["sections"]:
        parts.append(itinerary_form(plan))
    return summary, parts


def confirmed_itinerary(context: dict) -> tuple[str, list[dict]]:
    """Step 3: show only what was submitted, split over the requested days."""
    stops, memo, days = context.get("stops"), context.get("memo"), context.get("days")
    if (
        not isinstance(stops, list)
        or not 0 < len(stops) <= 40
        or any(not isinstance(stop, str) or ":" not in stop for stop in stops)
    ):
        raise ValueError("방문할 곳을 한 곳 이상 선택해 주세요.")
    if type(days) is not int or not 1 <= days <= 5:
        raise ValueError("여행 기간은 1~5일입니다.")
    if not isinstance(memo, str) or len(memo) > MEMO_LIMIT:
        raise ValueError(f"메모는 {MEMO_LIMIT}자까지 입력할 수 있습니다.")

    cities = city_list(list(dict.fromkeys(s.split(":", 1)[0] for s in stops)))
    known = dict(stop_options(cities, days))
    if any(stop not in known for stop in stops):
        raise ValueError("방문지 목록이 바뀌었습니다. 동선을 다시 만들어 주세요.")

    surface = TravelSurface(cities)
    cards = []
    for position, (query, city) in enumerate(zip(cities, surface.cities, strict=True)):
        # Keep the recommended visiting order, whatever order the chips were tapped in.
        names = [
            label.split(" · ", 1)[1]
            for value, label in known.items()
            if value in stops and value.startswith(f"{query}:")
        ]
        lines = [
            surface.text(
                f"c{position}_confirmed_{number}",
                f"{number}일차  {' → '.join(group)}",
            )
            for number, group in enumerate(split_days(names, days), 1)
            if group
        ]
        title = surface.text(f"c{position}_confirmed_title", city["name"])
        cards.append(surface.card(f"c{position}_confirmed", title, *lines))
    if memo.strip():
        cards.append(surface.text("confirmed_memo", f"메모: {memo.strip()}"))
    surface.panel(
        "root", *cards, surface.submit("submit_restart", "새 조건으로 다시 만들기")
    )
    summary = f"{len(stops)}곳으로 일정을 확정했습니다."
    plan = composition_plan({"cities": cities, "sections": ["route"], "days": days})
    return summary, [
        a2ui_part("confirmed", a2ui_messages(surface.components, {}), plan)
    ]


def handle_submission(submission: object) -> tuple[str, list[dict]]:
    """Validate one submitted form and build the next reply."""
    if not isinstance(submission, dict) or not isinstance(
        submission.get("context"), dict
    ):
        raise TypeError("Invalid form submission.")
    name, context = submission.get("name"), submission["context"]
    if name == "submit_restart":
        return "여행 조건", [trip_form()]
    if name == "submit_itinerary":
        return confirmed_itinerary(context)
    if name != "submit_trip":
        raise ValueError("Unknown form submission.")
    typed = context.get("cities")
    cities = (
        [city for city in re.split(r"[,，、/]", typed) if city.strip()]
        if isinstance(typed, str)
        else []
    )
    if not cities or not context.get("sections"):
        raise ValueError("도시를 입력하고 보고 싶은 정보를 선택해 주세요.")
    day = context.get("date")
    try:
        day = date.fromisoformat(day).isoformat()
    except TypeError, ValueError:
        raise ValueError("기준일을 선택해 주세요.") from None
    return composed_reply(
        composition_plan(
            {
                "cities": cities,
                "sections": context["sections"],
                "days": context.get("days"),
                "date": day,
            }
        )
    )
