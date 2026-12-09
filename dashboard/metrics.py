"""The data layer: one function for each figure the dashboard shows.

Each function takes the database engine and returns a small DataFrame. The
heavy work (joining, filtering, adding up) happens in SQL on the server, so
only the finished numbers travel to the app. Queries on the course server
stop after 30 seconds; aggregating in SQL keeps them well under that.

The screens in streamlit_app.py call these functions; the tests in tests/
call the same functions and check their answers against the database.

Add one function here for each figure your spec defines.
"""

import pandas as pd
import sqlalchemy
from sqlalchemy import text


def read_sql(engine: sqlalchemy.Engine, sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run one read-only query and hand back the rows.

    Values from filters go in `params` (written `:name` in the SQL), never
    pasted into the SQL text.
    """
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def about(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """What this database is, in one row. Every course database has it."""
    return read_sql(engine, "SELECT display_name, description, granularity FROM meta.about")



# --- Screen 1: Where the money goes (Issue #15) ---------------------------
# Filters: `year` is the calendar year of `report_date`; `state` is a
# two-letter code; `fuel` is a `fuel_group_code` ("natural_gas", "coal",
# "petroleum", "petroleum_coke"). None means "all".

# Energy in one delivery (MMBtu): physical units × heat content per unit.
MMBTU = "fuel_received_units * fuel_mmbtu_per_unit"

# Supplier: `supplier_name` lowercased with spacing and punctuation removed,
# so "J.P. Morgan" and "jp morgan" count as one supplier (M7, M8).
SUPPLIER_KEY = "REGEXP_REPLACE(LOWER(supplier_name), '[^a-z0-9]', '', 'g')"

# Abbreviations that title case would spell wrongly ("Gunvor Usa Llc").
NAME_ABBREVIATIONS = ("LLC", "LP", "LLP", "INC", "USA", "BP")


def _display_name(column: str) -> str:
    """SQL for a supplier name in title case, abbreviations in capitals."""
    sql = f"INITCAP({column})"
    for abbr in NAME_ABBREVIATIONS:
        sql = f"REGEXP_REPLACE({sql}, '\\m{abbr.title()}\\M', '{abbr}', 'g')"
    return sql


# Unattributed spot gas: one catch-all name, never ranked as a supplier.
UNATTRIBUTED_NAME = "various (natural gas spot purchases only)"
NAMED_SUPPLIER = f"""
    supplier_name IS NOT NULL AND LOWER(supplier_name) <> '{UNATTRIBUTED_NAME}'
"""

# The year / state / fuel filters; a filter left as None matches every row.
FILTERS = """
    (CAST(:year AS integer) IS NULL OR EXTRACT(YEAR FROM report_date) = :year)
    AND (CAST(:state AS text) IS NULL OR state = :state)
    AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
"""


def states(engine: sqlalchemy.Engine) -> pd.DataFrame:
    """The states with deliveries, for the State filter. Column: state."""
    return read_sql(engine, """
        SELECT DISTINCT state FROM fuel_receipt WHERE state IS NOT NULL ORDER BY state
    """)


def _filter_params(year, state, fuel) -> dict:
    return {"year": year, "state": state, "fuel": fuel}


def spend_tiles(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M1–M3 and the unpriced-energy note (G4), as one row.

    Columns: spend ($, M1, priced deliveries), mmbtu (M2, all deliveries),
    priced_mmbtu (MMBtu of priced deliveries), cost_per_mmbtu (M3 =
    spend ÷ priced_mmbtu), unpriced_mmbtu (MMBtu with no cost reported) and
    unpriced_share (unpriced_mmbtu ÷ mmbtu, a fraction).
    """
    sql = f"""
        WITH totals AS (
            SELECT
                SUM(total_fuel_cost) AS spend,
                SUM({MMBTU}) AS mmbtu,
                SUM(CASE WHEN total_fuel_cost IS NOT NULL THEN {MMBTU} END) AS priced_mmbtu,
                COALESCE(SUM(CASE WHEN total_fuel_cost IS NULL THEN {MMBTU} END), 0) AS unpriced_mmbtu
            FROM fuel_receipt
            WHERE {FILTERS}
        )
        SELECT spend, mmbtu, priced_mmbtu,
               spend / NULLIF(priced_mmbtu, 0) AS cost_per_mmbtu,
               unpriced_mmbtu,
               unpriced_mmbtu / NULLIF(mmbtu, 0) AS unpriced_share
        FROM totals
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


def spend_by_fuel(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M11 at fuel level: one row per fuel, largest spend first.

    Columns: fuel (`fuel_group_code`), spend ($, M1), spend_share (fraction
    of total M1), mmbtu (M2) and energy_share (fraction of total M2).
    Deliveries with no fuel group form their own "unclassified" row, so the
    fuel amounts add up to the spend tile (one of them, KS 2022-09-01, has
    a cost of $1.06M).
    """
    sql = f"""
        WITH by_fuel AS (
            SELECT COALESCE(fuel_group_code, 'unclassified') AS fuel,
                   SUM(total_fuel_cost) AS spend,
                   SUM({MMBTU}) AS mmbtu
            FROM fuel_receipt
            WHERE {FILTERS}
            GROUP BY 1
        )
        SELECT fuel,
               spend,
               spend / NULLIF(SUM(spend) OVER (), 0) AS spend_share,
               mmbtu,
               mmbtu / NULLIF(SUM(mmbtu) OVER (), 0) AS energy_share
        FROM by_fuel
        ORDER BY spend DESC NULLS LAST, fuel
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


# --- Price swing screens (from main) ---------------------------------------

_PRICED = """
    SELECT EXTRACT(YEAR FROM report_date)::int AS year, fuel_group_code AS fuel,
           state, SUM(total_fuel_cost) AS cost,
           SUM(fuel_received_units * fuel_mmbtu_per_unit) AS mmbtu
    FROM fuel_receipt
    WHERE EXTRACT(YEAR FROM report_date) IN (:a, :b)
      AND total_fuel_cost IS NOT NULL
      AND state IS NOT NULL AND fuel_group_code IS NOT NULL
      AND (CAST(:state AS text) IS NULL OR state = :state)
    GROUP BY 1, 2, 3
"""


def price_by_fuel(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                  state: str | None = None) -> pd.DataFrame:
    """M3 trend: cost per MMBtu for each fuel in two years (priced deliveries only).

    Columns: fuel, price_start, price_end, change. `state` limits it to one state.
    Only fuels priced in both years are listed.
    """
    return read_sql(
        engine,
        f"""
        WITH d AS ({_PRICED}), f AS (
            SELECT fuel,
                   SUM(cost) FILTER (WHERE year = :a) / NULLIF(SUM(mmbtu) FILTER (WHERE year = :a), 0) AS p0,
                   SUM(cost) FILTER (WHERE year = :b) / NULLIF(SUM(mmbtu) FILTER (WHERE year = :b), 0) AS p1
            FROM d GROUP BY fuel
        )
        SELECT fuel, p0::float8 AS price_start, p1::float8 AS price_end,
               (p1 - p0)::float8 AS change
        FROM f WHERE p0 IS NOT NULL AND p1 IS NOT NULL ORDER BY fuel
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


def price_by_state(engine: sqlalchemy.Engine, fuel: str, start_year: int,
                   end_year: int) -> pd.DataFrame:
    """M3 trend: one fuel's cost per MMBtu by state, only states with both years.

    Columns: state, price_start, price_end, change.
    """
    return read_sql(
        engine,
        f"""
        WITH d AS ({_PRICED}), s AS (
            SELECT state,
                   SUM(cost) FILTER (WHERE year = :a) / NULLIF(SUM(mmbtu) FILTER (WHERE year = :a), 0) AS p0,
                   SUM(cost) FILTER (WHERE year = :b) / NULLIF(SUM(mmbtu) FILTER (WHERE year = :b), 0) AS p1
            FROM d WHERE fuel = :fuel GROUP BY state
        )
        SELECT state, p0::float8 AS price_start, p1::float8 AS price_end,
               (p1 - p0)::float8 AS change
        FROM s WHERE p0 IS NOT NULL AND p1 IS NOT NULL ORDER BY state
        """,
        {"a": start_year, "b": end_year, "state": None, "fuel": fuel},
    )


def price_mix_effect(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                     state: str | None = None) -> pd.DataFrame:
    """M14: the change in blended price split into price and fuel-mix effects.

    One row per fuel plus a 'total' row. Columns: fuel, share_start, share_end
    (share of priced MMBtu), price_start, price_end, price_effect, mix_effect.
    The total row's two effects add exactly to its price_end - price_start.
    A fuel sold in only one year uses that year's price for the other, so its
    whole contribution counts as mix and the parts still add up exactly.
    """
    d = read_sql(engine, _PRICED, {"a": start_year, "b": end_year, "state": state})
    g = d.groupby(["fuel", "year"])[["cost", "mmbtu"]].sum().unstack("year")
    cols = ["fuel", "share_start", "share_end", "price_start", "price_end",
            "price_effect", "mix_effect"]
    if g.empty:
        return pd.DataFrame(columns=cols)
    cost = g["cost"].reindex(columns=[start_year, end_year])
    mmbtu = g["mmbtu"].reindex(columns=[start_year, end_year])
    share = (mmbtu / mmbtu.sum()).fillna(0.0)
    price = cost / mmbtu
    p0 = price[start_year].fillna(price[end_year])
    p1 = price[end_year].fillna(price[start_year])
    s0, s1 = share[start_year], share[end_year]
    out = pd.DataFrame({
        "fuel": share.index, "share_start": s0.values, "share_end": s1.values,
        "price_start": p0.values, "price_end": p1.values,
        "price_effect": (s0 * (p1 - p0)).values,
        "mix_effect": ((s1 - s0) * p1).values,
    })
    out = out.dropna(subset=["price_start", "price_end"]).sort_values("fuel")
    blended0 = cost[start_year].sum() / mmbtu[start_year].sum()
    blended1 = cost[end_year].sum() / mmbtu[end_year].sum()
    total = {"fuel": "total", "share_start": out["share_start"].sum(),
             "share_end": out["share_end"].sum(),
             "price_start": blended0, "price_end": blended1,
             "price_effect": out["price_effect"].sum(),
             "mix_effect": out["mix_effect"].sum()}
    return pd.concat([out, pd.DataFrame([total])], ignore_index=True)[cols]


def state_fuel_ranking(engine: sqlalchemy.Engine, year: int, state: str | None = None,
                       fuel: str | None = None) -> pd.DataFrame:
    """M11: every state-and-fuel combination ranked by spend (priced deliveries).

    Columns: state, fuel, spend (dollars), share (0-1 of total spend that year
    within the state and fuel chosen), cumulative_share (running total of
    share, biggest first). A filter left as None matches every row.
    """
    return read_sql(
        engine,
        """
        WITH combo AS (
            SELECT state, fuel_group_code AS fuel, SUM(total_fuel_cost) AS spend
            FROM fuel_receipt
            WHERE EXTRACT(YEAR FROM report_date) = :year
              AND total_fuel_cost IS NOT NULL
              AND state IS NOT NULL AND fuel_group_code IS NOT NULL
              AND (CAST(:state AS text) IS NULL OR state = :state)
              AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
            GROUP BY state, fuel_group_code
        )
        SELECT state, fuel, spend::float8 AS spend,
               (spend / SUM(spend) OVER ())::float8 AS share,
               (SUM(spend) OVER (ORDER BY spend DESC, state, fuel)
                / SUM(spend) OVER ())::float8 AS cumulative_share
        FROM combo
        ORDER BY spend DESC, state, fuel
        """,
        {"year": year, "state": state, "fuel": fuel},
    )


def above_going_rate(engine: sqlalchemy.Engine, year: int, state: str | None = None,
                     fuel: str | None = None) -> pd.DataFrame:
    """M12: where a state pays more than the going rate for a fuel.

    One row per state-and-fuel combination whose cost per MMBtu is above the
    volume-weighted price of that fuel across all states that year.
    Columns: state, fuel, price, going_rate, priced_mmbtu, above_amount
    (dollars), biggest first. Only positive gaps count. The state and fuel
    filters pick rows after the going rate is set, so it stays national.
    """
    return read_sql(
        engine,
        """
        WITH combo AS (
            SELECT state, fuel_group_code AS fuel,
                   SUM(total_fuel_cost) AS cost,
                   SUM(fuel_received_units * fuel_mmbtu_per_unit) AS mmbtu
            FROM fuel_receipt
            WHERE EXTRACT(YEAR FROM report_date) = :year
              AND total_fuel_cost IS NOT NULL
              AND state IS NOT NULL AND fuel_group_code IS NOT NULL
            GROUP BY state, fuel_group_code
        ), rated AS (
            SELECT *, cost / NULLIF(mmbtu, 0) AS price,
                   SUM(cost) OVER (PARTITION BY fuel)
                   / NULLIF(SUM(mmbtu) OVER (PARTITION BY fuel), 0) AS going_rate
            FROM combo
        )
        SELECT state, fuel, price::float8 AS price, going_rate::float8 AS going_rate,
               mmbtu::float8 AS priced_mmbtu,
               ((price - going_rate) * mmbtu)::float8 AS above_amount
        FROM rated
        WHERE price > going_rate
          AND (CAST(:state AS text) IS NULL OR state = :state)
          AND (CAST(:fuel AS text) IS NULL OR fuel = :fuel)
        ORDER BY above_amount DESC, state, fuel
        """,
        {"year": year, "state": state, "fuel": fuel},
    )


def named_suppliers(engine: sqlalchemy.Engine, year: int, state: str | None = None,
                    fuel: str | None = None) -> int:
    """Named suppliers that delivered in the year, all chosen fuels together.

    Names are matched as for M7 and M8 (case, spacing and punctuation ignored);
    Unattributed is left out. A supplier of two fuels counts once. Screen 3
    sets this against 2015 (Issue #87).
    """
    return int(read_sql(
        engine,
        f"""
        SELECT COUNT(DISTINCT {SUPPLIER_KEY})::int AS n
        FROM fuel_receipt
        WHERE {FILTERS} AND fuel_group_code IS NOT NULL AND {NAMED_SUPPLIER}
        """,
        _filter_params(year, state, fuel),
    ).iloc[0]["n"])


def supplier_concentration(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                           state: str | None = None) -> pd.DataFrame:
    """M8: supplier concentration score (HHI) for each fuel and year.

    HHI = sum over named suppliers of (share of that fuel's named energy, in
    percent) squared, from 0 to 10,000. Supplier names are matched ignoring
    case, spacing and punctuation. "Various (natural gas spot purchases only)"
    is Unattributed and left out. Columns: year, fuel, hhi, n_suppliers.
    """
    return read_sql(
        engine,
        f"""
        WITH named AS (
            SELECT EXTRACT(YEAR FROM report_date)::int AS year,
                   fuel_group_code AS fuel,
                   {SUPPLIER_KEY} AS supplier,
                   SUM({MMBTU}) AS mmbtu
            FROM fuel_receipt
            WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
              AND fuel_group_code IS NOT NULL AND {NAMED_SUPPLIER}
              AND (CAST(:state AS text) IS NULL OR state = :state)
            GROUP BY 1, 2, 3
        )
        , shares AS (
            SELECT year, fuel,
                   mmbtu / SUM(mmbtu) OVER (PARTITION BY year, fuel) * 100 AS pct
            FROM named
        )
        SELECT year, fuel, SUM(pct * pct)::float8 AS hhi, COUNT(*)::int AS n_suppliers
        FROM shares
        GROUP BY year, fuel
        ORDER BY year, fuel
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


def contract_vs_spot(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                     state: str | None = None) -> pd.DataFrame:
    """M3 by contract kind: cost per MMBtu on contract, spot and tolling, by fuel and year.

    Contract = codes C and NC, spot = S, tolling = T, anything else 'unknown'.
    Columns: year, fuel, kind, price, priced_mmbtu, mmbtu (all deliveries), deliveries (all),
    priced_deliveries. Price is empty when a group has no priced energy.
    """
    return read_sql(
        engine,
        """
        SELECT EXTRACT(YEAR FROM report_date)::int AS year,
               fuel_group_code AS fuel,
               CASE WHEN contract_type_code IN ('C', 'NC') THEN 'contract'
                    WHEN contract_type_code = 'S' THEN 'spot'
                    WHEN contract_type_code = 'T' THEN 'tolling'
                    ELSE 'unknown' END AS kind,
               (SUM(total_fuel_cost) / NULLIF(SUM(CASE WHEN total_fuel_cost IS NOT NULL
                    THEN fuel_received_units * fuel_mmbtu_per_unit END), 0))::float8 AS price,
               COALESCE(SUM(CASE WHEN total_fuel_cost IS NOT NULL
                    THEN fuel_received_units * fuel_mmbtu_per_unit END), 0)::float8 AS priced_mmbtu,
               COALESCE(SUM(fuel_received_units * fuel_mmbtu_per_unit), 0)::float8 AS mmbtu,
               COUNT(*)::int AS deliveries,
               COUNT(total_fuel_cost)::int AS priced_deliveries
        FROM fuel_receipt
        WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
          AND fuel_group_code IS NOT NULL
          AND (CAST(:state AS text) IS NULL OR state = :state)
        GROUP BY 1, 2, 3
        ORDER BY 1, 2, 3
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


def tolling_unpriced_share(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                           state: str | None = None) -> pd.DataFrame:
    """One row: tolling deliveries, how many have no cost, and that share (0-1)."""
    return read_sql(
        engine,
        """
        SELECT COUNT(*)::int AS tolling_deliveries,
               (COUNT(*) - COUNT(total_fuel_cost))::int AS unpriced_deliveries,
               ((COUNT(*) - COUNT(total_fuel_cost))::float8 / NULLIF(COUNT(*), 0)) AS share
        FROM fuel_receipt
        WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
          AND fuel_group_code IS NOT NULL AND contract_type_code = 'T'
          AND (CAST(:state AS text) IS NULL OR state = :state)
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


# The 10% rule (M4): a plant is compared only when its spot energy that year is
# at least this share of its contract energy.
SPOT_SHARE_RULE = 0.10

# One row per plant × fuel × year that bought both on contract (C, NC) and on
# spot (S), with both sides priced and the 10% rule met. Tolling and unlabelled
# deliveries are left out. The rule, the prices and the saving all use priced
# deliveries only.
_SAME_PLANT_GAPS = f"""
    WITH sides AS (
        SELECT plant_id, fuel_group_code AS fuel,
               EXTRACT(YEAR FROM report_date)::int AS year,
               MIN(state) AS state,
               SUM(total_fuel_cost) FILTER (WHERE contract_type_code <> 'S') AS contract_cost,
               SUM(total_fuel_cost) FILTER (WHERE contract_type_code = 'S') AS spot_cost,
               SUM({MMBTU}) FILTER (WHERE contract_type_code <> 'S'
                    AND total_fuel_cost IS NOT NULL) AS contract_mmbtu,
               SUM({MMBTU}) FILTER (WHERE contract_type_code = 'S'
                    AND total_fuel_cost IS NOT NULL) AS spot_mmbtu
        FROM fuel_receipt
        WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
          AND contract_type_code IN ('C', 'NC', 'S')
          AND fuel_group_code IS NOT NULL
          AND (CAST(:state AS text) IS NULL OR state = :state)
          AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
        GROUP BY 1, 2, 3
    ), compared AS (
        SELECT sides.*,
               contract_cost / contract_mmbtu AS contract_price,
               spot_cost / spot_mmbtu AS spot_price,
               contract_cost / contract_mmbtu - spot_cost / spot_mmbtu AS gap
        FROM sides
        WHERE contract_mmbtu > 0 AND spot_mmbtu > 0
          AND spot_mmbtu >= :rule * contract_mmbtu
    ), gaps AS (
        SELECT compared.*, GREATEST(gap, 0) * contract_mmbtu AS saving
        FROM compared
    )
"""


def _gap_params(start_year, end_year, state, fuel) -> dict:
    return {"a": start_year, "b": end_year, "state": state, "fuel": fuel,
            "rule": SPOT_SHARE_RULE}


def contract_spot_gap(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                      state: str | None = None, fuel: str | None = None) -> pd.DataFrame:
    """M4 and M5: each plant's contract price against its own spot price.

    Every comparison that meets the 10% rule, largest estimated saving first.
    Columns: plant_id, plant_name, state, fuel, year, contract_price and
    spot_price ($/MMBtu), gap (contract − spot), contract_mmbtu and spot_mmbtu
    (priced deliveries), saving ($: gap × contract MMBtu where the gap is above
    zero, otherwise 0).
    """
    return read_sql(
        engine,
        _SAME_PLANT_GAPS + """
        SELECT g.plant_id, p.plant_name, g.state, g.fuel, g.year,
               g.contract_price::float8 AS contract_price,
               g.spot_price::float8 AS spot_price,
               g.gap::float8 AS gap,
               g.contract_mmbtu::float8 AS contract_mmbtu,
               g.spot_mmbtu::float8 AS spot_mmbtu,
               g.saving::float8 AS saving
        FROM gaps AS g
        LEFT JOIN plant AS p ON p.plant_id = g.plant_id
        ORDER BY g.saving DESC, g.gap DESC, g.plant_id, g.fuel, g.year
        """,
        _gap_params(start_year, end_year, state, fuel),
    )


def estimated_saving(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                     state: str | None = None, fuel: str | None = None) -> pd.DataFrame:
    """M5 total, as one row.

    Columns: comparisons (plant × fuel × year meeting the 10% rule), costlier
    (those where contract cost more), plants (distinct plants among the
    costlier ones), saving ($, 0 when nothing is costlier).
    """
    return read_sql(
        engine,
        _SAME_PLANT_GAPS + """
        SELECT COUNT(*)::int AS comparisons,
               (COUNT(*) FILTER (WHERE gap > 0))::int AS costlier,
               (COUNT(DISTINCT plant_id) FILTER (WHERE gap > 0))::int AS plants,
               COALESCE(SUM(saving), 0)::float8 AS saving
        FROM gaps
        """,
        _gap_params(start_year, end_year, state, fuel),
    )


def price_swing(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                state: str | None = None) -> pd.DataFrame:
    """M6: how much contract and spot prices swing from year to year, by fuel.

    For each fuel and contract kind (contract = codes C and NC, spot = S;
    tolling and unlabelled deliveries are left out), take M3 (cost per MMBtu
    of priced deliveries) for each year, the % change between each pair of
    consecutive years that both have a price, and the sample standard
    deviation (n - 1) of those changes. `state` limits it to one state.
    Columns: fuel, kind, swing (0-1, e.g. 0.229 = 22.9%), changes (how many
    year-over-year changes it rests on). Swing is empty with fewer than two.
    """
    return read_sql(
        engine,
        """
        WITH p AS (
            SELECT EXTRACT(YEAR FROM report_date)::int AS year,
                   fuel_group_code AS fuel,
                   CASE WHEN contract_type_code IN ('C', 'NC') THEN 'contract'
                        WHEN contract_type_code = 'S' THEN 'spot' END AS kind,
                   SUM(total_fuel_cost)
                     / NULLIF(SUM(fuel_received_units * fuel_mmbtu_per_unit), 0) AS price
            FROM fuel_receipt
            WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
              AND total_fuel_cost IS NOT NULL AND fuel_group_code IS NOT NULL
              AND contract_type_code IN ('C', 'NC', 'S')
              AND (CAST(:state AS text) IS NULL OR state = :state)
            GROUP BY 1, 2, 3
        ), c AS (
            -- % change only between back-to-back years; a gap year breaks the chain
            SELECT fuel, kind,
                   CASE WHEN LAG(year) OVER w = year - 1
                        THEN (price - LAG(price) OVER w) / NULLIF(LAG(price) OVER w, 0)
                   END AS change
            FROM p
            WINDOW w AS (PARTITION BY fuel, kind ORDER BY year)
        )
        SELECT fuel, kind, STDDEV_SAMP(change)::float8 AS swing,
               COUNT(change)::int AS changes
        FROM c GROUP BY fuel, kind ORDER BY fuel, kind
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


def customer_price(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                   customer_class: str | None = None,
                   national: bool = False) -> pd.DataFrame:
    """M10: average customer electricity price ($/MWh), by state and year.

    Sum of `sales_revenue` / sum of `sales_mwh` in `retail_sales`, bundled
    service only, over rows where both are above zero. `customer_class`
    (residential, commercial, industrial) limits it to one class; None means
    all classes combined. `national` gives one row per year for all states
    together instead of one row per state and year.
    Columns: state (left out when national), year, revenue, mwh, price.
    """
    keys = "year" if national else "state, year"
    return read_sql(
        engine,
        f"""
        WITH s AS ({_SALES})
        SELECT {keys}, SUM(revenue)::float8 AS revenue, SUM(mwh)::float8 AS mwh,
               (SUM(revenue) / SUM(mwh))::float8 AS price
        FROM s GROUP BY {keys} ORDER BY {keys}
        """,
        {"a": start_year, "b": end_year, "cls": customer_class},
    )


_SALES = """
    SELECT state, report_year::int AS year,
           sales_revenue AS revenue, sales_mwh AS mwh
    FROM retail_sales
    WHERE service_type = 'bundled'
      AND sales_revenue > 0 AND sales_mwh > 0
      AND report_year BETWEEN :a AND :b
      AND (CAST(:cls AS text) IS NULL OR customer_class = :cls)
"""

_FUEL = """
    SELECT state, EXTRACT(YEAR FROM report_date)::int AS year,
           total_fuel_cost AS cost,
           fuel_received_units * fuel_mmbtu_per_unit AS mmbtu
    FROM fuel_receipt
    WHERE EXTRACT(YEAR FROM report_date) BETWEEN :a AND :b
      AND total_fuel_cost IS NOT NULL
      AND state IS NOT NULL AND fuel_group_code IS NOT NULL
"""


def indexed_change(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                   customer_class: str | None = None,
                   national: bool = False) -> pd.DataFrame:
    """M15: fuel cost and customer price as an index (start year = 100).

    For each state and year: fuel cost is M3 over all fuels (priced cost /
    priced MMBtu) and customer price is M10; each is divided by its own
    start-year value and multiplied by 100. Only states with both measures
    in every year from start_year to end_year are included.
    `customer_class` applies to customer price only. `national` gives one
    row per year for all states together.
    Columns: state (left out when national), year, fuel_cost ($/MMBtu),
    customer_price ($/MWh), fuel_index, price_index.
    """
    keys = "year" if national else "state, year"
    part = "" if national else "PARTITION BY state"
    on = "USING (year)" if national else "USING (state, year)"
    complete = "" if national else "WHERE n_years = :b - :a + 1"
    return read_sql(
        engine,
        f"""
        WITH f AS (
            SELECT {keys}, SUM(cost) / NULLIF(SUM(mmbtu), 0) AS fuel_cost
            FROM ({_FUEL}) x GROUP BY {keys}
        ), p AS (
            SELECT {keys}, SUM(revenue) / SUM(mwh) AS customer_price
            FROM ({_SALES}) y GROUP BY {keys}
        ), j AS (
            SELECT {keys}, fuel_cost, customer_price,
                   COUNT(*) OVER ({part}) AS n_years,
                   FIRST_VALUE(fuel_cost) OVER ({part} ORDER BY year) AS fuel_base,
                   FIRST_VALUE(customer_price) OVER ({part} ORDER BY year) AS price_base
            FROM f JOIN p {on}
            WHERE fuel_cost IS NOT NULL AND customer_price IS NOT NULL
        )
        SELECT {keys}, fuel_cost::float8 AS fuel_cost,
               customer_price::float8 AS customer_price,
               (fuel_cost / NULLIF(fuel_base, 0) * 100)::float8 AS fuel_index,
               (customer_price / NULLIF(price_base, 0) * 100)::float8 AS price_index
        FROM j {complete}
        ORDER BY {keys}
        """,
        {"a": start_year, "b": end_year, "cls": customer_class},
    )


def _yearly_changes(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                    customer_class: str | None):
    """Fuel cost (M3, all fuels) and customer price (M10) per state x year.

    Returns (levels, changes): two dicts of wide tables keyed "fuel" and
    "price", one row per state with fuel data, one column per year. Changes
    are year-on-year percentage changes (first year dropped); a missing year
    leaves a gap rather than bridging it.
    """
    df = read_sql(
        engine,
        f"""
        WITH f AS (
            SELECT state, year, SUM(cost) / NULLIF(SUM(mmbtu), 0) AS fuel
            FROM ({_FUEL}) x GROUP BY state, year
        ), p AS (
            SELECT state, year, SUM(revenue) / SUM(mwh) AS price
            FROM ({_SALES}) y GROUP BY state, year
        )
        SELECT state, year, fuel::float8 AS fuel, price::float8 AS price
        FROM f LEFT JOIN p USING (state, year)
        """,
        {"a": start_year, "b": end_year, "cls": customer_class},
    )
    years = range(start_year, end_year + 1)
    levels = {k: df.pivot(index="state", columns="year", values=k).reindex(columns=years)
              for k in ("fuel", "price")}
    changes = {k: v.pct_change(axis=1, fill_method=None).iloc[:, 1:]
               for k, v in levels.items()}
    return levels, changes


# With two yearly changes every correlation is forced to 1 or -1 (spec M16).
MIN_SCORED_CHANGES = 3


def co_movement(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                customer_class: str | None = None) -> pd.DataFrame:
    """M16: how closely fuel cost and customer price move together, by state.

    For each state, the correlation of yearly percentage changes in fuel cost
    (M3, all fuels) and customer price (M10, bundled service). A state is
    scored only when both measures exist in every year from start_year to
    end_year and those years give at least MIN_SCORED_CHANGES yearly changes
    (2015-2024 gives nine: "indicative"); otherwise its
    correlation is blank and it is listed as unscored. `customer_class`
    applies to customer price only.
    Columns: state, changes (yearly changes with both measures), correlation.
    """
    _, ch = _yearly_changes(engine, start_year, end_year, customer_class)
    full = end_year - start_year
    rows = []
    for s in ch["fuel"].index:
        pair = pd.DataFrame({"f": ch["fuel"].loc[s], "c": ch["price"].loc[s]}).dropna()
        enough = len(pair) == full and full >= MIN_SCORED_CHANGES
        corr = pair["f"].corr(pair["c"]) if enough else float("nan")
        rows.append({"state": s, "changes": len(pair), "correlation": corr})
    return pd.DataFrame(rows, columns=["state", "changes", "correlation"])


def fall_together(engine: sqlalchemy.Engine, start_year: int, end_year: int,
                  customer_class: str | None = None) -> pd.DataFrame:
    """M17: when fuel cost fell, did customer price fall too? By state.

    Scored states only (both measures in every year, as for M16). For each:
    fuel_falls (years fuel cost fell), both_fall (of those, years customer
    price also fell), rate (both_fall / fuel_falls; blank with no falls),
    fuel_lower (fuel cost lower in end_year than start_year),
    price_higher (customer price higher in end_year than start_year), and the
    comparison for the rate (Issue #87): fuel_rises (years fuel cost rose) and
    price_falls_on_rise (of those, years customer price fell anyway).
    `customer_class` applies to customer price only.
    """
    lv, ch = _yearly_changes(engine, start_year, end_year, customer_class)
    full = end_year - start_year
    rows = []
    for s in ch["fuel"].index:
        pair = pd.DataFrame({"f": ch["fuel"].loc[s], "c": ch["price"].loc[s]}).dropna()
        if len(pair) != full:
            continue
        falls = int((pair["f"] < 0).sum())
        both = int(((pair["f"] < 0) & (pair["c"] < 0)).sum())
        rows.append({
            "state": s, "fuel_falls": falls, "both_fall": both,
            "rate": both / falls if falls else float("nan"),
            "fuel_lower": bool(lv["fuel"].loc[s, end_year] < lv["fuel"].loc[s, start_year]),
            "price_higher": bool(lv["price"].loc[s, end_year] > lv["price"].loc[s, start_year]),
            "fuel_rises": int((pair["f"] > 0).sum()),
            "price_falls_on_rise": int(((pair["f"] > 0) & (pair["c"] < 0)).sum()),
        })
    return pd.DataFrame(rows, columns=["state", "fuel_falls", "both_fall", "rate",
                                       "fuel_lower", "price_higher", "fuel_rises",
                                       "price_falls_on_rise"])


# M13: trend years run 2015-2024 only (AC-16); 2025 is a part year.
TREND_FIRST, TREND_LAST = 2015, 2024

# Years :a-:b, clipped to the trend range, and one state or all (:state).
_TREND_YEARS_AND_STATE = f"""
    EXTRACT(YEAR FROM report_date) BETWEEN GREATEST(:a, {TREND_FIRST}) AND LEAST(:b, {TREND_LAST})
    AND (CAST(:state AS text) IS NULL OR state = :state)"""

_YEAR = "EXTRACT(YEAR FROM report_date)::int"


def _energy_by_fuel(key: str, where: str) -> str:
    """Query for M2 (energy bought) per `key` and fuel, over deliveries matching `where`.

    Columns: key, fuel, mmbtu. Deliveries with no fuel group count as
    "unclassified" so shares add up to 1.
    """
    return f"""
        SELECT {key} AS key,
               COALESCE(fuel_group_code, 'unclassified') AS fuel,
               SUM(fuel_received_units * fuel_mmbtu_per_unit)::float8 AS mmbtu
        FROM fuel_receipt
        WHERE {where}
        GROUP BY 1, 2"""


def fuel_share_by_year(engine: sqlalchemy.Engine, start_year: int = 2015,
                       end_year: int = 2024, state: str | None = None) -> pd.DataFrame:
    """M13 trend: each fuel's share of energy bought (M2), by year.

    Columns: year, fuel, mmbtu, share. One row per fuel and year, ordered by
    year then fuel. `share` is a fraction of that year's total M2 over all
    deliveries; deliveries with no fuel group are their own row, fuel
    "unclassified", so each year's shares add up to 1. Trend years run
    2015-2024 only: years outside that range are never returned. `state`
    limits it to one state.
    """
    return read_sql(
        engine,
        f"""
        WITH f AS ({_energy_by_fuel(_YEAR, _TREND_YEARS_AND_STATE)})
        SELECT key AS year, fuel, mmbtu,
               mmbtu / NULLIF(SUM(mmbtu) OVER (PARTITION BY key), 0) AS share
        FROM f ORDER BY year, fuel
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


def fuel_share_by_state(engine: sqlalchemy.Engine, year: int) -> pd.DataFrame:
    """M13 by state: each fuel's share of energy bought (M2) in each state, one year.

    Columns: state, fuel, mmbtu, share. One row per state and fuel, ordered by
    state then fuel. `share` is a fraction of that state's total M2 that year
    (no-group deliveries are fuel "unclassified"), so each state's shares add
    up to 1.
    """
    return read_sql(
        engine,
        f"""
        WITH f AS ({_energy_by_fuel('state', 'EXTRACT(YEAR FROM report_date) = :y')})
        SELECT key AS state, fuel, mmbtu,
               mmbtu / NULLIF(SUM(mmbtu) OVER (PARTITION BY key), 0) AS share
        FROM f ORDER BY state, fuel
        """,
        {"y": year},
    )


def gas_coal_lead_by_state(engine: sqlalchemy.Engine, year: int) -> pd.DataFrame:
    """M13 state count: in how many states gas or coal is the larger share of energy.

    One row. Columns: states (states with any delivery that year), gas_leads,
    coal_leads, neither (gas and coal energy equal, including states that
    buy neither). The three counts add up to `states`.
    """
    return read_sql(
        engine,
        f"""
        WITH f AS ({_energy_by_fuel('state', 'EXTRACT(YEAR FROM report_date) = :y')}), s AS (
            SELECT key,
                   COALESCE(SUM(mmbtu) FILTER (WHERE fuel = 'natural_gas'), 0) AS gas,
                   COALESCE(SUM(mmbtu) FILTER (WHERE fuel = 'coal'), 0) AS coal
            FROM f GROUP BY key
        )
        SELECT COUNT(*)::int AS states,
               COUNT(*) FILTER (WHERE gas > coal)::int AS gas_leads,
               COUNT(*) FILTER (WHERE coal > gas)::int AS coal_leads,
               COUNT(*) FILTER (WHERE gas = coal)::int AS neither
        FROM s
        """,
        {"y": year},
    )


def gas_overtake_year(engine: sqlalchemy.Engine, start_year: int = 2015,
                      end_year: int = 2024, state: str | None = None) -> pd.DataFrame:
    """M13 crossover: the year gas overtook coal as the larger share of energy.

    One row. Columns: year, gas_share, coal_share (fractions, for that year).
    The year is the first in the range from which gas's share is above
    coal's in that year and every later year of the range. No such year (or
    gas ahead from the start): no rows. Range 2015-2024 only, as in
    fuel_share_by_year.
    """
    return read_sql(
        engine,
        f"""
        WITH f AS ({_energy_by_fuel(_YEAR, _TREND_YEARS_AND_STATE)}), y AS (
            SELECT key AS year,
                   COALESCE(SUM(mmbtu) FILTER (WHERE fuel = 'natural_gas'), 0)
                     / NULLIF(SUM(mmbtu), 0) AS gas_share,
                   COALESCE(SUM(mmbtu) FILTER (WHERE fuel = 'coal'), 0)
                     / NULLIF(SUM(mmbtu), 0) AS coal_share
            FROM f GROUP BY key
        ), r AS (
            -- ahead_since: gas is ahead in this year and every later year
            SELECT *, BOOL_AND(gas_share > coal_share)
                        OVER (ORDER BY year DESC ROWS UNBOUNDED PRECEDING) AS ahead_since,
                      MIN(year) OVER () AS first_year
            FROM y
        )
        SELECT year, gas_share, coal_share
        FROM (SELECT * FROM r WHERE ahead_since ORDER BY year LIMIT 1) AS since
        WHERE year > first_year  -- ahead from the start is no crossover
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


# --- Screen 3: Suppliers, share and top-5 share (Issue #19, M7) -------------
# "Various (natural gas spot purchases only)" is Unattributed: it is left out
# of every ranking and denominator and reported on its own line (AC-24).


def supplier_share(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M7: each named supplier's share of named energy, largest first.

    Suppliers are matched ignoring case, spacing and punctuation (as in M8);
    `supplier` is the most-delivered spelling in title case, e.g. "Peabody
    Coal Sales". Unattributed is left out. Columns: rank (1 = largest),
    supplier, mmbtu (M2 basis) and share (fraction of named MMBtu). The top-5
    headline is the sum of the first five shares.
    """
    sql = f"""
        WITH spellings AS (
            SELECT {SUPPLIER_KEY} AS key,
                   supplier_name,
                   SUM({MMBTU}) AS mmbtu
            FROM fuel_receipt
            WHERE {FILTERS} AND {NAMED_SUPPLIER}
            GROUP BY 1, 2
        ),
        by_supplier AS (
            -- One row per supplier: total energy, shown under its most-delivered spelling.
            SELECT key,
                   SUM(mmbtu) AS mmbtu,
                   (ARRAY_AGG(supplier_name ORDER BY mmbtu DESC, supplier_name))[1] AS spelling
            FROM spellings
            GROUP BY key
        )
        SELECT ROW_NUMBER() OVER (ORDER BY mmbtu DESC, key)::int AS rank,
               {_display_name('spelling')} AS supplier,
               mmbtu::float8 AS mmbtu,
               (mmbtu / NULLIF(SUM(mmbtu) OVER (), 0))::float8 AS share
        FROM by_supplier
        ORDER BY rank
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


def unattributed_energy(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M7's separate line: Unattributed energy against all energy, one row.

    Columns: label ("Unattributed spot gas"), unattributed_mmbtu,
    named_mmbtu (the ranking's denominator), total_mmbtu (all deliveries)
    and unattributed_share (unattributed_mmbtu ÷ total_mmbtu, a fraction).
    """
    sql = f"""
        WITH totals AS (
            -- COALESCE: with no spot gas in the filter (e.g. coal) this is 0, not blank.
            SELECT COALESCE(SUM(CASE WHEN LOWER(supplier_name) = '{UNATTRIBUTED_NAME}'
                                     THEN {MMBTU} END), 0) AS unattributed_mmbtu,
                   COALESCE(SUM(CASE WHEN {NAMED_SUPPLIER} THEN {MMBTU} END), 0) AS named_mmbtu,
                   COALESCE(SUM({MMBTU}), 0) AS total_mmbtu
            FROM fuel_receipt
            WHERE {FILTERS}
        )
        SELECT 'Unattributed spot gas' AS label,
               unattributed_mmbtu::float8 AS unattributed_mmbtu,
               named_mmbtu::float8 AS named_mmbtu,
               total_mmbtu::float8 AS total_mmbtu,
               (unattributed_mmbtu / NULLIF(total_mmbtu, 0))::float8 AS unattributed_share
        FROM totals
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


def top5_share_by_fuel(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
) -> pd.DataFrame:
    """M7 by fuel: the five largest named suppliers' share of each fuel.

    Columns: fuel (`fuel_group_code`), top5_share (fraction of that fuel's
    named MMBtu; 1.0 when a fuel has five suppliers or fewer) and
    n_suppliers (named suppliers of that fuel). Unattributed is left out.
    """
    sql = f"""
        WITH by_supplier AS (
            SELECT fuel_group_code AS fuel,
                   {SUPPLIER_KEY} AS key,
                   SUM({MMBTU}) AS mmbtu
            FROM fuel_receipt
            WHERE {FILTERS} AND {NAMED_SUPPLIER} AND fuel_group_code IS NOT NULL
            GROUP BY 1, 2
        ),
        ranked AS (
            SELECT fuel, mmbtu,
                   ROW_NUMBER() OVER (PARTITION BY fuel ORDER BY mmbtu DESC, key) AS rank
            FROM by_supplier
        )
        SELECT fuel,
               (SUM(mmbtu) FILTER (WHERE rank <= 5) / NULLIF(SUM(mmbtu), 0))::float8 AS top5_share,
               COUNT(*)::int AS n_suppliers
        FROM ranked
        GROUP BY fuel
        ORDER BY fuel
    """
    return read_sql(engine, sql, _filter_params(year, state, None))


def supply_at_risk(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M9: each fuel's largest named supplier and what it delivered.

    The "bad year" test: the energy and spend exposed if that one supplier
    stopped delivering. Suppliers are matched as in M7 and ranked by named
    MMBtu within each fuel; Unattributed is left out. Columns: fuel
    (`fuel_group_code`), supplier (display name as in M7), mmbtu (M2 basis)
    and spend (M1: priced deliveries only). One row per fuel. This shows
    exposure only: the data shows who delivered, not who else could have.
    """
    sql = f"""
        WITH spellings AS (
            SELECT fuel_group_code AS fuel,
                   {SUPPLIER_KEY} AS key,
                   supplier_name,
                   SUM({MMBTU}) AS mmbtu,
                   COALESCE(SUM(total_fuel_cost), 0) AS spend
            FROM fuel_receipt
            WHERE {FILTERS} AND {NAMED_SUPPLIER} AND fuel_group_code IS NOT NULL
            GROUP BY 1, 2, 3
        ),
        by_supplier AS (
            -- One row per fuel × supplier, shown under its most-delivered spelling.
            SELECT fuel, key,
                   SUM(mmbtu) AS mmbtu,
                   SUM(spend) AS spend,
                   (ARRAY_AGG(supplier_name ORDER BY mmbtu DESC, supplier_name))[1] AS spelling
            FROM spellings
            GROUP BY fuel, key
        ),
        ranked AS (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY fuel ORDER BY mmbtu DESC NULLS LAST, key) AS rank
            FROM by_supplier
        )
        SELECT fuel,
               {_display_name('spelling')} AS supplier,
               mmbtu::float8 AS mmbtu,
               spend::float8 AS spend
        FROM ranked
        WHERE rank = 1
        ORDER BY fuel
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


# Shared by single_supplier_plants and single_supplier_by_fuel: one row per
# plant × fuel with its largest named supplier's share of named energy.
_SINGLE_SUPPLIER_PLANTS = f"""
        WITH spellings AS (
            SELECT plant_id,
                   fuel_group_code AS fuel,
                   {SUPPLIER_KEY} AS key,
                   supplier_name,
                   SUM({MMBTU}) AS mmbtu
            FROM fuel_receipt
            WHERE {FILTERS} AND {NAMED_SUPPLIER} AND fuel_group_code IS NOT NULL
            GROUP BY 1, 2, 3, 4
        ),
        by_supplier AS (
            -- One row per plant × fuel × supplier, shown under its most-delivered spelling.
            SELECT plant_id, fuel, key,
                   SUM(mmbtu) AS mmbtu,
                   (ARRAY_AGG(supplier_name ORDER BY mmbtu DESC, supplier_name))[1] AS spelling
            FROM spellings
            GROUP BY plant_id, fuel, key
        ),
        ranked AS (
            SELECT *,
                   ROW_NUMBER() OVER (PARTITION BY plant_id, fuel ORDER BY mmbtu DESC NULLS LAST, key) AS rank,
                   SUM(mmbtu) OVER (PARTITION BY plant_id, fuel) AS named_mmbtu
            FROM by_supplier
        )
        SELECT plant_id,
               fuel,
               {_display_name('spelling')} AS supplier,
               mmbtu::float8 AS supplier_mmbtu,
               named_mmbtu::float8 AS named_mmbtu,
               (mmbtu / named_mmbtu)::float8 AS share,
               (mmbtu / named_mmbtu > 0.5) AS over_half
        FROM ranked
        WHERE rank = 1 AND named_mmbtu > 0
        ORDER BY fuel, plant_id
"""


def single_supplier_plants(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M9: for each plant and fuel, how much rests on its largest named supplier.

    One row per plant × fuel with named energy above zero. Columns: plant_id,
    fuel, supplier (that plant's largest named supplier, display name as in
    M7), supplier_mmbtu, named_mmbtu (the plant's named energy for the fuel),
    share (supplier_mmbtu ÷ named_mmbtu) and over_half (share above 0.5).
    Unattributed energy is left out of both sides of the share.
    """
    sql = _SINGLE_SUPPLIER_PLANTS
    return read_sql(engine, sql, _filter_params(year, state, fuel))


def single_supplier_by_fuel(
    engine: sqlalchemy.Engine,
    year: int | None = None,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M9 by fuel: plants relying on one named supplier, of all plants.

    single_supplier_plants added up in SQL, so the screen gets one row per
    fuel. Columns: fuel, over_half (plants where one named supplier delivers
    more than half of that fuel's named energy) and pairs (plants with named
    energy for the fuel). Unattributed is left out.
    """
    sql = f"""
        SELECT fuel,
               COUNT(*) FILTER (WHERE over_half)::int AS over_half,
               COUNT(*)::int AS pairs
        FROM ({_SINGLE_SUPPLIER_PLANTS}) AS plants
        GROUP BY fuel
        ORDER BY fuel
    """
    return read_sql(engine, sql, _filter_params(year, state, fuel))


# --- Total to check and bridge lines (M18, M19, Issue #27) ----------------

PARTIAL_YEAR = 2025
PARTIAL_LABEL = "Partial: Jan–Nov, preliminary"
FINANCE_NOTE = (
    "Compare this total with Finance's figure for the same years and scope "
    "before the review. Finance's number is not available to this dashboard."
)

# Every delivery under the state and fuel filters, with the price used to value
# it if its cost is missing: that fuel's weighted price that year, all states.
_BRIDGE_ROWS = f"""
    WITH prices AS (
        SELECT EXTRACT(YEAR FROM report_date)::int AS year, fuel_group_code,
               SUM(total_fuel_cost)
                 / NULLIF(SUM({MMBTU}) FILTER (WHERE total_fuel_cost IS NOT NULL), 0) AS price
        FROM fuel_receipt
        GROUP BY 1, 2
    ), deliveries AS (
        SELECT EXTRACT(YEAR FROM r.report_date)::int AS year,
               r.total_fuel_cost AS cost, r.contract_type_code AS code,
               r.fuel_group_code AS fuel, LOWER(r.supplier_name) AS supplier,
               {MMBTU} AS mmbtu,
               CASE WHEN r.total_fuel_cost IS NULL THEN {MMBTU} * p.price END AS estimate
        FROM fuel_receipt AS r
        LEFT JOIN prices AS p
          ON p.year = EXTRACT(YEAR FROM r.report_date)::int
         AND p.fuel_group_code = r.fuel_group_code
        WHERE (CAST(:state AS text) IS NULL OR r.state = :state)
          AND (CAST(:fuel AS text) IS NULL OR r.fuel_group_code = :fuel)
    )
"""

# The selected year, or every full year when no year is chosen.
_IN_SCOPE = """
    (year = CAST(:year AS integer)
     OR (CAST(:year AS integer) IS NULL AND year <> :partial))
"""

# line, label, condition, amount, counted in the dashboard total.
_BRIDGE_LINES = (
    ("unpriced", "No cost reported (value is an estimate)",
     "cost IS NULL", "estimate", False),
    ("negative_cost", "Negative cost entries (net)", "cost < 0", "cost", True),
    ("zero_cost", "Zero cost entries", "cost = 0", "cost", True),
    ("no_contract_label", "No contract label",
     "(code IS NULL OR code NOT IN ('C', 'NC', 'S', 'T'))", "cost", True),
    ("tolling", "Tolling agreements (not in same-plant comparisons)",
     "code = 'T'", "cost", True),
    ("unattributed", "Unattributed supplier (spot gas)",
     f"supplier = '{UNATTRIBUTED_NAME}'", "cost", True),
    ("unclassified_fuel", "Unclassified fuel", "fuel IS NULL", "cost", True),
    ("part_year_2025", f"{PARTIAL_YEAR}, January to November ({PARTIAL_LABEL})",
     "year = :partial", "cost", False),
)


def _bridge_params(year, state, fuel) -> dict:
    return {**_filter_params(year, state, fuel), "partial": PARTIAL_YEAR}


def total_to_check(engine: sqlalchemy.Engine, year: int | None = None,
                   state: str | None = None, fuel: str | None = None) -> pd.DataFrame:
    """M18: the total to compare with Finance's figure, by year and overall.

    One row per year, then an overall row (year empty). With no year chosen the
    overall row covers full years only, so 2025 is listed but not added in.
    Columns: year, partial (True for 2025), deliveries, priced (deliveries that
    report a cost; with none, spend is unknown, not $0), spend ($, M1), unpriced_estimate
    ($, estimated value of deliveries with no cost) and all_in (spend plus
    that estimate). Show FINANCE_NOTE beside it.
    """
    sums = """COUNT(*)::int AS deliveries, COUNT(cost)::int AS priced,
              COALESCE(SUM(cost), 0)::float8 AS spend,
              COALESCE(SUM(estimate), 0)::float8 AS unpriced_estimate,
              (COALESCE(SUM(cost), 0) + COALESCE(SUM(estimate), 0))::float8 AS all_in"""
    out = read_sql(
        engine,
        _BRIDGE_ROWS + f"""
        SELECT year, year = :partial AS partial, {sums}
        FROM deliveries
        WHERE CAST(:year AS integer) IS NULL OR year = :year
        GROUP BY year
        UNION ALL
        SELECT NULL, COALESCE(CAST(:year AS integer) = :partial, FALSE), {sums}
        FROM deliveries
        WHERE {_IN_SCOPE}
        ORDER BY 1 NULLS LAST
        """,
        _bridge_params(year, state, fuel),
    )
    out["year"] = out["year"].astype("Int64")
    return out


def bridge_lines(engine: sqlalchemy.Engine, year: int | None = None,
                 state: str | None = None, fuel: str | None = None) -> pd.DataFrame:
    """M19: what could explain a difference from Finance's figure, with amounts.

    One row per line, always all of them (zeros when nothing matches). Columns:
    line, label, deliveries, priced (those that report a cost), mmbtu, amount ($; an estimate for "unpriced"),
    in_total (True when the amount is already inside the M18 total). Lines
    cover the chosen year, or all full years; "part_year_2025" is always 2025.
    Lines can overlap, so they are not meant to be added together.
    """
    columns = []
    for key, _, condition, amount, _ in _BRIDGE_LINES:
        where = condition if key == "part_year_2025" else f"{condition} AND {_IN_SCOPE}"
        columns += [
            f"(COUNT(*) FILTER (WHERE {where}))::int AS {key}__deliveries",
            f"(COUNT(cost) FILTER (WHERE {where}))::int AS {key}__priced",
            f"COALESCE(SUM(mmbtu) FILTER (WHERE {where}), 0)::float8 AS {key}__mmbtu",
            f"COALESCE(SUM({amount}) FILTER (WHERE {where}), 0)::float8 AS {key}__amount",
        ]
    wide = read_sql(
        engine,
        _BRIDGE_ROWS + f"SELECT {', '.join(columns)} FROM deliveries",
        _bridge_params(year, state, fuel),
    ).iloc[0]
    return pd.DataFrame(
        [
            {
                "line": key,
                "label": label,
                "deliveries": int(wide[f"{key}__deliveries"]),
                "priced": int(wide[f"{key}__priced"]),
                "mmbtu": float(wide[f"{key}__mmbtu"]),
                "amount": float(wide[f"{key}__amount"]),
                # Choosing 2025 itself makes the 2025 line the total.
                "in_total": in_total or (key == "part_year_2025" and year == PARTIAL_YEAR),
            }
            for key, label, _, _, in_total in _BRIDGE_LINES
        ]
    )


# --- Same months, same plants (M20) -----------------------------------------


# Shared by the three M20 functions. `deliveries` keeps January–November of
# the two years (2025 has no December yet); `by_plant` then has one row per
# plant, with each year's figures side by side.
_SAME_MONTHS_PLANTS = f"""
    WITH deliveries AS (
        SELECT plant_id, state, total_fuel_cost,
               {MMBTU} AS mmbtu,
               CASE WHEN total_fuel_cost IS NOT NULL THEN {MMBTU} END AS priced_mmbtu,
               EXTRACT(YEAR FROM report_date) = :base_year AS is_base,
               EXTRACT(YEAR FROM report_date) = :year AS is_year
        FROM fuel_receipt
        WHERE EXTRACT(YEAR FROM report_date) IN (:base_year, :year)
          AND EXTRACT(MONTH FROM report_date) <= 11
          AND (CAST(:state AS text) IS NULL OR state = :state)
          AND (CAST(:fuel AS text) IS NULL OR fuel_group_code = :fuel)
    ),
    by_plant AS (
        SELECT plant_id,
               MIN(state) AS state,
               BOOL_OR(is_base) AS in_base,
               BOOL_OR(is_year) AS in_year,
               COALESCE(SUM(total_fuel_cost) FILTER (WHERE is_base), 0) AS base_spend,
               COALESCE(SUM(mmbtu) FILTER (WHERE is_base), 0) AS base_mmbtu,
               COALESCE(SUM(priced_mmbtu) FILTER (WHERE is_base), 0) AS base_priced_mmbtu,
               COALESCE(SUM(mmbtu) FILTER (WHERE is_base AND total_fuel_cost IS NULL), 0) AS base_unpriced_mmbtu,
               COALESCE(SUM(total_fuel_cost) FILTER (WHERE is_year), 0) AS spend,
               COALESCE(SUM(mmbtu) FILTER (WHERE is_year), 0) AS mmbtu,
               COALESCE(SUM(priced_mmbtu) FILTER (WHERE is_year), 0) AS priced_mmbtu,
               COALESCE(SUM(mmbtu) FILTER (WHERE is_year AND total_fuel_cost IS NULL), 0) AS unpriced_mmbtu
        FROM deliveries
        GROUP BY plant_id
    )
"""


def _same_months_params(year, base_year, state, fuel) -> dict:
    return {"year": year, "base_year": base_year, "state": state, "fuel": fuel}


def same_months_tiles(
    engine: sqlalchemy.Engine,
    year: int,
    base_year: int,
    state: str | None = None,
    fuel: str | None = None,
    same_plants: bool = True,
) -> pd.DataFrame:
    """M20 tiles: M1–M3 for January–November of `base_year` and `year`, as one row.

    With `same_plants`, only plants with a delivery in January–November of
    both years (within the state / fuel selection) count; without it, every
    plant counts.

    Columns: base_plants, plants (plants counted in each year), base_spend,
    spend ($, M1), spend_change, base_mmbtu, mmbtu (M2), mmbtu_change,
    base_cost_per_mmbtu, cost_per_mmbtu (M3), cost_change (changes are
    fractions of the base-year figure), base_unpriced_mmbtu,
    base_unpriced_share, unpriced_mmbtu, unpriced_share (energy with no cost
    reported, and its fraction of M2; G4) and note ("plants differ between
    years" when `same_plants` is off, otherwise "").
    """
    sql = f"""
        {_SAME_MONTHS_PLANTS},
        totals AS (
            SELECT COUNT(*) FILTER (WHERE in_base)::int AS base_plants,
                   COUNT(*) FILTER (WHERE in_year)::int AS plants,
                   SUM(base_spend) AS base_spend, SUM(spend) AS spend,
                   SUM(base_mmbtu) AS base_mmbtu, SUM(mmbtu) AS mmbtu,
                   SUM(base_spend) / NULLIF(SUM(base_priced_mmbtu), 0) AS base_cost_per_mmbtu,
                   SUM(spend) / NULLIF(SUM(priced_mmbtu), 0) AS cost_per_mmbtu,
                   SUM(base_unpriced_mmbtu) AS base_unpriced_mmbtu,
                   SUM(unpriced_mmbtu) AS unpriced_mmbtu
            FROM by_plant
            WHERE NOT :same_plants OR (in_base AND in_year)
        )
        SELECT base_plants, plants,
               base_spend, spend, spend / NULLIF(base_spend, 0) - 1 AS spend_change,
               base_mmbtu, mmbtu, mmbtu / NULLIF(base_mmbtu, 0) - 1 AS mmbtu_change,
               base_cost_per_mmbtu, cost_per_mmbtu,
               cost_per_mmbtu / NULLIF(base_cost_per_mmbtu, 0) - 1 AS cost_change,
               base_unpriced_mmbtu, base_unpriced_mmbtu / NULLIF(base_mmbtu, 0) AS base_unpriced_share,
               unpriced_mmbtu, unpriced_mmbtu / NULLIF(mmbtu, 0) AS unpriced_share,
               CASE WHEN :same_plants THEN '' ELSE 'plants differ between years' END AS note
        FROM totals
    """
    params = _same_months_params(year, base_year, state, fuel)
    return read_sql(engine, sql, {**params, "same_plants": same_plants})


def same_months_plants(
    engine: sqlalchemy.Engine,
    year: int,
    base_year: int,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M20 plant list: one row per plant with a January–November delivery in either year.

    Columns: plant_id, plant_name, state, status ("included" = both years,
    "not_yet_reported" = `base_year` only, "new" = `year` only), base_spend,
    base_mmbtu, base_unpriced_mmbtu, base_cost_per_mmbtu, spend, mmbtu,
    unpriced_mmbtu and cost_per_mmbtu (that plant's January–November M1, M2,
    energy with no cost reported, and M3). In a year a plant did not report,
    spend and mmbtu are 0. Where it bought energy but reported no cost, spend
    and cost per MMBtu are empty.
    """
    sql = f"""
        {_SAME_MONTHS_PLANTS}
        SELECT b.plant_id, p.plant_name, b.state,
               CASE WHEN in_base AND in_year THEN 'included'
                    WHEN in_base THEN 'not_yet_reported'
                    ELSE 'new' END AS status,
               -- Energy bought with no cost at all: spend is blank, not $0.
               CASE WHEN base_mmbtu > 0 AND base_priced_mmbtu = 0 THEN NULL
                    ELSE base_spend END AS base_spend,
               base_mmbtu, base_unpriced_mmbtu,
               base_spend / NULLIF(base_priced_mmbtu, 0) AS base_cost_per_mmbtu,
               CASE WHEN mmbtu > 0 AND priced_mmbtu = 0 THEN NULL
                    ELSE spend END AS spend,
               mmbtu, unpriced_mmbtu,
               spend / NULLIF(priced_mmbtu, 0) AS cost_per_mmbtu
        FROM by_plant AS b
        LEFT JOIN plant AS p ON p.plant_id = b.plant_id
        ORDER BY b.base_spend DESC, b.spend DESC, b.plant_id
    """
    return read_sql(engine, sql, _same_months_params(year, base_year, state, fuel))


def same_months_left_out(
    engine: sqlalchemy.Engine,
    year: int,
    base_year: int,
    state: str | None = None,
    fuel: str | None = None,
) -> pd.DataFrame:
    """M20 summary of the plants left out of the comparison, as one row.

    Columns: left_out_plants (reported in January–November of `base_year`,
    not of `year`), left_out_energy_share (their fraction of all
    `base_year` January–November M2), left_out_spend (their `base_year`
    January–November M1) and new_plants (reported only in `year`).
    """
    sql = f"""
        {_SAME_MONTHS_PLANTS}
        SELECT COUNT(*) FILTER (WHERE NOT in_year)::int AS left_out_plants,
               COALESCE(SUM(base_mmbtu) FILTER (WHERE NOT in_year), 0)
                   / NULLIF(SUM(base_mmbtu), 0) AS left_out_energy_share,
               COALESCE(SUM(base_spend) FILTER (WHERE NOT in_year), 0) AS left_out_spend,
               COUNT(*) FILTER (WHERE NOT in_base)::int AS new_plants
        FROM by_plant
    """
    return read_sql(engine, sql, _same_months_params(year, base_year, state, fuel))


# --- Data limitations (Issue #28) -------------------------------------------

FIRST_YEAR = 2015
LAST_FULL_YEAR = PARTIAL_YEAR - 1
FUEL_LABELS = {
    "natural_gas": "Natural gas",
    "coal": "Coal",
    "petroleum": "Petroleum",
    "petroleum_coke": "Petroleum coke",
}
CANNOT_BE_KNOWN = "cannot be known"


def _limitation(line, label, total, part, screens, mmbtu=None, amount=None,
                unpriced_mmbtu=None, note="") -> dict:
    """One row of the limitations note; no total means nothing can be said."""
    known = bool(total > 0)
    blank = float("nan")
    return {
        "line": line,
        "label": label,
        "known": known,
        "share": part / total if known else blank,
        "mmbtu": mmbtu if known and mmbtu is not None else blank,
        "amount": amount if known and amount is not None else blank,
        "total": total if known else blank,
        "unpriced_mmbtu": unpriced_mmbtu if known and unpriced_mmbtu is not None else blank,
        "screens": screens,
        "note": note if known else CANNOT_BE_KNOWN,
    }


def limitations_note(engine: sqlalchemy.Engine, year: int | None = None,
                     state: str | None = None, fuel: str | None = None) -> pd.DataFrame:
    """What can't be known, with amounts and the screens affected (AC-41).

    One row per line: "unpriced_<fuel>" for natural_gas, coal, petroleum and
    petroleum_coke (only the chosen fuel's when `fuel` is set), "unattributed"
    and "customer_revenue". year None means all full years (2015–2024).
    Columns:
      line, label
      known    False when the figure cannot be worked out for the selection
      share    fraction of `total` affected
      mmbtu    energy affected (blank for customer_revenue)
      amount   $ affected: Unattributed spend or customer revenue left out
               (blank for unpriced lines, whose cost is not reported)
      total    the base of `share`: MMBtu, or all customer revenue ($)
      screens  list of screen numbers the gap affects
      unpriced_mmbtu
               Unattributed energy with no cost reported, which `amount` does
               not cover (blank for other lines)
      note     "cannot be known" when known is False; "spend cannot be known"
               when there is Unattributed energy but none of it has a cost
               (amount is then blank); otherwise empty
    share, mmbtu, amount, total and unpriced_mmbtu are blank when known is False.
    """
    fuels = [fuel] if fuel else list(FUEL_LABELS)
    deliveries = read_sql(
        engine,
        _BRIDGE_ROWS + f"""
        SELECT fuel,
               COALESCE(SUM(mmbtu), 0)::float8 AS mmbtu,
               COALESCE(SUM(mmbtu) FILTER (WHERE cost IS NULL), 0)::float8 AS unpriced_mmbtu,
               COALESCE(SUM(mmbtu) FILTER (WHERE supplier = '{UNATTRIBUTED_NAME}'), 0)::float8
                   AS unattributed_mmbtu,
               COALESCE(SUM(cost) FILTER (WHERE supplier = '{UNATTRIBUTED_NAME}'), 0)::float8
                   AS unattributed_spend,
               (COUNT(*) FILTER (WHERE supplier = '{UNATTRIBUTED_NAME}'))::int
                   AS unattributed_deliveries,
               (COUNT(cost) FILTER (WHERE supplier = '{UNATTRIBUTED_NAME}'))::int
                   AS unattributed_priced_deliveries,
               COALESCE(SUM(mmbtu) FILTER (WHERE supplier = '{UNATTRIBUTED_NAME}'
                                           AND cost IS NULL), 0)::float8
                   AS unattributed_unpriced_mmbtu
        FROM deliveries
        WHERE {_IN_SCOPE}
        GROUP BY fuel
        """,
        _bridge_params(year, state, fuel),
    )
    sales = read_sql(
        engine,
        """
        SELECT COALESCE(SUM(sales_revenue), 0)::float8 AS revenue,
               COALESCE(SUM(sales_revenue) FILTER (WHERE service_type <> 'bundled'), 0)::float8
                   AS left_out
        FROM retail_sales
        WHERE sales_revenue > 0
          AND report_year BETWEEN COALESCE(CAST(:year AS integer), :first)
                              AND COALESCE(CAST(:year AS integer), :last)
          AND (CAST(:state AS text) IS NULL OR state = :state)
        """,
        {"year": year, "state": state, "first": FIRST_YEAR, "last": LAST_FULL_YEAR},
    ).iloc[0]

    rows = []
    for key in fuels:
        of_fuel = deliveries[deliveries["fuel"] == key]
        unpriced = of_fuel["unpriced_mmbtu"].sum()
        rows.append(_limitation(
            f"unpriced_{key}", f"{FUEL_LABELS[key]}: energy with no cost reported",
            total=of_fuel["mmbtu"].sum(), part=unpriced, mmbtu=unpriced, screens=[1, 2, 3, 4, 5, 6],
        ))
    unattributed = deliveries["unattributed_mmbtu"].sum()
    # Deliveries with none priced have an unknown spend, which is not $0.
    none_priced = (deliveries["unattributed_deliveries"].sum() > 0
                   and deliveries["unattributed_priced_deliveries"].sum() == 0)
    rows.append(_limitation(
        "unattributed", "Unattributed supplier (spot gas)",
        total=deliveries["mmbtu"].sum(), part=unattributed, mmbtu=unattributed,
        amount=None if none_priced else deliveries["unattributed_spend"].sum(),
        unpriced_mmbtu=deliveries["unattributed_unpriced_mmbtu"].sum(),
        note=f"spend {CANNOT_BE_KNOWN}" if none_priced else "",
        screens=[3, 6],
    ))
    # Customer sales are not split by fuel, so a fuel filter leaves nothing to measure.
    rows.append(_limitation(
        "customer_revenue", "Customer revenue left out of customer prices",
        total=0 if fuel else sales["revenue"], part=sales["left_out"],
        amount=sales["left_out"], screens=[5],
    ))
    return pd.DataFrame(rows)


# --- Screen 2: missing data by year (Issue #31, G4) -------------------------


def unpriced_by_year(engine: sqlalchemy.Engine, start_year: int = 2015,
                     end_year: int = 2024, state: str | None = None) -> pd.DataFrame:
    """G4 by year: energy bought with no cost reported, for each trend year.

    Columns: year, mmbtu (M2, all deliveries), unpriced_mmbtu (MMBtu with no
    cost reported), unpriced_share (unpriced_mmbtu / mmbtu, a fraction). One
    row per year, ordered by year. Trend years run 2015-2024 only. `state`
    limits it to one state.
    """
    return read_sql(
        engine,
        f"""
        SELECT {_YEAR} AS year, SUM({MMBTU})::float8 AS mmbtu,
               COALESCE(SUM({MMBTU}) FILTER (WHERE total_fuel_cost IS NULL), 0)::float8
                 AS unpriced_mmbtu,
               (COALESCE(SUM({MMBTU}) FILTER (WHERE total_fuel_cost IS NULL), 0)
                 / NULLIF(SUM({MMBTU}), 0))::float8 AS unpriced_share
        FROM fuel_receipt
        WHERE {_TREND_YEARS_AND_STATE}
        GROUP BY 1 ORDER BY 1
        """,
        {"a": start_year, "b": end_year, "state": state},
    )


# ------------------------------------------------- cover: the three moves
# Each card on the cover reuses a figure the screens already show, and picks
# the one item the card is about. One row each.


def move_contracts(engine: sqlalchemy.Engine, year: int) -> pd.DataFrame:
    """Move 1: contract volumes that cost more than the same plant's spot price.

    Columns: plants (plants where contract cost more), saving ($, M5 for the
    year), fuel (the fuel carrying the largest share of that saving),
    fuel_saving ($), contract_swing and spot_swing (M6 for that fuel,
    2015 to `year`, 0-1).
    """
    total = estimated_saving(engine, year, year).iloc[0]
    gaps = contract_spot_gap(engine, year, year)
    by_fuel = gaps.groupby("fuel")["saving"].sum().sort_values(ascending=False)
    fuel = by_fuel.index[0]
    swing = price_swing(engine, 2015, year).set_index(["fuel", "kind"])["swing"]
    return pd.DataFrame([{
        "plants": int(total["plants"]), "saving": float(total["saving"]),
        "fuel": fuel, "fuel_saving": float(by_fuel.iloc[0]),
        "contract_swing": float(swing[(fuel, "contract")]),
        "spot_swing": float(swing[(fuel, "spot")]),
    }])


def move_suppliers(engine: sqlalchemy.Engine, year: int) -> pd.DataFrame:
    """Move 2: the one supplier with the most spend riding on it.

    Of each fuel's largest named supplier (M9), the one with the most spend.
    Columns: fuel, supplier, spend ($), mmbtu, over_half and pairs (plants
    of that fuel getting more than half their named energy from one
    supplier, of all plants with named energy for it).
    """
    risk = supply_at_risk(engine, year).sort_values("spend", ascending=False).iloc[0]
    plants = single_supplier_by_fuel(engine, year).set_index("fuel").loc[risk["fuel"]]
    return pd.DataFrame([{
        "fuel": risk["fuel"], "supplier": risk["supplier"],
        "spend": float(risk["spend"]), "mmbtu": float(risk["mmbtu"]),
        "over_half": int(plants["over_half"]), "pairs": int(plants["pairs"]),
    }])


def move_going_rate(engine: sqlalchemy.Engine, year: int) -> pd.DataFrame:
    """Move 3: the state and fuel paying the most above the going rate (M12).

    Columns: state, fuel, price and going_rate ($/MMBtu), above_amount ($).
    """
    top = above_going_rate(engine, year).iloc[0]
    return pd.DataFrame([{
        "state": top["state"], "fuel": top["fuel"], "price": float(top["price"]),
        "going_rate": float(top["going_rate"]), "above_amount": float(top["above_amount"]),
    }])
