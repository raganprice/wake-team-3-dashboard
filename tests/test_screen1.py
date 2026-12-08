"""Issue #30: Screen 1, Where the money goes.

Each test opens the app the way a viewer does (Streamlit's AppTest), picks
"1 Where the money goes" from the sidebar's Screen menu and the filters
design.md and mockup.py draw, then checks what the page shows against the
acceptance criterion it is named after (AC-1 to AC-9, AC-42).

The figures themselves already reconcile to independent SQL in
test_spend_tiles.py (#15) and test_state_fuel_ranking.py (#16); these tests
prove the screen shows them, at the precision the spec checks.

A figure counts as shown when it appears anywhere a viewer can read it: a
title, headline, caption, tile, table, note, or a chart's labels. Format is
free ($1,456.8M and $1.4568B both match $1,456.8M); precision is not
($1.5B does not).
"""

import base64
import json
import re
from pathlib import Path

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "streamlit_app.py"
SCREEN = "1 Where the money goes"  # the Screen menu option, as mockup.py names it
CHANGE_BOX = "What we'd change & why"


# ---------------------------------------------------------------- helpers


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screen reads the database: skip with the conftest note when it can't."""


def open_screen(year="2024", state="All", fuel="All", app_file=APP):
    """Open the app, go to Screen 1, set its filters, and return the page."""
    at = AppTest.from_file(str(app_file), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    if not menu:
        pytest.fail("Screen 1 not built yet: no 'Screen' menu in the sidebar (Issue #30)")
    menu[0].set_value(SCREEN).run()
    for key, value in (("s1_year", year), ("s1_state", state), ("s1_fuel", fuel)):
        boxes = [s for s in at.selectbox if s.key == key]
        if not boxes:
            pytest.fail(f"Screen 1 not built yet: no '{key}' filter in the sidebar (Issue #30)")
        if boxes[0].value != value:
            boxes[0].set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _leaves(node):
    """Every element under a block, in the order the page draws them."""
    children = getattr(node, "children", None)
    if children is None:
        yield node
        return
    for key in sorted(children):
        yield from _leaves(children[key])


def _decode(arr):
    """A plotly array: a plain list, or numpy packed as {'dtype', 'bdata'}."""
    if isinstance(arr, dict) and "bdata" in arr:
        return np.frombuffer(base64.b64decode(arr["bdata"]), dtype=arr["dtype"]).tolist()
    return list(arr or [])


def charts(at):
    """Each chart on the page as its plotly figure (a dict)."""
    return [json.loads(el.proto.spec) for el in at.get("plotly_chart")]


def chart_labels(at):
    """The category labels (bar names) of each chart: one list per bar series."""
    labels = []
    for fig in charts(at):
        for trace in fig.get("data", []):
            for axis in ("y", "x"):
                values = _decode(trace.get(axis))
                if values and all(isinstance(v, str) for v in values):
                    labels.append(values)
    return labels


def _element_text(el) -> str:
    kind = type(el).__name__
    # The navigation row under the change box ("Three moves", "Next circuit")
    # moves between screens; it is not content. AC42 change approved by
    # Kylie Judy (student), 2026-12-06, in Make it yours.
    if kind == "Button" and str(getattr(el, "key", "") or "").startswith("nav_"):
        return ""
    if kind == "Metric":
        return f"{el.label} {el.value} {el.delta or ''}"
    if kind == "Dataframe":
        return el.value.to_string()
    if kind in ("Expander",):
        return str(el.label)
    if hasattr(el, "proto") and getattr(el.proto, "spec", None):  # a chart
        fig = json.loads(el.proto.spec)
        bits = []
        for trace in fig.get("data", []):
            for field in ("text", "customdata", "hovertext", "x", "y"):
                bits += [str(v) for v in _decode(trace.get(field)) if isinstance(v, str)]
        for note in fig.get("layout", {}).get("annotations", []):
            bits.append(str(note.get("text", "")))
        return " ".join(bits)
    value = getattr(el, "value", None)
    return "" if value is None else str(value)


def page_text(at, skip_change_box=False) -> str:
    """All text a viewer can read on the main page, with Streamlit's \\$ undone."""
    parts = []
    for el in _leaves(at.main):
        text = _element_text(el)
        if skip_change_box and CHANGE_BOX in text:
            continue
        parts.append(text)
    return "\n".join(parts).replace("\\$", "$")


_UNIT = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}
_NUMBER = r"(\d[\d,]*(?:\.\d+)?)\s*([KMB]?)\b"


def _numbers(text, money: bool):
    pattern = (r"\$" if money else r"(?<![\$\d.,])") + _NUMBER
    for digits, unit in re.findall(pattern, text):
        yield float(digits.replace(",", "")) * _UNIT[unit]


def shows_money(text, amount: float, unit: str = "", decimals: int = 1) -> bool:
    """True when some dollar figure on the page equals `amount` (in `unit`) to `decimals`."""
    want = round(amount, decimals)
    return any(round(v / _UNIT[unit], decimals) == want for v in _numbers(text, money=True))


def shows_count(text, amount: float, unit: str = "", decimals: int = 1) -> bool:
    """As shows_money, for a figure without a $ (MMBtu, counts)."""
    want = round(amount, decimals)
    return any(round(v / _UNIT[unit], decimals) == want for v in _numbers(text, money=False))


def shows_percent(text, pct: float) -> bool:
    """True when the page shows `pct`% to one decimal."""
    return any(round(float(p), 1) == round(pct, 1) for p in re.findall(r"(\d+(?:\.\d+)?)%", text))


# ---------------------------------------------------------------- acceptance


def test_ac1_tiles_show_spend_energy_and_cost_per_mmbtu_2024():
    at = open_screen()
    assert len(at.metric) >= 3, "the headline tiles (spend, energy, $/MMBtu) are missing"
    text = page_text(at)
    assert shows_money(text, 53.889, "B", 3), "spend $53.889B not shown"
    assert shows_count(text, 20.891, "B", 3), "energy bought 20.891B MMBtu not shown"
    assert shows_money(text, 2.699, "", 3), "cost $2.699 per MMBtu not shown"
    assert shows_count(text, 19.967, "B", 3), "priced energy 19.967B MMBtu not shown"
    assert "priced" in text.lower(), "the $/MMBtu tile must say it uses priced deliveries only"


def test_ac1_cost_per_mmbtu_tile_itself_reads_2_699():
    """The tile, not just the page, shows $2.699 (cents would round it to $2.70)."""
    tile = next(m for m in open_screen().metric if m.label == "Cost per MMBtu")
    assert tile.value == "$2.699", f"cost tile reads {tile.value}, spec AC-1 says $2.699"


def test_ac2_spend_by_fuel_amounts_and_shares_2024():
    at = open_screen()
    text = page_text(at)
    for fuel in ("Natural gas", "Coal", "Petroleum", "Petroleum coke"):
        assert any(fuel in labels for labels in chart_labels(at)), f"{fuel} missing from the fuel bars"
    for amount in (37.551, 15.664, 0.594, 0.079):
        assert shows_money(text, amount, "B", 3), f"spend ${amount}B not shown"
    for pct in (69.7, 29.1, 1.1, 0.1):  # share of spend
        assert shows_percent(text, pct), f"spend share {pct}% not shown"
    for pct in (67.9, 31.8, 0.2, 0.1):  # share of energy
        assert shows_percent(text, pct), f"energy share {pct}% not shown"


def _share_charts(at):
    """The fuel-share bars: percentage charts whose bars are the fuels."""
    found = []
    for fig in charts(at):
        for trace in fig.get("data", []):
            labels = [v for v in _decode(trace.get("y")) if isinstance(v, str)]
            if "Coal" in labels or "Natural gas" in labels:
                values = [float(v) for v in _decode(trace.get("x"))]
                found.append(values)
    return found


@pytest.mark.parametrize(
    "year, state, fuel",
    # One fuel selected draws no share bars (AC-45, #83): the Coal-only case
    # was removed, approved by Ragan Price (student), 2026-12-08.
    [("2024", "All", "All"), ("2019", "TX", "All")],
)
def test_ac3_fuel_shares_add_to_100_and_amounts_to_spend_tile(engine, year, state, fuel):
    at = open_screen(year, state, fuel)
    shares = _share_charts(at)
    assert shares, "no spend-by-fuel bars on the screen"
    for values in shares:
        assert abs(sum(values) - 1) < 0.0005, f"fuel shares add to {sum(values):.2%}, not 100%"
    # The amounts behind the bars are the data layer's; that they add up to
    # the spend tile under these filters is reconciled in test_spend_tiles.py.
    text = page_text(at)
    from dashboard import metrics

    eng = engine
    y = int(year)
    s = None if state == "All" else state
    f = None if fuel == "All" else {"Coal": "coal"}[fuel]
    by_fuel = metrics.spend_by_fuel(eng, y, s, f)
    tile = float(metrics.spend_tiles(eng, y, s, f)["spend"].iloc[0])
    assert round(float(by_fuel["spend"].sum()), 2) == round(tile, 2)
    assert shows_money(text, tile / 1e9, "B", 1), "spend tile does not match this selection"


TOP_TEN = [
    ("TX gas", 5479.3, 10.2), ("FL gas", 5111.6, 9.5), ("CA gas", 2213.8, 4.1),
    ("PA gas", 2099.3, 3.9), ("NC gas", 1990.5, 3.7), ("LA gas", 1617.9, 3.0),
    ("TX coal", 1456.8, 2.7), ("OH gas", 1419.8, 2.6), ("VA gas", 1411.8, 2.6),
    ("NY gas", 1332.0, 2.5),
]


def test_ac4_top_ten_state_and_fuel_ranked_2024():
    at = open_screen()
    order = [pair for pair, _, _ in TOP_TEN]
    assert any(labels[:10] == order for labels in chart_labels(at)), (
        f"no chart ranks the top 10 as {order}; got {chart_labels(at)}"
    )
    text = page_text(at)
    for pair, spend, share in TOP_TEN:
        assert shows_money(text, spend, "M", 1), f"{pair} spend ${spend:,.1f}M not shown"
        assert shows_percent(text, share), f"{pair} share {share}% not shown"
    assert shows_percent(text, 44.8), "running total 44.8% after the tenth not shown"


def test_ac5_cumulative_share_13_of_127_make_half_35_make_80_2024():
    text = page_text(open_screen())
    assert re.search(r"\b127\b", text), "the 127 combinations are not stated"
    assert re.search(r"\b13\b[^.\n]*half", text), "'13 ... half of spend' not stated"
    assert re.search(r"\b35\b[^.\n]*80%", text), "'35 ... 80%' not stated"


ABOVE_TOP_FIVE = [
    ("FL gas", 3.64, 2.77, 1223.2), ("NC gas", 4.72, 2.77, 823.8),
    ("CA gas", 3.99, 2.77, 678.2), ("NC coal", 4.50, 2.47, 327.3),
    ("GA coal", 4.14, 2.47, 278.2),
]


def test_ac6_top_five_above_the_going_rate_2024():
    at = open_screen()
    order = [pair for pair, *_ in ABOVE_TOP_FIVE]
    assert any(labels[:5] == order for labels in chart_labels(at)), (
        f"no chart ranks above-the-going-rate as {order}"
    )
    text = page_text(at)
    for pair, price, going, above in ABOVE_TOP_FIVE:
        assert shows_money(text, price, "", 2), f"{pair} price ${price:.2f} not shown"
        assert shows_money(text, going, "", 2), f"going rate ${going:.2f} not shown"
        assert shows_money(text, above, "M", 1), f"{pair} ${above:,.1f}M above not shown"


def test_ac7_total_above_going_rate_labelled_where_to_look_first_2024():
    text = page_text(open_screen())
    assert shows_money(text, 5599.8, "M", 1), "total $5,599.8M not shown"
    assert re.search(r"\b55 state-and-fuel pairs\b", text), "the 55 combinations are not stated"
    assert "where to look first, not a guaranteed saving" in text.lower()


def test_ac8_energy_with_no_cost_reported_stated_2024():
    text = page_text(open_screen())
    assert shows_count(text, 0.924, "B", 3), "0.924B MMBtu with no cost not shown"
    assert shows_percent(text, 4.4), "4.4% with no cost not shown"
    assert "no cost reported" in text.lower()


def test_ac9_tx_coal_covers_only_that_selection_2024():
    at = open_screen("2024", "TX", "Coal")
    text = page_text(at)
    assert shows_money(text, 1456.8, "M", 1), "TX coal spend $1,456.8M not shown"
    assert not shows_money(text, 53.889, "B", 3), "the all-states total is still shown"
    for labels in chart_labels(at):
        others = [x for x in labels if x not in ("Coal", "TX coal", "TX")]
        assert not others, f"a chart shows bars outside TX coal: {others}"


def test_ac42_screen_ends_with_change_box_citing_a_shown_figure():
    at = open_screen()
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    rest = page_text(at, skip_change_box=True)
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%", box)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"


def test_selection_with_no_cost_reported_shows_a_note_not_an_error():
    """Review of PR #56: 2015 + CT + coal has energy bought but no cost at all.

    The screen says so plainly (energy, 100% with no cost, the change box)
    instead of crashing on the missing spend.
    """
    at = open_screen("2015", "CT", "Coal")  # fails if the page raised an error
    assert not at.error, [e.value for e in at.error]
    text = page_text(at)
    assert "no cost reported" in text.lower()
    assert shows_percent(text, 100.0), "100% of energy with no cost not stated"
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    assert CHANGE_BOX in _element_text(last), "the screen does not end with the change box"


# Issue #83: one fuel chosen. TX + coal is included because there the single
# state-and-fuel pair would also read as 100% of spend.
ONE_FUEL = [("All", "Coal"), ("TX", "Coal")]
LEAD_TILES = ["Fuel spend", "Energy bought (MMBtu)", "Cost per MMBtu"]


@pytest.mark.parametrize("state, fuel", ONE_FUEL)
def test_ac45_one_fuel_leads_with_fuel_figures(engine, state, fuel):
    from dashboard import metrics

    at = open_screen("2024", state, fuel)
    assert [m.label for m in at.metric][:3] == LEAD_TILES
    row = metrics.spend_tiles(engine, 2024, None if state == "All" else state, "coal").iloc[0]
    head = at.main.title[0].value.replace("\\$", "$")
    assert fuel.lower() in head.lower(), f"the headline does not name the fuel: {head}"
    assert shows_money(head, float(row["spend"]) / 1e9, "B", 1), f"no fuel spend in: {head}"
    assert shows_count(head, float(row["mmbtu"]) / 1e9, "B", 1), f"no energy bought in: {head}"
    assert shows_money(head, float(row["cost_per_mmbtu"]), "", 2), f"no cost per MMBtu in: {head}"


@pytest.mark.parametrize("state, fuel", ONE_FUEL)
def test_ac45_one_fuel_note_replaces_share_chart(state, fuel):
    at = open_screen("2024", state, fuel)
    assert not _share_charts(at), "the spend-by-fuel share bars are still drawn"
    text = page_text(at)
    assert re.search(r"one fuel (is )?selected", text, re.IGNORECASE), "no one-fuel note"
    everything = "\n".join([text] + [t.label for t in at.tabs]).replace("\\$", "$")
    everything = re.sub(r"<style.*?</style>", "", everything, flags=re.DOTALL)  # styling, not words
    full = [line for line in everything.splitlines() if re.search(r"(?<![\d.])100(\.0)?%", line)]
    assert not full, f"the screen still reports a 100% share: {full}"


def test_ac45_headline_keeps_spend_apart_from_energy(engine):
    """Review of #89: spend and price cover priced deliveries only, so the headline
    must not say the spend bought all the energy; an expensive fuel keeps its cents."""
    from dashboard import metrics

    row = metrics.spend_tiles(engine, 2024, None, "petroleum").iloc[0]
    head = open_screen("2024", "All", "Petroleum").main.title[0].value.replace("\\$", "$")
    assert shows_money(head, float(row["cost_per_mmbtu"]), "", 2), f"no cents in the price: {head}"
    assert "where cost was reported" in head, head
    assert "spend bought" not in head, head
