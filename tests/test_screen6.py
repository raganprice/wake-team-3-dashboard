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
