"""Issue #15: spend, energy and $/MMBtu tiles, and spend by fuel (screen 1).

Expected values are the acceptance criteria in spec.md (AC-1, 2, 3, 8, 9),
checked against the live database on 2026-11-30.
"""

import pytest

from conftest import scalar
from dashboard.metrics import spend_by_fuel, spend_tiles

B = 1e9  # billions
M = 1e6  # millions

# Independent route: a date range (not EXTRACT on the year), and each total
# built from separate priced / unpriced pieces instead of one pass.
IND_WHERE = """
    report_date >= make_date(:year, 1, 1) AND report_date < make_date(:year + 1, 1, 1)
    AND (CAST(:state AS text) IS NULL OR state = :state)
    AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
"""


def independent(engine, year, state=None, fuel=None):
    p = {"year": year, "state": state, "fuel": fuel}
    spend = scalar(engine, f"""
        SELECT SUM(fuel_total) FROM (
            SELECT fuel_group_code, SUM(total_fuel_cost) AS fuel_total
            FROM fuel_receipt
            WHERE total_fuel_cost IS NOT NULL AND {IND_WHERE}
            GROUP BY fuel_group_code) AS by_fuel""", p)
    priced = scalar(engine, f"""
        SELECT SUM(fuel_received_units * fuel_mmbtu_per_unit) FROM fuel_receipt
        WHERE total_fuel_cost IS NOT NULL AND {IND_WHERE}""", p)
    unpriced = scalar(engine, f"""
        SELECT COALESCE(SUM(fuel_received_units * fuel_mmbtu_per_unit), 0) FROM fuel_receipt
        WHERE total_fuel_cost IS NULL AND {IND_WHERE}""", p)
    return float(spend), float(priced), float(unpriced)


@pytest.mark.parametrize("year, state, fuel", [(2024, None, None), (2024, "TX", "coal"), (2019, None, "natural_gas")])
def test_spend_tiles_reconciles_to_independent_sql(engine, year, state, fuel):
    tiles = spend_tiles(engine, year=year, state=state, fuel=fuel).iloc[0]
    spend, priced, unpriced = independent(engine, year, state, fuel)
    assert round(float(tiles["spend"]), 2) == round(spend, 2)
    assert round(float(tiles["priced_mmbtu"])) == round(priced)
    assert round(float(tiles["mmbtu"])) == round(priced + unpriced)
    assert round(float(tiles["unpriced_mmbtu"])) == round(unpriced)
    assert round(float(tiles["cost_per_mmbtu"]), 6) == round(spend / priced, 6)


def test_ac1_tiles_2024_spend_energy_and_cost_per_mmbtu(engine):
    tiles = spend_tiles(engine, year=2024).iloc[0]
    assert round(float(tiles["spend"]) / B, 3) == 53.889
    assert round(float(tiles["mmbtu"]) / B, 3) == 20.891
    assert round(float(tiles["priced_mmbtu"]) / B, 3) == 19.967
    assert round(float(tiles["cost_per_mmbtu"]), 3) == 2.699


def test_ac2_spend_by_fuel_2024_amounts_and_shares(engine):
    by_fuel = spend_by_fuel(engine, year=2024).set_index("fuel")
    expected = {  # fuel: (spend $B, share of spend %, share of energy %)
        "natural_gas": (37.551, 69.7, 67.9),
        "coal": (15.664, 29.1, 31.8),
        "petroleum": (0.594, 1.1, 0.2),
        "petroleum_coke": (0.079, 0.1, 0.1),
    }
    assert list(by_fuel.index) == list(expected)  # largest spend first
    for fuel, (spend_b, spend_pct, energy_pct) in expected.items():
        row = by_fuel.loc[fuel]
        assert round(float(row["spend"]) / B, 3) == spend_b, fuel
        assert round(float(row["spend_share"]) * 100, 1) == spend_pct, fuel
        assert round(float(row["energy_share"]) * 100, 1) == energy_pct, fuel


# The 2022, 2022/KS and all-years cases include the one delivery with no fuel
# group that has a cost (KS, 2022-09-01); added on review of PR #46.
@pytest.mark.parametrize("year, state, fuel", [
    (2024, None, None), (2024, "TX", None), (2016, "FL", None), (2024, "TX", "coal"),
    (2022, None, None), (2022, "KS", None), (None, None, None),
])
def test_ac3_fuel_amounts_add_up_to_spend_tile(engine, year, state, fuel):
    tile = float(spend_tiles(engine, year=year, state=state, fuel=fuel).iloc[0]["spend"])
    by_fuel = spend_by_fuel(engine, year=year, state=state, fuel=fuel)
    assert round(float(by_fuel["spend"].sum()), 2) == round(tile, 2)
    assert round(float(by_fuel["spend_share"].sum()), 9) == 1.0
    assert round(float(by_fuel["energy_share"].sum()), 9) == 1.0


def test_ac8_unpriced_energy_2024_is_stated(engine):
    tiles = spend_tiles(engine, year=2024).iloc[0]
    assert round(float(tiles["unpriced_mmbtu"]) / B, 3) == 0.924
    assert round(float(tiles["unpriced_share"]) * 100, 1) == 4.4


def test_ac9_tx_coal_2024_covers_only_that_selection(engine):
    tiles = spend_tiles(engine, year=2024, state="TX", fuel="coal").iloc[0]
    assert round(float(tiles["spend"]) / M, 1) == 1456.8
    by_fuel = spend_by_fuel(engine, year=2024, state="TX", fuel="coal")
    assert list(by_fuel["fuel"]) == ["coal"]
    assert round(float(by_fuel["spend"].iloc[0]) / M, 1) == 1456.8
    assert round(float(by_fuel["spend_share"].iloc[0]), 9) == 1.0


@pytest.mark.parametrize("state", [None, "TX"])
def test_ac45_one_fuel_tiles_reconcile(engine, state):
    """Issue #83: with coal chosen, the tiles and headline on screen equal the
    independent SQL answer for coal alone."""
    from test_screen1 import open_screen, shows_count, shows_money

    spend, priced, unpriced = independent(engine, 2024, state, "coal")
    at = open_screen("2024", state or "All", "Coal")
    tiles = {m.label: m.value.replace("\\$", "$") for m in at.metric}
    head = at.main.title[0].value.replace("\\$", "$")
    for where_spend, where_energy, where_price in [
        (tiles["Fuel spend"], tiles["Energy bought (MMBtu)"], tiles["Cost per MMBtu"]),
        (head, head, head),
    ]:
        assert shows_money(where_spend, spend / B, "B", 1), where_spend
        assert shows_count(where_energy, (priced + unpriced) / B, "B", 1), where_energy
        assert shows_money(where_price, spend / priced, "", 2), where_price
