"""Issue #35: Screen 6, Do the numbers tie out.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"6 Do the numbers tie out" from the sidebar's Screen menu and the filters
design.md and mockup.py draw, then checks what the page shows against the
acceptance criterion it is named after (AC-37 to AC-42).

The data-layer figures already reconcile to independent SQL in
test_bridge.py (#27) and test_limitations.py (#28). Under filters, the tests
here check what the screen shows against those same independent rebuilds.

The screen's two tables, as mockup.py heads them:
  bridge lines    "Bridge line", "Deliveries", "Amount"
  limitations     "Gap", "Amount", "Screens affected"
"""

import re

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from test_bridge import _scope, _want_lines, raw  # noqa: F401  (raw is a fixture)
from test_limitations import _want, deliveries, sales  # noqa: F401  (fixtures)
from test_screen1 import APP, page_text, shows_count, shows_money, shows_percent
from test_screen4 import _change_box, table_with

SCREEN = "6 Do the numbers tie out"  # the Screen menu option, as mockup.py names it
ALL_SCREENS = ["1 Where the money goes", "2 Gas vs. coal, and prices", "3 Suppliers",
               "4 Contract vs. spot", "5 Fuel cost vs. customer prices", SCREEN]
PARTIAL = "2025 (Partial: Jan–Nov, preliminary)"
PARTIAL_LABEL = "Partial: Jan–Nov, preliminary"

# How each bridge line is recognised in the "Bridge line" column.
LINES = {
    "unpriced": r"no cost",
    "negative_cost": r"negative",
    "zero_cost": r"zero",
    "no_contract_label": r"contract label",
    "tolling": r"tolling",
    "unclassified_fuel": r"unclassified",
    "part_year_2025": r"\b2025\b",
}
INSIDE = r"inside|included|already in|\byes\b"


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def pick_screen(at, screen):
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu or screen not in menu[0].options:
        pytest.fail(f"Screen 6 not built yet: no '{screen}' in the Screen menu (Issue #35)")
    menu[0].set_value(screen).run()
    assert not at.exception, [e.value for e in at.exception]


def open_screen(year="2024", state="All", fuel="All"):
    """Open the app, go to Screen 6, set its filters, and return the page."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    pick_screen(at, SCREEN)
    for key, value in (("s6_year", year), ("s6_state", state), ("s6_fuel", fuel)):
        boxes = [s for s in at.selectbox if s.key == key]
        if not boxes:
            pytest.fail(f"Screen 6 not built yet: no '{key}' filter in the sidebar (Issue #35)")
        if boxes[0].value != value:
            boxes[0].set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def bridge_row(at, line: str) -> pd.Series:
    table = table_with(at, "Bridge line", "Deliveries", "Amount")
    rows = table[table["Bridge line"].str.contains(LINES[line], case=False, regex=True)]
    assert len(rows) == 1, f"expected one bridge line for {line}, got {len(rows)}"
    return rows.iloc[0]


def row_text(row: pd.Series) -> str:
    return " ".join(row.astype(str))


def count_in(row: pd.Series) -> int:
    return int(float(row["Deliveries"].replace(",", "")))


def gap_rows(at) -> list[pd.Series]:
    table = table_with(at, "Gap", "Amount", "Screens affected")
    return [r for _, r in table.iterrows()]


def gap_row(at, pattern: str) -> pd.Series:
    rows = [r for r in gap_rows(at)
            if re.search(pattern, f"{r['Gap']} {r['Amount']}", re.IGNORECASE)]
    assert len(rows) == 1, f"expected one limitations line matching {pattern!r}, got {len(rows)}"
    return rows[0]


def screens_named(cell: str) -> set[int]:
    """The screen numbers in a cell such as "1, 2, 3" or "1–6"."""
    found = set()
    for low, high in re.findall(r"([1-6])\s*(?:–|-|to)\s*([1-6])", cell):
        found |= set(range(int(low), int(high) + 1))
    return found | {int(d) for d in re.findall(r"[1-6]", cell)}


def shows_amount(text: str, value: float) -> bool:
    """True when the page shows this dollar amount, to one decimal of B, M or less."""
    size = abs(value)
    if size >= 1e9:
        return shows_money(text, size / 1e9, "B", 1)
    if size >= 1e6:
        return shows_money(text, size / 1e6, "M", 1)
    if size >= 1e3:
        return shows_money(text, size / 1e3, "K", 0) or shows_money(text, size, "", 0)
    return shows_money(text, size, "", 0)


def labelled_estimate(text: str, figure: str) -> None:
    lines = [l for l in text.splitlines() if figure in l]
    assert lines, f"{figure} is not on the screen"
    for line in lines:
        assert re.search(r"\best(\.|imate)", line, re.IGNORECASE), (
            f"{figure} is shown without saying it is an estimate: {line[:120]!r}"
        )


# ---------------------------------------------------------------- acceptance


def test_ac37_2024_total_all_in_estimate_and_finance_note():
    text = page_text(open_screen())
    assert shows_money(text, 53.889, "B", 3), "dashboard total $53.889B not shown"
    assert shows_money(text, 56.658, "B", 3), "all-in $56.658B not shown"
    labelled_estimate(text, "56.658")
    assert metrics.FINANCE_NOTE in text, "the note on comparing with Finance's figure is missing"


@pytest.mark.parametrize("year, option", [(2019, "2019"), (2025, PARTIAL)])
def test_ac37_total_follows_the_year_selected(raw, year, option):  # noqa: F811
    text = page_text(open_screen(year=option))
    want = _scope(raw, year, None, None)["cost"].sum()
    assert shows_amount(text, want), f"the {year} total ${want / 1e9:,.3f}B is not shown"
    assert not shows_money(text, 53.889, "B", 3), "the 2024 total is still on the screen"
    assert metrics.FINANCE_NOTE in text
    if year == 2025:
        assert PARTIAL_LABEL in text, "2025 is not labelled partial"


@pytest.mark.parametrize("state, fuel_option, fuel", [("TX", "All", None),
                                                      ("All", "Coal", "coal")])
def test_ac38_filters_recompute_total_and_every_bridge_line(raw, state, fuel_option, fuel):  # noqa: F811
    at = open_screen(state=state, fuel=fuel_option)
    text = page_text(at)
    place = None if state == "All" else state
    d = _scope(raw, 2024, place, fuel)

    assert shows_amount(text, d["cost"].sum()), "the filtered total is not shown"
    assert shows_amount(text, d["cost"].sum() + d["estimate"].sum()), (
        "the filtered all-in estimate is not shown"
    )
    assert not shows_money(text, 53.889, "B", 3), "the unfiltered total is still on the screen"
    assert metrics.FINANCE_NOTE in text, "the Finance note must stay on screen under a filter"

    want = _want_lines(raw, 2024, place, fuel)
    for line in LINES:
        count, _, amount = want[line]
        row = bridge_row(at, line)
        assert count_in(row) == count, f"{line}: {count} deliveries expected, row is {row_text(row)}"
        assert shows_amount(row_text(row), amount), (
            f"{line}: ${amount:,.0f} expected, row is {row_text(row)}"
        )


def test_ac39_2024_bridge_lines():
    at = open_screen()
    unpriced = row_text(bridge_row(at, "unpriced"))
    assert count_in(bridge_row(at, "unpriced")) == 1625
    assert shows_count(unpriced, 924, "M", 0), "924M MMBtu of unpriced energy not shown"
    assert shows_money(unpriced, 2769, "M", 0), "estimated value $2,769M not shown"
    assert re.search(r"\best(\.|imate)", unpriced, re.IGNORECASE), "not labelled an estimate"
    text = page_text(at)
    assert shows_money(text, 56.658, "B", 3), "about $56.658B all-in not shown"
    labelled_estimate(text, "56.658")

    negative = bridge_row(at, "negative_cost")
    assert count_in(negative) == 66
    assert re.search(r"[-–−]\s*\\?\$23\.7M", row_text(negative)), "net -$23.7M not shown"
    zero = bridge_row(at, "zero_cost")
    assert count_in(zero) == 74
    for row in (negative, zero):
        assert re.search(INSIDE, row_text(row), re.IGNORECASE), (
            f"does not say it is already inside the total: {row_text(row)}"
        )

    unlabelled = bridge_row(at, "no_contract_label")
    assert count_in(unlabelled) == 2
    assert shows_count(row_text(unlabelled), 0.8, "M", 1), "0.8M MMBtu not shown"
    assert count_in(bridge_row(at, "unclassified_fuel")) == 0


def test_ac40_2024_scope_differences_2025_and_tolling():
    at = open_screen()
    part = bridge_row(at, "part_year_2025")
    words = row_text(part)
    assert count_in(part) == 19691
    assert shows_money(words, 56.384, "B", 3), "2025 spend $56.384B not shown"
    assert PARTIAL_LABEL in words, "2025 is not labelled partial"
    assert re.search(r"january (to|–|-) ?november|jan–nov", words, re.IGNORECASE)
    assert re.search(r"(kept out|not included|left out|excluded|outside)[^\n]*total",
                     words, re.IGNORECASE), "2025 is not said to be kept out of full-year totals"

    tolling = bridge_row(at, "tolling")
    assert count_in(tolling) == 1420
    assert shows_money(row_text(tolling), 2.463, "B", 3), "tolling $2.463B not shown"
    assert re.search(INSIDE, row_text(tolling), re.IGNORECASE), "tolling not said to be in total"
    text = page_text(at)
    assert re.search(r"third group", text, re.IGNORECASE), (
        "tolling not said to be a third group in the contract-vs-spot comparison"
    )
    assert re.search(r"same[- ]plant", text, re.IGNORECASE), (
        "tolling not said to be outside the same-plant comparisons"
    )


def test_ac41_2024_limitations_note_states_each_gap_and_its_screens():
    at = open_screen()
    for pattern, share in ((r"\bgas\b[^\n]*?(?<![\d.])4\.4%", "gas 4.4%"),
                           (r"\bcoal\b[^\n]*?(?<![\d.])4\.3%", "coal 4.3%"),
                           (r"\bpetroleum\b(?! coke)[^\n]*?(?<![\d.])37\.0%", "petroleum 37.0%"),
                           (r"\bcoke\b[^\n]*?(?<![\d.])0(\.0)?%", "petroleum coke 0%")):
        row = gap_row(at, pattern)
        assert screens_named(row["Screens affected"]) == {1, 2, 3, 4, 5, 6}, (
            f"unpriced energy ({share}) must name screens 1-6"
        )

    supplier = gap_row(at, r"unattributed")
    assert shows_money(row_text(supplier), 4.963, "B", 3), "Unattributed $4.963B not shown"
    assert shows_percent(row_text(supplier), 9.3), "Unattributed 9.3% of energy not shown"
    assert screens_named(supplier["Screens affected"]) == {3, 6}

    customer = gap_row(at, r"customer")
    words = row_text(customer)
    assert re.search(r"(?<![\d.])19(\.\d)?%", words), "about 19% of customer revenue not shown"
    assert shows_money(words, 99.7, "B", 1), "$99.7B left out not shown"
    assert shows_money(words, 520.3, "B", 1), "of $520.3B not shown"
    assert screens_named(customer["Screens affected"]) == {5}


@pytest.mark.parametrize("state, fuel_option, fuel", [("TX", "All", None),
                                                      ("All", "Coal", "coal")])
def test_ac41_limitations_are_recomputed_under_a_filter(
        deliveries, sales, state, fuel_option, fuel):  # noqa: F811
    at = open_screen(state=state, fuel=fuel_option)
    want = _want(deliveries, sales, 2024, None if state == "All" else state, fuel)

    coal = gap_row(at, r"\bcoal\b[^\n]*%")
    assert shows_percent(row_text(coal), 100 * want["unpriced_coal"][0])

    share, _, amount, _ = want["unattributed"]
    supplier = row_text(gap_row(at, r"unattributed"))
    assert shows_percent(supplier, 100 * share), f"Unattributed share not recomputed: {supplier}"
    assert shows_amount(supplier, amount), f"Unattributed spend not recomputed: {supplier}"

    customer = row_text(gap_row(at, r"customer"))
    if fuel:
        assert "cannot be known" in customer.lower(), (
            "customer sales aren't split by fuel: the line must say it cannot be known"
        )
    else:
        share, _, amount, _ = want["customer_revenue"]
        assert shows_amount(customer, amount), f"customer revenue not recomputed: {customer}"


@pytest.mark.parametrize("state, line", [("All", r"customer"), ("FL", r"unattributed")])
def test_ac41_2025_lines_that_cannot_be_known_say_so(state, line):
    """2025 has no customer data; Florida's 2025 spot gas has no cost on any delivery."""
    row = row_text(gap_row(open_screen(year=PARTIAL, state=state), line))
    assert "cannot be known" in row.lower(), f"the line must say it cannot be known: {row}"


def test_ac42_every_one_of_the_six_screens_ends_with_a_change_box_citing_a_figure():
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    for screen in ALL_SCREENS:
        pick_screen(at, screen)
        box = _change_box(at)
        rest = page_text(at, skip_change_box=True)
        cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\b\d[\d,]* of \d[\d,]*\b",
                           box)
        assert any(c in rest for c in cited), (
            f"{screen}: the box cites none of the screen's figures: {cited}"
        )


# ---------------------------------------------------------------- review fixes (PR #71)
# Added after the review of PR #71 and approved by Owen Edwards.


def _priced(raw):  # noqa: F811
    return raw[raw["cost_kind"] != "none"]


def tile(at, label: str):
    found = [m for m in at.metric if m.label == label]
    assert len(found) == 1, f"expected one tile {label!r}, got {len(found)}"
    return found[0]


def cell_number(cell: str) -> tuple[float, float]:
    """An energy cell such as "923.6M", "1.150B" or "13,346": value and rounding room."""
    unit = {"B": (1e9, 0.0005), "M": (1e6, 0.05)}.get(cell[-1])
    if unit is None:
        return float(cell.replace(",", "")), 0.5
    return float(cell[:-1].replace(",", "")) * unit[0], unit[1] * unit[0] * 1.001


@pytest.mark.parametrize("year, state, fuel", [(2024, None, None), (2024, "ME", None),
                                              (2025, "FL", "natural_gas"), (None, "KS", None)])
def test_review71_priced_counts_reconcile_to_independent_sql(engine, raw, year, state, fuel):  # noqa: F811
    lines = metrics.bridge_lines(engine, year, state, fuel).set_index("line")
    for line, (count, _, _) in _want_lines(_priced(raw), year, state, fuel).items():
        assert lines.loc[line, "priced"] == count, line
    totals = metrics.total_to_check(engine, year, state, fuel)
    overall = totals[totals["year"].isna()].iloc[0]
    assert overall["deliveries"] == _scope(raw, year, state, fuel)["deliveries"].sum()
    assert overall["priced"] == _scope(_priced(raw), year, state, fuel)["deliveries"].sum()


@pytest.mark.parametrize("year, option, state", [(2024, "2024", "ME"), (2025, PARTIAL, "NH")])
def test_review71_a_total_with_no_reported_cost_cannot_be_known(raw, year, option, state):  # noqa: F811
    d = _scope(raw, year, state, None)
    assert d["deliveries"].sum() > 0 and (d["cost_kind"] == "none").all()
    at = open_screen(year=option, state=state)
    text = page_text(at)
    assert tile(at, "Dashboard total").value == "cannot be known"
    assert "No cost was reported" in text
    assert "fuel spend is $0" not in text and "check $0" not in text
    assert shows_amount(text, d["estimate"].sum()), "the estimate is not shown"
    box = _change_box(at)
    assert "estimate" in box and "$" in box
    assert metrics.FINANCE_NOTE in text


def test_review71_a_total_recorded_as_zero_says_so(raw):  # noqa: F811
    d = _scope(raw, 2023, "DE", None)
    assert d["cost"].sum() == 0 and (d["cost_kind"] == "zero").any()
    at = open_screen(year="2023", state="DE")
    assert tile(at, "Dashboard total").value == "$0"
    zeros = d[d["cost_kind"] == "zero"]["deliveries"].sum()
    assert re.search(rf"{zeros} deliver\w+ (is|are) recorded as \$0", page_text(at))


def test_review71_a_line_with_no_reported_cost_cannot_be_known(raw):  # noqa: F811
    assert _want_lines(raw, 2025, "FL", "natural_gas")["tolling"][0] > 0
    assert _want_lines(_priced(raw), 2025, "FL", "natural_gas")["tolling"][0] == 0
    row = bridge_row(open_screen(year=PARTIAL, state="FL", fuel="Natural gas"), "tolling")
    assert row["Amount"] == "cannot be known"
    assert not row["In the dashboard total?"].startswith("Yes")


def test_review71_a_line_with_one_recorded_zero_says_what_is_missing(raw):  # noqa: F811
    count = _want_lines(raw, 2024, "ME", None)["part_year_2025"][0]
    priced, _, amount = _want_lines(_priced(raw), 2024, "ME", None)["part_year_2025"]
    assert priced > 0 and amount == 0
    row = bridge_row(open_screen(state="ME"), "part_year_2025")
    assert row["Amount"] == f"$0 ({count - priced} deliveries have no cost reported)"


def test_review71_partly_unpriced_amounts_say_what_is_missing(raw):  # noqa: F811
    every = _want_lines(raw, 2024, None, None)
    priced = _want_lines(_priced(raw), 2024, None, None)
    gap = {k: int(every[k][0] - priced[k][0]) for k in every}
    assert gap["unattributed"] == 60 and gap["tolling"] == 433
    at = open_screen()
    for line in ("tolling", "part_year_2025"):
        assert f"{gap[line]:,} deliveries have no cost" in bridge_row(at, line)["Amount"]
    table = table_with(at, "Bridge line", "Deliveries", "Amount")
    supplier = table[table["Bridge line"].str.contains("Unattributed")].iloc[0]
    assert "60 deliveries have no cost" in supplier["Amount"]
    assert "60 with no cost" in tile(at, "Unattributed supplier spend").delta
    assert re.search(r"60 deliveries \(84\.9M MMBtu\) have no cost",
                     gap_row(at, r"unattributed")["Amount"])


def test_review71_fully_unpriced_fuels_are_named_together():
    text = page_text(open_screen(state="ME"))
    assert "101%" not in text
    assert re.search(r"(is|are) 100% unpriced", text)


def test_review71_a_tiny_unpriced_share_is_not_shown_as_zero(raw):  # noqa: F811
    d = _scope(raw, 2024, "WY", "natural_gas")
    missing = d[d["cost_kind"] == "none"]["mmbtu"].sum()
    assert 0 < missing / d["mmbtu"].sum() < 0.0005
    amount = gap_row(open_screen(state="WY"), r"^natural gas")["Amount"]
    assert "under 0.1%" in amount and f"{missing:,.0f} MMBtu" in amount


def test_review71_similar_supplier_names_are_stated_as_a_limit():
    row = gap_row(open_screen(), r"similar supplier names")
    assert "not merged" in row["Gap"]
    assert "cannot be known" in row["Amount"]
    assert screens_named(row["Screens affected"]) == {3}


def test_review71_an_empty_selection_follows_the_house_layout(raw):  # noqa: F811
    assert _scope(raw, 2025, "CT", "coal").empty
    at = open_screen(year=PARTIAL, state="CT", fuel="Coal")
    text = page_text(at)
    assert "No data for" in text and "Widen the filters" in text
    assert "Missing data:" in text
    assert metrics.FINANCE_NOTE in text
    assert "widen the filters" in _change_box(at)


@pytest.mark.parametrize("state, fuel_option, fuel", [("TX", "All", None),
                                                      ("All", "Coal", "coal")])
def test_review71_unattributed_line_and_energy_column_reconcile(raw, state, fuel_option, fuel):  # noqa: F811
    at = open_screen(state=state, fuel=fuel_option)
    want = _want_lines(raw, 2024, None if state == "All" else state, fuel)
    table = table_with(at, "Bridge line", "Deliveries", "Energy (MMBtu)", "Amount")
    patterns = LINES | {"unattributed": r"unattributed"}
    for line, pattern in patterns.items():
        row = table[table["Bridge line"].str.contains(pattern, case=False)].iloc[0]
        count, mmbtu, amount = want[line]
        shown, room = cell_number(row["Energy (MMBtu)"])
        assert shown == pytest.approx(mmbtu, abs=room), line
        if line == "unattributed":
            assert count_in(row) == count
            assert shows_amount(row["Amount"], amount), row["Amount"]


def test_review71_unpriced_share_of_every_fuel_is_recomputed_under_a_filter(raw):  # noqa: F811
    at = open_screen(state="TX")
    d = _scope(raw, 2024, "TX", None)
    for fuel, pattern in (("natural_gas", r"^natural gas"), ("coal", r"^coal"),
                          ("petroleum", r"^petroleum:"), ("petroleum_coke", r"^petroleum coke")):
        of = d[d["fuel"] == fuel]
        amount = gap_row(at, pattern)["Amount"]
        if of.empty:
            assert "cannot be known" in amount, fuel
            continue
        share = of[of["cost_kind"] == "none"]["mmbtu"].sum() / of["mmbtu"].sum()
        if 0 < share < 0.0005:
            assert "under 0.1%" in amount, fuel
        else:
            assert shows_percent(amount, 100 * share), f"{fuel}: {amount}"


# ---------------------------------------------------------------- review fixes (Issue #86)


def test_ac41_missing_data_line_names_the_tab():
    """The missing-data line names the tab that lists the gaps, rather than pointing
    "above" into a tab that is closed when the screen loads (design.md, Every
    screen's frame)."""
    at = open_screen()
    line = next(l for l in page_text(at).splitlines() if l.startswith("Missing data:"))
    assert "covered in full above" not in line, line
    assert any(str(t.label).startswith("What can't be known") for t in at.tabs), (
        "no 'What can't be known' tab on the screen"
    )
    assert re.search(r"What can't be known[^\n]*\btab\b", line), (
        f"the missing-data line does not name the What can't be known tab: {line!r}"
    )


# ---------------------------------------------------------------- Issue #87: every tile has a comparison
# design.md Style rules: each headline number is shown against a comparison.
# Each of the four tiles is set against the year before, under the same
# filters; the year-before figures reconcile here to test_bridge.py's
# independent rebuild. 2015 has no year before, and 2025 is partial, so
# their tiles say why they carry no comparison.

HEADLINE_TILES = ["Dashboard total", "All-in total (estimate)",
                  "Unpriced deliveries (estimate)", "Unattributed supplier spend"]


@pytest.mark.parametrize("state", ["All", "TX"])
def test_ac39_tiles_have_comparison(raw, state):  # noqa: F811
    where = None if state == "All" else state
    before = _scope(raw, 2023, where, None)
    spend, estimate = before["cost"].sum(), before["estimate"].sum()
    unattributed = _want_lines(raw, 2023, where, None)["unattributed"][2]
    at = open_screen(state=state)
    want = {
        "Dashboard total": (spend / 1e9, "B", 3),
        "All-in total (estimate)": ((spend + estimate) / 1e9, "B", 3),
        "Unpriced deliveries (estimate)": (estimate / 1e6, "M", 1),
        "Unattributed supplier spend": (unattributed / 1e9, "B", 3),
    }
    for label, (amount, unit, decimals) in want.items():
        delta = (tile(at, label).delta or "").replace("\$", "$")
        assert "2023" in delta, f"{label}: not compared with 2023: {delta!r}"
        assert shows_money(delta, amount, unit, decimals), (
            f"{label}: 2023's {amount:,.{decimals}f}{unit} not shown: {delta!r}"
        )


@pytest.mark.parametrize("year, why", [("2015", "first year"), (PARTIAL, PARTIAL_LABEL)])
def test_ac39_tiles_without_a_comparison_say_why(year, why):
    at = open_screen(year=year)
    silent = [label for label in HEADLINE_TILES if why not in (tile(at, label).delta or "")]
    assert not silent, f"{year}: tiles that do not say why they have no comparison: {silent}"
