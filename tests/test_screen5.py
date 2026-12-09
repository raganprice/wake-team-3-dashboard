"""Issue #34: Screen 5, Fuel cost vs. customer prices.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"5 Fuel cost vs. customer prices" from the sidebar's Screen menu and the
filters design.md draws (Start year, End year, State, Customer class), then
checks what the page shows against the acceptance criterion it is named
after (AC-32 to AC-36, AC-42).

The per-state figures already reconcile to independent SQL in
test_customer_price.py (#25) and test_co_movement.py (#26). Three figures
are new on this screen, added up across states by the screen itself, and
reconcile here to SQL that takes another road (date ranges instead of
EXTRACT, a self-join instead of FIRST_VALUE, LAG and Postgres's own corr()
instead of pandas): the middle state's 2024 index, the "33 of 46 states move
together" count, and the "100 of 223" fall-together total.

As in test_screen1.py, a figure counts as shown when a viewer can read it
anywhere on the page; format is free, precision is not.
"""

import re

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from dashboard.metrics import read_sql
from test_screen1 import (
    APP, CHANGE_BOX, _decode, _element_text, _leaves, chart_labels, charts, page_text,
    shows_count, shows_money, shows_percent,
)
from test_screen2 import assert_trend_axis_stops_at

SCREEN = "5 Fuel cost vs. customer prices"  # the Screen menu option, as mockup.py names it
CLASSES = {"All": None, "Residential": "residential",
           "Commercial": "commercial", "Industrial": "industrial"}


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def open_screen(start="2015", end="2024", state="All", customer_class="All"):
    """Open the app, go to Screen 5, set its filters, and return the page."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu or SCREEN not in menu[0].options:
        pytest.fail(f"Screen 5 not built yet: no '{SCREEN}' in the Screen menu (Issue #34)")
    menu[0].set_value(SCREEN).run()
    for key, value in (("s5_start", start), ("s5_end", end), ("s5_state", state),
                       ("s5_class", customer_class)):
        box = _box(at, key)
        if str(box.value) != value:
            box.set_value(type(box.value)(value)).run()
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    return at


def _box(at, key):
    boxes = [s for s in at.selectbox if s.key == key]
    if not boxes:
        pytest.fail(f"Screen 5 not built yet: no '{key}' filter in the sidebar (Issue #34)")
    return boxes[0]


def text_of(at, skip_change_box=False) -> str:
    """The page's text, including the titles of expandable sections."""
    titles = "\n".join(str(e.label) for e in at.expander)
    return page_text(at, skip_change_box) + "\n" + titles.replace("\\$", "$")


def lines_with(text: str, *patterns: str) -> list[str]:
    """The lines (or table rows) that match every pattern, ignoring case."""
    return [line for line in text.splitlines()
            if all(re.search(p, line, re.IGNORECASE) for p in patterns)]


def table_rows(at) -> list[str]:
    """Every row of every table on the page, as one line of text each."""
    rows = []
    for el in at.dataframe:
        df = el.value.astype(str)
        rows += [" ".join(r) for r in df.itertuples(index=False)]
    return [r.replace("\\$", "$") for r in rows]


def index_lines(at) -> dict[str, dict[int, float]]:
    """The index chart: {'fuel': {year: index}, 'price': {year: index}}."""
    for fig in charts(at):
        series = {}
        for trace in fig.get("data", []):
            if "lines" not in str(trace.get("mode", "")):
                continue
            name = str(trace.get("name", "")).lower()
            years = [int(float(str(x)[:4])) for x in _decode(trace.get("x"))]
            values = [float(v) for v in _decode(trace.get("y"))]
            key = "fuel" if "fuel" in name else "price" if ("price" in name or
                                                            "customer" in name) else None
            if key:
                series[key] = dict(zip(years, values))
        if {"fuel", "price"} <= set(series):
            return series
    pytest.fail("no line chart with a fuel-cost line and a customer-price line")


def shows_score(text: str, score: float) -> bool:
    """True when the page shows this correlation to two decimals, sign included."""
    digits = re.escape(f"{abs(score):.2f}")
    sign = r"[-–−]" if score < 0 else r"(?<![-–−])"
    return re.search(rf"{sign}{digits}(?!\d)", text) is not None


def _state_years(start=2015, end=2024):
    """Fuel cost and customer price per state x year, for states with both in every year.

    Another road to M15: date ranges on report_date (not EXTRACT), and the
    complete-series rule applied with GROUP BY ... HAVING.
    """
    return f"""
        WITH f AS (
            SELECT state, EXTRACT(YEAR FROM report_date)::int AS year,
                   SUM(total_fuel_cost)
                       / NULLIF(SUM(fuel_received_units * fuel_mmbtu_per_unit), 0) AS fuel
            FROM fuel_receipt
            WHERE total_fuel_cost IS NOT NULL AND fuel_group_code IS NOT NULL
              AND state IS NOT NULL
              AND report_date >= make_date({start}, 1, 1)
              AND report_date < make_date({end + 1}, 1, 1)
            GROUP BY 1, 2
        ), p AS (
            SELECT state, report_year::int AS year,
                   SUM(sales_revenue) / SUM(sales_mwh) AS price
            FROM retail_sales
            WHERE service_type = 'bundled' AND sales_revenue > 0 AND sales_mwh > 0
              AND report_year >= {start} AND report_year <= {end}
            GROUP BY 1, 2
        ), j AS (
            SELECT state, year, fuel, price FROM f JOIN p USING (state, year)
            WHERE fuel IS NOT NULL
        ), k AS (
            SELECT j.* FROM j
            JOIN (SELECT state FROM j GROUP BY state HAVING COUNT(*) = {end - start + 1}) c
              USING (state)
        ), d AS (
            SELECT state, year,
                   fuel / NULLIF(LAG(fuel) OVER w, 0) - 1 AS df,
                   price / NULLIF(LAG(price) OVER w, 0) - 1 AS dp
            FROM k WINDOW w AS (PARTITION BY state ORDER BY year)
        )
    """


# ---------------------------------------------------------------- reconciliation


def test_ac32_middle_state_2024_index_reconciles_to_independent_sql(engine):
    """The 104.2 and 121.4 equal a median taken in SQL over a 2015-to-2024 self-join."""
    want = read_sql(engine, _state_years() + """
        SELECT COUNT(*) AS states,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY a.fuel / NULLIF(b.fuel, 0) * 100)::float8 AS fuel,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY a.price / NULLIF(b.price, 0) * 100)::float8 AS price
        FROM k a JOIN k b ON a.state = b.state AND a.year = 2024 AND b.year = 2015
    """).iloc[0]
    at = open_screen()
    text = text_of(at)
    assert shows_count(text, float(want["fuel"]), "", 1), (
        f"the middle state's 2024 fuel-cost index {want['fuel']:.1f} is not shown"
    )
    assert shows_count(text, float(want["price"]), "", 1), (
        f"the middle state's 2024 customer-price index {want['price']:.1f} is not shown"
    )
    lines = index_lines(at)
    assert lines["fuel"][2024] == pytest.approx(float(want["fuel"]), abs=0.05)
    assert lines["price"][2024] == pytest.approx(float(want["price"]), abs=0.05)


def test_ac34_states_moving_together_reconciles_to_postgres_corr(engine):
    """The "33 of 46" equals a count of Postgres corr() over LAG-built yearly changes."""
    want = read_sql(engine, _state_years() + """
        , s AS (SELECT state, corr(df, dp) AS r FROM d WHERE df IS NOT NULL GROUP BY state)
        SELECT COUNT(r) AS scored, COUNT(*) FILTER (WHERE r > 0) AS positive FROM s
    """).iloc[0]
    scored, positive = int(want["scored"]), int(want["positive"])
    text = text_of(open_screen())
    assert lines_with(text, rf"\b{positive}\b", rf"\b{scored}\b"), (
        f"no line shows {positive} of {scored} states moving together"
    )


def test_ac35_fall_together_total_reconciles_to_independent_sql(engine):
    """The "100 of 223" equals a count of LAG-built yearly falls in SQL."""
    want = read_sql(engine, _state_years() + """
        SELECT COUNT(*) FILTER (WHERE df < 0) AS fuel_falls,
               COUNT(*) FILTER (WHERE df < 0 AND dp < 0) AS both_fall
        FROM d
    """).iloc[0]
    falls, both = int(want["fuel_falls"]), int(want["both_fall"])
    text = text_of(open_screen())
    assert re.search(rf"\b{both}\b[^.\n]*\b{falls}\b", text), (
        f"the page does not show {both} of {falls} state-years falling together"
    )
    assert shows_percent(text, 100 * both / falls), f"{both / falls:.1%} not shown"


# ---------------------------------------------------------------- acceptance


def test_ac32_national_picture_2015_to_2024_all_states_all_classes():
    at = open_screen()
    text = text_of(at)
    for amount, decimals in ((103.47, 2), (124.58, 2), (2.669, 3), (2.699, 3)):
        assert shows_money(text, amount, "", decimals), f"${amount} not shown"
    assert shows_percent(text, 20.4), "customer price +20.4% not shown"
    assert shows_percent(text, 1.1), "fuel cost +1.1% not shown"
    assert shows_count(text, 47, "", 0), "the 47 states with both measures are not stated"
    for index in (104.2, 121.4):
        assert shows_count(text, index, "", 1), f"middle state's 2024 index {index} not shown"
    lines = index_lines(at)
    assert lines["fuel"][2015] == pytest.approx(100, abs=0.05), "fuel-cost line not 100 in 2015"
    assert lines["price"][2015] == pytest.approx(100, abs=0.05), "price line not 100 in 2015"
    assert lines["fuel"][2024] == pytest.approx(104.2, abs=0.05)
    assert lines["price"][2024] == pytest.approx(121.4, abs=0.05)


@pytest.mark.parametrize("state, fuel_index, price_index", [("TX", 85.1, 112.1),
                                                             ("FL", 89.3, 119.4)])
def test_ac33_state_view_2024_index(state, fuel_index, price_index):
    at = open_screen(state=state)
    lines = index_lines(at)
    assert lines["fuel"][2024] == pytest.approx(fuel_index, abs=0.05), (
        f"{state}: fuel-cost index {lines['fuel'][2024]:.1f} in 2024, not {fuel_index}"
    )
    assert lines["price"][2024] == pytest.approx(price_index, abs=0.05), (
        f"{state}: customer-price index {lines['price'][2024]:.1f} in 2024, not {price_index}"
    )
    text = text_of(at)
    assert shows_count(text, fuel_index, "", 1), f"{state}: {fuel_index} not stated"
    assert shows_count(text, price_index, "", 1), f"{state}: {price_index} not stated"


STRONGEST = [("KY", 0.97), ("HI", 0.96), ("TN", 0.92)]
WEAKEST = [("WY", -0.59), ("NE", -0.58), ("OH", -0.55)]


def test_ac34_states_ranked_by_how_closely_fuel_cost_and_customer_price_move(engine):
    at = open_screen()
    text = text_of(at)

    # The counts: 46 scored, 33 positive, 18 at 0.5 or higher, 13 negative.
    assert lines_with(text, r"\b33\b", r"\b46\b"), "no line shows 33 of 46 states"
    assert lines_with(text, r"\b18\b", r"0\.5"), "18 states at 0.5 or higher not stated"
    assert lines_with(text, r"\b13\b", r"negative|opposite"), "13 negative states not stated"

    # The ranked bars: strongest first, weakest first, with their scores.
    labels = chart_labels(at)
    top = [s for s, _ in STRONGEST]
    bottom = [s for s, _ in WEAKEST]
    assert any(l[:3] == top for l in labels), f"no bar chart starts {top}; got {labels}"
    assert any(l[:3] == bottom for l in labels), f"no bar chart starts {bottom}; got {labels}"
    for state, score in STRONGEST + WEAKEST:
        assert shows_score(text, score), f"{state} {score:+.2f} not shown"

    # The label, every scored state in the full list, and the ones that can't be scored.
    assert "indicative: nine yearly changes per state" in text.lower(), (
        "the ranking is not labelled 'indicative: nine yearly changes per state'"
    )
    scores = metrics.co_movement(engine, 2015, 2024)
    rows = " ".join(table_rows(at))
    for state in scores.loc[scores["correlation"].notna(), "state"]:
        assert re.search(rf"\b{state}\b", rows), f"{state} missing from the full list of 46"
    for state in scores.loc[scores["correlation"].isna(), "state"]:
        assert re.search(rf"\b{state}\b", text), f"{state} can't be scored but isn't listed"


def test_ac35_fall_together_rate_2015_to_2024():
    at = open_screen()
    text = text_of(at)
    assert re.search(r"\b100\b[^.\n]*\b223\b", text), "100 of 223 state-years not shown"
    assert shows_percent(text, 44.8), "fall-together rate 44.8% not shown"
    assert re.search(r"\b19\b[^.\n]*\b20\b", text), (
        "'customer price was higher in 19 of the 20 states with lower fuel cost' not stated"
    )
    assert table_rows(at), "no table of the fall-together rate by state"


@pytest.mark.parametrize("customer_class", ["All", "Residential"])
def test_ac36_association_only_missing_states_no_2025_and_class_recomputes(
        engine, customer_class):
    at = open_screen(customer_class=customer_class)
    text = text_of(at)
    cls = CLASSES[customer_class]

    # Association only.
    assert "association only" in text.lower(), "the page does not say 'association only'"

    # States with customer data but no fuel data, or an incomplete series, are listed.
    customer_states = set(metrics.customer_price(engine, 2015, 2024, cls)["state"])
    complete = set(metrics.indexed_change(engine, 2015, 2024, cls)["state"])
    assert re.search(r"\bDC\b|District of Columbia", text), "DC (no fuel data) not listed"
    assert re.search(r"\bVT\b|Vermont", text), "Vermont (no fuel data) not listed"
    for state in sorted(customer_states - complete):
        assert re.search(rf"\b{state}\b", text), f"{state} has an incomplete series but isn't listed"

    # No 2025: it is neither offered in the year filters nor drawn.
    for key in ("s5_start", "s5_end"):
        assert "2025" not in [str(o) for o in _box(at, key).options], f"{key} offers 2025"
    lines = index_lines(at)
    assert 2025 not in lines["fuel"] and 2025 not in lines["price"], "the chart draws 2025"
    for el in at.dataframe:
        assert "2025" not in el.value.astype(str).to_string(), "a table shows 2025"

    # Both lines recomputed for the chosen class: the middle state's index each year.
    idx = metrics.indexed_change(engine, 2015, 2024, cls)
    middle = idx.groupby("year")[["fuel_index", "price_index"]].median()
    for year, row in middle.iterrows():
        year = int(year)
        assert lines["fuel"][year] == pytest.approx(row["fuel_index"], abs=0.05), (
            f"{customer_class}: fuel-cost line {year} is not the middle state's index"
        )
        assert lines["price"][year] == pytest.approx(row["price_index"], abs=0.05), (
            f"{customer_class}: customer-price line {year} is not the middle state's index"
        )

    # The national customer price follows the class too.
    national = metrics.customer_price(engine, 2015, 2024, cls, national=True)
    for year in (2015, 2024):
        price = float(national.loc[national["year"] == year, "price"].iloc[0])
        assert shows_money(text, price, "", 2), (
            f"{customer_class}: national customer price ${price:.2f} for {year} not shown"
        )


@pytest.mark.parametrize("start, end", [("2015", "2024"), ("2017", "2020")])
def test_ac16_trend_axis_ends_2024(start, end):
    assert_trend_axis_stops_at(open_screen(start, end), int(end))


def test_ac42_screen_ends_with_change_box_citing_a_shown_figure():
    at = open_screen()
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    rest = text_of(at, skip_change_box=True)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\b\d[\d,]* of \d[\d,]*\b", box)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"


# ---------------------------------------------------------------- Issue #81: whose figure is it
#
# Review F5: the takeaway and tiles quote national figures (+20.4%, +1.1%), the
# chart and change box middle-state ones (121.4 and 104.2, so +21.4% and +4.2%),
# and nothing said which was which. AC-32 gives both sets; each must say whose it is.

NATIONAL = {  # AC-32: the national picture, 2015-2024, all states, all classes
    "customer price +20.4%": r"(?<![\d.])20\.4%",
    "fuel cost +1.1%": r"(?<![\d.])1\.1%",
    "$103.47": r"\$103\.47(?!\d)", "$124.58": r"\$124\.58(?!\d)",
    "$2.669": r"\$2\.669(?!\d)", "$2.699": r"\$2\.699(?!\d)",
}
MIDDLE_STATE = {  # AC-32: the middle state's 2024 index, 2015 = 100
    "customer price index 121.4": r"(?<![\d.$])121\.4(?!\d)",
    "fuel cost index 104.2": r"(?<![\d.$])104\.2(?!\d)",
    "customer price +21.4%": r"(?<![\d.])21\.4%",
    "fuel cost +4.2%": r"(?<![\d.])4\.2%",
}


def worded_pieces(at) -> list[str]:
    """Each piece of text a viewer reads as one unit: takeaway, caption, tile, headline,
    paragraph, tab title, section title, change box.

    Charts and tables are left out: the headline above each names whose figures it draws.
    """
    pieces = [str(t.label) for t in at.tabs] + [str(e.label) for e in at.expander]
    for el in _leaves(at.main):
        if type(el).__name__ == "Dataframe" or getattr(getattr(el, "proto", None), "spec", None):
            continue
        pieces.append(_element_text(el))
    return [p.replace("\\$", "$") for p in pieces if p.strip()]


def test_ac32_figures_labelled_national_or_middle_state():
    """Every national figure on Screen 5 says "national"; every middle-state one says so."""
    pieces = worded_pieces(open_screen())
    unlabelled = []
    for figures, label, word in ((NATIONAL, r"national", "national"),
                                 (MIDDLE_STATE, r"middle[ -]state", "middle state")):
        for name, pattern in figures.items():
            for piece in pieces:
                if re.search(pattern, piece) and not re.search(label, piece, re.IGNORECASE):
                    unlabelled.append(f"{name} without '{word}': {piece[:120]!r}")
    assert not unlabelled, "figures shown without saying whose they are:\n" + "\n".join(unlabelled)


def test_ac42_change_box_quotes_national_figures():
    """The change box quotes the national +20.4% and +1.1% the takeaway leads with."""
    at = open_screen()
    boxes = [p for p in worded_pieces(at) if CHANGE_BOX in p]
    assert boxes, "Screen 5 has no change box"
    box = boxes[-1]
    assert shows_percent(box, 20.4), f"the change box does not quote customer price +20.4%: {box!r}"
    assert shows_percent(box, 1.1), f"the change box does not quote fuel cost +1.1%: {box!r}"
    assert re.search(r"national", box, re.IGNORECASE), (
        f"the change box does not say its figures are national: {box!r}"
    )


# ---------------------------------------------------------------- Issue #87: every tile has a comparison
# design.md Style rules: each headline number is shown against a comparison.
# The fall-together rate is set against how often customer price fell when
# fuel cost rose; "33 of 46 states move together" has no fair comparison, so
# its tile goes (the count stays in the Move together tab's label). A chosen
# state's move-together score is set against the middle scored state's.

FALL_TILE = "Fell together"


def fall_tile(at):
    found = [m for m in at.metric if m.label.startswith(FALL_TILE)]
    assert len(found) == 1, f"expected one '{FALL_TILE}' tile, got {[m.label for m in at.metric]}"
    return found[0]


def _rise_years(engine):
    """Years fuel cost rose, and of those the years customer price fell, by LAG in SQL."""
    want = read_sql(engine, _state_years() + """
        SELECT COUNT(*) FILTER (WHERE df > 0) AS fuel_rises,
               COUNT(*) FILTER (WHERE df > 0 AND dp < 0) AS price_falls
        FROM d
    """).iloc[0]
    return int(want["fuel_rises"]), int(want["price_falls"])


def test_ac35_rise_years_reconcile_to_independent_sql(engine):
    rises, falls = _rise_years(engine)
    got = metrics.fall_together(engine, 2015, 2024)
    assert int(got["fuel_rises"].sum()) == rises
    assert int(got["price_falls_on_rise"].sum()) == falls
    delta = fall_tile(open_screen()).delta or ""
    assert re.search(rf"\b{falls}\b[^\n]*\b{rises}\b", delta), (
        f"the fall-together tile does not compare with {falls} of {rises} fuel-cost rises: {delta!r}"
    )
    assert shows_percent(delta, 100 * falls / rises), f"{falls / rises:.1%} not shown: {delta!r}"


def test_ac35_tiles_have_comparison():
    at = open_screen()
    blank = [m.label for m in at.metric if not (m.delta or "").strip()]
    assert not blank, f"tiles with no comparison: {blank}"
    assert not [m.label for m in at.metric if "Scored states" in m.label], (
        "the '33 of 46 states' tile has no fair comparison: drop it"
    )
    assert len(at.metric) >= 3, "the row needs three or four headline numbers"
    tile = fall_tile(at)
    assert shows_percent(tile.value, 44.8), tile.value
    assert "rose" in tile.delta and shows_percent(tile.delta, 22.0), tile.delta
    assert re.search(r"\b42 of 191\b", tile.delta), tile.delta


def test_ac34_state_score_against_the_middle_scored_state(engine):
    """TX's score tile sets it against the median of every scored state's
    score, taken here with Postgres corr() and percentile_cont."""
    want = read_sql(engine, _state_years() + """
        , s AS (SELECT state, corr(df, dp) AS r FROM d WHERE df IS NOT NULL GROUP BY state)
        SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY r)::float8 AS middle,
               MAX(r) FILTER (WHERE state = 'TX')::float8 AS tx
        FROM s WHERE r IS NOT NULL
    """).iloc[0]
    at = open_screen(state="TX")
    blank = [m.label for m in at.metric if not (m.delta or "").strip()]
    assert not blank, f"TX: tiles with no comparison: {blank}"
    tile = next(m for m in at.metric if m.label.startswith("Move-together score"))
    assert shows_score(tile.value, float(want["tx"])), tile.value
    assert "middle" in tile.delta and shows_score(tile.delta, float(want["middle"])), tile.delta
