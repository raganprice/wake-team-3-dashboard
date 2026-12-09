"""The dashboard's screens. Run it with:  streamlit run streamlit_app.py

Every query lives in dashboard/metrics.py and every headline, tile and chart
is drawn with dashboard/charts.py, as design.md draws each screen.

Rule for a public app on a shared login: no box where a viewer can type SQL.
Filters (dropdowns, sliders, dates) pass values to the queries as parameters.
"""

import html
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard import charts, db, metrics

st.set_page_config(page_title="Load Dispatch · Meridian Power fuel procurement", layout="wide")

# Shown instead of a technical error when the server is down, unreachable,
# or too slow (queries stop at 30 seconds).
DATA_UNAVAILABLE = "We can't reach the data right now. Try again in a minute."

SCREENS = ["1 Where the money goes", "2 Gas vs. coal, and prices", "3 Suppliers",
           "4 Contract vs. spot", "5 Fuel cost vs. customer prices",
           "6 Do the numbers tie out"]

FIRST_YEAR = 2015
LAST_FULL_YEAR = 2024  # 2025 is partial (Jan–Nov, preliminary)
PARTIAL_2025 = "2025 (Partial: Jan–Nov, preliminary)"
YEARS = [str(y) for y in range(FIRST_YEAR, 2025)] + [PARTIAL_2025]
# Trend screens run on full years only: 2025 is neither offered nor drawn.
TREND_YEARS = [str(y) for y in range(FIRST_YEAR, 2025)]

# Fuel filter: the name a viewer sees -> the database's fuel_group_code.
FUELS = {"Natural gas": "natural_gas", "Coal": "coal",
         "Petroleum": "petroleum", "Petroleum coke": "petroleum_coke"}
FUEL_NAME = {code: name for name, code in FUELS.items()} | {"unclassified": "Unclassified"}
# The short fuel word in a state-and-fuel pair label: "TX gas", "NC coal".
FUEL_SHORT = {"natural_gas": "gas", "coal": "coal",
              "petroleum": "petroleum", "petroleum_coke": "petroleum coke"}


# ---------------------------------------------------------------- loaders
# Cached for ten minutes: every viewer shares one answer instead of each
# sending the same query to the server.


@st.cache_data(ttl=600)
def load_about():
    return metrics.about(db.get_engine())


@st.cache_data(ttl=600)
def load_states():
    return metrics.states(db.get_engine())["state"].tolist()


@st.cache_data(ttl=600)
def load_spend_tiles(year, state, fuel):
    return metrics.spend_tiles(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_spend_by_fuel(year, state, fuel):
    return metrics.spend_by_fuel(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_state_fuel_ranking(year, state, fuel):
    return metrics.state_fuel_ranking(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_above_going_rate(year, state, fuel):
    return metrics.above_going_rate(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_fuel_share_by_year(start, end, state):
    return metrics.fuel_share_by_year(db.get_engine(), start, end, state)


@st.cache_data(ttl=600)
def load_gas_overtake_year(start, end, state):
    return metrics.gas_overtake_year(db.get_engine(), start, end, state)


@st.cache_data(ttl=600)
def load_gas_coal_lead(year):
    return metrics.gas_coal_lead_by_state(db.get_engine(), year)


@st.cache_data(ttl=600)
def load_fuel_share_by_state(year):
    return metrics.fuel_share_by_state(db.get_engine(), year)


@st.cache_data(ttl=600)
def load_price_by_fuel(start, end, state):
    return metrics.price_by_fuel(db.get_engine(), start, end, state)


@st.cache_data(ttl=600)
def load_price_by_state(fuel, start, end):
    return metrics.price_by_state(db.get_engine(), fuel, start, end)


@st.cache_data(ttl=600)
def load_price_mix_effect(start, end, state):
    return metrics.price_mix_effect(db.get_engine(), start, end, state)


@st.cache_data(ttl=600)
def load_unpriced_by_year(start, end, state):
    return metrics.unpriced_by_year(db.get_engine(), start, end, state)


@st.cache_data(ttl=600)
def load_supplier_share(year, state, fuel):
    return metrics.supplier_share(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_unattributed(year, state, fuel):
    return metrics.unattributed_energy(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_top5_by_fuel(year, state):
    return metrics.top5_share_by_fuel(db.get_engine(), year, state)


@st.cache_data(ttl=600)
def load_named_suppliers(year, state, fuel):
    return metrics.named_suppliers(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_concentration(start_year, end_year, state):
    return metrics.supplier_concentration(db.get_engine(), start_year, end_year, state)


@st.cache_data(ttl=600)
def load_supply_at_risk(year, state, fuel):
    return metrics.supply_at_risk(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_single_supplier(year, state, fuel):
    return metrics.single_supplier_by_fuel(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_contract_vs_spot(start_year, end_year, state):
    return metrics.contract_vs_spot(db.get_engine(), start_year, end_year, state)


@st.cache_data(ttl=600)
def load_same_months_tiles(year, state, fuel, same_plants):
    return metrics.same_months_tiles(db.get_engine(), year, LAST_FULL_YEAR, state, fuel,
                                     same_plants)


@st.cache_data(ttl=600)
def load_same_months_left_out(year, state, fuel):
    return metrics.same_months_left_out(db.get_engine(), year, LAST_FULL_YEAR, state, fuel)


@st.cache_data(ttl=600)
def load_same_months_plants(year, state, fuel):
    return metrics.same_months_plants(db.get_engine(), year, LAST_FULL_YEAR, state, fuel)


@st.cache_data(ttl=600)
def load_plant_gaps(year, state, fuel):
    return metrics.contract_spot_gap(db.get_engine(), year, year, state, fuel)


@st.cache_data(ttl=600)
def load_estimated_saving(start_year, end_year, state, fuel):
    return metrics.estimated_saving(db.get_engine(), start_year, end_year, state, fuel)


@st.cache_data(ttl=600)
def load_price_swing(start_year, end_year, state):
    return metrics.price_swing(db.get_engine(), start_year, end_year, state)


@st.cache_data(ttl=600)
def load_customer_price(start, end, customer_class, national):
    return metrics.customer_price(db.get_engine(), start, end, customer_class, national)


@st.cache_data(ttl=600)
def load_indexed_change(start, end, customer_class, national):
    return metrics.indexed_change(db.get_engine(), start, end, customer_class, national)


@st.cache_data(ttl=600)
def load_co_movement(start, end, customer_class):
    return metrics.co_movement(db.get_engine(), start, end, customer_class)


@st.cache_data(ttl=600)
def load_fall_together(start, end, customer_class):
    return metrics.fall_together(db.get_engine(), start, end, customer_class)


@st.cache_data(ttl=600)
def load_revenue_left_out(year, state):
    note = metrics.limitations_note(db.get_engine(), year, state)
    return note[note["line"] == "customer_revenue"].iloc[0]


@st.cache_data(ttl=600)
def load_total_to_check(year, state, fuel):
    return metrics.total_to_check(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_bridge_lines(year, state, fuel):
    return metrics.bridge_lines(db.get_engine(), year, state, fuel)


@st.cache_data(ttl=600)
def load_limitations(year, state, fuel):
    return metrics.limitations_note(db.get_engine(), year, state, fuel)


# ---------------------------------------------------------------- helpers


def year_state_fuel(key: str) -> tuple[int, str | None, str | None, str]:
    """The sidebar's Year, State and Fuel filters.

    Returns the year, the state and fuel code (None for "All"), and the
    filters in words for captions ("2024", "2024, TX, coal").
    """
    year_choice = st.sidebar.selectbox("Year", YEARS, index=YEARS.index("2024"), key=f"{key}_year")
    state_choice = st.sidebar.selectbox("State", ["All"] + load_states(), key=f"{key}_state")
    fuel_choice = st.sidebar.selectbox("Fuel", ["All"] + list(FUELS), key=f"{key}_fuel")
    year = int(year_choice[:4])
    state = None if state_choice == "All" else state_choice
    fuel = FUELS.get(fuel_choice)
    words = [year_choice]
    if state:
        words.append(state)
    if fuel:
        words.append(fuel_choice.lower())
    return year, state, fuel, ", ".join(words)


def same_plants_switch(key: str, year: int) -> bool:
    """The "Same months, same plants" switch, under the Fuel filter.

    Offered only when the partial year (2025) is chosen (the one partial year); on by default,
    so the comparison with 2024 is fair unless the viewer turns it off.
    """
    if year != metrics.PARTIAL_YEAR:
        return False
    return st.sidebar.checkbox("Same months, same plants", value=True, key=f"{key}_same_plants")


def percent_change_text(change) -> str:
    if pd.isna(change):
        return "no change shown"
    return f"{'+' if change >= 0 else '-'}{abs(change):.1%}"


def same_months_block(year: int, state, fuel, same_plants: bool) -> None:
    """January–November 2025 against January–November 2024 (M20), as tiles.

    With the switch on, only plants that reported in both periods count;
    off, every plant counts and the page says the plants differ.
    """
    base = LAST_FULL_YEAR
    tiles = load_same_months_tiles(year, state, fuel, same_plants).iloc[0]
    if pd.isna(tiles["spend"]) or pd.isna(tiles["base_spend"]):
        return
    if same_plants:
        note = (f"Only plants that reported in both periods are counted: "
                f"{int(tiles['plants']):,} plants.")
        plants = f"{int(tiles['plants']):,} plants"
    else:
        note = "plants differ between years: every plant that reported in either period is counted."
        plants = f"{int(tiles['base_plants']):,} → {int(tiles['plants']):,} plants"
    charts.headline(
        f"January–November {year} against January–November {base}: fuel spend "
        f"{percent_change_text(tiles['spend_change'])}",
        note,
    )

    def money_b(v):
        return charts.safe(f"${v / 1e9:,.2f}B")

    def price(v):
        return "—" if pd.isna(v) else charts.safe(charts.exact(v, "money", ""))

    def versus(change, was):
        if pd.isna(change):
            return "no change shown"
        return f"{percent_change_text(change)} vs {was} in {base}"

    charts.kpi_row([
        {"label": "Plants compared", "value": plants, "kind": "text",
         "delta": None if same_plants else "plants differ between years"},
        {"label": f"Fuel spend, Jan–Nov {year}", "value": money_b(tiles["spend"]),
         "kind": "text", "delta": versus(tiles["spend_change"], money_b(tiles["base_spend"]))},
        {"label": f"Energy bought, Jan–Nov {year} (MMBtu)",
         "value": charts.exact(tiles["mmbtu"], "count", "B"), "kind": "text",
         "delta": versus(tiles["mmbtu_change"], charts.exact(tiles["base_mmbtu"], "count", "B"))},
        {"label": f"Cost per MMBtu, Jan–Nov {year}", "value": price(tiles["cost_per_mmbtu"]),
         "kind": "text",
         "delta": versus(tiles["cost_change"], price(tiles["base_cost_per_mmbtu"]))},
    ])
    st.caption(
        f"Energy with no cost reported (left out of cost per MMBtu): "
        f"{charts.fmt(tiles['unpriced_share'], 'percent')} of Jan–Nov {year} energy, "
        f"{charts.fmt(tiles['base_unpriced_share'], 'percent')} of Jan–Nov {base}."
    )


LIST_ROWS = 25  # plants shown in each table of the plant list


def plant_rows(plants: pd.DataFrame, column: str) -> dict:
    """A table of plants: name, state and one year's January–November spend."""
    return {
        "Plant": [plant_label(n, s) if isinstance(n, str) else str(i)
                  for i, n, s in zip(plants["plant_id"], plants["plant_name"], plants["state"])],
        "Spend (Jan–Nov)": [charts.exact(v, "money", "M") if pd.notna(v) else "no cost reported"
                            for v in plants[column]],
    }


def same_months_plant_list(year: int, state, fuel) -> None:
    """The plants included in, left out of, and new to the like-for-like comparison."""
    base = LAST_FULL_YEAR
    out = load_same_months_left_out(year, state, fuel).iloc[0]
    plants = load_same_months_plants(year, state, fuel)
    included = plants[plants["status"] == "included"]
    left = plants[plants["status"] == "not_yet_reported"]
    new = plants[plants["status"] == "new"].sort_values("spend", ascending=False, na_position="last")
    label = (f"Plants in the comparison: {len(included):,} included, "
             f"{int(out['left_out_plants']):,} left out")
    with st.expander(label):
        st.markdown(charts.safe(
            f"{int(out['left_out_plants']):,} plants reported in January–November {base} but "
            f"not yet in {year}. They were {charts.fmt(out['left_out_energy_share'], 'percent')} "
            f"of that {base} energy and ${out['left_out_spend'] / 1e9:,.2f}B of {base} spend."
        ))
        st.markdown(f"{int(out['new_plants']):,} plants are new in {year} (no deliveries in "
                    f"January–November {base}).")
        for title, rows, column in (
            (f"Left out: reported in {base}, not yet in {year} ({base} spend)", left, "base_spend"),
            (f"New in {year} ({year} spend)", new, "spend"),
            (f"Included: reported in both ({year} spend)", included, "spend"),
        ):
            if len(rows):
                st.markdown(f"**{title}**")
                table(plant_rows(rows.head(LIST_ROWS), column))
        st.caption(f"Each table shows the {LIST_ROWS} largest by spend.")


def same_months_section(year: int, state, fuel, same_plants: bool) -> None:
    """The comparison block and the plant list, when the partial year is chosen."""
    if year == metrics.PARTIAL_YEAR:
        same_months_block(year, state, fuel, same_plants)
        same_months_plant_list(year, state, fuel)


def with_pair_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Add a "pair" column naming each state-and-fuel row the way charts show it: "TX gas"."""
    df["pair"] = df["state"] + " " + df["fuel"].map(FUEL_SHORT).fillna(df["fuel"])
    return df


def pairs(n: int) -> str:
    return f"{n} state-and-fuel pair" + ("" if n == 1 else "s")


def listed(names: list[str]) -> str:
    """Names as a sentence would list them: "FL gas, NC gas and CA gas"."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def make(n: int) -> str:
    """The verb after a count: "1 makes", "13 make"."""
    return "makes" if n == 1 else "make"


def table(rows: dict) -> None:
    """Exact values someone will look up (design.md: a table)."""
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ---------------------------------------------------------------- Screen 1


def no_cost_reported(tiles: pd.Series, words: str) -> None:
    """Screen 1 for a selection where energy was bought but no cost was reported.

    Spend, prices and rankings need costs, so the page says so plainly and
    shows only what is known: the energy bought.
    """
    energy = charts.exact(tiles["mmbtu"], "count", "B" if tiles["mmbtu"] >= 1e9 else "M")
    charts.takeaway(f"No cost was reported for {words}, so spend and prices can't be shown")
    charts.kpi_row([
        {"label": "Energy bought (MMBtu)", "value": tiles["mmbtu"], "kind": "count"},
        {"label": "Energy with no cost reported", "value": tiles["unpriced_share"],
         "kind": "percent"},
    ])
    charts.missing_data(
        f"{energy} MMBtu ({charts.fmt(tiles['unpriced_share'], 'percent')}) of energy bought "
        "has no cost reported, so this selection has no spend, prices or rankings."
    )
    charts.change_box(
        f"ask the plants behind these {energy} MMBtu to report their fuel costs; "
        "until they do, this spend is invisible to price reviews."
    )



def question_tabs(labels: list[str]):
    """Make it yours: one tab per question, each label carrying its key number so
    nothing the change box cites is hidden behind a closed tab. Use with next()."""
    return iter(st.tabs([charts.safe(label) for label in labels]))


def fuel_share_section(by_fuel: pd.DataFrame, words: str) -> None:
    """Question 1 with all fuels chosen: each fuel's share of spend and of energy."""
    lead = by_fuel.iloc[0]
    charts.headline(
        f"{lead['name']} is {charts.fmt(lead['spend_share'], 'percent')} of spend and "
        f"{charts.fmt(lead['energy_share'], 'percent')} of energy bought",
        f"Share of spend (priced deliveries) and of energy bought (MMBtu), by fuel, {words}.",
    )
    left, right = st.columns(2)
    with left:
        st.markdown("**Share of spend**")
        charts.show(charts.ranked_bar(by_fuel, "name", "spend_share", kind="percent"))
    with right:
        st.markdown("**Share of energy**")
        charts.show(charts.ranked_bar(by_fuel, "name", "energy_share", kind="percent"))
    table({
        "Fuel": by_fuel["name"],
        "Spend": [charts.exact(v, "money", "B") for v in by_fuel["spend"]],
        "Share of spend": [charts.fmt(v, "percent") for v in by_fuel["spend_share"]],
        "Energy bought (MMBtu)": [charts.exact(v, "count", "B") for v in by_fuel["mmbtu"]],
        "Share of energy": [charts.fmt(v, "percent") for v in by_fuel["energy_share"]],
    })


def screen_money() -> None:
    year, state, fuel, words = year_state_fuel("s1")
    same_plants = same_plants_switch("s1", year)
    tiles = load_spend_tiles(year, state, fuel).iloc[0]
    if pd.isna(tiles["mmbtu"]):
        charts.nothing_to_show()
        return
    if pd.isna(tiles["spend"]):
        no_cost_reported(tiles, words)
        return
    by_fuel = load_spend_by_fuel(year, state, fuel).fillna(
        {"spend": 0, "spend_share": 0, "mmbtu": 0, "energy_share": 0})
    by_fuel["name"] = by_fuel["fuel"].map(FUEL_NAME)
    ranking = with_pair_labels(load_state_fuel_ranking(year, state, fuel))
    above = with_pair_labels(load_above_going_rate(year, state, fuel))

    top_n = min(10, len(ranking))
    top_share = ranking["cumulative_share"].iloc[top_n - 1] if top_n else 0
    total_above = above["above_amount"].sum()
    lead = by_fuel.iloc[0]

    above_words = (f"{charts.fmt(total_above, 'money')} was paid above the going rate"
                   if len(above) else "nothing was paid above the going rate")
    # With one fuel chosen every fuel share is the whole, so lead with its own figures (AC-45).
    if fuel:
        charts.takeaway(
            f"{lead['name']}: {charts.fmt(tiles['spend'], 'money')} of fuel spend and "
            f"{charts.fmt(tiles['mmbtu'], 'count')} MMBtu bought, at "
            f"{charts.fmt(tiles['cost_per_mmbtu'], 'cents')} per MMBtu where cost was reported; "
            f"{above_words}."
        )
    else:
        charts.takeaway(
            f"{lead['name']} is {charts.fmt(lead['spend_share'], 'percent')} of fuel spend; "
            f"{pairs(top_n)} {'carries' if top_n == 1 else 'carry'} "
            f"{charts.fmt(top_share, 'percent')} of it, and {above_words}."
        )

    # Tiles, each against last year. 2025 is partial (Jan–Nov), so a raw
    # comparison with a full 2024 would mislead: its tiles show no change.
    prior = None
    if FIRST_YEAR < year < 2025:
        prior = load_spend_tiles(year - 1, state, fuel).iloc[0]

    def change(column):
        if prior is None or pd.isna(prior[column]) or pd.isna(tiles[column]):
            return None
        return tiles[column] - prior[column]

    versus = f"vs {year - 1}"
    # A share's change is written "down from 0.3% in 2023": "-0.1%" would read as percent growth.
    unpriced = {"label": "Energy with no cost reported", "value": tiles["unpriced_share"],
                "kind": "percent"}
    if prior is not None and pd.notna(prior["unpriced_share"]) and pd.notna(tiles["unpriced_share"]):
        unpriced["was"] = {"value": prior["unpriced_share"], "when": f"in {year - 1}"}
    charts.kpi_row([
        {"label": "Fuel spend", "value": tiles["spend"], "kind": "money",
         "delta": change("spend"), "versus": versus},
        {"label": "Energy bought (MMBtu)", "value": tiles["mmbtu"], "kind": "count",
         "delta": change("mmbtu"), "versus": versus},
        {"label": "Cost per MMBtu", "value": tiles["cost_per_mmbtu"], "kind": "price",
         "delta": change("cost_per_mmbtu"), "versus": versus},
        unpriced,
    ])
    if year == metrics.PARTIAL_YEAR:
        st.caption("Partial: Jan–Nov, preliminary. The 2025 tiles above show no change against 2024; "
                   "the like-for-like comparison is just below.")
        same_months_section(year, state, fuel, same_plants)
    st.caption(charts.safe(
        f"Exact figures, {words}: spend {charts.exact(tiles['spend'], 'money', 'B')}; "
        f"energy bought {charts.exact(tiles['mmbtu'], 'count', 'B')} MMBtu; cost "
        f"{charts.exact(tiles['cost_per_mmbtu'], 'money', '')} per MMBtu, from priced "
        f"deliveries only ({charts.exact(tiles['priced_mmbtu'], 'count', 'B')} MMBtu)."
    ))

    # Make it yours: one tab per question, each labelled with its key number so
    # nothing the change box cites is hidden behind a closed tab.
    # With one fuel, a short list of pairs is all of its spend: show amounts, not shares.
    lists_all_spend = bool(fuel) and charts.fmt(top_share, "percent") == charts.fmt(1, "percent")
    if lists_all_spend:
        pairs_headline = f"{pairs(top_n)} {'carries' if top_n == 1 else 'carry'} this spend"
    else:
        pairs_headline = f"{pairs(top_n)} {make(top_n)} up {charts.fmt(top_share, 'percent')} of spend"
    labels = [f"Spend by fuel · {lead['name']} only, {charts.fmt(tiles['spend'], 'money')}" if fuel else
              f"Spend by fuel · {lead['name']} {charts.fmt(lead['spend_share'], 'percent')}"]
    if top_n:
        labels.append(f"{pairs(top_n)} · {charts.fmt(tiles['spend'], 'money')}" if lists_all_spend else
                      f"Top {top_n} pairs · {charts.fmt(top_share, 'percent')} of spend")
    labels.append("Above the going rate · " + (charts.fmt(total_above, "money")
                                               if len(above) else "none"))
    tabs = question_tabs(labels)

    # Q1: which fuels carry the spend.
    with next(tabs):
        if fuel:
            st.markdown(f"One fuel is selected ({lead['name'].lower()}), so there is no fuel "
                        "mix to compare. Set Fuel to All to see it.")
        else:
            fuel_share_section(by_fuel, words)

    # Q2: which state-and-fuel pairs carry the spend.
    if top_n:
        with next(tabs):
                half = int((ranking["cumulative_share"] < 0.5).sum()) + 1
                most = int((ranking["cumulative_share"] < 0.8).sum()) + 1
                charts.headline(
                    pairs_headline,
                    f"Spend by state and fuel (priced deliveries), top {top_n} of {len(ranking)}, "
                    f"{words}." + ("" if lists_all_spend else
                                   f" {pairs(half)} {make(half)} half of spend; "
                                   f"{most} {make(most)} 80%."),
                )
                top = ranking.head(10)
                charts.show(charts.ranked_bar(top, "pair", "spend"))
                rows = {
                    "State and fuel": top["pair"],
                    "Spend": [charts.exact(v, "money", "M") for v in top["spend"]],
                }
                if not (lists_all_spend and top_n == 1):
                    rows["Share of spend"] = [charts.fmt(v, "percent") for v in top["share"]]
                if not lists_all_spend:  # a running total over every pair would end at the whole
                    rows["Running total"] = [charts.fmt(v, "percent")
                                             for v in top["cumulative_share"]]
                table(rows)

    # Q3: where we pay more than the going rate.
    method = ("(Price per MMBtu − that fuel's volume-weighted national price) × MMBtu bought, "
              f"{pairs(len(above))}, {words}. Where to look first, not a guaranteed saving.")
    with next(tabs):
        if len(above):
            first = above.iloc[0]
            charts.headline(
                f"{charts.exact(total_above, 'money', 'M')} was paid above the going rate, led by "
                f"{first['pair']} ({charts.exact(first['above_amount'], 'money', 'M')})",
                method,
            )
            worst = above.head(10)
            charts.show(charts.ranked_bar(worst, "pair", "above_amount"))
            table({
                "State and fuel": worst["pair"],
                "Price per MMBtu": [charts.fmt(v, "money") for v in worst["price"]],
                "Going rate": [charts.fmt(v, "money") for v in worst["going_rate"]],
                "Above the going rate": [charts.exact(v, "money", "M")
                                         for v in worst["above_amount"]],
            })
        else:
            charts.headline("Nothing was paid above the going rate", method)

    charts.missing_data(
        f"{charts.exact(tiles['unpriced_mmbtu'], 'count', 'B')} MMBtu "
        f"({charts.fmt(tiles['unpriced_share'], 'percent')}) of energy bought has no cost "
        "reported and is left out of prices."
    )
    if len(above):
        first_three = above.head(3)
        charts.change_box(
            f"start price reviews with {listed(list(first_three['pair']))}: "
            f"{charts.fmt(first_three['above_amount'].sum(), 'money')} of the "
            f"{charts.fmt(total_above, 'money')} paid above the going rate."
        )
    else:
        charts.change_box(
            f"no pair here paid above the going rate, so price reviews should look elsewhere "
            f"first; this selection's {charts.fmt(tiles['spend'], 'money')} was bought at or below it."
        )


# ---------------------------------------------------------------- Screen 2


def signed(value: float) -> str:
    """A change in price per MMBtu with its direction: "+$0.030", "-$0.023"."""
    return ("+" if value >= 0 else "") + charts.exact(value, "money", "")


def direction(change: float) -> str:
    if change > 0:
        return "▲ up"
    return "▼ down" if change < 0 else "no change"


def states_moved(prices: pd.DataFrame) -> tuple[int, int, int]:
    """Of the states with a price in both years: how many fell, rose, and the count."""
    return int((prices["change"] < 0).sum()), int((prices["change"] > 0).sum()), len(prices)


def blended_words(total: pd.Series, start: int, end: int) -> str:
    """The takeaway's second half: how the blended price moved, and why."""
    if zero_price(total):
        return "the blended price can't be compared, with a cost recorded as $0 or less"
    change = total["price_end"] - total["price_start"]
    if round(change, 3) == 0:
        return f"the blended price per MMBtu has barely moved {period(start, end)}"
    if total["price_effect"] * change <= 0:
        why = "all from the shift in fuel mix"
    elif total["mix_effect"] * change <= 0:
        why = "all from changes in fuel prices"
    else:
        why = "from both fuel prices and the fuel mix"
    return (f"the blended price {'rose' if change > 0 else 'fell'} "
            f"{charts.exact(abs(change), 'money', '')} per MMBtu {period(start, end)}, {why}")


def table_by_state(df: pd.DataFrame, write) -> None:
    """A table with one row per state (the index); `write` formats a value, a dash if none."""
    table({"State": df.index} | {
        name: ["—" if pd.isna(v) else write(v) for v in df[name]] for name in df})


def percent(value) -> str:
    return charts.fmt(value, "percent")


def per_mmbtu(value) -> str:
    """A price per MMBtu to three decimals: "$2.699"."""
    return charts.exact(value, "money", "")


def gas_vs_coal_lead(start, end, state, wide, overtake) -> None:
    """Q4: has gas overtaken coal? Fuel shares by year, then gas and coal by state."""
    gas, coal = wide["natural_gas"], wide["coal"]
    scope = f" in {state}" if state else ""
    where = state or "all states"
    if len(overtake) and int(overtake["year"].iloc[0]) == end:
        title = (f"Gas led coal{scope} in {end} ({percent(gas[end])} vs {percent(coal[end])}), "
                 "overtaking it that year")
    elif len(overtake):
        year = int(overtake["year"].iloc[0])
        title = (f"Gas has led coal{scope} every year from {year} to {end} "
                 f"({percent(overtake['gas_share'].iloc[0])} vs {percent(overtake['coal_share'].iloc[0])} "
                 f"in {year})")
    else:
        title = (f"Gas was {percent(gas[start])} of energy{scope} in {start} and {percent(gas[end])} "
                 f"in {end}; coal was {percent(coal[start])} and {percent(coal[end])}")
    charts.headline(title, f"Share of energy bought (MMBtu), by fuel and year, {start}–{end}, {where}.")
    # Every fuel on every year, so each year's lines add to 100%.
    lines = wide.reset_index().melt(id_vars="year", var_name="fuel", value_name="share")
    lines["year"] = lines["year"].astype(int)
    lines["name"] = lines["fuel"].map(FUEL_NAME)
    charts.show(charts.trend_line(lines, "year", "share", kind="percent", series="name",
                                  highlight=FUEL_NAME["natural_gas"]))

    detail = {y: load_fuel_share_by_state(y) for y in (start, end)}
    columns = {}
    for y, df in detail.items():
        by = df.pivot(index="state", columns="fuel", values="share").fillna(0.0)
        for fuel, word in (("natural_gas", "Gas"), ("coal", "Coal")):
            columns[f"{word} share {y}"] = by.get(fuel, pd.Series(0.0, index=by.index))
    state_shares = pd.DataFrame(columns)
    if state:
        state_shares = state_shares.loc[[state]]
    else:
        first, last = (load_gas_coal_lead(y).iloc[0] for y in (start, end))
        count = (f"{int(first['states'])} states in {start} and {int(last['gas_leads'])} in {end}"
                 if first["states"] == last["states"] else
                 f"{int(first['states'])} states in {start} and {int(last['gas_leads'])} of "
                 f"{int(last['states'])} in {end}")
        st.markdown(f"Gas leads coal in {int(first['gas_leads'])} of {count}.")
        neither = int(last["neither"])
        st.markdown(f"Coal still leads in {int(last['coal_leads'])} states in {end}; "
                    f"{neither} {'state has' if neither == 1 else 'states have'} neither.")
    table_by_state(state_shares, percent)


def fuel_prices(start, end, state, by_fuel, rated, by_state) -> None:
    """Q5: is fuel getting cheaper? Change in price by fuel, then prices by state."""
    gas_price = rated[rated["fuel"] == "natural_gas"]
    where = state or "all states"
    note = (f"Change in cost per MMBtu (priced deliveries, weighted by volume), by fuel, "
            f"{start} to {end}, {where}.")
    zeroed = by_fuel[(by_fuel["price_start"] <= 0) | (by_fuel["price_end"] <= 0)]
    if len(by_fuel):
        parts = []
        if len(gas_price):
            change = gas_price["pct"].iloc[0]
            parts.append(f"Gas got {abs(change):.1%} {'cheaper' if change < 0 else 'dearer'} "
                         f"{period(start, end)}")
        others = rated[rated["fuel"] != "natural_gas"]
        for verb, chosen in (("rose", others[others["change"] > 0]),
                             ("fell", others[others["change"] < 0])):
            if len(chosen):
                named = [f"{row.name_lower} ({row.label})" for row in
                         chosen.assign(name_lower=chosen["name"].str.lower()).itertuples()]
                when = "" if parts else f" {period(start, end)}"
                parts.append(f"{listed(named)} {verb}{when}")
        title = "; ".join(parts) if parts else f"No fuel price change to report {period(start, end)}"
        charts.headline(title[0].upper() + title[1:], note)
        if len(rated):
            charts.show(charts.ranked_bar(
                rated, "name", "pct", kind="percent", labels="label",
                highlight=FUEL_NAME["natural_gas"] if len(gas_price) else None))
        table({
            "Fuel": by_fuel["name"],
            f"Price per MMBtu {start}": [per_mmbtu(v) for v in by_fuel["price_start"]],
            f"Price per MMBtu {end}": [per_mmbtu(v) for v in by_fuel["price_end"]],
            "Change": list(by_fuel["label"]),
            "Direction": [direction(v) for v in by_fuel["change"]],
        })
    else:
        charts.headline(f"No fuel has a reported price in both {start} and {end}", note)
    if len(zeroed):
        st.markdown(f"Cost is recorded as $0 or less for {listed([n.lower() for n in zeroed['name']])} "
                    f"in {start} or {end}, so no price change is claimed for it.")
    gas_states, coal_states = by_state["natural_gas"], by_state["coal"]
    if not state:
        lower, higher, n = states_moved(gas_states)
        st.markdown(f"Natural gas price: lower in {lower} of {n} states with both years, "
                    f"higher in {higher}.")
        lower, higher, n = states_moved(coal_states)
        st.markdown(f"Coal price: higher in {higher} of {n} states with both years, "
                    f"lower in {lower}.")
    prices = {}
    for name, fuel in FUELS.items():
        df = by_state[fuel].set_index("state")
        prices[f"{name} {start}"] = df["price_start"]
        prices[f"{name} {end}"] = df["price_end"]
    prices = pd.DataFrame(prices).sort_index()
    if len(prices):
        st.caption(f"Price per MMBtu by state; a dash means no price in both {start} and {end}.")
        table_by_state(prices, per_mmbtu)


def missing_amount(mmbtu: float) -> str:
    """An MMBtu amount that never rounds away to zero: "0.924B", "4.2M", "538,289"."""
    if mmbtu >= 1e8:
        return charts.exact(mmbtu, "count", "B")
    return charts.exact(mmbtu, "count", "M") if mmbtu >= 1e6 else f"{mmbtu:,.0f}"


def period(start: int, end: int) -> str:
    """"since 2015" up to the latest full year; otherwise both ends are named."""
    return f"since {start}" if end == int(TREND_YEARS[-1]) else f"from {start} to {end}"


def zero_price(row) -> bool:
    """A price of $0 or less in either year (costs reported as zero or as credits)."""
    return row["price_start"] <= 0 or row["price_end"] <= 0


def added_or_taken(value: float) -> str:
    """An effect on the blended price in words: "added $0.053", "took away $0.023"."""
    return f"{'added' if value >= 0 else 'took away'} {per_mmbtu(abs(value))}"


def price_or_mix(start, end, state, mix, total) -> None:
    """Q6: did the blended price move because of fuel prices or the shift in fuel mix?"""
    where = state or "all states"
    if total is not None and zero_price(total):
        charts.headline(
            "The blended price can't be compared: a cost is recorded as $0 or less",
            f"Blended cost per MMBtu is recorded as {per_mmbtu(total['price_start'])} in {start} "
            f"and {per_mmbtu(total['price_end'])} in {end}, {where}.")
    elif total is not None:
        change = total["price_end"] - total["price_start"]
        larger = ("Price effect" if abs(total["price_effect"]) > abs(total["mix_effect"])
                  else "Fuel-mix effect")
        charts.headline(
            f"Fuel mix {added_or_taken(total['mix_effect'])}, prices {added_or_taken(total['price_effect'])}: "
            f"net {signed(change)} per MMBtu",
            f"Blended cost per MMBtu went from {per_mmbtu(total['price_start'])} "
            f"in {start} to {per_mmbtu(total['price_end'])} in {end}, {where}. "
            "Price effect: each fuel's price change at its starting share. Fuel-mix effect: "
            "the change in shares at ending prices. The two add up to the total.")
        parts = pd.DataFrame({
            "part": ["Price effect", "Fuel-mix effect", "Total change"],
            "value": [total["price_effect"], total["mix_effect"], change]})
        parts["label"] = [signed(v) for v in parts["value"]]
        charts.show(charts.ranked_bar(parts, "part", "value", kind="price", labels="label",
                                      highlight=larger))
        table({"Part": parts["part"], "Change per MMBtu": parts["label"]})
    else:
        unpriced = [str(y) for y, column in ((start, "price_start"), (end, "price_end"))
                    if not len(mix) or pd.isna(mix.iloc[-1][column])]
        charts.headline("The blended price can't be split for this selection",
                        f"No cost was reported in {' or in '.join(unpriced)}, {where}.")


def missing_cost_by_year(start, end, state, shares) -> None:
    """The missing-data line: energy with no cost reported, and any with no fuel group."""
    unpriced = load_unpriced_by_year(start, end, state)
    latest = unpriced.iloc[-1]
    gap = (f"{missing_amount(latest['unpriced_mmbtu'])} MMBtu "
           f"({percent(latest['unpriced_share'])}) of energy bought in {end} has no cost reported "
           "and is left out of prices. By year: "
           + ", ".join(f"{int(r.year)} {percent(r.unpriced_share)}" for r in unpriced.itertuples())
           + ".")
    unclassified = shares.loc[shares["fuel"] == "unclassified", "mmbtu"].sum()
    if unclassified:
        gap += (f" {charts.fmt(unclassified, 'count')} MMBtu has no fuel group: it is shown as "
                "Unclassified in shares and left out of by-fuel prices.")
    charts.missing_data(gap)


def screen_gas_vs_coal() -> None:
    start = int(st.sidebar.selectbox("Start year", TREND_YEARS, index=0, key="s2_start"))
    end = int(st.sidebar.selectbox("End year", TREND_YEARS, index=len(TREND_YEARS) - 1,
                                   key="s2_end"))
    choice = st.sidebar.selectbox("State", ["All"] + load_states(), key="s2_state")
    state = None if choice == "All" else choice
    where = state or "all states"
    if start >= end:
        st.info("Pick an end year after the start year to see how fuels and prices changed.")
        return

    shares = load_fuel_share_by_year(start, end, state)
    if not {start, end} <= set(shares["year"]):
        charts.nothing_to_show(f"{where} in both {start} and {end}")
        return
    wide = shares.pivot(index="year", columns="fuel", values="share").fillna(0.0)
    for fuel in ("natural_gas", "coal"):
        if fuel not in wide:
            wide[fuel] = 0.0
    gas, coal = wide["natural_gas"], wide["coal"]
    overtake = load_gas_overtake_year(start, end, state)
    by_fuel = load_price_by_fuel(start, end, state)
    by_fuel["name"] = by_fuel["fuel"].map(FUEL_NAME)
    # A price of $0 or less in either year (costs reported as zero) backs no change claim.
    usable = (by_fuel["price_start"] > 0) & (by_fuel["price_end"] > 0)
    by_fuel["pct"] = (by_fuel["price_end"] / by_fuel["price_start"] - 1).where(usable)
    by_fuel["label"] = ["—" if pd.isna(v) else f"{v:+.1%}" for v in by_fuel["pct"]]
    rated = by_fuel.dropna(subset=["pct"]).copy()  # fuels whose change can be stated
    mix = load_price_mix_effect(start, end, state)
    total = None
    if len(mix) and mix.iloc[-1][["price_start", "price_end"]].notna().all():
        total = mix.iloc[-1]
    by_state = {fuel: load_price_by_state(fuel, start, end) for fuel in FUELS.values()}
    if state:
        by_state = {fuel: df[df["state"] == state] for fuel, df in by_state.items()}

    # The takeaway: who leads, and what happened to the blended price.
    scope = f" in {state}" if state else ""
    if len(overtake):
        leader = (f"Gas overtook coal{scope} in {int(overtake['year'].iloc[0])} and was "
                  f"{percent(gas[end])} of energy in {end}")
    elif (gas > coal).all():
        leader = (f"Gas led coal{scope} every year {start}–{end} and was "
                  f"{percent(gas[end])} of energy in {end}")
    elif coal[end] > gas[end]:
        verb = "still led" if coal[start] > gas[start] else "led"
        leader = f"Coal {verb} gas{scope} in {end} ({percent(coal[end])} vs {percent(gas[end])} of energy)"
    else:
        leader = f"Gas was {percent(gas[end])} and coal {percent(coal[end])} of energy{scope} in {end}"
    charts.takeaway(f"{leader}; {blended_words(total, start, end)}." if total is not None
                    else f"{leader}.")

    tiles = [
        {"label": "Gas share of energy", "value": gas[end], "kind": "percent",
         "was": {"value": gas[start], "when": f"in {start}"}},
        {"label": "Coal share of energy", "value": coal[end], "kind": "percent",
         "was": {"value": coal[start], "when": f"in {start}"}},
    ]
    if total is not None:
        tiles.append({
            "label": "Blended price per MMBtu", "value": total["price_end"], "kind": "price",
            "delta": None if zero_price(total) else total["price_end"] - total["price_start"],
            "versus": f"vs {charts.exact(total['price_start'], 'money', '')} in {start}"})
    if not state:
        first, last = (load_gas_coal_lead(y).iloc[0] for y in (start, end))
        tiles.append({
            "label": "States where gas leads coal", "value": last["gas_leads"], "kind": "count",
            "delta": last["gas_leads"] - first["gas_leads"],
            "versus": f"vs {int(first['gas_leads'])} in {start}"})
    charts.kpi_row(tiles)

    gas_change = rated[rated["fuel"] == "natural_gas"]["pct"]
    mix_label = "Price or mix"
    if total is not None and not zero_price(total):
        mix_label += f" · net {signed(total['price_end'] - total['price_start'])} per MMBtu"
    tabs = question_tabs([
        f"Gas vs coal · gas {percent(gas[end])} in {end}",
        "Fuel prices" + (f" · gas {gas_change.iloc[0]:+.1%}" if len(gas_change) else ""),
        mix_label,
    ])
    with next(tabs):
        gas_vs_coal_lead(start, end, state, wide, overtake)
    with next(tabs):
        fuel_prices(start, end, state, by_fuel, rated, by_state)
    with next(tabs):
        price_or_mix(start, end, state, mix, total)
    missing_cost_by_year(start, end, state, shares)
    charts.change_box(gas_vs_coal_change(
        start, end, state, gas[end], rated[rated["fuel"] == "natural_gas"],
        rated[rated["fuel"] == "coal"], by_state["natural_gas"], by_state["coal"]))


def gas_vs_coal_change(start, end, state, gas_share, gas_price, coal_price,
                       gas_states, coal_states) -> str:
    """Screen 2's "What we'd change & why", built from the figures shown above it."""
    advice = []
    if len(gas_price):
        change = gas_price["pct"].iloc[0]
        if change < 0:
            words = f"keep leaning on gas, which is {abs(change):.1%} cheaper in {end} than in {start}"
            if not state:
                lower, _, n = states_moved(gas_states)
                words += f" (cheaper in {lower} of {n} states)"
        else:
            words = (f"revisit how much we lean on gas, whose price rose {change:.1%} "
                     f"{period(start, end)}")
        advice.append(words)
    if not state:
        _, higher, n = states_moved(coal_states)
        if higher:
            advice.append(f"review coal contracts in the {higher} of {n} states where coal's "
                          "price rose")
    elif len(coal_price) and coal_price["pct"].iloc[0] > 0:
        advice.append(f"review coal contracts, where the price rose {coal_price['pct'].iloc[0]:.1%}")
    if not advice:
        share = f"with gas at {charts.fmt(gas_share, 'percent')} of energy in {end}"
        if len(gas_price) and len(coal_price):
            advice.append(f"look beyond price here: {share}, neither gas nor coal shows a "
                          "price rise to act on")
        else:
            missing = [word for word, df in (("gas", gas_price), ("coal", coal_price))
                       if not len(df)]
            advice.append(f"get complete fuel costs before acting on price: {share}, "
                          f"{listed(missing)} prices can't be compared between {start} and {end}")
    return "; ".join(advice) + "."


# ---------------------------------------------------------------- Screen 3


UNATTRIBUTED = "Unattributed spot gas"


def energy(mmbtu: float) -> str:
    """Energy at the spec's precision, in billions or millions: 18.951B, 988.3M."""
    return charts.exact(mmbtu, "count", "B" if abs(mmbtu) >= 1e9 else "M")


def suppliers(n: int) -> str:
    return f"{n} supplier" + ("" if n == 1 else "s")


def with_sign(change: float, text: str) -> str:
    """A tile comparison written as "+0.42% vs 2023"."""
    return ("+" if change >= 0 else "-") + text


def concentration_section(trend, by_fuel, now, base, fewer, year, state, fuel) -> None:
    """Screen 3, Q8: how concentrated each fuel is, and whether it is rising.

    trend: the score (HHI) by year and fuel; now and base: the selected year's
    and the first year's rows, indexed by fuel; fewer: fuels whose number of
    named suppliers fell.
    """
    since = year > FIRST_YEAR
    years = f"{FIRST_YEAR}–{year}" if since else f"{year}"
    named = now["n_suppliers"].astype(int)
    most = now["hhi"].idxmax()
    n, score = named[most], now.at[most, "hhi"]
    lead_words = (f"is down to {suppliers(n)}" if most in fewer
                  else f"is the most concentrated, with {suppliers(n)}")
    charts.headline(
        f"{FUEL_NAME[most]} {lead_words} (score {score:,.0f})",
        "Concentration score (HHI): the sum of each named supplier's squared share of "
        "that fuel's named energy, from 0 to 10,000; higher means fewer, larger "
        f"suppliers. Unattributed is excluded. {years}, "
        f"{state or 'all states'}.",
    )
    # Petroleum coke's score would flatten the other lines: with all fuels
    # selected it stays in the table only (design.md Q8).
    lines = trend if fuel else trend[trend["fuel"] != "petroleum_coke"]
    # Trends run 2015–2024 (spec.md): partial 2025 stays in the table only.
    lines = lines[lines["year"] <= LAST_FULL_YEAR]
    if year > LAST_FULL_YEAR:
        st.caption(f"{year} is partial (Jan–Nov, preliminary): its scores are in the table, "
                   f"not the chart, which runs {FIRST_YEAR}–{LAST_FULL_YEAR}.")
    if len(lines):
        lines = lines.assign(name=lines["fuel"].map(FUEL_NAME))
        # Amber: the fuel whose score rose most, or with one year, the highest score.
        rank = now["hhi"] - base["hhi"] if since else now["hhi"]
        rank = rank.reindex(lines["fuel"].unique()).dropna()
        focus = FUEL_NAME[rank.idxmax()] if len(rank) else None
        charts.show(charts.trend_line(lines, "year", "hhi", kind="count",
                                      series="name", highlight=focus))
        if not fuel and "petroleum_coke" in now.index:
            st.caption(f"Petroleum coke (score {now.at['petroleum_coke', 'hhi']:,.0f}) "
                       "is in the table, not the chart: its score would flatten the "
                       "other lines.")
    if fewer:
        changes = [f"{FUEL_NAME[f].lower()} ({int(base.at[f, 'n_suppliers'])} → "
                   f"{named[f]})" for f in fewer]
        st.caption(f"Named suppliers fell between {FIRST_YEAR} and {year} for "
                   f"{listed(changes)}.")
    top5_of = by_fuel.set_index("fuel")["top5_share"]
    rows = {"Fuel": [FUEL_NAME[f] for f in now.index],
            "Top-5 share": [charts.fmt(top5_of.get(f, 0), "percent") for f in now.index]}
    if since:
        rows[f"Score {FIRST_YEAR}"] = [
            f"{base.at[f, 'hhi']:,.0f}" if f in base.index else "–" for f in now.index]
    partial = " (partial)" if year > LAST_FULL_YEAR else ""
    rows[f"Score {year}{partial}"] = [f"{now.at[f, 'hhi']:,.0f}" for f in now.index]
    rows["Named suppliers"] = [
        f"{int(base.at[f, 'n_suppliers'])} → {named[f]}"
        if since and f in base.index else f"{named[f]}"
        for f in now.index]
    table(rows)
    few = [f"{FUEL_NAME[f].lower()} has only {suppliers(named[f])}"
           for f in now.index if named[f] <= 5]
    if few:
        st.caption(f"The top-5 share is 100% where a fuel has five suppliers or fewer: "
                   f"{listed(few)}.")


def concentration_tile(rose: list, compared: list, since: bool) -> str:
    """The tile's value: "4 of 4 fuels", or "Up"/"Not up" when one fuel is selected."""
    if not since:
        return "Base year"
    if len(compared) == 1:
        return "Up" if rose else "Not up"
    return f"{len(rose)} of {len(compared)} fuels"


def screen_suppliers() -> None:
    year, state, fuel, words = year_state_fuel("s3")
    same_plants = same_plants_switch("s3", year)
    unattributed = load_unattributed(year, state, fuel).iloc[0]
    share = load_supplier_share(year, state, fuel)
    if share.empty:
        charts.nothing_to_show(f"named suppliers in {words}")
        return

    # Concentration by fuel: the selected year against the first year.
    by_fuel = load_top5_by_fuel(year, state)
    trend = load_concentration(FIRST_YEAR, year, state)
    if fuel:
        by_fuel = by_fuel[by_fuel["fuel"] == fuel]
        trend = trend[trend["fuel"] == fuel]
    now = trend[trend["year"] == year].set_index("fuel")
    base = trend[trend["year"] == FIRST_YEAR].set_index("fuel")
    compared = [f for f in now.index if f in base.index]
    rose = [f for f in compared if now.at[f, "hhi"] > base.at[f, "hhi"]]
    fewer = [f for f in compared if now.at[f, "n_suppliers"] < base.at[f, "n_suppliers"]]

    risk = load_supply_at_risk(year, state, fuel)
    single = load_single_supplier(year, state, fuel).set_index("fuel")
    over, total_pairs = int(single["over_half"].sum()), int(single["pairs"].sum())
    top_n = min(5, len(share))
    top5 = share["share"].head(5).sum()
    lead = share.iloc[0]
    since = year > FIRST_YEAR

    reliance = (f"{over:,} of {total_pairs:,} plant-and-fuel pairs get more than half "
                "from one supplier")
    partial = " (2025: Partial: Jan–Nov, preliminary)" if year > LAST_FULL_YEAR else ""
    if since and len(compared) == 1:
        # One fuel selected: say it plainly, not "rose for 1 of 1 fuels".
        verb = "rose" if rose else "did not rise"
        charts.takeaway(f"{FUEL_NAME[compared[0]]} concentration {verb} since {FIRST_YEAR}"
                        f"{partial}, and {reliance}.")
    elif since:
        charts.takeaway(f"Concentration rose for {len(rose)} of {len(compared)} fuels since "
                        f"{FIRST_YEAR}{partial}, and {reliance}.")
    else:
        charts.takeaway(f"The top {top_n} named suppliers hold "
                        f"{charts.exact(top5, 'percent', '')}, and {reliance}.")

    # Tiles. Three against last year, named suppliers against 2015 (Issue #87).
    # 2015 has no year before it, and 2025 is partial (Jan–Nov), so, as on
    # Screen 1, their tiles show no change and say why.
    # A share's change is written "up from 41.1% in 2023", never "+1.0%": that would read as growth.
    why_none = (f"{FIRST_YEAR} is the first year of data" if year == FIRST_YEAR
                else "Partial: Jan–Nov, preliminary" if year > LAST_FULL_YEAR else None)
    # A selection with nothing to compare last year: say so, not a change from zero.
    no_prior = why_none or f"no {year - 1} figure to compare"
    top5_delta = single_delta = no_prior
    top5_arrow = single_arrow = "off"
    unattributed_tile = {"label": "Unattributed energy", "kind": "text",
                         "value": charts.fmt(unattributed["unattributed_share"] or 0, "percent"),
                         "delta": no_prior, "arrow": "off"}
    if not why_none:
        versus = f"vs {year - 1}"
        prior_share = load_supplier_share(year - 1, state, fuel)
        if not prior_share.empty:
            before = prior_share["share"].head(5).sum()
            move = "unchanged from" if top5 == before else ("up from" if top5 > before else "down from")
            top5_arrow = "off" if top5 == before else ("up" if top5 > before else "down")
            top5_delta = f"{move} {charts.exact(before, 'percent', '')} in {year - 1}"
        prior_u = load_unattributed(year - 1, state, fuel).iloc[0]["unattributed_share"]
        if pd.notna(prior_u) and pd.notna(unattributed["unattributed_share"]):
            unattributed_tile = {"label": "Unattributed energy", "kind": "percent",
                                 "value": unattributed["unattributed_share"],
                                 "was": {"value": prior_u, "when": f"in {year - 1}"}}
        prior_single = load_single_supplier(year - 1, state, fuel)
        if not prior_single.empty:
            change = over - int(prior_single["over_half"].sum())
            single_delta, single_arrow = with_sign(change, f"{abs(change):,} {versus}"), "auto"
    named = load_named_suppliers(year, state, fuel)
    named_delta, named_arrow = why_none, "off"
    if not why_none:
        then = load_named_suppliers(FIRST_YEAR, state, fuel)
        if not then:
            named_delta = f"none named in {FIRST_YEAR}"
        elif named == then:
            named_delta = f"unchanged from {then:,} in {FIRST_YEAR}"
        else:
            named_arrow = "up" if named > then else "down"
            named_delta = f"{named_arrow} from {then:,} in {FIRST_YEAR}"
    charts.kpi_row([
        {"label": f"Top-{top_n} supplier share", "kind": "text",
         "value": charts.exact(top5, "percent", ""), "delta": top5_delta, "arrow": top5_arrow},
        unattributed_tile,
        # A plant burning two fuels counts once per fuel: the tile counts pairs.
        {"label": "Plant-fuel pairs, one supplier", "kind": "text",
         "value": f"{over:,} of {total_pairs:,}", "delta": single_delta, "arrow": single_arrow},
        # A supplier of two fuels counts once.
        {"label": "Named suppliers", "kind": "text", "value": f"{named:,}",
         "delta": named_delta, "arrow": named_arrow},
    ])
    same_months_section(year, state, fuel, same_plants)

    risk = risk.assign(name=risk["fuel"].map(FUEL_NAME))
    worst = risk.loc[risk["mmbtu"].idxmax()]
    labels = [f"Top suppliers · top {top_n} hold {charts.exact(top5, 'percent', '')}"]
    if len(now):
        labels.append(f"Concentration · {concentration_tile(rose, compared, since)}")
    labels.append(f"If the largest supplier fails · {energy(worst['mmbtu'])} MMBtu")
    tabs = question_tabs(labels)

    with next(tabs):
        # Q7: who the top suppliers are. Unattributed has no supplier, so it is
        # shown on its own line and never ranked (spec M7).
        charts.headline(
            f"The top {top_n} named suppliers hold {charts.exact(top5, 'percent', '')}, led by "
            f"{lead['supplier']} ({charts.exact(lead['share'], 'percent', '')})",
            f"Share of the {energy(unattributed['named_mmbtu'])} MMBtu delivered by named "
            f"suppliers, {words}; top {min(10, len(share))} of {len(share):,} named suppliers. "
            "Names are matched ignoring case, spacing and punctuation.",
        )
        top = share.head(10)
        charts.show(charts.ranked_bar(top, "supplier", "share", kind="percent"))
        st.markdown(charts.safe(
            f"**{UNATTRIBUTED}** (no supplier named, so not ranked): "
            f"{charts.fmt(unattributed['unattributed_share'] or 0, 'percent')} of all energy, "
            f"{energy(unattributed['unattributed_mmbtu'])} of "
            f"{energy(unattributed['total_mmbtu'])} MMBtu."
        ))
        table({
            "Supplier": top["supplier"],
            "Energy (MMBtu)": [energy(v) for v in top["mmbtu"]],
            "Share of named energy": [charts.exact(v, "percent", "") for v in top["share"]],
        })
        # Review F7: the top-5 share by fuel, in one line, so the ranking
        # above reads against each fuel's own concentration.
        if len(by_fuel):
            def fuel_share(row):
                n = int(now.at[row.fuel, "n_suppliers"]) if row.fuel in now.index else 6
                few = f" (only {suppliers(n)})" if n <= 5 else ""
                return (f"{FUEL_NAME[row.fuel].lower()} "
                        f"{charts.fmt(row.top5_share, 'percent')}{few}")
            st.caption(charts.safe("Top-5 share of named energy by fuel: " + ", ".join(
                fuel_share(r) for r in by_fuel.itertuples()) + "."))

    # Q8: how concentrated each fuel is, and whether it is rising.
    if len(now):
        with next(tabs):
            concentration_section(trend, by_fuel, now, base, fewer, year, state, fuel)

    with next(tabs):
        # Q9: what is exposed if each fuel's largest supplier had a bad year.
        charts.headline(
            f"If {worst['supplier']} had a bad year, {energy(worst['mmbtu'])} MMBtu and "
            f"{charts.exact(worst['spend'], 'money', 'M')} of {worst['name'].lower()} is exposed",
            f"Each fuel's largest named supplier by MMBtu, {words}: the energy it delivered and "
            "its spend (priced deliveries). A plant relies on one supplier when one named "
            "supplier delivers more than half of that plant's named energy for the fuel; this "
            "excludes Unattributed energy. Exposure only: the data shows who delivered, not "
            "who else could have.",
        )

        def relying(f):
            if f not in single.index:
                return "–"
            return f"{int(single.at[f, 'over_half'])} of {int(single.at[f, 'pairs'])}"

        table({
            "Fuel": risk["name"],
            "Largest supplier": risk["supplier"],
            "Energy (MMBtu)": [energy(v) for v in risk["mmbtu"]],
            "Spend": [charts.exact(v, "money", "M") for v in risk["spend"]],
            "Plants relying on one supplier": [relying(f) for f in risk["fuel"]],
        })

    charts.missing_data(
        f"{UNATTRIBUTED} is {charts.fmt(unattributed['unattributed_share'] or 0, 'percent')} "
        f"of energy ({energy(unattributed['unattributed_mmbtu'])} MMBtu) and names no "
        "supplier, so it is left out of every ranking and score. Similar supplier names "
        "(a company and its subsidiaries) are not merged."
    )
    count = f" ({relying(worst['fuel'])} plants)" if worst["fuel"] in single.index else ""
    charts.change_box(
        "bring in a second supplier at plants that rely on one, starting with "
        f"{worst['name'].lower()}{count}, where "
        f"{worst['supplier']} alone delivered {energy(worst['mmbtu'])} MMBtu of "
        f"{worst['name'].lower()}."
    )


# ---------------------------------------------------------------- Screen 4


TEN_YEARS = f"{FIRST_YEAR}–{LAST_FULL_YEAR}"
FEW_DELIVERIES = 100  # a tolling price resting on fewer says how many


def millions(dollars: float) -> str:
    """Savings at the spec's precision: $2,310.5M, never rounded up to billions."""
    return charts.exact(dollars, "money", "M")


def deliveries(n: int) -> str:
    return f"{n:,} deliver" + ("y" if n == 1 else "ies")


def price_text(price, places: int = 3) -> str:
    return "–" if pd.isna(price) else f"${price:,.{places}f}"


def prices_by_kind(rows: pd.DataFrame) -> pd.DataFrame:
    """Price per MMBtu with a column for contract, spot and tolling."""
    wide = rows.pivot_table(index=["fuel", "year"], columns="kind", values="price")
    return wide.reindex(columns=["contract", "spot", "tolling"])


def tolling_cell(rows: pd.DataFrame) -> str:
    """A fuel's tolling price, saying how few deliveries it rests on when it is few."""
    if rows.empty:
        return "–"
    row = rows.iloc[0]
    if pd.isna(row["price"]):
        return f"no cost reported ({deliveries(int(row['deliveries']))})"
    n, priced = int(row["deliveries"]), int(row["priced_deliveries"])
    if priced >= FEW_DELIVERIES:
        return price_text(row["price"])
    with_cost = f", {priced:,} with a cost" if priced < n else ""
    return f"{price_text(row['price'])} ({deliveries(n)}{with_cost})"


def uncomparable(fuels, gaps: pd.Series) -> list[str]:
    """The fuels in the selection that lack a contract price or a spot price."""
    return [FUEL_NAME[f].lower() for f in fuels if f not in gaps.index]


def costlier_fuels(gaps: pd.Series, fuels) -> str:
    """Which fuels cost more on contract, named so nothing is claimed for the others."""
    more = [FUEL_NAME[f].lower() for f in sorted(gaps[gaps > 0].index)]
    if len(more) == len(fuels) == len(FUELS):
        return "all four fuels"
    return listed(more)


def cannot_compare(missing: list[str]) -> str:
    return f"; {listed(missing)} can't be compared" if missing else ""


def gap_headline(gaps: pd.Series, fuels, year, words: str) -> str:
    """What the gap bars say. gaps: contract minus spot, indexed by fuel."""
    where = f" in {words}" if words != str(year) else ""
    missing = uncomparable(fuels, gaps)
    more = int((gaps > 0).sum())
    if len(gaps) == 1:
        fuel, gap = gaps.index[0], gaps.iloc[0]
        side = "more" if gap > 0 else "less"
        text = (f"{FUEL_NAME[fuel]} cost ${abs(gap):,.3f} per MMBtu {side} on contract "
                f"than on spot in {words}")
    elif more == len(gaps) and not missing:
        gas = gaps.get("natural_gas")
        tail = "; gas by under a cent" if gas is not None and gas < 0.01 else ""
        text = f"Contract cost more than spot for every fuel{where}{tail}"
    else:
        text = (f"Contract cost more than spot for {more} of {len(gaps)} fuels that can "
                f"be compared{where}")
    return text + cannot_compare(missing)


def years_cheaper_lines(history: pd.DataFrame) -> list[str]:
    """In how many of the ten years contract (and tolling gas) was the cheaper buy."""
    wide = prices_by_kind(history)
    lines = []
    for fuel, rows in wide.groupby(level="fuel"):
        both = rows.dropna(subset=["contract", "spot"])
        if len(both):
            cheaper = int((both["contract"] < both["spot"]).sum())
            lines.append(f"{FUEL_NAME[fuel]}: contract cheaper than spot in "
                         f"{cheaper} of {len(both)} years")
        if fuel == "natural_gas":
            three = rows.dropna()
            if len(three):
                best = int(((three["tolling"] < three["contract"])
                            & (three["tolling"] < three["spot"])).sum())
                lines.append(f"Tolling gas: cheaper than both contract and spot gas in "
                             f"{best} of {len(three)} years")
    return lines


def price_section(now: pd.DataFrame, history: pd.DataFrame, year, words) -> str:
    """Screen 4, Q10: contract against spot by fuel.

    Returns the tolling-with-no-cost sentence, reused in the missing-data line.
    """
    wide = prices_by_kind(now).droplevel("year")
    gaps = (wide["contract"] - wide["spot"]).dropna().sort_values(ascending=False)
    note = (f"Contract minus spot, cost per MMBtu (volume-weighted), {words}. "
            "Contract = codes C and NC; spot = S; tolling = T. These code meanings are assumed.")
    if len(gaps):
        charts.headline(gap_headline(gaps, wide.index, year, words), note)
        bars = pd.DataFrame({
            "fuel": [FUEL_NAME[f] for f in gaps.index],
            "gap": gaps.values,
            "label": [("+" if g >= 0 else "-") + f"${abs(g):,.3f}" for g in gaps],
        })
        # Gas keeps the amber it has on Screens 1-2 (design.md, Color).
        charts.show(charts.ranked_bar(
            bars, "fuel", "gap", labels="label",
            highlight=FUEL_NAME["natural_gas"] if "natural_gas" in gaps.index else None))
    else:
        charts.headline(f"No fuel has both a contract and a spot price in {words}", note)
        charts.nothing_to_show(f"a contract-to-spot comparison in {words}")

    tolling = now[now["kind"] == "tolling"]
    table({
        "Fuel": [FUEL_NAME[f] for f in wide.index],
        "Contract": [price_text(v) for v in wide["contract"]],
        "Spot": [price_text(v) for v in wide["spot"]],
        "Tolling": [tolling_cell(tolling[tolling["fuel"] == f]) for f in wide.index],
    })
    lines = years_cheaper_lines(history)
    if lines:
        st.markdown(charts.safe(
            f"**Years contract was cheaper, {TEN_YEARS}** (the Year filter does not apply):\n\n"
            + "\n".join(f"- {line}" for line in lines)))

    ten = history[history["kind"] == "tolling"]
    total = int(ten["deliveries"].sum())
    no_cost = ""
    if total:
        share = 1 - ten["priced_deliveries"].sum() / total
        no_cost = f"{share:.1%} of tolling deliveries have no cost reported ({TEN_YEARS})"
    st.caption(charts.safe(
        "Tolling: someone else bought the fuel Meridian burned, so Meridian did not choose "
        "that price. Tolling is left out of the same-plant comparisons and the savings "
        "estimate below." + (f" {no_cost}." if no_cost else "")))
    return no_cost


def unlabelled_line(now: pd.DataFrame, year) -> tuple[int, float]:
    """Deliveries with no contract label, on their own line. Returns count and MMBtu."""
    unknown = now[now["kind"] == "unknown"]
    n = int(unknown["deliveries"].sum())
    if n:
        priced = [f"{FUEL_NAME[r.fuel].lower()} {price_text(r.price)} per MMBtu"
                  for r in unknown.itertuples() if pd.notna(r.price)]
        prices = f": {listed(priced)}" if priced else ""
        st.markdown(charts.safe(
            f"**Unknown:** {deliveries(n)} with no contract label in {year}, counted as "
            f"neither contract nor spot{prices}."))
    return n, float(unknown["mmbtu"].sum())


def plants_section(gaps: pd.DataFrame, one: pd.Series, words) -> pd.DataFrame:
    """Screen 4, Q11: plants paying more on contract. Returns the costlier ones, ranked."""
    costlier = gaps[gaps["saving"] > 0].reset_index(drop=True)
    rule = ("Same plant, fuel and year, bought both ways; counted only when spot energy is "
            "at least 10% of that plant's contract energy (the 10% rule). "
            f"{words}: contract cost more in {int(one['costlier'])} of "
            f"{int(one['comparisons'])} comparisons.")
    if not one["comparisons"]:
        charts.headline(f"No plant met the 10% rule in {words}", rule)
        charts.nothing_to_show(f"same-plant comparisons in {words}")
        return costlier
    if costlier.empty:
        charts.headline(f"No plant paid more on contract than on spot in {words}", rule)
        charts.nothing_to_show(f"plants paying more on contract in {words}")
        return costlier
    lead = costlier.iloc[0]
    n = int(one["plants"])
    charts.headline(
        f"{n} plant{'' if n == 1 else 's'} paid more on contract, led by {lead['plant_name']} "
        f"({price_text(lead['contract_price'], 2)} vs {price_text(lead['spot_price'], 2)})",
        f"{rule} Top {min(10, len(costlier))} by estimated saving, $ per MMBtu.")
    top = costlier.head(10)
    table({
        "Plant": [plant_label(r.plant_name, r.state) for r in top.itertuples()],
        "Fuel": [FUEL_NAME[f] for f in top["fuel"]],
        "Contract": [price_text(v, 2) for v in top["contract_price"]],
        "Spot": [price_text(v, 2) for v in top["spot_price"]],
        "Difference": [price_text(v, 2) for v in top["gap"]],
        "Estimated saving": [millions(v) for v in top["saving"]],
    })
    return costlier


def plant_label(name: str, state: str, extra: str = "") -> str:
    """"Welsh (TX)", without repeating a state the plant's name already carries."""
    name = name.removesuffix(f" ({state})")
    return f"{name} ({state}{extra})"


# Wording rests on a fuel's swings only with this many year-over-year changes
# (of nine) on both sides; spot within 5% of contract reads as "about the same".
MIN_CHANGES = 5
SAME_SWING = 1.05


def swing_table(swings: pd.DataFrame) -> pd.DataFrame:
    """One row per fuel: contract and spot swing, and the changes each rests on."""
    wide = swings.pivot_table(index="fuel", columns="kind", values=["swing", "changes"],
                              dropna=False)
    out = pd.DataFrame(index=wide.index)
    for kind in ("contract", "spot"):
        for value, column in (("swing", kind), ("changes", f"{kind}_changes")):
            out[column] = wide[(value, kind)] if (value, kind) in wide else float("nan")
    return out.fillna({"contract_changes": 0, "spot_changes": 0})


def swing_pair(swings: pd.DataFrame, fuel: str):
    """A fuel's (contract, spot) yearly price swing, or None without both."""
    if fuel not in swings.index:
        return None
    contract, spot = swings.at[fuel, "contract"], swings.at[fuel, "spot"]
    return None if pd.isna(contract) or pd.isna(spot) else (contract, spot)


def fewest_changes(swings: pd.DataFrame, fuel: str) -> int:
    return int(swings.loc[fuel, ["contract_changes", "spot_changes"]].min())


def reliable_fuels(swings: pd.DataFrame) -> list[str]:
    """Fuels with both swings and enough yearly changes to say something about them."""
    return [f for f in swings.index
            if swing_pair(swings, f) and fewest_changes(swings, f) >= MIN_CHANGES]


def lead_swing_fuel(swings: pd.DataFrame) -> str | None:
    """The one fuel the headline, caption and advice name: spot swings furthest beyond contract."""
    ratios = {f: swings.at[f, "spot"] / swings.at[f, "contract"]
              for f in reliable_fuels(swings) if swings.at[f, "contract"] > 0}
    clear = {f: r for f, r in ratios.items() if r >= SAME_SWING}
    return max(clear, key=clear.get) if clear else None


def swing_verdict(swings: pd.DataFrame) -> str:
    """What to say when no fuel with enough history swings clearly more on spot."""
    fuels = reliable_fuels(swings)
    if not fuels:
        return "too few yearly changes to compare contract and spot swings"
    if len(fuels) > 1:
        return "no fuel swings clearly more on spot than on contract"
    contract, spot = swing_pair(swings, fuels[0])
    name = FUEL_NAME[fuels[0]].lower()
    if spot * SAME_SWING > contract:
        return f"spot and contract {name} swung about the same"
    return f"spot {name} swung less than contract"


def savings_section(costlier, one, ten, swings, words, ten_words) -> None:
    """Screen 4, Q12: what buying at spot would have saved, and what it would risk."""
    lead = lead_swing_fuel(swings)
    if lead:
        contract, spot = swing_pair(swings, lead)
        swing_words = (f"spot {FUEL_NAME[lead].lower()} swings {spot / contract:.1f} "
                       "times as much as contract")
    else:
        swing_words = swing_verdict(swings)
    saving = (f"{millions(one['saving'])} estimated saving" if one["comparisons"]
              else "No saving can be estimated")
    history = (f"Over {ten_words}, the same method gives {millions(ten['saving'])} across "
               f"{int(ten['costlier']):,} comparisons where contract cost more (of "
               f"{int(ten['comparisons']):,})." if ten["comparisons"]
               else f"No plant met the 10% rule in {ten_words}.")
    charts.headline(
        f"{saving}; {swing_words}",
        f"Saving: each costlier plant's contract energy bought at its own spot price, {words}. "
        f"{history} Swing: standard deviation of the year-over-year % change in price, "
        f"{ten_words}.")
    if len(costlier):
        bars = costlier.head(10).copy()
        bars["label"] = [plant_label(r.plant_name, r.state, f", {FUEL_SHORT[r.fuel]}")
                         for r in bars.itertuples()]
        charts.show(charts.ranked_bar(bars, "label", "saving", kind="money"))
    if swings.empty:
        charts.nothing_to_show(f"price swings in {ten_words}")
        return

    def swing(fuel, kind):
        value, n = swings.at[fuel, kind], int(swings.at[fuel, f"{kind}_changes"])
        if pd.isna(value):
            return "–"
        thin = f" ({n} yearly changes)" if n < MIN_CHANGES else ""
        return charts.fmt(value, "percent") + thin

    table({
        "Fuel": [FUEL_NAME[f] for f in swings.index],
        "Contract swing": [swing(f, "contract") for f in swings.index],
        "Spot swing": [swing(f, "spot") for f in swings.index],
    })
    rule = (f"A fuel needs at least {MIN_CHANGES} yearly changes on both sides to drive "
            "this wording.")
    if lead:
        contract, spot = swing_pair(swings, lead)
        name = FUEL_NAME[lead].lower()
        which = f", most clearly for {name}" if len(reliable_fuels(swings)) > 1 else f" for {name}"
        st.caption(charts.safe(
            f"Spot carries price risk{which}: its price swung {spot:.1%} a year against "
            f"{contract:.1%} on contract ({ten_words}). {rule}"))
    else:
        verdict = swing_verdict(swings)
        st.caption(charts.safe(
            f"{verdict[0].upper()}{verdict[1:]} ({ten_words}). {rule} Spot still carries "
            "price risk: past swings do not remove it."))


def contract_change(costlier, one, swings, words, ten_words) -> str:
    """The change box: which contracts to act on, what it would save, and spot's price risk."""
    if not one["comparisons"]:
        action = f"no switch to recommend yet: no plant met the 10% rule in {words}"
    elif costlier.empty:
        action = f"no switch to spot on this evidence: no plant paid more on contract in {words}"
    else:
        top = costlier.head(5)
        fuels = sorted(top["fuel"].unique(), key=lambda f: f != "coal")  # coal first
        groups = []
        for f in fuels:
            # Each plant carries its own saving, so the box does not lean on the
            # Plants tab, which is closed when the screen loads (Issue #86).
            each = top[top["fuel"] == f].groupby("plant_name", sort=False)["saving"].sum()
            names = [f"{name} ({millions(saving)})" for name, saving in each.items()]
            plural = "s" if len(names) > 1 else ""
            groups.append(f"the {FUEL_NAME[f].lower()} contract{plural} at {listed(names)}")
        action = (f"renegotiate {' and '.join(groups)}; together they are "
                  f"{millions(top['saving'].sum())} of the {millions(one['saving'])} "
                  f"estimated saving on {words} prices")
    lead = lead_swing_fuel(swings)
    if lead:
        contract, spot = swing_pair(swings, lead)
        name = FUEL_NAME[lead].lower()
        risk = (f"keep a contract base for {name} rather than moving it all to spot, because "
                f"spot carries price risk: {name}'s spot price swung {spot:.1%} a year "
                f"against {contract:.1%} on contract ({ten_words})")
    else:
        risk = "weigh spot's price risk before moving any volume"
    return f"{action}; {risk}."


def contract_takeaway(now: pd.DataFrame, one: pd.Series, words: str) -> str:
    """The screen's opening sentence: who was cheaper, and what spot would have saved."""
    wide = prices_by_kind(now).droplevel("year")
    gaps = (wide["contract"] - wide["spot"]).dropna()
    missing = uncomparable(wide.index, gaps)
    more = int((gaps > 0).sum())
    if len(gaps) == 0:
        first = f"No fuel can be compared on contract and spot in {words}"
    elif len(gaps) == 1:
        side = "more" if more else "less"
        first = (f"Contract {FUEL_NAME[gaps.index[0]].lower()} cost {side} than spot "
                 f"in {words}")
    elif more:
        first = f"Contract cost more than spot for {costlier_fuels(gaps, wide.index)} in {words}"
    else:
        first = f"Contract cost no more than spot for any fuel compared in {words}"
    if len(gaps):
        first += cannot_compare(missing)
    plants = int(one["plants"])
    if not one["comparisons"]:
        second = "no plant met the 10% rule, so no saving can be estimated"
    elif plants:
        whose = "1 plant's" if plants == 1 else f"{plants} plants'"
        second = (f"buying {whose} contract volumes at spot would have saved about "
                  f"{millions(one['saving'])}")
    else:
        second = "no plant's own prices show a saving from buying at spot"
    return f"{first}; {second}."


def contract_tiles(year, state, fuel, one, ten, swings) -> None:
    """Screen 4's four headline numbers."""
    # Tiles. Each against a comparison; 2025 is partial, so it shows none against 2024.
    # Only a change gets an arrow; the other comparisons are plain text.
    count_delta = saving_delta = None
    saving_arrow = "off"
    if FIRST_YEAR < year <= LAST_FULL_YEAR:
        prior = load_estimated_saving(year - 1, year - 1, state, fuel).iloc[0]
        count_delta = f"{int(prior['costlier'])} of {int(prior['comparisons'])} in {year - 1}"
        if one["comparisons"] and prior["comparisons"]:
            change = one["saving"] - prior["saving"]
            saving_delta = with_sign(change, f"{millions(abs(change))} vs {year - 1}")
            saving_arrow = "auto"
    elif year > LAST_FULL_YEAR:
        count_delta = saving_delta = "Partial: Jan–Nov, preliminary"
    if not one["comparisons"]:
        saving_delta = "No plant met the 10% rule"
    years = LAST_FULL_YEAR - FIRST_YEAR + 1
    swing_fuel = fuel or "coal"
    pair = swing_pair(swings, swing_fuel)
    versus = None
    if pair:
        versus = f"vs {pair[0]:.1%} on contract"
        if fewest_changes(swings, swing_fuel) < MIN_CHANGES:
            versus += f" (only {fewest_changes(swings, swing_fuel)} yearly changes)"
    charts.kpi_row([
        {"label": "Contract costlier (comparisons)", "kind": "text", "arrow": "off",
         "value": f"{int(one['costlier'])} of {int(one['comparisons'])}", "delta": count_delta},
        {"label": f"Estimated saving, {year}", "kind": "text", "arrow": saving_arrow,
         "value": millions(one["saving"]) if one["comparisons"] else "–",
         "delta": saving_delta},
        {"label": f"Estimated saving, {TEN_YEARS}", "kind": "text", "arrow": "off",
         "value": millions(ten["saving"]) if ten["comparisons"] else "–",
         "delta": f"{millions(ten['saving'] / years)} a year on average"
                  if ten["comparisons"] else "No plant met the 10% rule"},
        {"label": f"{FUEL_NAME[swing_fuel]} spot price swing", "kind": "text", "arrow": "off",
         "value": f"{pair[1]:.1%}" if pair else "–", "delta": versus},
    ])


def screen_contract() -> None:
    year, state, fuel, words = year_state_fuel("s4")
    same_plants = same_plants_switch("s4", year)
    history = load_contract_vs_spot(FIRST_YEAR, LAST_FULL_YEAR, state)
    now = load_contract_vs_spot(year, year, state)
    if fuel:
        history = history[history["fuel"] == fuel]
        now = now[now["fuel"] == fuel]
    if now.empty:
        charts.nothing_to_show(words)
        return
    gaps = load_plant_gaps(year, state, fuel)
    one = load_estimated_saving(year, year, state, fuel).iloc[0]
    ten = load_estimated_saving(FIRST_YEAR, LAST_FULL_YEAR, state, fuel).iloc[0]
    swings = load_price_swing(FIRST_YEAR, LAST_FULL_YEAR, state)
    if fuel:
        swings = swings[swings["fuel"] == fuel]
    swings = swing_table(swings)
    # Built from the filters, not cut out of `words`: the 2025 label has commas of its own.
    ten_words = ", ".join(filter(None, [TEN_YEARS, state,
                                        FUEL_NAME[fuel].lower() if fuel else None]))

    charts.takeaway(contract_takeaway(now, one, words))
    contract_tiles(year, state, fuel, one, ten, swings)
    same_months_section(year, state, fuel, same_plants)

    wide = prices_by_kind(now).droplevel("year")
    fuel_gaps = (wide["contract"] - wide["spot"]).dropna()
    dearer = int((fuel_gaps > 0).sum())
    n_costlier = int((gaps["saving"] > 0).sum()) if one["comparisons"] else 0
    tabs = question_tabs([
        "Contract vs spot · " + (f"contract dearer for {dearer} of {len(fuel_gaps)} fuels"
                                 if len(fuel_gaps) else "no comparison"),
        f"Plants paying more on contract · {n_costlier}",
        "Saving at spot · " + (millions(one["saving"]) if one["comparisons"] else "none estimated"),
    ])
    with next(tabs):
        tolling_no_cost = price_section(now, history, year, words)
        unlabelled, unlabelled_mmbtu = unlabelled_line(now, year)
    with next(tabs):
        costlier = plants_section(gaps, one, words)
    with next(tabs):
        savings_section(costlier, one, ten, swings, words, ten_words)

    tiles = load_spend_tiles(year, state, fuel).iloc[0]
    missing = [
        f"{energy(tiles['unpriced_mmbtu'])} MMBtu "
        f"({charts.fmt(tiles['unpriced_share'] or 0, 'percent')} of energy) has no cost "
        "reported, so prices and the saving leave it out",
        f"{deliveries(unlabelled)} ({energy(unlabelled_mmbtu)} MMBtu) with no contract label",
    ]
    if tolling_no_cost:
        missing.append(tolling_no_cost)
    charts.missing_data(f"In {words}: " + "; ".join(missing) + ".")
    charts.change_box(contract_change(costlier, one, swings, words, ten_words))


# ---------------------------------------------------------------- Screen 5

# Customer class filter: the name a viewer sees -> retail_sales.customer_class.
CLASSES = {"All": None, "Residential": "residential",
           "Commercial": "commercial", "Industrial": "industrial"}
NUMBER_WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
FUEL_LINE, PRICE_LINE = "Fuel cost", "Customer price"


def per_mwh(value) -> str:
    """A customer price per MWh to the cent: "$124.58"."""
    return f"${float(value):,.2f}"


def percent_change(end, start) -> str:
    return f"{float(end) / float(start) - 1:+.1%}"


def index_line(value) -> str:
    return charts.fmt(value, "index")


def score(value) -> str:
    return charts.fmt(value, "score")


def up_or_down(index: float) -> str:
    """An index (start year = 100) as a change in words: "up 21.4%"."""
    return f"{'up' if index >= 100 else 'down'} {abs(index - 100):.1f}%"


def ordinal(n: int) -> str:
    """1st, 2nd, 3rd, 20th."""
    end = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{end}"


def marked(name: str, chosen: str | None) -> str:
    """A table's state, marked when it is the one chosen in the sidebar."""
    return f"{name} ◀ selected" if name == chosen else name


def rose_or_fell(change: float) -> str:
    return "rose" if change >= 0 else "fell"


def fall_rate(falls: pd.DataFrame, state: str | None) -> tuple[int, int, float | None]:
    """Years customer price also fell, years fuel cost fell, and their ratio (None if
    fuel cost never fell), for one state or for all states added up."""
    if state:
        falls = falls[falls["state"] == state]
    fell, both = int(falls["fuel_falls"].sum()), int(falls["both_fall"].sum())
    return both, fell, (both / fell if fell else None)


def screen_fuel_vs_price() -> None:
    start = int(st.sidebar.selectbox("Start year", TREND_YEARS, index=0, key="s5_start"))
    end = int(st.sidebar.selectbox("End year", TREND_YEARS, index=len(TREND_YEARS) - 1,
                                   key="s5_end"))
    choice = st.sidebar.selectbox("State", ["All"] + load_states(), key="s5_state")
    class_choice = st.sidebar.selectbox("Customer class", list(CLASSES), key="s5_class")
    state = None if choice == "All" else choice
    cls = CLASSES[class_choice]
    if start >= end:
        st.info("Pick an end year after the start year to see how fuel cost and prices moved.")
        # No range to describe, so the missing states are listed for all the years offered.
        first, last = int(TREND_YEARS[0]), int(TREND_YEARS[-1])
        nothing_compared_note(
            set(load_customer_price(first, last, cls, False)["state"]),
            set(load_co_movement(first, last, cls)["state"]),
            load_indexed_change(first, last, cls, False),
            first, last, state, drawn=False)
        return

    by_state = load_indexed_change(start, end, cls, False)
    scores = load_co_movement(start, end, cls)
    falls = load_fall_together(start, end, cls)
    customer_states = set(load_customer_price(start, end, cls, False)["state"])
    def in_words(where):
        return f"{start}–{end}, {where}" + (
            f", {class_choice.lower()} customers" if cls else ", all customer classes")
    filters = in_words(state or "all states")

    def left_out():
        nothing_compared_note(customer_states, set(scores["state"]), by_state, start, end, state)

    def rest_of_screen():
        """For a state with nothing to compare: the sections that cover all states
        still show, and the screen still ends with its change box (AC-42)."""
        scored = scores.dropna(subset=["correlation"])
        move_together(scored, scores, start, end, in_words("all states"), state)
        fall_together_section(falls, start, end, in_words("all states"), state)
        charts.missing_data(fuel_price_left_out(
            customer_states, set(scores["state"]), by_state, start, end, state))
        charts.change_box(no_comparison_change(state, fall_rate(falls, None)[2], len(scored),
                                               len(customer_states)))

    # The two lines: one state's index, or the middle state's in each year.
    if state:
        rows = by_state[by_state["state"] == state].set_index("year")
        if rows.empty:
            charts.nothing_to_show(f"{state}: it lacks fuel cost or customer price "
                                   f"in some year {start}–{end}")
            rest_of_screen()
            return
        if rows["fuel_cost"][start] == 0:  # no starting point: an index would divide by $0
            when = (f"every year {start}–{end}" if (rows["fuel_cost"] == 0).all()
                    else str(start))
            another = "" if (rows["fuel_cost"] == 0).all() else " or start year"
            st.info(charts.safe(
                f"{state}'s fuel cost is recorded as $0 in {when}, so it cannot be "
                f"compared with customer price. Choose another state{another}."))
            rest_of_screen()
            return
        lines = rows[["fuel_index", "price_index"]]
        fuel_start, fuel_end = rows["fuel_cost"][start], rows["fuel_cost"][end]
        price_start, price_end = rows["customer_price"][start], rows["customer_price"][end]
        whose = state
    else:
        if by_state.empty:
            charts.nothing_to_show(filters)
            left_out()
            return
        lines = by_state.groupby("year")[["fuel_index", "price_index"]].median()
        nation = load_indexed_change(start, end, cls, True).set_index("year")
        fuel_start, fuel_end = nation["fuel_cost"][start], nation["fuel_cost"][end]
        prices = load_customer_price(start, end, cls, True).set_index("year")["price"]
        price_start, price_end = prices[start], prices[end]
        whose = f"the middle state of the {by_state['state'].nunique()}"
    fuel_idx, price_idx = lines["fuel_index"][end], lines["price_index"][end]

    scored = scores.dropna(subset=["correlation"])
    together = int((scored["correlation"] > 0).sum())
    both, fell, rate = fall_rate(falls, state)

    # The takeaway.
    price_pct, fuel_pct = percent_change(price_end, price_start), percent_change(fuel_end, fuel_start)
    # A team rule of thumb, not from spec.md: a gap of more than 5 points in the
    # two changes since the start year reads as "moved apart".
    gap = abs((price_end / price_start) - (fuel_end / fuel_start))
    apart = "have moved apart" if gap > 0.05 else "have moved roughly in step"
    # With no state chosen, the takeaway, caption and tiles are national figures and the
    # chart is the middle state's: each says whose it is (AC-32, review F5).
    lead = f"Customer prices in {state}" if state else "Nationally, customer prices"
    charts.takeaway(
        f"{lead} {rose_or_fell(price_end - price_start)} {price_pct.lstrip('+-')} "
        f"since {start} while fuel cost {rose_or_fell(fuel_end - fuel_start)} "
        f"{fuel_pct.lstrip('+-')}; the two {apart} (association only).")
    st.caption(charts.safe(
        f"{'Average' if state else 'National average'} customer price went from "
        f"{per_mwh(price_start)} to {per_mwh(price_end)} "
        f"per MWh ({price_pct}); blended fuel cost from {per_mmbtu(fuel_start)} to "
        f"{per_mmbtu(fuel_end)} per MMBtu ({fuel_pct}). {filters}. These show that the two "
        "move together or apart, not that one causes the other: association only."))

    # The change leads each price tile's comparison line, so its arrow points the way
    # the price moved; count tiles carry their comparison in the label (no arrow).
    average = f" ({state})" if state else " (national average)"
    tiles = [
        {"label": f"Customer price per MWh{average}", "value": per_mwh(price_end),
         "kind": "text", "delta": f"{price_pct} vs {per_mwh(price_start)} in {start}"},
        {"label": f"Fuel cost per MMBtu{average}", "value": per_mmbtu(fuel_end),
         "kind": "text", "delta": f"{fuel_pct} vs {per_mmbtu(fuel_start)} in {start}"},
    ]
    # The fall-together rate is one state's, or all states' years pooled: say which.
    # Its comparison is how often customer price fell when fuel cost rose (Issue #87).
    pooled = state or "all states"
    if rate is not None:
        mine_falls = falls[falls["state"] == state] if state else falls
        rises = int(mine_falls["fuel_rises"].sum())
        anyway = int(mine_falls["price_falls_on_rise"].sum())
        versus = (f"vs {percent(anyway / rises)} when fuel cost rose ({anyway} of {rises})"
                  if rises else "fuel cost never rose: nothing to compare")
        tiles.append({"label": f"Fell together, {pooled} ({both} of {fell} fuel-cost falls)",
                      "value": percent(rate), "kind": "text", "delta": versus, "arrow": "off"})
    # A chosen state's score is set against the middle scored state's. With no state
    # chosen, "33 of 46 states move together" has no fair comparison, so it has no
    # tile: its count leads the Move together tab's label (Issue #87).
    if state:
        mine = scored[scored["state"] == state]["correlation"]
        if len(mine):
            middle = scored["correlation"].median()
            tiles.append({"label": "Move-together score (-1 to 1)",
                          "value": score(mine.iloc[0]), "kind": "text",
                          "delta": f"vs {score(middle)} for the middle scored state of "
                                   f"{len(scored)}", "arrow": "off"})
    charts.kpi_row(tiles)

    labels = [f"Price vs fuel cost · {state or 'national'} price {price_pct}, fuel {fuel_pct}",
              "Move together" + (f" · {together} of {len(scored)} states" if len(scored) else "")]
    labels.append("Fall together" + (f" · {pooled} {percent(rate)}" if rate is not None else ""))
    tabs = question_tabs(labels)
    with next(tabs):
        index_chart(lines, fuel_idx, price_idx, state, whose, start, filters)
    # The ranking and the fall-together table compare all states; a chosen state is marked.
    with next(tabs):
        move_together(scored, scores, start, end, in_words("all states"), state)
    with next(tabs):
        fall_together_section(falls, start, end, in_words("all states"), state)

    charts.missing_data(fuel_price_left_out(customer_states, set(scores["state"]),
                                            by_state, start, end, state))
    charts.change_box(fuel_price_change(price_end / price_start, fuel_end / fuel_start,
                                        price_idx, fuel_idx, rate, whose, start, state))


def fuel_price_left_out(customer_states, fuel_states, by_state, start, end, state,
                        drawn=True) -> str:
    """Screen 5's missing-data line: the states the lines and scores leave out, and why.

    by_state: load_indexed_change's rows by state. drawn: False when the selection
    draws no lines, scores or rates.
    """
    complete = set(by_state["state"])
    zero = by_state[by_state["fuel_cost"] == 0]
    no_fuel = sorted(customer_states - fuel_states)
    incomplete = sorted((customer_states & fuel_states) - complete)
    revenue = load_revenue_left_out(end, state)
    parts = []
    if no_fuel:
        parts.append(f"{listed(no_fuel)} {'has' if len(no_fuel) == 1 else 'have'} customer "
                     "data but no fuel data")
    if incomplete:
        parts.append(f"{listed(incomplete)} {'lacks' if len(incomplete) == 1 else 'lack'} "
                     f"fuel cost or customer price in some year {start}–{end}")
    if drawn:
        parts.append("these are left out of the lines, scores and rates")
    for name, rows in zero[zero["state"].isin(zero.loc[zero["year"] == start, "state"])
                           ].groupby("state"):
        when = f"every year {start}–{end}" if len(rows) == end - start + 1 else str(start)
        parts.append(f"{name}'s fuel cost is recorded as $0 in {when}, so it has no fuel-cost "
                     "line, although it is counted among the states with both measures")
    if revenue["known"] and revenue["share"] > 0:
        parts.append(f"customer prices use bundled service only, leaving out about "
                     f"{percent(revenue['share'])} of all customer revenue in {end}")
    parts.append("no 2025, because customer data ends in 2024")
    return "; ".join(parts) + "."


def nothing_compared_note(customer_states, fuel_states, by_state, start, end, state,
                          drawn=True) -> None:
    """The missing-data line on its own, for a selection with nothing to draw."""
    years = "" if drawn else f"listed for {start}–{end}: "
    charts.missing_data(
        years + fuel_price_left_out(customer_states, fuel_states, by_state, start, end, state,
                                    drawn)
        + " Any comparison of fuel cost and customer price is association only.")


def no_comparison_change(state, rate, scored, customer_states) -> str:
    """The change box for a state with nothing to compare, citing the all-state figures."""
    if rate is not None:
        seen = (f"across all states, when fuel cost fell, customer prices also fell "
                f"{percent(rate)} of the time")
    else:
        seen = f"only {scored} of {customer_states} states can be scored for these years"
    return (f"don't draw a conclusion about fuel cost and prices in {state}, which can't be "
            f"compared here; {seen} (association only).")


def fuel_price_change(price_ratio, fuel_ratio, price_idx, fuel_idx, rate, whose, start,
                      state) -> str:
    """Screen 5's "What we'd change & why", built from the figures shown above it.

    It leads with the takeaway's figures (end over start, national or the chosen
    state's); with no state chosen it adds the middle state's, labelled as such.
    The advice follows the lead figures: when customer prices outran fuel cost, fuel
    is not the explanation; when fuel cost rose as much or more, it may be part
    of it (association only).
    """
    # The lead figures as indexes (start year = 100), so up_or_down words them too.
    price_lead, fuel_lead = float(price_ratio) * 100, float(fuel_ratio) * 100
    where = f"in {state}" if state else "nationally"
    changes = (f"{where}, customer prices are {up_or_down(price_lead)} since {start} "
               f"while fuel cost is {up_or_down(fuel_lead)}")
    if not state:
        changes += (f" ({whose}: customer prices {up_or_down(price_idx)}, fuel cost "
                    f"{up_or_down(fuel_idx)})")
    falls = ""
    if rate is not None:
        only = "only " if rate < 0.5 else ""
        when = f"when {state}'s fuel cost fell" if state else "across all states, when fuel cost fell"
        falls = f", and {when}, customer prices fell {only}{percent(rate)} of the time"
    # The advice follows the lead (national or chosen-state) figures only; the middle
    # state's are shown alongside for context, even in the rare case they point the other way.
    if price_lead > fuel_lead:
        return f"don't point to fuel when explaining price rises: {changes}{falls}."
    return (f"fuel cost may explain part of the price change here, but check other costs "
            f"before saying so (association only): {changes}{falls}.")


def index_chart(lines, fuel_idx, price_idx, state, whose, start, filters) -> None:
    """Q13: fuel cost and customer price as an index, start year = 100."""
    median = "" if state else (" with both measures in every year (the middle state is "
                               "the median, taken year by year)")
    charts.headline(
        f"In {whose}, the customer price index reached {index_line(price_idx)} against "
        f"{index_line(fuel_idx)} for fuel cost",
        f"Index, {start} = 100, for {whose}{median}. {filters}.")
    long = (lines.rename(columns={"fuel_index": FUEL_LINE, "price_index": PRICE_LINE})
            .reset_index().melt(id_vars="year", var_name="line", value_name="index"))
    charts.show(charts.trend_line(long, "year", "index", kind="index", series="line",
                                  highlight=PRICE_LINE))


def move_together(scored, scores, start, end, filters, state=None) -> None:
    """Q14: the states whose fuel cost and customer price move most and least together."""
    changes = end - start
    many = NUMBER_WORDS[changes] if changes < len(NUMBER_WORDS) else str(changes)
    ranked = scored.sort_values("correlation", ascending=False)
    if ranked.empty:
        charts.headline(
            "No state can be scored for these years",
            f"Correlation of yearly changes in fuel cost and customer price, {filters}: "
            f"{many} yearly change{'' if changes == 1 else 's'} per state. A score needs "
            "at least three yearly changes (four years or more).")
        return
    top, bottom = list(ranked["state"][:3]), list(ranked["state"][::-1][:3])
    charts.headline(
        f"{listed(top)} move together most; {listed(bottom)} least",
        f"Correlation of yearly changes in fuel cost and customer price, {filters} "
        f"(indicative: {many} yearly changes per state). 1 means they always move together, "
        "-1 always opposite.")
    corr = scored["correlation"]
    st.markdown(
        f"{int((corr > 0).sum())} of {len(scored)} states move together (a positive score); "
        f"{int((corr >= 0.5).sum())} score 0.5 or higher; {int((corr < 0).sum())} have a "
        "negative score (they tend to move in opposite directions).")
    if state in set(ranked["state"]):
        place = list(ranked["state"]).index(state) + 1
        mine = ranked.loc[ranked["state"] == state, "correlation"].iloc[0]
        st.markdown(f"**{state} scores {score(mine)}, {ordinal(place)} of {len(ranked)} "
                    "states.**")
    elif state:
        st.markdown(f"**{state} can't be scored** for these years.")
    written = scored.assign(label=[score(v) for v in scored["correlation"]])
    left, right = st.columns(2)
    with left:
        st.caption("Move together most")
        charts.show(charts.ranked_bar(written, "state", "correlation", kind="score",
                                      top=5, labels="label", highlight=state))
    with right:
        st.caption("Move together least")
        charts.show(charts.ranked_bar(written, "state", "correlation", kind="score",
                                      top=5, labels="label", highlight=state, smallest=True))
    with st.expander(f"All {len(scored)} scored states"):
        table({"State": [marked(s, state) for s in ranked["state"]],
               "Score": [score(v) for v in ranked["correlation"]],
               "Yearly changes": ranked["changes"]})
    unscored = sorted(scores.loc[scores["correlation"].isna(), "state"])
    if unscored:
        st.caption(f"Can't be scored (a year of fuel cost or customer price missing, or no "
                   f"change to compare): {listed(unscored)}.")


def fall_together_section(falls, start, end, filters, state=None) -> None:
    """Q15: when fuel cost fell, did customer price fall too? By state."""
    both, fell, rate = fall_rate(falls, None)
    if rate is None:
        return
    lower = falls[falls["fuel_lower"]]
    higher = int(lower["price_higher"].sum())
    charts.headline(
        f"When fuel cost fell, customer price also fell {percent(rate)} of the time",
        f"In {both} of {fell} state-years where fuel cost fell, customer price also fell "
        f"({percent(rate)}), {filters}. Customer price was higher in {end} than {start} in "
        f"{higher} of the {len(lower)} states whose fuel cost was lower.")
    if state:
        own_both, own_fell, own_rate = fall_rate(falls, state)
        st.markdown(f"**In {state}, customer price also fell in {own_both} of {own_fell} "
                    f"years fuel cost fell ({percent(own_rate)}).**" if own_rate is not None
                    else f"**{state}: fuel cost never fell in these years, or it isn't "
                    "in the table.**")
    rows = falls.sort_values(["rate", "state"], ascending=[False, True])
    table({
        "State": [marked(s, state) for s in rows["state"]],
        "Years fuel cost fell": rows["fuel_falls"],
        "Customer price also fell": rows["both_fall"],
        "Fall-together rate": ["—" if pd.isna(v) else percent(v) for v in rows["rate"]],
        f"Fuel cost, {end} vs {start}": ["lower" if v else "higher or same"
                                         for v in rows["fuel_lower"]],
        f"Customer price, {end} vs {start}": ["higher" if v else "lower or same"
                                              for v in rows["price_higher"]],
    })


# ---------------------------------------------------------------- Screen 6


def dollars(value: float, unit: str = "") -> str:
    """A tie-out amount: billions to three decimals, millions to one, else whole dollars.

    `unit` "M" keeps an amount of a billion or more in millions ($2,769.2M).
    """
    if abs(value) >= 1e6:
        return charts.exact(value, "money", unit or ("B" if abs(value) >= 1e9 else "M"))
    return f"{'-' if value <= -0.5 else ''}${abs(value):,.0f}"


def cost_unknown(row: pd.Series) -> bool:
    """True when there are deliveries and none reports a cost: the spend is not $0."""
    return bool(row["deliveries"] > 0 and row["priced"] == 0)


def no_cost_note(n: int) -> str:
    return f"{deliveries(n)} {'has' if n == 1 else 'have'} no cost reported"


def line_amount(line: pd.Series) -> str:
    """A bridge line's amount, saying how many of its deliveries it can't cover."""
    if cost_unknown(line):
        return metrics.CANNOT_BE_KNOWN
    missing = int(line["deliveries"] - line["priced"])
    return dollars(line["amount"]) + (f" ({no_cost_note(missing)})" if missing else "")


def in_total_words(key: str, line: pd.Series) -> str:
    """Whether a bridge line's amount is already inside the dashboard total."""
    if not line["in_total"]:
        return ("No: kept out of full-year totals" if key == "part_year_2025"
                else "No: would add to the total")
    return "No amount: no cost reported" if cost_unknown(line) else "Yes, already in the total"


def energy_words(mmbtu: float) -> str:
    """Energy in millions or billions, or the whole number when that would round to nothing."""
    return energy(mmbtu) if mmbtu >= 1e5 else f"{mmbtu:,.0f}"


def bridge_section(lines: pd.DataFrame, estimate: str, words: str) -> None:
    """Q17: what could explain a difference from Finance's figure."""
    unpriced = lines.loc["unpriced", "deliveries"]
    charts.headline(
        f"Unpriced deliveries would add about {estimate} (estimate) to the total" if unpriced
        else "Every delivery in this selection reports a cost",
        f"Known reasons the dashboard total could differ from Finance's, {words}. "
        f"The {metrics.PARTIAL_YEAR} line is always January to November {metrics.PARTIAL_YEAR}. "
        "Lines can overlap, so don't add them together.")
    amounts = {key: line_amount(line) for key, line in lines.iterrows()}
    amounts["unpriced"] = f"about {estimate} (estimate)"
    table({
        "Bridge line": lines["label"].tolist(),
        "Deliveries": [f"{n:,}" for n in lines["deliveries"]],
        "Energy (MMBtu)": [energy_words(v) for v in lines["mmbtu"]],
        "Amount": [amounts[key] for key in lines.index],
        "In the dashboard total?": [in_total_words(key, line) for key, line in lines.iterrows()],
    })
    st.caption("Tolling agreements are included in total spend and shown as a third group in "
               "the fuel-level contract-vs-spot comparison (screen 4), but stay outside the "
               "same-plant comparisons.")


def share_words(share: float) -> str:
    """A share that never rounds a real gap to 0.0%, or a near-total one to 100.0%."""
    if 0 < share < 0.0005:
        return "under 0.1%"
    if 0.9995 <= share < 1 - 1e-9:
        return "over 99.9%"
    return percent(share)


def unpriced_headline(gaps: pd.DataFrame) -> str:
    """The most unpriced fuel (or the wholly unpriced ones), and a ceiling for the others."""
    rows = gaps[gaps.index.str.startswith("unpriced_") & gaps["known"]]
    if rows.empty:
        return "The unpriced share by fuel cannot be known for this selection"
    rows = rows.sort_values("share", ascending=False)
    if rows["share"].iloc[0] == 0:
        return "No energy in this selection lacks a cost"
    names = [FUEL_NAME[key.removeprefix("unpriced_")] for key in rows.index]
    full = int((rows["share"] >= 1 - 1e-9).sum())
    if full:
        named = listed(names[:1] + [name.lower() for name in names[1:full]])
        lead = f"{named} {'is' if full == 1 else 'are'} 100% unpriced"
    else:
        lead = f"{names[0]} is {share_words(rows['share'].iloc[0])} unpriced"
    others = rows["share"].iloc[max(full, 1):]
    if others.empty:
        return lead
    return f"{lead}; every other fuel is under {min(int(others.iloc[0] * 100) + 1, 100)}%"


def gap_amount(key: str, gap: pd.Series, unattributed: pd.Series) -> str:
    """One limitations line's figure in words, or "cannot be known".

    `unattributed` is that supplier's bridge line, for its deliveries with no cost.
    """
    if not gap["known"]:
        return metrics.CANNOT_BE_KNOWN
    if key == "customer_revenue":
        return (f"about {percent(gap['share'])} of customer revenue "
                f"({charts.fmt(gap['amount'], 'money')} of {charts.fmt(gap['total'], 'money')})")
    share = f"{share_words(gap['share'])} of energy"
    if key != "unattributed":
        return f"{share} ({energy_words(gap['mmbtu'])} MMBtu)"
    if pd.isna(gap["amount"]):
        return f"{share}; {gap['note']}"
    missing = int(unattributed["deliveries"] - unattributed["priced"])
    note = (f"; {deliveries(missing)} ({energy_words(gap['unpriced_mmbtu'])} MMBtu) "
            f"{'has' if missing == 1 else 'have'} no cost reported") if missing else ""
    return f"{dollars(gap['amount'])} of spend, {share}{note}"


def screens_text(screens: list[int]) -> str:
    return "1–6" if len(screens) == 6 else ", ".join(str(n) for n in screens)


# A limit with no figure: spec.md asks the limitations note to state it.
SUPPLIER_NAMES_GAP = ('Similar supplier names not merged (for example "arch" and "arch coal sales")',
                      f"{metrics.CANNOT_BE_KNOWN}; supplier concentration may be somewhat "
                      "understated", "3")


def gaps_section(gaps: pd.DataFrame, lines: pd.DataFrame, words: str) -> None:
    """Q18: what can't be known, and which screens it affects."""
    charts.headline(unpriced_headline(gaps),
                    f"What can't be known from the data, and which screens it affects, {words}.")
    name, amount, screens = SUPPLIER_NAMES_GAP
    table({
        "Gap": gaps["label"].tolist() + [name],
        "Amount": [gap_amount(key, gap, lines.loc["unattributed"])
                   for key, gap in gaps.iterrows()] + [amount],
        "Screens affected": [screens_text(v) for v in gaps["screens"]] + [screens],
    })


def tie_out_takeaway(total: pd.Series, unpriced: pd.Series, spend: str, estimate: str,
                     words: str) -> None:
    """The opening sentence: the total, and what unpriced deliveries would add."""
    if cost_unknown(total):
        charts.takeaway(f"No cost was reported for {words}, so spend cannot be known; about "
                        f"{estimate} is the estimate for {deliveries(int(total['deliveries']))}")
    elif not unpriced["deliveries"]:
        charts.takeaway(f"The dashboard's {words} fuel spend is {spend}; every delivery "
                        "in it reports a cost")
    else:
        charts.takeaway(f"The dashboard's {words} fuel spend is {spend}; deliveries with no "
                        f"cost reported would add about {estimate} (estimate)")


def tie_out_tiles(total: pd.Series, lines: pd.DataFrame, spend: str, estimate: str,
                  year: int, prior: tuple[pd.Series, pd.DataFrame] | None) -> None:
    """The four headline numbers, each against the year before (Issue #87).

    `prior` is the year before's total row and bridge lines, under the same
    filters; None when there is no year before to compare (2015) or the year
    is partial (2025), and the tiles then say why.
    """
    why_none = (f"{FIRST_YEAR} is the first year of data" if year == FIRST_YEAR
                else "Partial: Jan–Nov, preliminary" if year > LAST_FULL_YEAR else None)
    before_total, before_lines = prior if prior else (None, None)
    had = before_total is not None and before_total["deliveries"] > 0

    def against(now, before, unit: str = "") -> tuple[str, str]:
        """A comparison such as "-16.7% vs $64.715B in 2023", or why there is none; and its arrow."""
        if why_none:
            return why_none, "off"
        if before is None:
            return f"no {year - 1} figure to compare", "off"
        shown = f"vs {dollars(before, unit)} in {year - 1}"
        if now is None or not before:  # unknown now, or a change from $0: no percentage
            return shown, "off"
        return f"{now / before - 1:+.1%} {shown}", "auto"

    supplier = lines.loc["unattributed"]
    missing = int(supplier["deliveries"] - supplier["priced"])
    was = before_lines.loc["unattributed"] if had else None
    tiles = [
        ("Dashboard total", spend,
         against(None if cost_unknown(total) else total["spend"],
                 before_total["spend"] if had and not cost_unknown(before_total) else None)),
        ("All-in total (estimate)", dollars(total["all_in"]),
         against(total["all_in"], before_total["all_in"] if had else None)),
        ("Unpriced deliveries (estimate)", estimate,
         against(total["unpriced_estimate"],
                 before_total["unpriced_estimate"] if had else None, "M")),
        ("Unattributed supplier spend",
         metrics.CANNOT_BE_KNOWN if cost_unknown(supplier) else dollars(supplier["amount"]),
         against(None if cost_unknown(supplier) else supplier["amount"],
                 was["amount"] if was is not None and not cost_unknown(was) else None)),
    ]
    rows = []
    for label, value, (delta, arrow) in tiles:
        if label == "Unattributed supplier spend" and missing:
            delta += f"; {missing:,} with no cost"
        rows.append({"label": label, "kind": "text", "value": value, "delta": delta,
                     "arrow": arrow})
    charts.kpi_row(rows)


def compare_section(total: pd.Series, zeros: int, spend: str, words: str) -> None:
    """Q16: the figure to set against Finance's, and the note that goes with it."""
    if cost_unknown(total):
        charts.headline("There is no reported total to compare with Finance's figure",
                        f"No delivery in {words} reports a cost.")
    else:
        note = f"Sum of reported cost over priced deliveries, {words}."
        if total["spend"] == 0:
            note += (f" The $0 is what the data records: {deliveries(zeros)} "
                     f"{'is' if zeros == 1 else 'are'} recorded as $0.")
        charts.headline(f"Compare {spend} with Finance's figure for the same scope", note)
    st.warning(metrics.FINANCE_NOTE)


def screen_tie_out() -> None:
    year, state, fuel, words = year_state_fuel("s6")
    same_plants = same_plants_switch("s6", year)
    totals = load_total_to_check(year, state, fuel)
    total = totals[totals["year"].isna()].iloc[0]
    lines = load_bridge_lines(year, state, fuel).set_index("line")
    gaps = load_limitations(year, state, fuel).set_index("line")
    unpriced = lines.loc["unpriced"]
    spend = metrics.CANNOT_BE_KNOWN if cost_unknown(total) else dollars(total["spend"])
    estimate = dollars(total["unpriced_estimate"], "M")

    if not total["deliveries"]:
        charts.takeaway(f"The dashboard's {words} fuel spend is {spend}: no deliveries match")
        st.warning(metrics.FINANCE_NOTE)
        charts.nothing_to_show(words)
        charts.missing_data("nothing to measure, because no deliveries match these filters.")
        charts.change_box(f"widen the filters; {words} has {spend} of fuel spend to check.")
        return

    tie_out_takeaway(total, unpriced, spend, estimate, words)
    prior = None
    if FIRST_YEAR < year <= LAST_FULL_YEAR:
        before = load_total_to_check(year - 1, state, fuel)
        prior = (before[before["year"].isna()].iloc[0],
                 load_bridge_lines(year - 1, state, fuel).set_index("line"))
    tie_out_tiles(total, lines, spend, estimate, year, prior)
    same_months_section(year, state, fuel, same_plants)
    tabs = question_tabs([
        f"Compare with Finance · {spend}",
        "Bridge · " + (f"about {estimate} unpriced (estimate)" if unpriced["deliveries"]
                       else "every delivery priced"),
        f"What can't be known · {share_words(gaps.loc['unattributed', 'share'])} unattributed",
    ])
    with next(tabs):
        compare_section(total, int(lines.loc["zero_cost", "deliveries"]), spend, words)
    with next(tabs):
        bridge_section(lines, estimate, words)
    with next(tabs):
        gaps_section(gaps, lines, words)

    charts.missing_data('the "What can\'t be known" tab above lists each gap, its amount '
                        "and the screens it affects.")
    if cost_unknown(total):
        advice = (f"ask for the costs behind these {deliveries(int(total['deliveries']))}; until "
                  f"then, set Finance's figure against about {estimate} (estimate).")
    else:
        first = (f"start with the unpriced deliveries (about {estimate}, estimate)"
                 if unpriced["deliveries"] else "start with the bridge lines above")
        advice = f"check {spend} against Finance before the review; if it differs, {first}."
    charts.change_box(advice)


# ---------------------------------------------------------------- page

# ---------------------------------------------------------------- cover
# Make it yours: the app opens on Billy Bob's three moves, then his brief,
# word for word. Every number on a card comes from metrics.move_*.

COVER = "Cover: your three moves"
BRIEF = Path(__file__).resolve().parent / "briefs" / "stakeholder-email.md"
MOVE_YEAR = LAST_FULL_YEAR



def _tower(c: int) -> str:
    """One transmission tower, drawn in outline at x = c."""
    return (f"<path class='tw' d='M{c-24},118 L{c-5},8 L{c+5},8 L{c+24},118 "
            f"M{c-36},30 L{c+36},30 M{c-28},50 L{c+28},50 "
            f"M{c-20},118 L{c+11},75 L{c-15},75 L{c+8},50 L{c-8},50 L{c+5},30 "
            f"M{c+20},118 L{c-11},75 M{c+15},75 L{c-8},50'/>")


def power_line() -> str:
    """The cover's banner: towers, wires, a pulse of current and a lightning flicker.

    Decoration for the cover only, never on a chart. Still for viewers who
    ask their computer for reduced motion.
    """
    towers = [150, 600, 1050]
    wires = []
    for dx, y in ((-36, 30), (36, 30), (0, 8)):
        d = f"M0,{y + 14}"
        prev = 0
        for c in towers + [1200]:
            x = c + dx if c != 1200 else 1200
            d += f" Q{(prev + x) / 2:.0f},{y + 46} {x},{y if c != 1200 else y + 14}"
            prev = x
        wires.append(d)
    lines = "".join(f"<path class='wire' d='{d}'/>" for d in wires)
    pulses = "".join(f"<path class='pulse p{i}' d='{d}'/>" for i, d in enumerate(wires))
    bolt = "<path class='bolt' d='M842,0 L826,34 L840,34 L818,74 L850,28 L836,28 L852,0 Z'/>"
    return f"""<div class="cr-banner"><svg viewBox="0 0 1200 120" preserveAspectRatio="none"
 role="img" aria-label="Power lines carrying current">
<defs><filter id="glow"><feGaussianBlur stdDeviation="3" result="b"/>
<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
{lines}{''.join(_tower(c) for c in towers)}{pulses}{bolt}</svg></div>"""


@st.cache_data(ttl=600)
def load_move_total_spend(year):
    return float(metrics.spend_tiles(db.get_engine(), year, None, None).iloc[0]["spend"])


@st.cache_data(ttl=600)
def load_move_contracts(year):
    return metrics.move_contracts(db.get_engine(), year)


@st.cache_data(ttl=600)
def load_move_suppliers(year):
    return metrics.move_suppliers(db.get_engine(), year)


@st.cache_data(ttl=600)
def load_move_going_rate(year):
    return metrics.move_going_rate(db.get_engine(), year)


def _go_to(screen: str) -> None:
    st.session_state["screen"] = screen
    st.session_state["cr_scroll_top"] = True


# The screens that prove a move on the cover, and which move.
BACKS_MOVE = {SCREENS[3]: "Move 1 · Contracts", SCREENS[2]: "Move 2 · Suppliers",
              SCREENS[0]: "Move 3 · Where to look first"}


def scroll_to_top() -> None:
    """After a jump between screens, start the new screen at its top."""
    st.html("<script>(document.querySelector('[data-testid=\"stMain\"]')"
            " || document.documentElement).scrollTo(0, 0); window.scrollTo(0, 0);</script>",
            unsafe_allow_javascript=True)


def navigation_row(screen: str) -> None:
    """Under the change box: back to the three moves, or on to the next circuit.
    On the cover, only the way into the first circuit."""
    i = SCREENS.index(screen) if screen in SCREENS else -1
    back, ahead = st.columns(2)
    if screen != COVER:
        back.button("← The three moves", key="nav_cover", on_click=_go_to, args=(COVER,))
    if i + 1 < len(SCREENS):
        nxt = SCREENS[i + 1]
        n, name = nxt.split(" ", 1)
        ahead.button(f"**Next** · {int(n):02d} {name}", key="nav_next", type="primary",
                     on_click=_go_to, args=(nxt,), width="stretch")


def three_moves(c, s, g) -> list[dict]:
    """The three cards' words and numbers, from one row each of move_*."""
    fuel_c, fuel_s, fuel_g = (FUEL_NAME[x].lower() for x in (c["fuel"], s["fuel"], g["fuel"]))
    return [
        {"tag": "MOVE 1 · CONTRACTS", "screen": SCREENS[3],
         "value": charts.fmt(c["saving"], "money"),
         "label": f"would have been saved in {MOVE_YEAR}",
         "action": f"Reprice or move contract volume at {c['plants']} plants.",
         "why": (f"At {c['plants']} plants, contract fuel cost more than the same plant "
                 f"paid on spot in {MOVE_YEAR}, mostly {fuel_c}."),
         "risk": (f"The catch: {fuel_c} spot prices swing {charts.fmt(c['spot_swing'], 'percent')}"
                  f" a year against {charts.fmt(c['contract_swing'], 'percent')} on contract,"
                  " so reopen these contracts rather than drop them.")},
        {"tag": "MOVE 2 · SUPPLIERS", "screen": SCREENS[2],
         "value": charts.fmt(s["spend"], "money"),
         "label": f"of {fuel_s} rides on {s['supplier']}",
         "action": f"Bring in a second {fuel_s} supplier where one carries a plant.",
         "why": (f"{s['over_half']:,} of {s['pairs']:,} {fuel_s} plants get more than half "
                 f"their {fuel_s} from a single supplier."),
         "risk": ("The data shows who delivered, not who else could have: "
                  "this is exposure, not a shortlist.")},
        {"tag": "MOVE 3 · WHERE TO LOOK FIRST", "screen": SCREENS[0],
         "value": charts.fmt(g["above_amount"], "money"),
         "label": f"above the going rate: {g['state']} {fuel_g}",
         "action": f"Start the price review with {g['state']} {fuel_g}.",
         "why": (f"{g['state']} paid {charts.fmt(g['price'], 'price')} per MMBtu against a "
                 f"{charts.fmt(g['going_rate'], 'price')} national going rate."),
         "risk": ("Transport and location explain part of any gap, "
                  "so this is where to ask first, not a saving to bank.")},
    ]


def meeting_script(moves: list[dict]) -> str:
    """About 60 seconds read aloud: the three moves, each with its number."""
    lines = [f"Three moves for next year's fuel plan, from our {MOVE_YEAR} deliveries."]
    for n, m in enumerate(moves, 1):
        lines.append(f"{n}. {m['action']} {m['value']} {m['label']}. {m['why']} {m['risk']}")
    lines.append("Every number ties out on Screen 6, and what the data can't tell us "
                 "is said on the page.")
    return "\n\n".join(lines)


def one_pager(moves: list[dict], total_spend: float, today: date) -> str:
    """The script as a printable page to bring into the budget review."""
    cards = "".join(
        f"<section><p class='tag'>{html.escape(m['tag'])}</p>"
        f"<p class='big'>{html.escape(m['value'])} <span>{html.escape(m['label'])}</span></p>"
        f"<p><b>{html.escape(m['action'])}</b> {html.escape(m['why'])}</p>"
        f"<p class='risk'>{html.escape(m['risk'])}</p></section>" for m in moves)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Meridian Power: three fuel moves</title><style>
body{{font-family:'IBM Plex Sans',Arial,sans-serif;max-width:760px;margin:40px auto;color:#0B1220}}
h1{{font-size:26px;margin:0 0 4px}} .sub{{color:#5C6B82;margin:0 0 24px}}
section{{border-top:4px solid #F5A623;padding:12px 0 8px;margin-bottom:12px}}
.tag{{font-family:'IBM Plex Mono',monospace;letter-spacing:.12em;font-size:12px;color:#8a5a00;margin:0}}
.big{{font-family:'IBM Plex Mono',monospace;font-size:28px;font-weight:600;margin:4px 0}}
.big span{{font-family:'IBM Plex Sans',Arial;font-size:15px;font-weight:400;color:#5C6B82}}
.risk{{color:#5C6B82;font-size:14px}}
.total{{font-size:17px;margin:0 0 20px}} .total b{{font-family:'IBM Plex Mono',monospace}}
</style></head><body>
<p class="tag">PREPARED FOR BILLY BOB, DIRECTOR OF FUEL PROCUREMENT ·
{today:%B} {today.day}, {today.year}</p>
<h1>Three moves for next year's fuel plan</h1>
<p class="sub">Meridian Power fuel procurement · from {MOVE_YEAR} deliveries ·
database meridian_power</p>
<p class="total">Total fuel spend in {MOVE_YEAR}: <b>{charts.fmt(total_spend, "money")}</b></p>
{cards}
<p class="risk">Every number ties out on Screen 6 of the dashboard.</p></body></html>"""


def screen_cover():
    st.markdown("<p class='cr-eyebrow'>MERIDIAN POWER · FUEL PROCUREMENT CONTROL ROOM"
                " · DATABASE meridian_power</p>", unsafe_allow_html=True)
    st.markdown("<p class='cr-wordmark'>Load Dispatch</p>"
                "<p class='cr-tagline'>Every fuel dollar, routed where it should go.</p>",
                unsafe_allow_html=True)
    st.markdown(power_line(), unsafe_allow_html=True)
    charts.takeaway("Three moves for next year's fuel plan")
    st.caption(f"From {MOVE_YEAR} deliveries, the last full year. "
               "Each move links to the screen that proves it.")
    moves = three_moves(load_move_contracts(MOVE_YEAR).iloc[0],
                        load_move_suppliers(MOVE_YEAR).iloc[0],
                        load_move_going_rate(MOVE_YEAR).iloc[0])
    for column, m in zip(st.columns(3), moves):
        with column.container(border=True):
            st.markdown(f"<p class='cr-move'>{m['tag']}</p>", unsafe_allow_html=True)
            st.metric(m["label"], m["value"])
            st.markdown(charts.safe(f"**{m['action']}** {m['why']}"))
            st.caption(charts.safe(m["risk"]))
            st.button(f"See the proof: {m['screen']}", key=f"go_{m['screen']}",
                      on_click=_go_to, args=(m["screen"],))

    st.subheader("Say it in the meeting")
    with st.expander("Your 60-second script"):
        st.markdown(charts.safe(meeting_script(moves)))
    st.download_button("Download the one-page brief",
                       one_pager(moves, load_move_total_spend(MOVE_YEAR), date.today()),
                       file_name="meridian-three-moves.html", mime="text/html")

    st.subheader("The brief")
    st.caption("Database: meridian_power. Billy Bob's email to the team, word for word.")
    with st.container(border=True):
        st.markdown(BRIEF.read_text(encoding="utf-8"))


# The first query also opens the connection: if either fails, say so plainly
# and draw nothing else. (The placeholder-password message stops the page
# itself, before any connection is tried.)
try:
    load_about()
except Exception:
    st.error(DATA_UNAVAILABLE)
    st.stop()

PAGES = {COVER: screen_cover} | dict(zip(SCREENS, [screen_money, screen_gas_vs_coal, screen_suppliers,
                           screen_contract, screen_fuel_vs_price, screen_tie_out]))
choice = st.sidebar.radio("Screen", [COVER] + SCREENS, key="screen")
charts.control_room()
if st.session_state.pop("cr_scroll_top", False):
    scroll_to_top()
if choice != COVER:
    number, name = choice.split(" ", 1)
    charts.circuit_label(int(number), name, BACKS_MOVE.get(choice))
PAGES[choice]()
navigation_row(choice)
