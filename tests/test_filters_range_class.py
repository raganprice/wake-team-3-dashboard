"""Issue #37: year-range filters on screens 2 and 5, customer class on screen 5.

AC-36 holds "given any selection", so these tests try the selections that
leave screen 5 with little or nothing to draw: states with incomplete or
$0 fuel cost, and a year range that is not a range.
"""

import re

import pytest

import test_screen2 as screen2
import test_screen5 as screen5
from dashboard import metrics
from test_screen1 import CHANGE_BOX, _element_text, _leaves

TREND_YEARS = [str(y) for y in range(2015, 2025)]


@pytest.fixture(scope="module", autouse=True)
def _needs_database(engine):
    """The screens read the database: skip with the conftest note when they can't."""


def states_missing_data(engine) -> list[str]:
    """States with customer data but no fuel data, or an incomplete series, 2015–2024."""
    customer = set(metrics.customer_price(engine, 2015, 2024)["state"])
    complete = set(metrics.indexed_change(engine, 2015, 2024)["state"])
    return sorted(customer - complete)


def missing_from_page(text: str, missing: list[str]) -> list[str]:
    """What AC-36 requires that the page does not say."""
    gaps = [] if "association only" in text.lower() else ["'association only'"]
    unlisted = [s for s in missing if not re.search(rf"\b{s}\b", text)]
    if unlisted:
        gaps.append(f"missing-data states {', '.join(unlisted)}")
    return gaps


def test_ac16_a_chosen_year_range_limits_both_screens_and_never_offers_2025():
    chosen = [2017, 2018, 2019, 2020]

    two = screen2.open_screen("2017", "2020")
    shares = screen2.share_lines(two)
    assert sorted(screen2.line_for(shares, "gas")) == chosen
    screen2.assert_shares_add_to_100(shares, chosen)

    five = screen5.open_screen("2017", "2020")
    lines = screen5.index_lines(five)
    assert sorted(lines["fuel"]) == chosen and sorted(lines["price"]) == chosen

    for at, keys in ((two, ("s2_start", "s2_end")), (five, ("s5_start", "s5_end"))):
        for key in keys:
            box = next(s for s in at.selectbox if s.key == key)
            assert [str(o) for o in box.options] == TREND_YEARS, f"{key} must offer 2015-2024 only"


def test_ac36_every_state_choice_states_association_only_and_lists_missing_states(engine):
    missing = states_missing_data(engine)
    at = screen5.open_screen()
    states = [str(o) for o in next(s for s in at.selectbox if s.key == "s5_state").options]

    wrong = {}
    for state in states:
        next(s for s in at.selectbox if s.key == "s5_state").set_value(state).run()
        if at.exception:
            wrong[state] = f"crashes: {at.exception[0].value}"
            continue
        gaps = missing_from_page(screen5.text_of(at), missing)
        if gaps:
            wrong[state] = "does not show " + " or ".join(gaps)

    assert not wrong, "\n".join(f"{state}: {why}" for state, why in wrong.items())


def test_ac36_a_state_with_fuel_cost_recorded_as_zero_says_so(engine):
    # Delaware: every priced delivery 2015–2024 has a cost of $0, so no index can be drawn.
    fuel = metrics.indexed_change(engine, 2015, 2024)
    assert (fuel.loc[fuel["state"] == "DE", "fuel_cost"] == 0).all()

    at = screen5.open_screen()
    next(s for s in at.selectbox if s.key == "s5_state").set_value("DE").run()
    assert not at.exception, f"choosing DE crashes the screen: {at.exception[0].value}"
    text = screen5.text_of(at)
    assert re.search(r"(recorded|reported) as \$0", text), (
        "the page does not say Delaware's fuel cost is recorded as $0"
    )


@pytest.mark.parametrize("start, end", [("2024", "2024"), ("2020", "2018")])
def test_ac36_a_year_range_with_nothing_to_compare_still_states_association_only(
        engine, start, end):
    # DC and Vermont have customer data but no fuel data in any year.
    at = screen5.open_screen(start, end)
    gaps = missing_from_page(screen5.text_of(at), ["DC", "VT"])
    assert not gaps, f"{start} to {end}: the page does not show " + " or ".join(gaps)


# ------------------------------------------------- PR #70 review findings


def choose_state(at, state):
    next(s for s in at.selectbox if s.key == "s5_state").set_value(state).run()
    assert not at.exception, f"choosing {state} crashes the screen: {at.exception[0].value}"
    return at


def assert_ends_with_cited_change_box(at):
    last = [el for el in _leaves(at.main) if _element_text(el).strip()][-1]
    box = _element_text(last).replace("\\$", "$")
    assert CHANGE_BOX in box, f"the screen ends with {box[:80]!r}, not the change box"
    cited = re.findall(r"\$\d[\d,]*(?:\.\d+)?[KMB]?|\d+(?:\.\d+)?%", box)
    rest = screen5.text_of(at, skip_change_box=True)
    assert any(c in rest for c in cited), f"the box cites none of the screen's figures: {cited}"


def missing_line(at) -> str:
    lines = screen5.lines_with(screen5.text_of(at), r"Missing data:")
    assert lines, "the page has no missing-data line"
    return "\n".join(lines)


@pytest.mark.parametrize("state", ["All", "TX"])
def test_ac36_a_two_year_range_shows_the_whole_screen(engine, state):
    at = choose_state(screen5.open_screen("2023", "2024"), state)
    text = screen5.text_of(at)
    assert "No state can be scored" in text
    assert "0 of 0" not in text
    assert "When fuel cost fell, customer price also fell" in text
    gaps = missing_from_page(missing_line(at) + text, ["DC", "VT"])
    assert not gaps, "the page does not show " + " or ".join(gaps)
    assert_ends_with_cited_change_box(at)


@pytest.mark.parametrize("state", ["All", "DE"])
def test_ac36_the_missing_data_line_says_delaware_fuel_cost_is_zero(state):
    at = choose_state(screen5.open_screen(), state)
    assert re.search(r"DE's fuel cost is recorded as \$0", missing_line(at))


def test_ac36_delaware_note_does_not_suggest_another_start_year():
    at = choose_state(screen5.open_screen(), "DE")
    text = screen5.text_of(at)
    assert "Choose another state." in text
    assert "or start year" not in text


@pytest.mark.parametrize("start, end", [("2024", "2024"), ("2020", "2018")])
def test_ac36_a_range_with_nothing_to_compare_says_which_years_are_listed(start, end):
    line = missing_line(screen5.open_screen(start, end))
    assert "listed for 2015–2024" in line
    assert "lines, scores and rates" not in line


@pytest.mark.parametrize("state", ["DE", "ME", "NH"])
def test_ac42_a_state_with_nothing_to_compare_still_ends_with_the_change_box(state):
    at = choose_state(screen5.open_screen(), state)
    text = screen5.text_of(at)
    assert "move together most" in text
    assert "When fuel cost fell, customer price also fell" in text
    assert_ends_with_cited_change_box(at)


def test_ac36_a_range_with_two_yearly_changes_ranks_no_states_and_says_why(engine):
    # Spec M16 (approved by Scott Robinson): fewer than three yearly changes, no scores.
    assert metrics.co_movement(engine, 2022, 2024)["correlation"].isna().all()
    assert metrics.co_movement(engine, 2021, 2024)["correlation"].notna().any()

    at = screen5.open_screen("2022", "2024")
    text = screen5.text_of(at)
    assert "No state can be scored" in text
    assert "at least three yearly changes" in text
    assert "move together most" not in text
