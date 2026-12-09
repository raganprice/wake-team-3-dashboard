"""Issue #32: Screen 3, Suppliers.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"3 Suppliers" from the sidebar's Screen menu and the filters design.md and
mockup.py draw, then checks what the page shows against the acceptance
criterion it is named after (AC-17 to AC-24, AC-42).

The figures themselves already reconcile to independent SQL in
test_supplier_share.py (#19), test_hhi.py (#20) and test_supply_at_risk.py
(#21); these tests prove the screen shows them, at the precision the spec
checks. The one figure the screen adds up itself, the "1,046 of 1,192
plant-and-fuel pairs rely on one supplier" tile, gets its own
reconciliation test here.

A figure counts as shown when it appears anywhere a viewer can read it (see
test_screen1.py for the helpers and the matching rules).
"""

import re

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from dashboard.charts import ACCENT
from test_screen1 import (
    APP, CHANGE_BOX, _decode, _element_text, _leaves, chart_labels, charts, page_text,
    shows_count, shows_money, shows_percent,
)
from test_screen2 import assert_trend_axis_stops_at
from test_hhi import _expected as expected_hhi
from test_supply_at_risk import _plants, _raw

SCREEN = "3 Suppliers"  # the Screen menu option, as mockup.py names it
UNATTRIBUTED = "Unattributed spot gas"
FUEL_NAMES = {"coal": "Coal", "natural_gas": "Natural gas",
              "petroleum": "Petroleum", "petroleum_coke": "Petroleum coke"}
FUEL_CODES = {name: code for code, name in FUEL_NAMES.items()}


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def open_screen(year="2024", state="All", fuel="All"):
    """Open the app, go to Screen 3, set its filters, and return the page."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu or SCREEN not in menu[0].options:
        pytest.fail(f"Screen 3 not built yet: no '{SCREEN}' in the Screen menu (Issue #32)")
    menu[0].set_value(SCREEN).run()
    for key, value in (("s3_year", year), ("s3_state", state), ("s3_fuel", fuel)):
        boxes = [s for s in at.selectbox if s.key == key]
        if not boxes:
            pytest.fail(f"Screen 3 not built yet: no '{key}' filter in the sidebar (Issue #32)")
        if boxes[0].value != value:
            boxes[0].set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def shows_exact_percent(text, pct: str) -> bool:
    """True when the page shows this percentage exactly as written ("5.22%")."""
    return re.search(rf"(?<![\d.]){re.escape(pct)}%", text) is not None


def table_rows(at) -> list[str]:
    """Every row of every table on the page, as one line of text each."""
    rows = []
    for el in at.dataframe:
        df = el.value.astype(str)
        rows += [" ".join(r) for r in df.itertuples(index=False)]
    return [r.replace("\\$", "$") for r in rows]


def supplier_bars(at) -> list[list[str]]:
    """The bar charts that rank named suppliers (the ones with Peabody in them)."""
    return [labels for labels in chart_labels(at)
            if any("Peabody" in label for label in labels)]


def line_names(at) -> set[str]:
    """The names of every line drawn in a line chart on the page."""
    names = set()
    for fig in charts(at):
        for trace in fig.get("data", []):
            if "lines" in str(trace.get("mode", "")):
                names.add(str(trace.get("name", "")))
    return names


# ---------------------------------------------------------------- reconciliation


def test_ac23_single_supplier_tile_reconciles_to_independent_count(engine):
    """The tile's "1,046 of 1,192" equals a count rebuilt in pandas from raw deliveries."""
    pairs = _plants(_raw(engine, 2024))
    over, total = int(pairs["over_half"].sum()), len(pairs)
    text = page_text(open_screen())
    assert re.search(rf"\b{over:,}\b[^.\n]*\bof\b[^.\n]*\b{total:,}\b", text), (
        f"the screen does not show {over:,} of {total:,} relying on one supplier"
    )


# ---------------------------------------------------------------- acceptance


def test_ac17_unattributed_on_its_own_line_and_ranking_uses_named_energy_2024():
    at = open_screen()
    text = page_text(at)
    assert UNATTRIBUTED in text, f"no '{UNATTRIBUTED}' line on the screen"
    assert shows_percent(text, 9.3), "Unattributed 9.3% of all energy not shown"
    assert shows_count(text, 20.891, "B", 3), "all energy 20.891B MMBtu not shown"
    assert shows_count(text, 18.951, "B", 3), "named-supplier energy 18.951B MMBtu not shown"
    bars = supplier_bars(at)
    assert bars, "no bar chart ranks the named suppliers"
    for labels in bars:
        assert UNATTRIBUTED not in labels, "Unattributed is ranked among the named suppliers"


TOP_FIVE = [("Peabody Coal Sales", "5.22"), ("Calpine Energy", "3.04"),
            ("Alliance Coal", "2.73"), ("Florida Gas", "2.66"), ("Kinder Morgan", "2.39")]


def test_ac18_top_five_named_suppliers_and_top5_headline_2024():
    at = open_screen()
    order = [name for name, _ in TOP_FIVE]
    assert any(labels[:5] == order for labels in supplier_bars(at)), (
        f"no chart ranks the top five as {order}; got {supplier_bars(at)}"
    )
    text = page_text(at)
    for name, pct in TOP_FIVE:
        assert shows_exact_percent(text, pct), f"{name} {pct}% not shown"
    headlines = " ".join(el.value for el in [*at.markdown, *at.subheader, *at.header])
    assert shows_exact_percent(headlines.replace("\\$", "$"), "16.05"), (
        "the top-5 headline does not say 16.05%"
    )


def test_ac19_top5_share_by_fuel_2024():
    at = open_screen()
    rows = table_rows(at)
    for fuel, pct in (("Coal", 37.5), ("Natural gas", 17.8), ("Petroleum", 54.1),
                      ("Petroleum coke", 100.0)):
        line = [r for r in rows if re.match(rf"{fuel}\b(?! coke)", r)]
        assert any(shows_percent(r, pct) for r in line), (
            f"no table row gives {fuel} a top-5 share of {pct}%"
        )
    assert re.search(r"\b4 suppliers\b", page_text(at)), "petroleum coke's 4 suppliers not stated"


HHI = {"Coal": (443, 391), "Natural gas": (141, 129),
       "Petroleum": (998, 419), "Petroleum coke": (6688, 1149)}


def test_ac20_concentration_score_by_fuel_2024_against_2015():
    at = open_screen()
    rows = table_rows(at)
    for fuel, (now, then) in HHI.items():
        line = [r for r in rows if re.match(rf"{fuel}\b(?! coke)", r)]
        assert any(shows_count(r, now, "", 0) and shows_count(r, then, "", 0) for r in line), (
            f"no table row gives {fuel} a score of {now:,} in 2024 against {then:,} in 2015"
        )
    names = line_names(at)
    assert {"Coal", "Natural gas", "Petroleum"} <= names, (
        f"the trend line does not draw coal, gas and petroleum; got {names}"
    )
    assert "Petroleum coke" not in names, "petroleum coke would flatten the line (design.md Q8)"


def test_ac21_concentration_up_in_all_four_fuels_and_named_suppliers_fell():
    text = page_text(open_screen())
    assert re.search(r"\b4 of 4\b", text), "'up in 4 of 4 fuels' not stated"
    for before, after in ((362, 178), (212, 152), (12, 4)):
        assert re.search(rf"\b{before}\s*(?:→|->|to)\s*{after}\b", text), (
            f"the fall in named suppliers {before} → {after} is not noted"
        )


BAD_YEAR = [("Coal", "Peabody Coal Sales", 988, 1982),
            ("Natural gas", "Calpine Energy", 577, 1213),
            ("Petroleum", "Tesoro", 13, 6),
            ("Petroleum coke", "Koch Carbon", 21, 63)]


def test_ac22_bad_year_largest_supplier_per_fuel_and_exposure_2024():
    rows = table_rows(open_screen())
    for fuel, supplier, mmbtu_m, spend_m in BAD_YEAR:
        line = [r for r in rows if re.match(rf"{fuel}\b(?! coke)", r) and supplier in r]
        assert line, f"no table row names {supplier} as {fuel}'s largest supplier"
        assert any(shows_count(r, mmbtu_m, "M", 0) for r in line), (
            f"{supplier}'s {mmbtu_m}M MMBtu not on its row"
        )
        assert any(shows_money(r, spend_m, "M", 0) for r in line), (
            f"{supplier}'s ${spend_m:,}M spend not on its row"
        )


def change_box(at) -> str:
    """The screen's last element, the "What we'd change & why" box, as text."""
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    return _element_text(last).replace("\\$", "$")


def test_ac22_change_box_says_mmbtu_of_coal():
    """Review F6 (#84): the box's 988.0M is coal only, so it says so; the
    ranking's 990.2M is Peabody across all fuels."""
    box = change_box(open_screen())
    assert re.search(r"Peabody Coal Sales alone delivered 988\.0M MMBtu of coal\b", box), (
        f"the change box does not say '988.0M MMBtu of coal': {box!r}"
    )


def tab_text(at, starts: str) -> str:
    """Everything shown inside the tab whose label starts with `starts`."""
    tabs = [t for t in at.tabs if t.label.startswith(starts)]
    assert tabs, f"no '{starts}' tab; tabs are {[t.label for t in at.tabs]}"
    return " ".join(_element_text(el) for el in _leaves(tabs[0])).replace("\\$", "$")


def test_ac19_top_suppliers_tab_shows_share_by_fuel():
    """Review F7 (#84): the Top suppliers tab gives the top-5 share by fuel in
    one line, not only the Concentration tab's table."""
    text = tab_text(open_screen(), "Top suppliers")
    for fuel, pct in (("coal", 37.5), ("natural gas", 17.8), ("petroleum", 54.1),
                      ("petroleum coke", 100.0)):
        found = re.findall(rf"\b{fuel}\b(?! coke)\W+(\d+(?:\.\d+)?)%", text, re.I)
        assert any(round(float(p), 1) == pct for p in found), (
            f"the Top suppliers tab does not give {fuel} a top-5 share of {pct}%"
        )
    assert re.search(r"\b4 suppliers\b", text), "petroleum coke's 4 suppliers not stated in the tab"


def test_ac23_plants_relying_on_one_supplier_by_fuel_2024():
    at = open_screen()
    rows = table_rows(at)
    for fuel, over, total in (("Coal", 152, 200), ("Natural gas", 640, 731),
                              ("Petroleum", 250, 257), ("Petroleum coke", 4, 4)):
        line = [r for r in rows if re.match(rf"{fuel}\b(?! coke)", r)]
        assert any(re.search(rf"\b{over}\b[^\d]*\b{total}\b", r) for r in line), (
            f"no table row gives {fuel}: {over} of {total} plants relying on one supplier"
        )
    text = page_text(at).lower()
    assert "exposure only" in text, "the page does not say it shows exposure only"
    assert re.search(r"(exclud|leav|left out)[^.\n]*unattributed|unattributed[^.\n]*(exclud|left out)",
                     text), "the page does not say Unattributed energy is excluded"


@pytest.mark.parametrize("state, fuel", [("TX", "All"), ("All", "Natural gas"),
                                         ("FL", "Natural gas")])
def test_ac24_unattributed_kept_out_of_top5_and_hhi_under_any_filter(engine, state, fuel):
    at = open_screen("2024", state, fuel)
    text = page_text(at)
    s = None if state == "All" else state
    f = FUEL_CODES.get(fuel)

    # Shown on its own line, with this selection's share of all energy.
    u = metrics.unattributed_energy(engine, 2024, s, f).iloc[0]
    assert UNATTRIBUTED in text, f"no '{UNATTRIBUTED}' line under {state}, {fuel}"
    assert shows_percent(text, float(u["unattributed_share"]) * 100), (
        f"Unattributed {float(u['unattributed_share']):.1%} not shown under {state}, {fuel}"
    )

    # Never ranked, and the top-5 share is of named energy only.
    for labels in supplier_bars(at):
        assert UNATTRIBUTED not in labels, "Unattributed is ranked among the named suppliers"
    named = metrics.supplier_share(engine, 2024, s, f)
    top5 = f"{float(named['share'].head(5).sum()) * 100:.2f}"
    assert shows_exact_percent(text, top5), f"top-5 share of named energy {top5}% not shown"

    # The gas concentration score shown is the one from named energy only.
    gas = metrics.supplier_concentration(engine, 2024, 2024, s)
    gas_hhi = float(gas.loc[gas["fuel"] == "natural_gas", "hhi"].iloc[0])
    gas_rows = [r for r in table_rows(at) if r.startswith("Natural gas")]
    assert any(shows_count(r, gas_hhi, "", 0) for r in gas_rows), (
        f"natural gas score {gas_hhi:,.0f} (named suppliers only) not shown under {state}, {fuel}"
    )


def test_ac42_screen_ends_with_change_box_citing_a_shown_figure():
    at = open_screen()
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    rest = page_text(at, skip_change_box=True)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%|\b\d[\d,]* of \d[\d,]*\b", box)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"


# ------------------------------------------- Issue #97: a one-year trend


def test_ac20_one_year_trend_shows_a_point_for_each_fuel(engine):
    """With Year = 2015 there is no line to draw, so each labeled fuel needs a
    visible point, at the score rebuilt from raw deliveries."""
    at = open_screen(year="2015")
    want = expected_hhi(engine, 2015, 2015)
    traces = {t["name"]: t for fig in charts(at) for t in fig.get("data", [])
              if "lines" in str(t.get("mode", ""))}
    assert {"Coal", "Natural gas", "Petroleum"} <= set(traces), (
        f"the 2015 trend does not name coal, gas and petroleum; got {set(traces)}"
    )
    for name, trace in traces.items():
        assert "markers" in trace["mode"], f"{name} has a label but no visible point in 2015"
        score = want[(2015, FUEL_CODES[name])][0]
        assert _decode(trace["x"]) == [2015]
        assert _decode(trace["y"]) == pytest.approx([score], abs=1e-6)


def test_ac21_trend_year_axis_ends_at_the_last_year_shown():
    """Screen 3's year axis stops at 2024, with no empty next year (review of #96)."""
    assert_trend_axis_stops_at(open_screen(), 2024)


def test_issue97_one_year_trend_highlights_the_highest_score_shown(engine):
    """In 2015 nothing has risen yet, so amber goes to the highest score on the
    chart (review of #99)."""
    want = expected_hhi(engine, 2015, 2015)
    highest = max(("Coal", "Natural gas", "Petroleum"),
                  key=lambda name: want[(2015, FUEL_CODES[name])][0])
    amber = [t["name"] for fig in charts(open_screen(year="2015")) for t in fig.get("data", [])
             if "markers" in str(t.get("mode", ""))
             and t.get("line", {}).get("color") == ACCENT]
    assert amber == [highest]


def test_issue97_one_year_headline_names_the_year_once():
    """With Year = 2015 the page says "2015", not "2015–2015" (review of #99)."""
    text = page_text(open_screen(year="2015"))
    assert "2015, all states" in text
    assert "2015–2015" not in text


# ---------------------------------------------------------------- Issue #87: every tile has a comparison
# design.md Style rules: each headline number is shown against a comparison
# (last year, a target, or the average). "Concentration up since 2015: 4 of 4
# fuels" carried none, so it is replaced by the number of named suppliers
# against 2015, the count AC-21's note is about (coal 362 → 178).

HEADLINE_TILES = 4  # the row under the takeaway; any same-months tiles come after it


def headline_tiles(at) -> list:
    return list(at.metric)[:HEADLINE_TILES]


def _named_suppliers(engine, year: int, state=None, fuel=None) -> int:
    """Named suppliers, all fuels together, by another road: a date range in SQL,
    names tidied and counted in Python (as test_hhi.py does), Unattributed left out."""
    from test_hhi import UNATTRIBUTED as VARIOUS, _tidy
    names = metrics.read_sql(
        engine,
        """
        SELECT DISTINCT supplier_name FROM fuel_receipt
        WHERE report_date >= make_date(:y, 1, 1) AND report_date < make_date(:y + 1, 1, 1)
          AND fuel_group_code IS NOT NULL AND supplier_name IS NOT NULL
          AND (CAST(:state AS text) IS NULL OR state = :state)
          AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
        """,
        {"y": year, "state": state, "fuel": fuel},
    )["supplier_name"]
    return names[names.str.lower() != VARIOUS].map(_tidy).nunique()


@pytest.mark.parametrize("year, state, fuel", [(2024, None, None), (2015, None, None),
                                               (2024, "TX", None), (2024, None, "coal")])
def test_ac21_named_suppliers_reconcile_to_independent_sql(engine, year, state, fuel):
    got = metrics.named_suppliers(engine, year, state, fuel)
    assert got == _named_suppliers(engine, year, state, fuel)


@pytest.mark.parametrize("fuel, now, then", [("All", None, None), ("Coal", 178, 362)])
def test_ac21_named_suppliers_tile_against_2015(engine, fuel, now, then):
    code = FUEL_CODES.get(fuel)
    now = now or _named_suppliers(engine, 2024, None, code)
    then = then or _named_suppliers(engine, 2015, None, code)
    tile = next((m for m in open_screen(fuel=fuel).metric if m.label == "Named suppliers"), None)
    assert tile is not None, "no 'Named suppliers' tile"
    assert tile.value == f"{now:,}", f"named suppliers read {tile.value}, want {now:,}"
    assert tile.delta == f"down from {then:,} in 2015", tile.delta


def test_ac21_tiles_have_comparison():
    tiles = headline_tiles(open_screen())
    assert not [m.label for m in tiles if m.label.startswith("Concentration up")], (
        "the 'Concentration up since 2015' tile has no comparison: replace it"
    )
    blank = [m.label for m in tiles if not (m.delta or "").strip()]
    assert not blank, f"tiles with no comparison: {blank}"


@pytest.mark.parametrize("year, why", [("2015", "first year"), ("2025 (Partial: Jan–Nov, preliminary)",
                                                                "Partial: Jan–Nov")])
def test_ac21_tiles_without_a_comparison_say_why(year, why):
    tiles = headline_tiles(open_screen(year=year))
    silent = [m.label for m in tiles if why not in (m.delta or "")]
    assert not silent, f"{year}: tiles that do not say why they have no comparison: {silent}"
