import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import live
from travel import (
    TravelQueryError,
    parse_interpretation,
    resolve_travel_parts,
    travel_options,
    ui_message_stream,
)
from travel_form import handle_submission
from travel_surface import (
    TRAVEL_CATALOG,
    compose_travel_messages,
    composition_plan,
    today,
)


def test_daily_weather_and_conversion():
    options = travel_options()
    query = {
        "country": "JP",
        "date": options["lastDate"],
        "kind": "both",
        "target": "KRW",
        "amount": "10000",
    }
    weather, currency = resolve_travel_parts(query)
    assert weather["type"] == "data-weather"
    assert weather["data"]["city"] == "Tokyo"
    assert len(weather["data"]["rows"]) == 7
    assert weather["data"]["rows"][-1]["date"] == options["lastDate"]
    assert currency["data"]["base"] == "JPY"
    assert currency["data"]["target"] == "KRW"
    assert currency["data"]["converted"] == pytest.approx(
        10000 * currency["data"]["rows"][-1]["rate"]
    )
    assert ui_message_stream("Sample", [weather, currency])[-1] == b"data: [DONE]\n\n"


def test_rejects_out_of_range_date_and_nonfinite_amount():
    options = travel_options()
    query = {
        "country": "JP",
        "date": "2027-01-01",
        "kind": "currency",
        "target": "USD",
        "amount": "100",
    }
    with pytest.raises(TravelQueryError, match="supported country"):
        resolve_travel_parts(query)
    with pytest.raises(TravelQueryError, match="amount"):
        resolve_travel_parts({**query, "date": options["firstDate"], "amount": "NaN"})


PLACES = [
    {
        "id": f"Q{number}",
        "name": f"명소{number}",
        "note": "",
        "point": (34.0 + number / 100, 135.0),
        "image": "",
    }
    for number in range(1, 11)
]


@pytest.fixture
def offline(monkeypatch):
    """Replace every live lookup, so the tests need no network."""
    names = {"Osaka": "오사카", "Paris": "파리"}

    def geocode(query):
        if query not in names:
            raise live.LiveDataError(f"'{query}' 도시를 찾지 못했습니다.")
        return {
            "key": query,
            "name": names[query],
            "country": "",
            "currency": "JPY" if query == "Osaka" else "EUR",
            "coordinates": (34.0, 135.0),
        }

    monkeypatch.setattr(live, "geocode", geocode)
    monkeypatch.setattr(live, "sights", lambda query, count: tuple(PLACES[:count]))
    monkeypatch.setattr(live, "malls", lambda query: ())
    monkeypatch.setattr(
        live,
        "forecast",
        lambda query: ({"date": today(), "high": 12.0, "low": 4.0, "rain": 0.0},),
    )
    monkeypatch.setattr(live, "exchange_rate", lambda day, base, target: (9.0, day))


def components_of(messages: list[dict]) -> dict:
    return {c["id"]: c for c in messages[1]["updateComponents"]["components"]}


def test_composes_requested_sections_for_any_city(offline):
    plan = composition_plan({"cities": ["Osaka"], "sections": ["map", "exchange"]})
    summary, messages = compose_travel_messages(plan)
    components = components_of(messages)
    assert summary == "오사카 | 지도 → 환율"
    assert components["root"]["children"] == ["map_section", "exchange_section"]
    assert components["world_map"]["connect"] is False
    data = messages[2]["updateDataModel"]["value"]
    assert (data["base"], data["target"]) == ("JPY", "KRW")


def test_three_day_route_keeps_every_stop(offline):
    plan = composition_plan({"cities": ["Osaka"], "sections": ["route"], "days": 3})
    summary, messages = compose_travel_messages(plan)
    components = components_of(messages)
    assert summary == "오사카 | 3일 동선"
    assert messages[0]["createSurface"]["catalogId"] == TRAVEL_CATALOG
    assert [len(components[f"c0_day_{d}_stops"]["children"]) for d in (1, 2, 3)] == [
        2,
        2,
        2,
    ]
    assert [pin["day"] for pin in components["c0_route_map"]["stops"]] == [
        1,
        1,
        2,
        2,
        3,
        3,
    ]


def test_unknown_city_is_reported(offline):
    plan = composition_plan({"cities": ["Atlantis"], "sections": ["route"]})
    with pytest.raises(ValueError, match="찾지 못했습니다"):
        compose_travel_messages(plan)


def test_reads_json_wrapped_in_prose_and_survives_plain_text():
    assert parse_interpretation('네. ```json\n{"intent":"compose"}\n```') == {
        "intent": "compose"
    }
    assert parse_interpretation("오사카는 지원하지 않습니다.") == {"intent": "clarify"}


def test_visiting_order_goes_to_the_nearest_next_place():
    places = [{"point": (0, 0)}, {"point": (0, 5)}, {"point": (0, 1)}]
    assert [p["point"][1] for p in live.visiting_order(places)] == [0, 1, 5]


def test_form_sequence_from_conditions_to_confirmed_itinerary(offline):
    _, [form] = handle_submission({"name": "submit_restart", "context": {}})
    assert components_of(form["data"]["messages"])["cities"]["component"] == "TextField"

    _, (result, next_form) = handle_submission(
        {
            "name": "submit_trip",
            "context": {
                "cities": "Osaka, Paris",
                "sections": ["route"],
                "days": 2,
                "date": today(),
            },
        }
    )
    assert result["data"]["plan"]["cities"] == ["Osaka", "Paris"]
    components = components_of(next_form["data"]["messages"])
    assert components["submit_itinerary"]["action"]["event"]["context"]["days"] == 2

    summary, [confirmed] = handle_submission(
        {
            "name": "submit_itinerary",
            "context": {
                "stops": ["Osaka:Q3", "Osaka:Q1", "Osaka:Q2"],
                "memo": "늦게 출발",
                "days": 2,
            },
        }
    )
    components = components_of(confirmed["data"]["messages"])
    assert summary == "3곳으로 일정을 확정했습니다."
    assert components["c0_confirmed_1"]["text"] == "1일차  명소1 → 명소2"
    assert components["c0_confirmed_2"]["text"] == "2일차  명소3"
    assert components["confirmed_memo"]["text"] == "메모: 늦게 출발"


@pytest.mark.parametrize(
    ("name", "context"),
    [
        ("submit_trip", {"cities": "", "sections": ["route"], "date": "2026-12-08"}),
        ("submit_itinerary", {"stops": [], "memo": "", "days": 1}),
        ("submit_itinerary", {"stops": ["Osaka:Q99"], "memo": "", "days": 1}),
        ("submit_itinerary", {"stops": ["Osaka:Q1"], "memo": "x" * 201, "days": 1}),
        ("submit_unknown", {}),
    ],
)
def test_rejects_invalid_form_submissions(offline, name, context):
    with pytest.raises(ValueError):
        handle_submission({"name": name, "context": context})
