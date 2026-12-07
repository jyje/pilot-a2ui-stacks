"""Sample project transactions and A2UI controls for their analysis."""

from datetime import date
from random import Random
from statistics import median, quantiles
from typing import NamedTuple

CATALOG = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
MONTHS = ("Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
TEAMS = ("Platform", "Product", "Operations")
CATEGORIES = ("Cloud", "Software", "Contractors", "Travel")
BASE_BUDGET = 80_000


class Transaction(NamedTuple):
    day: date
    team: str
    category: str
    amount: int


def sample_transactions() -> tuple[Transaction, ...]:
    rng = Random(27)
    return tuple(
        Transaction(
            date(2026, month, rng.randint(1, 28)),
            team,
            category,
            rng.randint(low, high) * (100 + 5 * (month - 7)) // 100,
        )
        for month in range(7, 13)
        for team in TEAMS
        for category, (low, high) in zip(
            CATEGORIES, ((140, 780), (40, 320), (260, 1250), (35, 420)), strict=True
        )
        for _ in range(3)
    )


TRANSACTIONS = sample_transactions()
TEAM_FILTERS = {f"team_{team.lower()}": team for team in TEAMS}
CATEGORY_FILTERS = {f"category_{category.lower()}": category for category in CATEGORIES}
PERIODS = {"period_all": 0, "period_recent": 3}
ACTIONS = {
    "team_all": "All teams",
    **TEAM_FILTERS,
    "category_all": "All types",
    **CATEGORY_FILTERS,
    "period_all": "Jul–Dec",
    "period_recent": "Oct–Dec",
    "increase_budget": "Increase budget by $5,000",
    "simulate_spend": "Model expenses +10%",
    "reset_simulation": "Reset simulation",
}
INITIAL = {
    "team": "All",
    "category": "All",
    "period": 0,
    "budget": BASE_BUDGET,
    "simulation": False,
}


def budget_update(state: dict) -> dict:
    team, category, period = state["team"], state["category"], state["period"]
    rows = sorted(
        (
            row
            for row in TRANSACTIONS
            if row.day.month >= 7 + period
            and team in ("All", row.team)
            and category in ("All", row.category)
        ),
        reverse=True,
    )
    amounts = [row.amount for row in rows]
    actual = sum(amounts)
    projected = actual * 110 // 100 if state["simulation"] else actual
    full_spend = sum(row.amount for row in TRANSACTIONS)
    full_projected = full_spend * 110 // 100 if state["simulation"] else full_spend
    by_month = [
        sum(row.amount for row in rows if row.day.month == month)
        for month in range(7, 13)
    ]
    by_category = {
        kind: sum(row.amount for row in rows if row.category == kind)
        for kind in CATEGORIES
    }
    p90 = quantiles(amounts, n=10, method="inclusive")[8]
    recent = [
        f"{row.day:%b %d} · {row.team} · {row.category} · ${row.amount:,}"
        for row in rows[:5]
    ]
    data = {
        **state,
        "scope": f"{team if team != 'All' else 'All teams'} · {category if category != 'All' else 'All types'} · {MONTHS[period]}–Dec",
        "total": f"{len(rows)} transactions · ${actual:,} filtered spend",
        "stats": f"Mean ${actual / len(rows):,.0f} · Median ${median(amounts):,.0f} · P90 ${p90:,.0f}",
        "forecast": f"Filtered projection: ${projected:,} ({'+10% scenario' if state['simulation'] else 'baseline'})",
        "budget_status": f"Portfolio budget: ${state['budget']:,} · Projected usage {full_projected / state['budget']:.0%}",
        **{
            f"month_{i}": f"{name}  {'▰' * max(1, round(amount / max(by_month) * 10)) if amount else '–'}  ${amount:,}"
            for i, (name, amount) in enumerate(zip(MONTHS, by_month, strict=True))
        },
        **{
            f"group_{i}": f"{kind}: ${amount:,} ({amount / actual:.0%})"
            for i, (kind, amount) in enumerate(by_category.items())
        },
        **{f"record_{i}": recent[i] if i < len(recent) else "" for i in range(5)},
    }
    return {
        "version": "1.0",
        "updateDataModel": {"surfaceId": "budget", "path": "/", "value": data},
    }


def budget_components() -> list[dict]:
    sections = {
        "filters": (
            "Filters",
            ["scope", "team_controls", "category_controls", "period_controls"],
        ),
        "summary": ("Spend overview", ["total", "stats", "forecast", "budget_status"]),
        "trend": ("Monthly spend", [f"month_{i}" for i in range(6)]),
        "groups": ("Cost breakdown", [f"group_{i}" for i in range(4)]),
        "recent": ("Latest matching transactions", [f"record_{i}" for i in range(5)]),
        "scenario": (
            "Budget and scenarios",
            ["increase_budget", "simulate_spend", "reset_simulation"],
        ),
    }
    controls = {
        "team_controls": ["team_all", *TEAM_FILTERS],
        "category_controls": ["category_all", *CATEGORY_FILTERS],
        "period_controls": list(PERIODS),
    }
    components = [{"id": "root", "component": "Column", "children": list(sections)}]
    for key, (title, children) in sections.items():
        components.extend(
            [
                {"id": key, "component": "Card", "child": f"{key}_body"},
                {
                    "id": f"{key}_body",
                    "component": "Column",
                    "children": [f"{key}_title", *children],
                },
                {
                    "id": f"{key}_title",
                    "component": "Text",
                    "text": title,
                },
            ]
        )
        for field in children:
            if field in controls:
                components.append(
                    {"id": field, "component": "Column", "children": controls[field]}
                )
            elif field not in ACTIONS:
                components.append(
                    {"id": field, "component": "Text", "text": {"@path": f"/{field}"}}
                )
    for name, label in ACTIONS.items():
        label_id = f"{name}_label"
        components.extend(
            [
                {
                    "id": name,
                    "component": "Button",
                    "child": label_id,
                    "action": {
                        "event": {
                            "name": name,
                            "context": {key: {"@path": f"/{key}"} for key in INITIAL},
                        }
                    },
                },
                {"id": label_id, "component": "Text", "text": label},
            ]
        )
    return components


def apply_budget_action(action: dict) -> dict:
    name = action["name"]
    if name not in ACTIONS or action["sourceComponentId"] != name:
        raise ValueError("Unknown budget action")
    state = {key: action["context"][key] for key in INITIAL}
    if (
        state["team"] not in ("All", *TEAMS)
        or state["category"] not in ("All", *CATEGORIES)
        or type(state["period"]) is not int
        or state["period"] not in PERIODS.values()
        or type(state["budget"]) is not int
        or not BASE_BUDGET <= state["budget"] <= 200_000
        or type(state["simulation"]) is not bool
    ):
        raise ValueError("Invalid dashboard state")
    if name == "team_all" or name in TEAM_FILTERS:
        state["team"] = TEAM_FILTERS.get(name, "All")
    elif name == "category_all" or name in CATEGORY_FILTERS:
        state["category"] = CATEGORY_FILTERS.get(name, "All")
    elif name in PERIODS:
        state["period"] = PERIODS[name]
    elif name == "increase_budget":
        state["budget"] = min(state["budget"] + 5000, 200_000)
    else:
        state["simulation"] = name == "simulate_spend"
    return budget_update(state)
