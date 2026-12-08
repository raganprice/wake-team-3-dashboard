"""The house style holds: the chart helpers draw what design.md promises.

These run without the database. They guard the rules every view relies on,
so a change to dashboard/charts.py that breaks one shows up here first.
"""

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
    assert app.metric[0].delta == "+$13 vs last year"


def test_kpi_row_shortens_large_values_and_their_comparison():
    def page():
        from dashboard import charts

        charts.kpi_row([{"label": "Spend", "value": 53.889e9, "kind": "money",
                         "delta": -4.1e9, "versus": "vs 2023"}])

    app = AppTest.from_function(page).run()
    assert app.metric[0].value == "$53.9B"
    assert app.metric[0].delta == "-$4.1B vs 2023"
