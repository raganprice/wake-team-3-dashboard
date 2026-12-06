"""Issue #38: the "Same months, same plants" switch (AC-43, AC-44).

The figures behind the switch already reconcile to independent SQL in
test_same_months_same_plants.py (#29). These tests prove the screens show
them: each opens the app the way a viewer does (Streamlit's AppTest), picks
2025 from the Year filter, and reads what the page says.

Names the screens must use (design.md draws the switch under the Fuel filter
on screens 1, 3, 4 and 6): a checkbox keyed `s<screen>_same_plants`, labelled
"Same months, same plants", on by default when 2025 is chosen; and, on screen
1, an expander whose label mentions "plants" that holds the plant list.
"""

import re

import pytest
from streamlit.testing.v1 import AppTest

from test_screen1 import APP, _leaves, page_text, shows_count, shows_money, shows_percent
from test_screen1 import _element_text

PARTIAL_2025 = "2025 (Partial: Jan–Nov, preliminary)"
SCREENS = {
    "s1": "1 Where the money goes",
    "s3": "3 Suppliers",
    "s4": "4 Contract vs. spot",
    "s6": "6 Do the numbers tie out",
}


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screens read the database: skip with the conftest note when they can't."""


def open_2025(prefix: str = "s1") -> AppTest:
    """Open the app on one screen with the Year filter set to 2025."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    menu = [r for r in at.radio if r.key == "screen"]
    assert menu, "no 'Screen' menu in the sidebar"
    menu[0].set_value(SCREENS[prefix]).run()
    year = next(s for s in at.selectbox if s.key == f"{prefix}_year")
    year.set_value(PARTIAL_2025).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def switch(at: AppTest, prefix: str):
    """The screen's 'Same months, same plants' checkbox, or a clear failure."""
    boxes = [c for c in at.checkbox if c.key == f"{prefix}_same_plants"]
    if not boxes:
        pytest.fail(f"no 'Same months, same plants' switch ({prefix}_same_plants) on screen {prefix[1]} yet (Issue #38)")
    return boxes[0]


# ---------------------------------------------------------------- AC-43


def test_ac43_switch_on_by_default_shows_same_plants_comparison():
    at = open_2025("s1")
    assert switch(at, "s1").value is True, "the switch must be on when 2025 is chosen"
    assert switch(at, "s1").label == "Same months, same plants"

    text = page_text(at)
    assert re.search(r"\b704\b[^.\n]*plants|plants[^.\n]*\b704\b", text), "704 plants included not shown"
    # Spend, January–November: $45.29B -> $56.37B (+24.5%)
    assert shows_money(text, 45.29, "B", 2) and shows_money(text, 56.37, "B", 2)
    assert shows_percent(text, 24.5)
    # Energy bought: 17.975B -> 18.031B MMBtu (+0.3%)
    assert shows_count(text, 17.975, "B", 3) and shows_count(text, 18.031, "B", 3)
    assert shows_percent(text, 0.3)
    # Cost per MMBtu: $2.630 -> $3.295 (+25.3%)
    assert shows_money(text, 2.630, "", 3) and shows_money(text, 3.295, "", 3)
    assert shows_percent(text, 25.3)
    assert "plants differ between years" not in text


def test_ac43_switch_off_shows_raw_figures_labelled_plants_differ():
    at = open_2025("s1")
    switch(at, "s1").set_value(False).run()
    assert not at.exception, [e.value for e in at.exception]

    text = page_text(at)
    assert shows_money(text, 48.45, "B", 2) and shows_money(text, 56.38, "B", 2)
    assert "plants differ between years" in text
    assert not shows_money(text, 45.29, "B", 2), "same-plants figure still shown with the switch off"


@pytest.mark.parametrize("prefix", ["s1", "s3", "s4", "s6"])
def test_ac43_switch_is_offered_on_screens_1_3_4_and_6(prefix):
    at = open_2025(prefix)
    assert switch(at, prefix).value is True


# ---------------------------------------------------------------- AC-44


def plant_list_text(at: AppTest) -> str:
    """The words inside the expander that holds the plant list."""
    lists = [e for e in at.expander if "plants" in str(e.label).lower()]
    if not lists:
        pytest.fail("no plant-list expander (label mentioning 'plants') on screen 1 yet (Issue #38)")
    return "\n".join(_element_text(leaf) for leaf in _leaves(lists[0])).replace("\\$", "$")


def test_ac44_plant_list_shows_left_out_and_new_plants():
    at = open_2025("s1")
    text = plant_list_text(at)

    assert re.search(r"\b249\b", text), "249 plants that have not yet reported are not shown"
    assert shows_percent(text, 6.4), "6.4% of that 2024 energy not shown"
    assert shows_money(text, 3.17, "B", 2), "$3.17B of 2024 spend not shown"
    assert re.search(r"\b3 plants?\b[^.\n]*\bnew\b|\bnew\b[^.\n]*\b3 plants?\b", text, re.I), \
        "the 3 plants new in 2025 are not noted"


# ------------------------------------------------- review follow-ups (PR #73)


def open_year(prefix: str, year_label: str, **filters) -> AppTest:
    """Open one screen with the Year filter (and any State / Fuel) set."""
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    next(r for r in at.radio if r.key == "screen").set_value(SCREENS[prefix]).run()
    next(s for s in at.selectbox if s.key == f"{prefix}_year").set_value(year_label).run()
    for name, value in filters.items():
        next(s for s in at.selectbox if s.key == f"{prefix}_{name}").set_value(value).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def test_ac43_switch_is_hidden_when_a_full_year_is_chosen():
    at = open_year("s1", "2024")
    assert not [c for c in at.checkbox if c.key == "s1_same_plants"]
    assert "plants differ between years" not in page_text(at)


def test_ac43_tiles_follow_the_state_filter(engine):
    from dashboard import metrics

    want = metrics.same_months_tiles(engine, 2025, 2024, state="TX").iloc[0]
    at = open_year("s1", PARTIAL_2025, state="TX")
    text = page_text(at)
    assert shows_money(text, want["spend"] / 1e9, "B", 2) or shows_money(text, want["spend"] / 1e6, "M", 2)
    assert shows_percent(text, want["spend_change"] * 100)


def test_ac43_tiles_say_how_much_energy_has_no_cost_reported(engine):
    from dashboard import metrics

    want = metrics.same_months_tiles(engine, 2025, 2024).iloc[0]
    text = page_text(open_2025("s1"))
    assert "no cost reported" in text
    assert shows_percent(text, want["unpriced_share"] * 100)
    assert shows_percent(text, want["base_unpriced_share"] * 100)


@pytest.mark.parametrize("prefix", ["s3", "s4", "s6"])
def test_ac44_plant_list_is_offered_on_screens_3_4_and_6(prefix):
    text = plant_list_text(open_2025(prefix))
    assert re.search(r"\b249\b", text) and shows_percent(text, 6.4)
    assert re.search(r"\b3 plants?\b[^.\n]*\bnew\b", text, re.I)


@pytest.mark.parametrize("prefix", ["s3", "s4", "s6"])
def test_ac43_screens_open_with_their_own_tiles_before_the_comparison(prefix):
    at = open_2025(prefix)
    labels = [el.label for el in _leaves(at.main) if type(el).__name__ == "Metric"]
    assert labels, "no tiles on the screen"
    assert not labels[0].startswith("Plants compared"), "the comparison comes before the screen's own tiles"
    assert any(l.startswith("Plants compared") for l in labels)
