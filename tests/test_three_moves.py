"""Make it yours: the three moves on the cover page.

Each card's numbers equal an independent answer built from raw SQL with the
helpers the screens' own reconciliation tests use, plus the 2024 values the
cover shows.
"""

import pytest

from dashboard import metrics
from dashboard.metrics import read_sql
from test_contract_spot_gap import _raw as gap_raw
from test_price_swing import _independent_swing
from test_supply_at_risk import _largest, _plants
from test_supply_at_risk import _raw as supply_raw


@pytest.mark.parametrize("year", [2024, 2019])
def test_move_contracts_reconciles_to_independent_sql(engine, year):
    got = metrics.move_contracts(engine, year).iloc[0]
    gaps = gap_raw(engine, year, year)
    costlier = gaps[gaps["gap"] > 0]
    by_fuel = costlier.groupby(level="fuel")["saving"].sum().sort_values(ascending=False)
    swing = _independent_swing(engine, 2015, year)["swing"]
    assert got["plants"] == costlier.index.get_level_values("plant_id").nunique()
    assert got["saving"] == pytest.approx(gaps["saving"].sum(), abs=1.0)
    assert got["fuel"] == by_fuel.index[0]
    assert got["fuel_saving"] == pytest.approx(by_fuel.iloc[0], abs=1.0)
    assert got["contract_swing"] == pytest.approx(swing[(got["fuel"], "contract")], abs=1e-9)
    assert got["spot_swing"] == pytest.approx(swing[(got["fuel"], "spot")], abs=1e-9)


@pytest.mark.parametrize("year", [2024, 2019])
def test_move_suppliers_reconciles_to_independent_sql(engine, year):
    got = metrics.move_suppliers(engine, year).iloc[0]
    raw = supply_raw(engine, year)
    top = _largest(raw).sort_values("spend", ascending=False)
    plants = _plants(raw).loc[top.index[0]]
    assert got["fuel"] == top.index[0]
    assert got["spend"] == pytest.approx(top["spend"].iloc[0], abs=1.0)
    assert got["mmbtu"] == pytest.approx(top["mmbtu"].iloc[0], rel=1e-9)
    assert got["over_half"] == int(plants["over_half"].sum())
    assert got["pairs"] == len(plants)


@pytest.mark.parametrize("year", [2024, 2019])
def test_move_going_rate_reconciles_to_independent_sql(engine, year):
    got = metrics.move_going_rate(engine, year).iloc[0]
    want = read_sql(
        engine,
        """
        WITH priced AS (
            SELECT state, fuel_group_code AS fuel, total_fuel_cost AS cost,
                   fuel_received_units * fuel_mmbtu_per_unit AS mmbtu
            FROM fuel_receipt
            WHERE EXTRACT(YEAR FROM report_date) = :y AND total_fuel_cost IS NOT NULL
              AND state IS NOT NULL AND fuel_group_code IS NOT NULL
        ), combo AS (
            SELECT state, fuel, SUM(cost) / SUM(mmbtu) AS price, SUM(mmbtu) AS mmbtu
            FROM priced GROUP BY 1, 2
        ), rate AS (
            SELECT fuel, SUM(cost) / SUM(mmbtu) AS going_rate FROM priced GROUP BY 1
        )
        SELECT c.state, c.fuel, c.price::float8 AS price, r.going_rate::float8 AS going_rate,
               ((c.price - r.going_rate) * c.mmbtu)::float8 AS above_amount
        FROM combo c JOIN rate r USING (fuel)
        ORDER BY above_amount DESC LIMIT 1
        """,
        {"y": year},
    ).iloc[0]
    assert (got["state"], got["fuel"]) == (want["state"], want["fuel"])
    assert got["price"] == pytest.approx(want["price"], abs=1e-9)
    assert got["going_rate"] == pytest.approx(want["going_rate"], abs=1e-9)
    assert got["above_amount"] == pytest.approx(want["above_amount"], abs=1.0)


def test_three_moves_2024_values(engine):
    c = metrics.move_contracts(engine, 2024).iloc[0]
    assert (c["plants"], round(c["saving"] / 1e6, 1), c["fuel"]) == (31, 153.6, "coal")
    assert (round(c["contract_swing"], 3), round(c["spot_swing"], 3)) == (0.064, 0.229)
    s = metrics.move_suppliers(engine, 2024).iloc[0]
    assert (s["fuel"], s["supplier"], round(s["spend"] / 1e9, 2)) == (
        "coal", "Peabody Coal Sales", 1.98)
    assert (s["over_half"], s["pairs"]) == (152, 200)
    g = metrics.move_going_rate(engine, 2024).iloc[0]
    assert (g["state"], g["fuel"]) == ("FL", "natural_gas")
    assert (round(g["price"], 3), round(g["going_rate"], 3)) == (3.640, 2.769)
    assert round(g["above_amount"] / 1e9, 2) == 1.22
