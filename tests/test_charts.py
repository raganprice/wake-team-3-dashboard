"""The house style holds: the chart helpers draw what design.md promises.

These run without the database. They guard the rules every view relies on,
so a change to dashboard/charts.py that breaks one shows up here first.
"""

import re

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard import charts

REGIONS = pd.DataFrame(
    {"region": ["North", "South", "East", "West"], "sales": [80.0, 830.0, 380.0, 260.0]}
)


def test_numbers_are_written_the_house_way():
    assert charts.fmt(1234.4, "money") == "$1,234"
    assert charts.fmt(5.65, "money") == "$5.65"  # small amounts keep their cents
    assert charts.fmt(1234, "count") == "1,234"
    assert charts.fmt(0.1234, "percent") == "12.3%"


def test_large_numbers_are_shortened():
    assert charts.fmt(53.889e9, "money") == "$53.9B"
    assert charts.fmt(153.6e6, "money") == "$153.6M"
    assert charts.fmt(-23.7e6, "money") == "-$23.7M"
    assert charts.fmt(20.891e9, "count") == "20.9B"
    assert charts.fmt(999_999, "money") == "$999,999"


def test_ac9_exact_line_small_amounts_not_zero():
    """Review F13 (#84): Screen 1's exact-figures line (2020, TX, Petroleum)
    read "0.000B MMBtu" for 498,235. A small amount steps down to M, or to a
    plain number, and never rounds away to zero."""
    assert charts.exact(498_235, "count", "B") == "498,235"
    assert charts.exact(4.2e6, "count", "B") == "4.2M"
    assert charts.exact(250_000, "money", "B") == "$250,000"
    assert charts.exact(498_235, "count", "M") == "498,235"
    # Amounts the spec checks in B or M keep their precision.
    assert charts.exact(20.891e9, "count", "B") == "20.891B"
    assert charts.exact(0.924e9, "count", "B") == "0.924B"
    assert charts.exact(53.889e9, "money", "B") == "$53.889B"
    assert charts.exact(5479.3e6, "money", "M") == "$5,479.3M"
    assert charts.exact(2.699, "money", "") == "$2.699"


def test_ranked_bar_labels_use_the_short_form():
    spend = pd.DataFrame({"pair": ["TX gas", "FL gas"], "spend": [5479.3e6, 5111.6e6]})
    fig = charts.ranked_bar(spend, "pair", "spend")
    assert list(fig.data[0].text) == ["$5.5B", "$5.1B"]


def test_dollar_signs_are_not_read_as_math():
    assert charts.safe("$5.6B above, led by $1.2B") == r"\$5.6B above, led by \$1.2B"


def test_ranked_bar_puts_the_largest_on_top_in_the_accent():
    fig = charts.ranked_bar(REGIONS, "region", "sales")
    bar = fig.data[0]
    assert fig.layout.yaxis.categoryorder == "total ascending"  # largest drawn on top
    assert list(bar.y) == ["South", "East", "West", "North"]
    assert list(bar.marker.color) == [charts.ACCENT] + [charts.NEUTRAL] * 3


def test_ranked_bar_can_highlight_another_item():
    fig = charts.ranked_bar(REGIONS, "region", "sales", highlight="North")
    colors = dict(zip(fig.data[0].y, fig.data[0].marker.color))
    assert colors["North"] == charts.ACCENT
    assert colors["South"] == charts.NEUTRAL


def test_ranked_bar_keeps_only_the_top_items():
    fig = charts.ranked_bar(REGIONS, "region", "sales", top=2)
    assert list(fig.data[0].y) == ["South", "East"]


def test_trend_line_labels_the_latest_value():
    months = pd.DataFrame(
        {"month": pd.to_datetime(["2026-02-01", "2026-01-01"]), "orders": [120, 100]}
    )
    fig = charts.trend_line(months, "month", "orders", kind="count")
    assert fig.layout.annotations[0].text == "120"


def test_trend_line_can_draw_several_named_lines():
    shares = pd.DataFrame(
        {
            "year": [2015, 2024, 2015, 2024],
            "fuel": ["Gas", "Gas", "Coal", "Coal"],
            "share": [0.411, 0.679, 0.579, 0.318],
        }
    )
    fig = charts.trend_line(shares, "year", "share", kind="percent", series="fuel", highlight="Gas")
    colors = {trace.name: trace.line.color for trace in fig.data}
    assert colors == {"Gas": charts.ACCENT, "Coal": charts.NEUTRAL}
    assert sorted(a.text for a in fig.layout.annotations) == ["Coal 31.8%", "Gas 67.9%"]


def test_kpi_row_shows_each_tile_with_its_comparison():
    def page():
        from dashboard import charts

        charts.kpi_row(
            [
                {"label": "Revenue", "value": 2328.6, "kind": "money", "delta": 12.9, "versus": "vs last year"},
                {"label": "Customers", "value": 59, "kind": "count"},
            ]
        )

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["$2,329", "59"]
    assert app.metric[0].delta == r"+\$13 vs last year"


def test_kpi_row_shortens_large_values_and_their_comparison():
    def page():
        from dashboard import charts

        charts.kpi_row([{"label": "Spend", "value": 53.889e9, "kind": "money",
                         "delta": -4.1e9, "versus": "vs 2023"}])

    app = AppTest.from_function(page).run()
    assert app.metric[0].value == "$53.9B"
    assert app.metric[0].delta == r"-\$4.1B vs 2023"


# ------------------------------------------- Issue #80: tiles show in full


def _rules(css: str) -> list[tuple[str, dict[str, str]]]:
    """Each style rule as (selector, {property: value}), comments dropped."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = []
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        decls = {}
        for part in body.split(";"):
            if ":" in part:
                prop, value = part.split(":", 1)
                decls[prop.strip().lower()] = value.replace("!important", "").strip().lower()
        found.append((selector.strip(), decls))
    return found


def _wraps_in_full(css: str, testid: str) -> bool:
    """True when a rule reaches inside the tile part `testid` (Streamlit puts
    its one-line cut on the text inside, not the part itself) and lets that
    text wrap with nothing hidden."""
    inside = re.compile(rf'{testid}"\]\s*(>\s*)?(\*|div|p)\b')
    for selector, decls in _rules(css):
        if not any(inside.search(s) for s in selector.split(",")):
            continue
        if (decls.get("white-space") == "normal"
                and decls.get("overflow") == "visible"
                and decls.get("text-overflow", "clip") == "clip"):
            return True
    return False


def _page_css(app) -> str:
    """Every style block the page loaded."""
    return "\n".join(m.value for m in app.markdown if "<style" in m.value)


def test_ac23_tile_values_wrap_in_full():
    """AC-23's counts sit in tiles on Screen 3; review F1 saw '1,046 of …' and
    '4 of 4 fu…'. Each value shows whole and wraps rather than being cut."""
    def page():
        from dashboard import charts

        charts.control_room()
        charts.kpi_row([
            {"label": "Coal plants on one supplier", "value": "152 of 200", "kind": "text"},
            {"label": "Gas plants on one supplier", "value": "640 of 731", "kind": "text"},
            {"label": "Petroleum plants on one supplier", "value": "250 of 257", "kind": "text"},
            {"label": "Fuels with petroleum coke on one supplier", "value": "4 of 4 fuels",
             "kind": "text"},
        ])

    app = AppTest.from_function(page).run()
    assert [m.value for m in app.metric] == ["152 of 200", "640 of 731", "250 of 257", "4 of 4 fuels"]
    assert _wraps_in_full(charts.tile_wrap_css(), "stMetricValue"), \
        "no rule lets a tile's value wrap in full"
    assert charts.tile_wrap_css() in _page_css(app), "control_room() does not load the wrap rules"


def test_ac8_tile_labels_wrap_in_full():
    """AC-8's tile is labelled 'Energy with no cost reported'; review F3 saw
    'ENERGY WITH NO COST REP…'. Each label shows whole and wraps rather than
    being cut, on every page (cover included, as control_room() loads it)."""
    def page():
        from dashboard import charts

        charts.control_room()
        charts.kpi_row([
            {"label": "Energy bought (MMBtu)", "value": 20.891e9, "kind": "count"},
            {"label": "Energy with no cost reported", "value": 0.044, "kind": "percent"},
        ])

    app = AppTest.from_function(page).run()
    assert app.metric[1].label == "Energy with no cost reported"
    assert _wraps_in_full(charts.tile_wrap_css(), "stMetricLabel"), \
        "no rule lets a tile's label wrap in full"
    assert charts.tile_wrap_css() in _page_css(app), "control_room() does not load the wrap rules"


# ------------------------------------- Issue #82: dollar signs in comparisons


def test_ac15_tile_comparison_escapes_dollar_signs():
    """AC-15's blended-price tile reads '+$0.030 vs $2.669 in 2015'; review F2
    saw the $ signs vanish and the text between them turn into math. Every
    tile's comparison line keeps its dollar signs: each $ reaches Streamlit
    escaped, whichever way the tile builds its comparison."""
    def page():
        from dashboard import charts

        charts.kpi_row([
            # Screen 2's tile, as streamlit_app.py builds it
            {"label": "Blended price per MMBtu", "value": 2.699, "kind": "price",
             "delta": 0.030, "versus": "vs $2.669 in 2015"},
            # a tile that compares with an earlier value
            {"label": "Spend", "value": 53.9e9, "kind": "money",
             "was": {"value": 49.8e9, "when": "in 2015"}},
            # a text tile whose comparison is written out
            {"label": "Spend on one supplier", "value": "$1.2B of $3.4B", "kind": "text",
             "delta": "up $0.2B from $1.0B", "arrow": "off"},
        ])

    app = AppTest.from_function(page).run()
    deltas = [m.delta for m in app.metric]
    assert deltas[0] == r"+\$0.030 vs \$2.669 in 2015"
    for delta in deltas:
        assert not re.search(r"(?<!\\)\$", delta), f"bare $ in tile comparison: {delta!r}"
