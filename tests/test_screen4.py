"""Issue #33: Screen 4, Contract vs. spot.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"4 Contract vs. spot" from the sidebar's Screen menu and the filters design.md
and mockup.py draw, then checks what the page shows against the acceptance
criterion it is named after (AC-25 to AC-31, AC-42).

The data-layer figures already reconcile to independent SQL in
test_contract_vs_spot.py (#22), test_contract_spot_gap.py (#23) and
test_price_swing.py (#24). The figures the screen works out itself (the gap
by fuel, the years contract was cheaper, and the five biggest savings added
together) get their own reconciliation tests here.

Year filter: single-year figures follow it. The ten-year figures (years
cheaper, ten-year saving, price swings, tolling with no cost) always cover
2015-2024 and follow only the state and fuel filters.
"""

import re

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from dashboard.charts import ACCENT, NEUTRAL
from dashboard.metrics import read_sql
from test_contract_spot_gap import _raw as _raw_gaps
from test_screen1 import (
    APP, CHANGE_BOX, _decode, _element_text, _leaves, chart_labels, charts,
    page_text, shows_count, shows_money, shows_percent,
)
from test_screen3 import table_rows

SCREEN = "4 Contract vs. spot"  # the Screen menu option, as mockup.py names it
FUEL_NAMES = {"coal": "Coal", "natural_gas": "Natural gas",
              "petroleum": "Petroleum", "petroleum_coke": "Petroleum coke"}


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def open_screen(year="2024", state="All", fuel="All"):
    """Open the app, go to Screen 4, set its filters, and return the page."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu or SCREEN not in menu[0].options:
        pytest.fail(f"Screen 4 not built yet: no '{SCREEN}' in the Screen menu (Issue #33)")
    menu[0].set_value(SCREEN).run()
    for key, value in (("s4_year", year), ("s4_state", state), ("s4_fuel", fuel)):
        boxes = [s for s in at.selectbox if s.key == key]
        if not boxes:
            pytest.fail(f"Screen 4 not built yet: no '{key}' filter in the sidebar (Issue #33)")
        if boxes[0].value != value:
            boxes[0].set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def table_with(at, *columns) -> pd.DataFrame:
    """The table on the page that has all these column headings, as text."""
    for el in at.dataframe:
        if set(columns) <= set(el.value.columns):
            return el.value.astype(str).replace(r"\\\$", "$", regex=True)
    pytest.fail(f"no table on the screen has the columns {columns}")


def fuel_row(df: pd.DataFrame, fuel: str) -> pd.Series:
    row = df[df["Fuel"] == fuel]
    assert len(row) == 1, f"expected one row for {fuel}, got {len(row)}"
    return row.iloc[0]


def years_stated(text: str, fuel_pattern: str) -> set[int]:
    """Each "N of 10" that is the first one to follow this fuel's name on a line."""
    found = re.findall(rf"{fuel_pattern}[^\n]*?\b(\d+) of 10\b", text, re.IGNORECASE)
    return {int(n) for n in found}


FUEL_PATTERN = {"coal": r"\bcoal\b", "natural_gas": r"\bgas\b",
                "petroleum": r"\bpetroleum\b(?! coke)", "petroleum_coke": r"\bpetroleum coke\b"}


def bar_chart(at, first_label_part: str):
    """The (labels, values) of the bar chart with a bar whose name contains this."""
    for fig in charts(at):
        for trace in fig.get("data", []):
            labels, values = _decode(trace.get("y")), _decode(trace.get("x"))
            if trace.get("type") == "bar" and any(first_label_part in str(v) for v in labels):
                return [str(v) for v in labels], [float(v) for v in values]
    pytest.fail(f"no bar chart has a bar named like '{first_label_part}'")


def _yearly_prices(engine, start, end, state=None) -> pd.DataFrame:
    """Price per MMBtu by year, fuel and contract kind, summed in pandas by contract code."""
    raw = read_sql(
        engine,
        """
        SELECT date_part('year', report_date)::int AS year, fuel_group_code AS fuel,
               contract_type_code AS code, SUM(total_fuel_cost)::float8 AS cost,
               SUM(fuel_received_units * fuel_mmbtu_per_unit)::float8 AS mmbtu
        FROM fuel_receipt
        WHERE report_date >= make_date(:a, 1, 1) AND report_date < make_date(:b + 1, 1, 1)
          AND total_fuel_cost IS NOT NULL AND fuel_group_code IS NOT NULL
          AND (CAST(:state AS text) IS NULL OR state = :state)
        GROUP BY 1, 2, 3
        """,
        {"a": start, "b": end, "state": state},
    )
    raw["kind"] = raw["code"].map({"C": "contract", "NC": "contract", "S": "spot", "T": "tolling"})
    sums = raw.dropna(subset=["kind"]).groupby(["year", "fuel", "kind"])[["cost", "mmbtu"]].sum()
    return (sums["cost"] / sums["mmbtu"]).unstack("kind")


# ---------------------------------------------------------------- reconciliation


def test_ac25_gap_by_fuel_bars_reconcile_to_independent_sql(engine):
    """The bars equal contract price minus spot price, rebuilt from raw deliveries."""
    prices = _yearly_prices(engine, 2024, 2024).loc[2024]
    want = (prices["contract"] - prices["spot"]).sort_values(ascending=False)
    labels, values = bar_chart(open_screen(), "Natural gas")
    assert labels == [FUEL_NAMES[f] for f in want.index]
    assert values == pytest.approx(list(want), abs=1e-6)


@pytest.mark.parametrize("state", ["All", "TX"])
def test_ac26_years_cheaper_reconcile_to_independent_sql(engine, state):
    """The "N of 10 years" counts equal counts rebuilt from raw deliveries."""
    w = _yearly_prices(engine, 2015, 2024, None if state == "All" else state)
    both = w.dropna(subset=["contract", "spot"])
    cheaper = (both["contract"] < both["spot"]).groupby("fuel").sum()
    text = page_text(open_screen(state=state))
    for fuel in ("coal", "natural_gas"):
        if len(both.xs(fuel, level="fuel")) == 10:
            assert int(cheaper[fuel]) in years_stated(text, FUEL_PATTERN[fuel]), (
                f"{fuel}: contract cheaper in {int(cheaper[fuel])} of 10 years not stated ({state})"
            )
    gas = w.xs("natural_gas", level="fuel")
    tolling = int(((gas["tolling"] < gas["contract"]) & (gas["tolling"] < gas["spot"])).sum())
    assert tolling in years_stated(text, r"\btolling\b"), (
        f"tolling gas cheaper than both in {tolling} of 10 years not stated ({state})"
    )


def test_ac42_top_five_saving_sum_reconciles_to_independent_sql(engine):
    """The change box's "five plants" amount equals the five biggest savings added up."""
    want = _raw_gaps(engine, 2024, 2024)["saving"].nlargest(5).sum() / 1e6
    box = _change_box(open_screen())
    assert shows_money(box, want, "M", 1), f"the change box does not cite ${want:,.1f}M"


# ---------------------------------------------------------------- acceptance


PRICES = {"Coal": (2.486, 2.276), "Natural gas": (2.778, 2.772),
          "Petroleum": (19.681, 18.510), "Petroleum coke": (2.963, 2.359)}


def test_ac25_contract_spot_and_tolling_price_by_fuel_2024():
    at = open_screen()
    prices = table_with(at, "Fuel", "Contract", "Spot", "Tolling")
    for fuel, (contract, spot) in PRICES.items():
        row = fuel_row(prices, fuel)
        assert shows_money(row["Contract"], contract, "", 3), f"{fuel} contract ${contract:.3f}"
        assert shows_money(row["Spot"], spot, "", 3), f"{fuel} spot ${spot:.3f}"
    assert shows_money(fuel_row(prices, "Natural gas")["Tolling"], 2.697, "", 3)
    for fuel, price, deliveries in (("Coal", 3.622, 11), ("Petroleum", 21.984, 53)):
        cell = fuel_row(prices, fuel)["Tolling"]
        assert shows_money(cell, price, "", 3), f"{fuel} tolling ${price:.3f}"
        assert re.search(rf"\b{deliveries} deliveries\b", cell), (
            f"{fuel} tolling does not say it rests on {deliveries} deliveries"
        )
    text = page_text(at).lower()
    assert re.search(r"(all four fuels|every fuel)", text), "'contract costs more for every fuel'"
    assert re.search(r"(under|less than) (a|one) cent", text), "gas 'by under a cent' not said"


def test_ac25_gas_keeps_its_color():
    """Issue #88, design.md Color: gas is amber on Screens 1-2, so it is amber on the
    gap-by-fuel bars too, and no other fuel takes the amber."""
    at = open_screen()
    for fig in charts(at):
        for trace in fig.get("data", []):
            names = [str(n) for n in _decode(trace.get("y"))]
            if trace.get("type") == "bar" and "Natural gas" in names:
                colors = dict(zip(names, trace["marker"]["color"]))
                assert colors == {name: ACCENT if name == "Natural gas" else NEUTRAL
                                  for name in FUEL_NAMES.values()}
                return
    pytest.fail("no bar chart has a bar for natural gas")


def test_ac26_years_contract_was_cheaper_than_spot_2015_to_2024():
    text = page_text(open_screen())
    for fuel, years in (("coal", 5), ("natural_gas", 2), ("petroleum", 1),
                        ("petroleum_coke", 9)):
        assert years in years_stated(text, FUEL_PATTERN[fuel]), (
            f"{fuel}: contract cheaper in {years} of 10 years not stated"
        )
    assert 8 in years_stated(text, r"\btolling\b"), (
        "tolling gas cheaper than both in 8 of 10 years not stated"
    )
    assert re.search(r"2015\s*[–-]\s*2024", text), "the ten years are not named"


def test_ac27_tolling_third_group_with_notes_and_unlabelled_on_own_line():
    at = open_screen()
    table_with(at, "Fuel", "Contract", "Spot", "Tolling")
    text = page_text(at)
    low = text.lower()
    assert re.search(r"did not choose", low), "no note that Meridian did not choose the price"
    assert re.search(r"2015\s*[–-]\s*2024[^\n]*25\.5%|25\.5%[^\n]*2015\s*[–-]\s*2024", text), (
        "tolling with no cost (25.5%) not shown with its years, 2015–2024"
    )
    assert re.search(r"tolling[^\n]*(left out|exclud|not in)[^\n]*(same-plant|saving)", low), (
        "the page does not say tolling is left out of same-plant comparisons and savings"
    )
    assert re.search(r"\b2 deliveries\b[^\n]*no contract label|no contract label[^\n]*\b2 deliveries\b",
                     low), "the 2 deliveries with no contract label are not on their own line"


@pytest.mark.parametrize("state", ["TX", "FL"])
def test_ac27_tolling_group_and_share_under_a_state_filter(engine, state):
    at = open_screen(state=state)
    table_with(at, "Fuel", "Contract", "Spot", "Tolling")
    t = metrics.tolling_unpriced_share(engine, 2015, 2024, state).iloc[0]
    if t["tolling_deliveries"]:
        assert shows_percent(page_text(at), float(t["share"]) * 100), (
            f"{state}'s tolling share with no cost, {float(t['share']):.1%}, not shown"
        )


def test_ac28_62_comparisons_31_costlier_and_the_10_percent_rule_2024():
    text = page_text(open_screen())
    assert re.search(r"\b31 of 62\b|\bof 62\b[^\n]*\b31\b", text), "'31 of 62' not shown"
    assert re.search(r"\b10% rule\b", text), "the 10% rule is not named"
    assert re.search(r"at least 10%", text), "the 10% rule is not explained"


def test_ac28_selection_with_no_comparisons_shows_a_note_not_an_error():
    at = open_screen(state="RI", fuel="Coal")
    text = page_text(at)
    assert not shows_money(text, 153.6, "M", 1), "the all-state saving shows under a filter"
    assert re.search(r"(?i)nothing to show|no (data|deliveries|comparisons)", text), (
        "an empty selection shows no note"
    )


TOP_FIVE = [  # name part, state, contract, spot, saving in $M (AC-29, AC-30)
    ("Spurlock", "KY", 3.11, 2.55, 35.4),
    ("Cumberland", "TN", 3.34, 2.20, 22.9),
    ("Gaston", "AL", 6.66, 5.61, 19.8),
    ("Williams", "SC", 4.81, 4.06, 11.2),
    ("Towantic", "CT", 3.92, 2.87, 10.2),
]


def test_ac29_top_five_plants_by_dollars_2024():
    plants = table_with(open_screen(), "Plant", "Fuel", "Contract", "Spot", "Estimated saving")
    assert len(plants) == 10, "the table lists the top 10 by dollars (design.md Q11)"
    for (_, row), (name, state, contract, spot, _saving) in zip(plants.iterrows(), TOP_FIVE):
        assert name in row["Plant"], f"expected {name} next, got {row['Plant']}"
        assert re.search(rf"\b{state}\b", " ".join(row)), f"{name}: state {state} not shown"
        assert "gas" in row["Fuel"].lower() if name == "Towantic" else row["Fuel"] == "Coal"
        assert shows_money(row["Contract"], contract, "", 2), f"{name} contract ${contract:.2f}"
        assert shows_money(row["Spot"], spot, "", 2), f"{name} spot ${spot:.2f}"


def test_ac30_estimated_saving_2024_and_over_ten_years():
    at = open_screen()
    text = page_text(at)
    assert shows_money(text, 153.6, "M", 1), "2024 saving $153.6M not shown"
    assert re.search(r"\b31 plants\b", text), "'across 31 plants' not shown"
    assert shows_money(text, 2310.5, "M", 1), "ten-year saving $2,310.5M not shown"
    assert shows_count(text, 574, "", 0), "574 comparisons behind the ten-year saving not shown"
    plants = table_with(at, "Plant", "Estimated saving")
    for (_, row), (name, *_, saving) in zip(plants.iterrows(), TOP_FIVE):
        assert shows_money(row["Estimated saving"], saving, "M", 1), f"{name} saving ${saving}M"
    labels, values = bar_chart(at, "Spurlock")
    assert [round(v / 1e6, 1) for v in values[:5]] == [s for *_, s in TOP_FIVE]
    for label, (name, *_) in zip(labels, TOP_FIVE):
        assert name in label, f"the saving chart does not follow the table's order: {labels[:5]}"


@pytest.mark.parametrize("year, state, fuel", [("2024", "TX", "All"), ("2024", "All", "Coal"),
                                               ("2023", "All", "All")])
def test_ac30_saving_follows_the_filters(engine, year, state, fuel):
    s = None if state == "All" else state
    f = {v: k for k, v in FUEL_NAMES.items()}.get(fuel)
    text = page_text(open_screen(year, state, fuel))
    one = metrics.estimated_saving(engine, int(year), int(year), s, f).iloc[0]
    ten = metrics.estimated_saving(engine, 2015, 2024, s, f).iloc[0]
    assert shows_money(text, one["saving"] / 1e6, "M", 1), f"{year} saving not shown"
    assert re.search(rf"\b{int(one['costlier'])} of {int(one['comparisons'])}\b"
                     rf"|\bof {int(one['comparisons'])}\b[^\n]*\b{int(one['costlier'])}\b", text)
    assert shows_money(text, ten["saving"] / 1e6, "M", 1), "ten-year saving not shown"


SWINGS = {"Coal": (6.4, 22.9), "Natural gas": (48.2, 51.0),
          "Petroleum": (30.7, 26.4), "Petroleum coke": (39.5, 43.5)}


def test_ac31_price_swings_by_fuel_and_spot_price_risk():
    at = open_screen()
    swings = table_with(at, "Fuel", "Contract swing", "Spot swing")
    for fuel, (contract, spot) in SWINGS.items():
        row = fuel_row(swings, fuel)
        assert shows_percent(row["Contract swing"], contract), f"{fuel} contract {contract}%"
        assert shows_percent(row["Spot swing"], spot), f"{fuel} spot {spot}%"
    text = page_text(at).lower()
    assert "price risk" in text, "the page does not say spot carries price risk"
    assert re.search(r"(most clearly|clearest)[^\n]*coal|coal[^\n]*(most clearly|clearest)", text), (
        "the page does not say the risk is clearest for coal"
    )


def _change_box(at) -> str:
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    return box


def open_text(at) -> str:
    """What a viewer reads without opening a tab: everything outside the tabs, every
    tab's label, and the first tab's contents (the one open when the screen loads).
    The change box itself is left out."""
    def walk(node):
        children = getattr(node, "children", None)
        if children is None:
            yield _element_text(node)
            return
        first_tab = True
        for key in sorted(children):
            child = children[key]
            if type(child).__name__ == "Tab":
                yield str(child.label)
                if not first_tab:
                    continue  # a closed tab: only its label shows
                first_tab = False
            yield from walk(child)
    return "\n".join(t for t in walk(at.main) if CHANGE_BOX not in t).replace("\\$", "$")


def test_ac42_change_box_figures_shown_outside_closed_tab():
    """design.md, Every screen's frame: nothing the change box cites is hidden behind a
    closed tab (Issue #86). Each plant the box names carries its own saving in the box,
    the five add up to the box's total, and every other figure the box cites is on the
    screen outside a closed tab."""
    at = open_screen()
    box = _change_box(at)
    own = set()
    for name, *_, saving in TOP_FIVE:
        assert re.search(rf"{name}[^$;]*\${saving:.1f}M", box), (
            f"the box names {name} without its ${saving:.1f}M saving next to it"
        )
        own.add(f"${saving:.1f}M")
    own.add(f"${sum(s for *_, s in TOP_FIVE):.1f}M")  # $99.5M, the five added up
    seen = open_text(at)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\b\d[\d,]* of \d[\d,]*\b", box)
    hidden = [c for c in cited if c not in own and c not in seen]
    assert not hidden, f"the box cites figures shown only in a closed tab: {hidden}"


def test_ac42_screen_ends_with_change_box_citing_a_shown_figure():
    at = open_screen()
    box = _change_box(at)
    rest = page_text(at, skip_change_box=True)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\b\d[\d,]* of \d[\d,]*\b", box)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"
    assert "price" in box.lower() and "spot" in box.lower(), (
        "the recommendation does not weigh spot's price risk (R4.4)"
    )


# ---------------------------------------------------------------- review fixes (PR #68)


PARTIAL = "2025 (Partial: Jan–Nov, preliminary)"


def test_review1_2025_wording_is_not_garbled():
    text = page_text(open_screen(year=PARTIAL))
    assert "2015–2024, preliminary" not in text, "the 2025 label is cut into the ten years"
    assert "preliminary))" not in text and "((" not in text, "double brackets"


def test_review2_contract_codes_are_labelled_as_assumed():
    text = page_text(open_screen())
    assert re.search(r"tolling = T[^\n]*assumed", text), "code meanings not said to be assumed"


def test_review3_missing_data_line_gives_energy_amounts():
    text = page_text(open_screen())
    line = next(l for l in text.splitlines() if l.startswith("Missing data:"))
    assert shows_count(line, 924, "M", 0) and shows_percent(line, 4.4), "unpriced energy"
    assert shows_count(line, 0.8, "M", 1), "energy of the unlabelled deliveries"


@pytest.mark.parametrize("state", ["AK", "FL"])
def test_review4_thin_swings_do_not_drive_headline_or_advice(state):
    at = open_screen(state=state)
    text = page_text(at)
    assert "1902.9 times" not in text and not re.search(r"spot petroleum coke swings", text)
    assert re.search(r"\(2 yearly changes\)", " ".join(table_rows(at))), "thin swing not flagged"
    thin = "petroleum coke" if state == "FL" else "petroleum"
    assert not re.search(rf"price risk[^\n]*\b{thin}\b", _change_box(at))


def test_review4_headline_caption_and_advice_pick_the_same_fuel():
    at = open_screen(state="FL")
    text = page_text(at)
    assert re.search(r"spot coal swings [\d.]+ times", text)
    assert re.search(r"most clearly for coal", text)
    assert "coal's spot price swung" in _change_box(at)


def test_review5_blank_swings_are_not_called_calmer():
    text = page_text(open_screen(state="CA", fuel="Coal"))
    assert "did not swing more" not in text
    assert re.search(r"(?i)too few yearly changes", text)


def test_review5_nothing_compared_shows_no_zero_saving():
    text = page_text(open_screen(state="CO", fuel="Natural gas"))
    assert "$0.0M" not in text.split("Over 2015")[0], "a $0.0M saving where nothing was compared"
    assert "no plant paid more" not in text.lower()
    assert re.search(r"(?i)no plant met the 10% rule", text)


def test_review5_near_equal_swings_are_called_about_the_same():
    text = page_text(open_screen(state="NJ", fuel="Natural gas"))
    assert "about the same" in text
    assert "1.0 times" not in text


def test_review5_uncomparable_fuel_is_named_and_state_is_in_headline():
    text = page_text(open_screen(state="CO"))
    assert "all 2 fuels" not in text and "every fuel" not in text
    assert re.search(r"(?i)natural gas can't be compared", text)
    line = next(l for l in text.splitlines() if l.startswith("Contract cost more than spot for coal"))
    assert "CO" in line


def test_review6_no_arrows_on_comparisons_that_are_not_changes():
    at = open_screen()
    arrows = {m.label: m.proto.direction for m in at.metric}
    none = type(at.metric[0].proto).MetricDirection.Value("NONE")
    for label, direction in arrows.items():
        if label == "Estimated saving, 2024":  # a real change against 2023
            assert direction != none
        else:
            assert direction == none, f"{label} shows an arrow"


def test_review7_change_box_names_each_plants_fuel():
    box = _change_box(open_screen())
    assert re.search(r"renegotiate the coal contracts at[^;]*Spurlock[^;]*Williams", box)
    assert re.search(r"natural gas contract at[^;]*Towantic", box)
    assert "2024" in box


def test_review8_yearly_average_reconciles_to_independent_sql(engine):
    want = _raw_gaps(engine, 2015, 2024)["saving"].sum() / 10 / 1e6
    tile = next(m for m in open_screen().metric if m.label == "Estimated saving, 2015–2024")
    assert shows_money(tile.delta.replace("\$", "$"), want, "M", 1)


def test_review8_tolling_share_matches_the_shared_data_function(engine):
    t = metrics.tolling_unpriced_share(engine, 2015, 2024).iloc[0]
    assert shows_percent(page_text(open_screen()), float(t["share"]) * 100)
