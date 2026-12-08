"""Issue #31: Screen 2, Gas vs. coal, and prices.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"2 Gas vs. coal, and prices" from the sidebar's Screen menu and the filters
design.md draws (Start year, End year, State), then checks what the page
shows against the acceptance criterion it is named after (AC-10 to AC-16,
AC-42).

The figures already reconcile to independent SQL in test_fuel_share.py (#17)
and test_price_trends.py (#18). Two figures are new on this screen and
reconcile here: the percent change in price by fuel, and energy with no cost
reported by year.

As in test_screen1.py, a figure counts as shown when a viewer can read it
anywhere on the page; format is free, precision is not.
"""

import re

import pytest
from streamlit.testing.v1 import AppTest

from conftest import scalar
from dashboard import metrics
from dashboard.charts import ACCENT
from dashboard.metrics import read_sql
from test_screen1 import (
    APP, CHANGE_BOX, _decode, _element_text, _leaves, charts, page_text,
    shows_money, shows_percent,
)

SCREEN = "2 Gas vs. coal, and prices"  # the Screen menu option, as mockup.py names it
TREND_YEARS = list(range(2015, 2025))
MMBTU = "fuel_received_units * fuel_mmbtu_per_unit"


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def open_screen(start="2015", end="2024", state="All"):
    """Open the app, go to Screen 2, set its filters, and return the page."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu or SCREEN not in menu[0].options:
        pytest.fail(f"Screen 2 not built yet: no '{SCREEN}' in the Screen menu (Issue #31)")
    menu[0].set_value(SCREEN).run()
    for key, value in (("s2_start", start), ("s2_end", end), ("s2_state", state)):
        box = _box(at, key)
        if str(box.value) != value:
            box.set_value(type(box.value)(value)).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    return at


def _box(at, key):
    boxes = [s for s in at.selectbox if s.key == key]
    if not boxes:
        pytest.fail(f"Screen 2 not built yet: no '{key}' filter in the sidebar (Issue #31)")
    return boxes[0]


def text_of(at, skip_change_box=False) -> str:
    """The page's text, including the titles of expandable sections."""
    titles = "\n".join(str(e.label) for e in at.expander)
    return page_text(at, skip_change_box) + "\n" + titles.replace("\\$", "$")


def lines_with(text: str, *patterns: str) -> list[str]:
    """The lines (or table rows) that match every pattern, ignoring case."""
    return [line for line in text.splitlines()
            if all(re.search(p, line, re.IGNORECASE) for p in patterns)]


def trend_charts(at):
    """Each line chart as {line name: {year: value}}."""
    found = []
    for fig in charts(at):
        series = {}
        for trace in fig.get("data", []):
            if "lines" not in str(trace.get("mode", "")):
                continue
            years = [int(float(str(x)[:4])) for x in _decode(trace.get("x"))]
            values = [float(v) for v in _decode(trace.get("y"))]
            series[str(trace.get("name", ""))] = dict(zip(years, values))
        if series:
            found.append(series)
    return found


def share_lines(at):
    """The fuel-share line chart: one line per fuel, each year's share as a fraction."""
    for series in trend_charts(at):
        names = [n.lower() for n in series]
        if any("gas" in n for n in names) and any("coal" in n for n in names):
            return series
    pytest.fail("no line chart of fuel share by year (gas and coal lines)")


def line_for(series, word):
    return next(values for name, values in series.items() if word in name.lower())


def assert_shares_add_to_100(series, years):
    for year in years:
        total = sum(values.get(year, 0.0) for values in series.values())
        assert total == pytest.approx(1.0, abs=0.0005), (
            f"{year}: the fuel lines add to {total:.2%}, not 100%"
        )


def assert_trend_axis_stops_at(at, end):
    """Every line chart's year axis is pinned to stop at `end` (Issue #85).

    Left to size itself, the chart stretches to fit the line labels and shows
    an empty next year, so the axis needs a fixed range.
    """
    found = 0
    for fig in charts(at):
        if not any("lines" in str(t.get("mode", "")) for t in fig.get("data", [])):
            continue
        found += 1
        span = fig.get("layout", {}).get("xaxis", {}).get("range")
        assert span, f"the year axis has no fixed end, so it can run past {end}"
        assert end <= float(span[1]) <= end + 0.5, (
            f"the year axis ends at {span[1]}, not at {end}"
        )
    assert found, "no trend chart on the screen"


# ---------------------------------------------------------------- reconciliation


def _price(engine, fuel, year):
    """M3 for one fuel and year, reached by a date range and a priced-only filter."""
    return scalar(
        engine,
        f"""SELECT (SUM(total_fuel_cost) / SUM({MMBTU}))::float8
            FROM fuel_receipt
            WHERE fuel_group_code = :f AND total_fuel_cost IS NOT NULL
              AND state IS NOT NULL
              AND report_date >= make_date(:y, 1, 1) AND report_date < make_date(:y + 1, 1, 1)""",
        {"f": fuel, "y": year},
    )


def test_ac13_percent_change_by_fuel_reconciles_to_independent_sql(engine):
    text = text_of(open_screen())
    shown = [abs(float(p)) for p in re.findall(r"(\d+(?:\.\d+)?)%", text)]
    for fuel in ("coal", "natural_gas", "petroleum", "petroleum_coke"):
        change = 100 * (_price(engine, fuel, 2024) / _price(engine, fuel, 2015) - 1)
        assert any(round(v, 1) == round(abs(change), 1) for v in shown), (
            f"{fuel}: price change {change:+.1f}% since 2015 not shown"
        )


@pytest.mark.parametrize("state", [None, "TX", "KS"])
def test_g4_unpriced_energy_by_year_reconciles_to_independent_sql(engine, state):
    got = metrics.unpriced_by_year(engine, 2015, 2024, state)
    assert list(got["year"].astype(int)) == TREND_YEARS
    # Another road: unpriced = all energy minus priced energy.
    want = read_sql(
        engine,
        f"""SELECT EXTRACT(YEAR FROM report_date)::int AS year,
                   SUM({MMBTU})::float8 AS mmbtu,
                   (SUM({MMBTU}) - COALESCE(SUM({MMBTU})
                       FILTER (WHERE total_fuel_cost IS NOT NULL), 0))::float8 AS unpriced
            FROM fuel_receipt
            WHERE report_date >= DATE '2015-01-01' AND report_date < DATE '2025-01-01'
              AND (CAST(:s AS text) IS NULL OR state = :s)
            GROUP BY 1 ORDER BY 1""",
        {"s": state},
    )
    assert got["mmbtu"].to_numpy(float) == pytest.approx(want["mmbtu"].to_numpy(float))
    assert got["unpriced_mmbtu"].to_numpy(float) == pytest.approx(
        want["unpriced"].to_numpy(float), abs=1.0)
    assert got["unpriced_share"].to_numpy(float) == pytest.approx(
        (want["unpriced"] / want["mmbtu"]).to_numpy(float), abs=1e-6)


# ---------------------------------------------------------------- acceptance


def test_ac10_gas_rises_and_coal_falls_2015_to_2024():
    at = open_screen()
    series = share_lines(at)
    gas, coal = line_for(series, "gas"), line_for(series, "coal")
    assert sorted(gas) == TREND_YEARS and sorted(coal) == TREND_YEARS
    assert (round(100 * gas[2015], 1), round(100 * gas[2024], 1)) == (41.1, 67.9)
    assert (round(100 * coal[2015], 1), round(100 * coal[2024], 1)) == (57.9, 31.8)
    text = text_of(at)
    for pct in (41.1, 67.9, 57.9, 31.8):
        assert shows_percent(text, pct), f"share {pct}% not shown"


def test_ac11_page_names_2018_as_the_year_gas_overtook_coal():
    at = open_screen()
    text = text_of(at)
    assert lines_with(text, r"gas", r"\b2018\b", r"overtook|since|led|ahead"), (
        "the page does not name 2018 as the year gas overtook coal"
    )
    assert shows_percent(text, 50.7) and shows_percent(text, 48.5), "2018 shares not shown"
    series = share_lines(at)
    gas, coal = line_for(series, "gas"), line_for(series, "coal")
    assert gas[2017] <= coal[2017]
    assert all(gas[y] > coal[y] for y in range(2018, 2025))


@pytest.mark.parametrize("state, start", [("TX", 2015), (None, 2019)])
def test_ac11_gas_already_ahead_is_not_called_an_overtake(engine, state, start):
    """Gas was ahead in the first year chosen, so no year in the range is an overtake."""
    assert metrics.gas_overtake_year(engine, start, 2024, state).empty
    text = text_of(open_screen(start=str(start), state=state or "All"))
    assert "overtook" not in text.lower(), "the page claims an overtake that did not happen"
    assert lines_with(text, r"gas", r"led", r"every year"), "the page does not say gas led every year"


def test_ac12_state_counts_where_gas_leads_coal_2015_and_2024():
    text = text_of(open_screen())
    assert lines_with(text, r"gas", r"\b19\b", r"\b33\b", r"\b49\b"), (
        "'gas leads coal in 19 of 49 states in 2015 and 33 in 2024' not stated"
    )
    assert lines_with(text, r"coal[^\n]*\b15\b|\b15\b[^\n]*coal", r"lead"), (
        "'coal still leads in 15 states' not stated"
    )
    assert lines_with(text, r"neither", r"\b1\b"), "'1 state has neither' not stated"


PRICES = [
    ("Coal", 2.222, 2.467, "up"),
    ("Natural gas", 3.264, 2.769, "down"),
    ("Petroleum", 12.242, 19.239, "up"),
    ("Petroleum coke", 1.836, 2.961, "up"),
]


def test_ac13_price_per_mmbtu_by_fuel_2015_and_2024_with_direction():
    text = text_of(open_screen())
    direction = {"up": r"\bup\b|▲|↑|\+", "down": r"\bdown\b|▼|↓|[-−]\$?\d"}
    for fuel, start, end, way in PRICES:
        assert shows_money(text, start, "", 3), f"{fuel} 2015 price ${start} not shown"
        assert shows_money(text, end, "", 3), f"{fuel} 2024 price ${end} not shown"
        rows = lines_with(text, fuel, re.escape(f"{start:.3f}"), re.escape(f"{end:.3f}"))
        assert rows, f"{fuel}: no row or sentence gives both prices together"
        assert any(re.search(direction[way], r, re.IGNORECASE) for r in rows), (
            f"{fuel} is not marked as {way}: {rows}"
        )


def test_ac14_state_view_counts_where_gas_and_coal_prices_moved():
    at = open_screen()
    text = text_of(at)
    assert lines_with(text, r"gas", r"\b38\b", r"\b47\b"), "gas lower in 38 of 47 not stated"
    assert lines_with(text, r"gas", r"higher[^\n]*\b8\b|\b8\b[^\n]*higher"), (
        "gas higher in 8 states not stated"
    )
    assert lines_with(text, r"coal", r"\b25\b", r"\b35\b"), "coal higher in 25 of 35 not stated"
    assert lines_with(text, r"coal", r"lower[^\n]*\b9\b|\b9\b[^\n]*lower"), (
        "coal lower in 9 states not stated"
    )
    by_state = [d.value for d in at.dataframe
                if len(d.value) >= 47 and "TX" in d.value.to_string()]
    assert by_state, "no table of prices by state (at least the 47 states with gas in both years)"


def test_ac15_blended_price_split_into_price_and_mix_effect():
    at = open_screen()
    text = text_of(at)
    assert shows_money(text, 2.669, "", 3) and shows_money(text, 2.699, "", 3)
    assert re.search(r"\+\s?\$0\.030", text), "the +$0.030 total change is not shown"
    assert re.search(r"[-−–]\s?\$0\.023", text), "the -$0.023 price effect is not shown"
    assert re.search(r"\$0\.053", text), "the +$0.053 fuel-mix effect is not shown"
    bars = []
    for fig in charts(at):
        for trace in fig.get("data", []):
            if trace.get("type") == "bar":
                bars.append(sorted(float(v) for v in _decode(trace.get("x"))
                                   if not isinstance(v, str)))
    three = [v for v in bars if [round(x, 3) for x in v] == [-0.023, 0.030, 0.053]]
    assert three, f"no bars for price effect, mix effect and total; got {bars}"
    price, total, mix = three[0]
    assert price + mix == pytest.approx(total, abs=1e-9)


@pytest.mark.parametrize("state", ["All", "TX", "KS"])
def test_ac16_years_run_2015_to_2024_and_each_years_shares_add_to_100(state):
    at = open_screen(state=state)
    for key in ("s2_start", "s2_end"):
        assert [str(o) for o in _box(at, key).options] == [str(y) for y in TREND_YEARS], (
            f"{key} must offer 2015-2024 only"
        )
    for series in trend_charts(at):
        for name, values in series.items():
            assert set(values) <= set(TREND_YEARS), f"{name} draws years outside 2015-2024"
    assert_shares_add_to_100(share_lines(at), TREND_YEARS)


def test_ac16_a_chosen_year_range_limits_the_trend_lines():
    at = open_screen("2017", "2020")
    series = share_lines(at)
    assert sorted(line_for(series, "gas")) == [2017, 2018, 2019, 2020]
    assert_shares_add_to_100(series, range(2017, 2021))


@pytest.mark.parametrize("start, end", [("2015", "2024"), ("2017", "2020")])
def test_ac16_trend_axis_ends_2024(start, end):
    assert_trend_axis_stops_at(open_screen(start, end), int(end))


def test_g4_missing_data_line_covers_the_selection():
    """G4: the page says how much energy has no cost reported (4.4% in 2024)."""
    text = text_of(open_screen())
    assert "no cost reported" in text.lower()
    assert shows_percent(text, 4.4), "2024's 4.4% with no cost reported not shown"


def test_ac42_screen_ends_with_change_box_citing_a_shown_figure():
    at = open_screen()
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    rest = text_of(at, skip_change_box=True)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\d+ of \d+", box)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"


# ---------------------------------------------------------------- review findings (PR #63)


def change_box_of(at) -> str:
    return next(i.value for i in at.info if CHANGE_BOX in i.value).replace("\\$", "$")


def headlines(at) -> str:
    """The takeaway and the section headlines."""
    return "\n".join(e.value for e in list(at.title) + list(at.subheader)).replace("\\$", "$")


@pytest.mark.parametrize("state", ["NH", "DE"])
def test_review1_a_price_of_zero_backs_no_claim_or_advice(state):
    at = open_screen(state=state)
    said = headlines(at) + "\n" + change_box_of(at)
    assert not re.search(r"gas[^\n;]*(cheaper|dearer|price rose)", said, re.IGNORECASE), said
    assert "the blended price rose" not in said and "the blended price fell" not in said
    assert "barely moved" not in said
    assert "recorded as $0" in text_of(at)


@pytest.mark.parametrize("state", ["ME", "HI", "DE"])
def test_review2_a_missing_price_is_not_called_no_price_rise(state):
    box = change_box_of(open_screen(state=state))
    assert "neither gas nor coal shows a price rise" not in box
    assert "can't be compared" in box, box


def test_review3_only_the_year_without_cost_is_named(engine):
    priced = {y: scalar(engine, """SELECT COUNT(total_fuel_cost) FROM fuel_receipt
                  WHERE state = 'ME' AND fuel_group_code IS NOT NULL
                    AND report_date >= make_date(:y, 1, 1)
                    AND report_date < make_date(:y + 1, 1, 1)""", {"y": y})
              for y in (2015, 2024)}
    assert priced[2015] and not priced[2024]
    text = text_of(open_screen(state="ME"))
    assert "No cost was reported in 2024" in text
    assert "No cost was reported in 2015" not in text


def test_review4_coal_is_not_still_ahead_when_gas_led_at_the_start():
    said = headlines(open_screen("2018", "2019", "NC"))
    assert "still led" not in said and "Coal led gas in NC in 2019" in said, said


def test_review4_a_one_year_lead_reads_as_one_year():
    said = headlines(open_screen(state="AR"))
    assert "from 2024 to 2024" not in said and "Gas led coal in AR in 2024" in said, said


def test_review5_share_tiles_show_the_starting_share_not_a_percent_change():
    deltas = {m.label: m.delta for m in open_screen().metric}
    assert deltas["Gas share of energy"] == "up from 41.1% in 2015"
    assert deltas["Coal share of energy"] == "down from 57.9% in 2015"


def test_review6_an_earlier_end_year_is_named():
    at = open_screen("2015", "2016")
    said = headlines(at) + "\n" + change_box_of(at)
    assert "since 2015" not in said and "from 2015 to 2016" in said, said


def test_review7_small_missing_amounts_do_not_print_as_zero():
    assert "0.000B" not in text_of(open_screen(state="DE"))


def test_review8_the_price_headline_states_each_number_to_one_decimal():
    assert ("Gas got 15.2% cheaper since 2015; coal (+11.0%), petroleum (+57.2%) and "
            "petroleum coke (+61.2%) rose") in headlines(open_screen())
    assert re.search(r"Petroleum \([+-]\d+\.\d%\)", headlines(open_screen(state="HI")))


@pytest.mark.parametrize("state, larger", [("All", "Fuel-mix effect"), ("TX", "Price effect")])
def test_review10_the_larger_effect_is_highlighted(state, larger):
    for fig in charts(open_screen(state=state)):
        for trace in fig.get("data", []):
            names = [str(v) for v in _decode(trace.get("y"))]
            if "Price effect" in names:
                colors = dict(zip(names, trace["marker"]["color"]))
                assert [n for n, c in colors.items() if c == ACCENT] == [larger], colors
                return
    pytest.fail("no price-or-mix chart")
