# Spec: Meridian Power Fuel Procurement Dashboard

**Database:** `meridian_power` on the course server
**Status:** Approved by Scott Robinson (Spec Lead), 2026-11-30. Reorganized onto the dashkit headings; wording of the approved requirements is unchanged. Data Lead proposals D3–D6 (`briefs/data-review-decisions.md`) accepted by the Spec Lead on 2026-11-30 and folded in; D1 and D2 matched the spec.

## Stakeholder and decision

**Reader:** Billy Bob, Director of Fuel Procurement, Meridian Power. He opens the dashboard before the annual budget review. He is the only user, but he will use it to explain the plan to others, so every screen must stand on its own and make the "what to change and why" easy to repeat out loud.

**Decision:** Set next year's fuel buying plan before the annual budget review: which fuels to lean on, how much to lock into long-term contracts vs. buy on the spot market, and whether to bring in new suppliers.

**What he asked for (from his email):** specific changes to make, not just a picture of the past. Fair comparison across fuels. Numbers that tie out to Finance. Anything that can't be known is said on the page. Simple: for each thing shown, what to change and why.

## Framed questions

### Numbered questions (accepted in step 2)

**Concern: where the money goes (R1)**
1. Which fuels account for the largest share of total fuel spend and of energy bought, for the selected years and states?
2. Which 10 state-and-fuel combinations carry the most spend, and what share of total spend do they make up together?
3. Where is Meridian paying the most above the going rate for a fuel? For each state and fuel, the gap between its cost per unit of energy and the volume-weighted average for that fuel, times the energy bought. This shows where to look first, not a guaranteed saving (transport costs and location can explain part of a gap).

**Concern: test the leadership claims (R2)**
4. Has natural gas overtaken coal as Meridian's largest source of energy (share of MMBtu bought)? In which years did it happen, and does it hold in each state?
5. For each fuel, is the cost per unit of energy ($/MMBtu) higher or lower than in 2015, overall and in each state?
6. Is Meridian's blended cost per unit of energy across all fuels falling? How much of the change comes from each fuel's price and how much from the shift in which fuels it buys?

Trends run 2015–2024; 2025 (January to November, preliminary) is not part of the trend screens; the single-year screens (1, 3, 4 and 6) can show it, labelled "Partial: Jan–Nov, preliminary."

**Concern: supplier concentration (R3)**
7. Which suppliers deliver the most fuel energy, and what share do the top 5 hold, overall and for each fuel?
8. How concentrated is each fuel's supplier base (HHI, the sum of each supplier's squared percentage share), by fuel and by state, and is it rising or falling since 2015?
9. If the largest supplier of each fuel had a bad year, how much energy and spend would be affected, and which plants get more than half their fuel from that one supplier? The data shows who delivered, not who else could have, so this shows exposure only and the page says so.

**Concern: contract vs. spot (R4)**
10. Is the cost per unit of energy lower on contract than on spot, for each fuel and each year 2015–2024 (volume-weighted)?
11. Which plant-and-fuel combinations paid more on contract than on spot in the same year, and by how much per unit of energy? Only plants that bought both ways for that fuel in that year are compared.
12. What would Meridian have saved in 2024 by buying those contract volumes at the same plant's spot price, and how much did spot prices swing from year to year compared with contract prices (the price risk of moving to spot)?

Contract means codes `C` and `NC`; spot means `S`. Tolling agreements (`T`) are shown as a third group beside contract and spot in the fuel-level comparison (question 10), with a note that Meridian did not choose that price and that about a quarter of tolling deliveries have no cost reported; tolling is left out of the same-plant comparisons and the savings estimate (questions 11 and 12). Deliveries with no contract label are reported as unknown. These code meanings are working assumptions accepted by the Spec Lead on 2026-12-02; the page says they are assumed.

**Concern: fuel cost vs. customer prices (R5)**
13. In each state, how have fuel cost per unit of energy and the average customer electricity price (revenue ÷ MWh sold) changed since 2015 (2015 = 100), year by year through 2024?
14. In which states do the two move together most closely, and in which least?
15. In the years when a state's fuel cost fell, how often did its customer price also fall?

The page states that this shows association only (customer prices also depend on regulation, taxes and other costs), that a plant's fuel cost belongs to the state where the plant sits while its power may be sold elsewhere, and that customer data ends in 2024. "States we serve" is not defined in the database; for now it means every state with fuel data.

**Concern: the numbers tie out (R6)**
16. What is the dashboard's total fuel spend for the selected filters, and how can Billy Bob check it against Finance's figure for the same years and scope? *Finance's figure is not in the database and is not on the dashboard; the page tells him what to compare and what could explain a difference.*
17. What makes up any difference, line by line with dollar amounts (for example deliveries with no cost reported, deliveries missing a contract label or supplier, the part-year 2025 data)?
18. What can't be known from the data, and how much spend and energy does each gap affect?

### Requirements carried over from the approved draft (unchanged)

### R1 — Where the money goes
Shows which fuels and which states drive fuel spend.
- **R1.1** Total fuel spend ($), total energy (MMBtu), and average $/MMBtu for the selected filters.
- **R1.2** Spend by fuel type, with each fuel's share of total spend.
- **R1.3** Spend by state × fuel, ranked, with cumulative share so the reader can see how few combinations make up most of the spend.
- **R1.4** Recommendation names the state/fuel combinations where a change would save the most.

### R2 — Test the leadership claims
Checks "gas has replaced coal" and "fuel is getting cheaper," overall and state by state.
- **R2.1** Each fuel's share of total MMBtu by year.
- **R2.2** $/MMBtu by fuel by year.
- **R2.3** Both of the above available by state, so the reader can see where each claim holds and where it doesn't.
- **R2.4** Recommendation says whether each claim holds and what that means for next year's fuel mix.

### R3 — Supplier concentration
Shows how dependent Meridian is on a few suppliers.
- **R3.1** Each supplier's share of MMBtu delivered, ranked, with the top-5 share as a headline number.
- **R3.2** Concentration (HHI = sum of squared percentage shares) by fuel, and by state where data allows.
- **R3.3** "If our largest supplier has a bad year": the volume (MMBtu) and spend at risk if the top supplier for each fuel stops delivering.
- **R3.4** Recommendation says whether, and for which fuels or states, to bring in new suppliers.

### R4 — Contract vs. spot
Tests whether long-term contracts are actually cheaper than spot purchases.
- **R4.1** Volume-weighted $/MMBtu for contract vs. spot, by fuel and by year.
- **R4.2** List of plants (and fuels) where contract cost exceeds spot cost, with the difference in $/MMBtu.
- **R4.3** Estimated savings for each: (contract $/MMBtu − spot $/MMBtu) × contract MMBtu, with the total.
- **R4.4** Recommendation names which plants/fuels to shift toward spot (or renegotiate) and roughly what it would save, noting that spot carries price risk.

### R5 — Fuel cost vs. customer prices
Checks whether fuel costs show up in what customers pay in the states Meridian serves.
- **R5.1** Average fuel $/MMBtu and average customer electricity price, by state and year.
- **R5.2** The page states that this shows association only, since customer prices also depend on regulation and other costs.
- **R5.3** Recommendation says whether fuel savings are likely to reach customers.

### R6 — Reconciliation
Prevents a repeat of last year's argument over the total.
- **R6.1** Dashboard total fuel spend for the selected filters, with a note on comparing it with Finance's figure (amended by decision D6: Finance's figure is not held by the dashboard, so no difference is calculated).
- **R6.2** A bridge listing what makes up any difference (e.g., rows with withheld cost, excluded plants, scope or timing differences), with amounts.
- **R6.3** A data-limitations note listing what can't be known and which requirements it affects.

## Metric definitions

All figures are confirmed against `meridian_power` by read-only queries (2026-11-30). "Priced" means a delivery whose `total_fuel_cost` is reported. Zero and negative costs (792 deliveries, net –$43.9M, likely credits and adjustments) stay in, as reported, and are counted in the limitations note.

| Metric | Formula | Granularity | Filters | Source |
|---|---|---|---|---|
| M1 Spend ($) | sum of `total_fuel_cost` over priced deliveries | one row per delivery (`fuel_receipt_id`), summed to the grouping shown | year (from `report_date`), state, fuel type | `fuel_receipt.total_fuel_cost` |
| M2 Energy bought (MMBtu) | sum of `fuel_received_units` × `fuel_mmbtu_per_unit` over all deliveries | one row per delivery, summed to the grouping shown | year, state, fuel type | `fuel_receipt.fuel_received_units`, `fuel_receipt.fuel_mmbtu_per_unit` |
| M3 Cost per MMBtu ($/MMBtu) | M1 ÷ MMBtu of priced deliveries only (never a simple mean of rows) | the grouping shown (fuel, state, year, plant, …) | year, state, fuel type | `fuel_receipt.total_fuel_cost`, `.fuel_received_units`, `.fuel_mmbtu_per_unit` |
| M4 Contract–spot gap ($/MMBtu) | M3 of contract deliveries (codes `C` and `NC`) minus M3 of spot deliveries (`S`), for the same plant, fuel and year. Counted only when both sides are priced and spot energy is at least 10% of that plant's contract energy that year. | one row per plant × fuel × year (2015–2024) | year, state, fuel type | `fuel_receipt.contract_type_code`, `.plant_id`, `.fuel_group_code`, `.report_date`, plus M3 columns |
| M5 Estimated saving ($) | for each M4 row where the gap is above zero: gap × contract MMBtu; shown per row and as a total | one row per plant × fuel × year, then summed | year, state, fuel type | M4, `fuel_receipt.fuel_received_units`, `.fuel_mmbtu_per_unit` |
| M6 Price swing (spot vs. contract) | sample standard deviation (n−1) of the year-over-year % change in M3, 2015–2024, computed separately for spot and for contract | one row per fuel × contract kind | fuel type, state | `fuel_receipt.contract_type_code`, M3 columns |
| M7 Supplier share (%) and top-5 share | a supplier's MMBtu (M2 basis) ÷ total MMBtu of attributed deliveries; top-5 share is the sum of the five largest shares. "Various (natural gas spot purchases only)" is Unattributed and excluded from the ranking and the denominator, and shown on its own line with its share of all energy. | one row per supplier × the grouping shown (all, fuel, state) | year, state, fuel type | `fuel_receipt.supplier_name`, `.fuel_received_units`, `.fuel_mmbtu_per_unit` |
| M8 Concentration score (HHI) | sum over attributed suppliers of (M7 share in percent)², from 0 to 10,000; higher means more dependence on a few suppliers | one row per fuel, per state, or per fuel × year | year, state, fuel type | same as M7 |
| M9 Supply at risk | for each fuel: MMBtu and priced spend (M1) of the largest attributed supplier; plus the plants where one attributed supplier delivers more than 50% of that plant's attributed energy for the fuel | one row per fuel; one row per plant × fuel | year, state, fuel type | same as M7, plus `fuel_receipt.plant_id`, `.total_fuel_cost` |
| M10 Customer price ($/MWh) | sum of `sales_revenue` ÷ sum of `sales_mwh`, for bundled service only, over rows where both are above zero | one row per state × year (2015–2024), optionally × customer class | year, state, customer class | `retail_sales.sales_revenue`, `.sales_mwh`, `.service_type` = `bundled`, `.state`, `.report_year`, `.customer_class` |
| M11 Spend share (%) and cumulative share | a group's M1 ÷ total M1; groups ranked by M1, with a running total of the shares | one row per fuel, and per state × fuel | year, state, fuel type | M1 columns, `fuel_receipt.fuel_group_code`, `.state` |
| M12 Price above the going rate ($) | for each state and fuel: (its M3 − the volume-weighted M3 for that fuel across all states, same years) × its priced MMBtu; only positive gaps count toward the total | one row per state × fuel | year, state, fuel type | M3 columns, `fuel_receipt.fuel_group_code`, `.state` |
| M13 Fuel share of energy (%) | a fuel's M2 ÷ total M2 | one row per fuel × year, and per fuel × state × year | year (2015–2024 for trends), state | M2 columns, `fuel_receipt.fuel_group_code`, `.state`, `.report_date` |
| M14 Price vs. fuel-mix effect | change in blended M3 between 2015 and 2024 = price effect (Σ each fuel's 2015 share of priced MMBtu × its change in M3) + mix effect (Σ change in share × 2024 M3); the two parts add up exactly to the total change | one row per fuel, plus the total, per state or overall | state | M3 columns, `fuel_receipt.fuel_group_code`, `.state`, `.report_date` |
| M15 Indexed change (2015 = 100) | a state's yearly M3 (all fuels) and yearly M10, each ÷ its own 2015 value × 100 | one row per state × year (2015–2024) | state, customer class (M10 only) | M3 columns, M10 columns |
| M16 Co-movement | per state, the correlation of the year-over-year % changes in M3 and in M10, 2015–2024 (nine changes per state, labelled "indicative"). A state is scored only when the chosen years give at least three yearly changes (four years or more); with fewer, no states are ranked and the page says why | one row per state | customer class | M15 |
| M17 Fall-together rate (%) | years in which the state's M3 fell and its M10 also fell ÷ years in which its M3 fell | one row per state | customer class | M15 |
| M18 Total to check against Finance ($) | M1 for the selected filters, shown with the list of known reasons it could differ from Finance's figure (M19); no Finance figure is held or entered | one row per year, and overall | year, state, fuel type | M1, M19 |
| M19 Bridge lines | listed with amounts: unpriced deliveries (count, MMBtu, and an estimated value at that fuel's weighted price for the year, labelled as an estimate); zero and negative cost entries (net $); 2025 part-year; unlabelled contracts; Unattributed supplier energy; unclassified fuel | one row per bridge line | year, state, fuel type | `fuel_receipt.total_fuel_cost`, `.fuel_received_units`, `.fuel_mmbtu_per_unit`, `.contract_type_code`, `.supplier_name`, `.fuel_group_code`, `.data_maturity`, `.report_date` |
| M20 Same months, same plants | M1, M2 and M3 computed only on January–November of each year and only for plants with at least one delivery in January–November of both years being compared; the plants included and left out are listed | one row per plant, summed to the grouping shown | year (2025 vs. an earlier year), state, fuel type | `fuel_receipt.plant_id`, `.report_date`, plus M1–M3 columns |

Customer price uses bundled service only (energy and delivery sold together), which every state reports. In the 20 states that also report "energy" and "delivery" separately, those rows are left out because the two halves of one sale have overlapping volumes and summing them would understate price. In 2023 this leaves out about 18% of revenue ($90B of $498B); the limitations note says so. All positive revenue has a matching energy figure, so no usable revenue is dropped; about 41% of rows are empty placeholders. The default is all classes combined, with a customer-class selector (residential, commercial, industrial) on the fuel-vs-customer-price screen only. Of the five classes in the table, transportation is tiny ($7.5B in total) and "other" is empty. DC and Vermont have customer data but no fuel data.

Supplier means `supplier_name` lowercased with spacing and punctuation tidied (24 safe merges of 1,559 names, e.g. "jp morgan" and "j p morgan"). Names that differ by more than punctuation, such as "arch" and "arch coal sales", are not merged, so concentration may be somewhat understated; the limitations note says so. The Unattributed entry is 23,667 deliveries and 7.4% of all energy. M9 shows exposure only: the data shows who delivered, not who else could have.

"Fuel" everywhere means `fuel_group_code`: natural gas, coal, petroleum, and petroleum coke as its own small group (about $1.8B). Coal therefore means coal only. The 5 deliveries with no group (one in Kansas in 2022 costing $1.06M for 0.54M MMBtu, and four in Florida in 2025 at $0) count in total spend (M1–M3 with no fuel filter) but are left out of every by-fuel figure and of the yearly state M3 behind M15–M17, and are shown as "Unclassified" in the limitations note.

Contract–spot check (2015–2024): of 1,489 same-plant comparisons, 795 show contract costing more; the 10% rule keeps 1,083 comparisons, 574 of them with contract costlier, for about $2.3B of estimated saving summed over the ten years. Without a guard the total would be $5.0B, so the guard is stated on the page. Tolling (`T`) is shown as a third group in the fuel-level comparison and left out of the same-plant comparisons (M4, M5) and the savings estimate, because a plant cannot simply switch a tolling deal to spot; deliveries with no label are reported as unknown. The code meanings fit the data: `C` averages 2.6 years to expiry, `NC` 1.7 years, `S` almost never has an expiry date.

Check on the data: 348,600 priced deliveries; total priced spend 2015–2025 is $665.3B; cost equals units × heat content × price per unit on every priced delivery. The volume-weighted price is $3.09 per MMBtu; a simple mean of rows would give $14.13, which is why M3 is weighted. 29,335 deliveries (7.8%, 21.1 billion MMBtu or about 9% of energy) have no cost reported; for oil 31.8% of energy is unpriced. The unpriced energy is shown on the page as "MMBtu with no cost reported" (G4).

### Rules for every figure
- **G1 — Fair comparison.** Every comparison across fuels uses cost per unit of energy ($/MMBtu). Quantities are converted to MMBtu using heat content. No figure compares $/ton to $/Mcf.
- **G2 — Weighted averages.** Every average cost is weighted by volume (total $ ÷ total MMBtu), never a simple mean of rows.
- **G3 — Ties out.** Total fuel spend on the dashboard is the sum of its own pieces on every screen, and the page lists what could make it differ from Finance's figure for the same scope, with amounts (amended by decision D6: the dashboard does not hold Finance's figure).
- **G4 — Says what can't be known.** Where data is missing, withheld, or unattributable (e.g., cost not reported, supplier unknown), the affected figure says so on the page and shows how much spend or volume is affected.

## Data sources

*Tables and columns used are listed below. Findings from read-only checks of `meridian_power` (2026-11-30):*

- **Main table:** `fuel_receipt`, one fuel delivery to one plant in one month, with its cost. Customer prices come from `retail_sales` (revenue and MWh sold by state, year, customer class).
- **Years:** fuel purchases cover 2015–2025. 2025 covers January to November only (`data_maturity` = `incremental_ytd`). Customer sales cover 2015–2024.
- **Contract labels** in `contract_type_code`: `C`, `S`, `NC`, `T`, and 23 rows with none. Their meanings (contract, spot, new contract, tolling) fit the expiry dates in the data but come from general knowledge of this kind of data; accepted by the Spec Lead on 2026-12-02 as working assumptions (there is no outside source to confirm them).
- **Missing cost:** about 1,000–3,600 deliveries a year have no `total_fuel_cost` (29,335 in all, 7.8%).
- **Still open:** which states Meridian serves is not stated in the database (fuel data covers 49 states, customer data 51); for now it means every state with fuel data. Finance's total fuel spend is not in the database and is not on the dashboard (decision D6).

| Table | Columns used | Used for |
|---|---|---|
| `fuel_receipt` | `fuel_receipt_id`, `report_date`, `plant_id`, `state`, `contract_type_code`, `fuel_group_code`, `supplier_name`, `fuel_received_units`, `fuel_mmbtu_per_unit`, `total_fuel_cost`, `data_maturity` | M1–M9, M11–M14, M18, M19 |
| `retail_sales` | `state`, `report_year`, `customer_class`, `service_type`, `sales_revenue`, `sales_mwh` | M10, M15–M17 |
| `plant` | `plant_id`, `plant_name` | plant names in plant lists (M20 and other screens that name a plant) |

Not used: `fuel_type_code_pudl` (we use `fuel_group_code`), `fuel_cost_per_mmbtu` (rebuilt from cost and energy), `generation_fuel`, `generator_year`, `plant_year`, `utility`, `utility_year`.

## Screens and interactions

| # | Screen | Questions | Filters | Notes |
|---|---|---|---|---|
| 1 | Where the money goes | 1, 2, 3 | year, state, fuel | Top tiles show spend, energy and price per MMBtu (M1–M3). |
| 2 | Gas vs. coal, and prices | 4, 5, 6 | year range (2015–2024), state | Trends need a range, so the single-year filter is a start and end year. Compares all fuels side by side, so no fuel filter. |
| 3 | Suppliers | 7, 8, 9 | year, state, fuel | The Unattributed line is always shown separately. |
| 4 | Contract vs. spot | 10, 11, 12 | year, state, fuel | Opens on 2024. The 10% rule is stated on screen. |
| 5 | Fuel cost vs. customer prices | 13, 14, 15 | year range (2015–2024), state, customer class | All fuels blended, so no fuel filter. States "association only." |
| 6 | Do the numbers tie out | 16, 17, 18 | year, state, fuel | Shows the dashboard total, the note on comparing it with Finance's figure, and the bridge lines; all recomputed under any filter. |

Every screen ends with a "What we'd change & why" box tied to the numbers shown (G5), carries a line stating how much spend or energy is affected by missing data (G4), and labels 2025 "Partial: Jan–Nov, preliminary" wherever it appears. Screen order and layout are decided in the design step.

Exceptions to G6 (accepted by the Spec Lead in step 4): screens 2 and 5 use a year range instead of a single year; screen 2 has no fuel filter (approved by Scott Robinson, Spec Lead, 2026-12-04, Issue #31); screen 5 adds a customer-class filter and has no fuel filter; screen 6 shows the dashboard total, a note on comparing it with Finance's figure, and the bridge lines, all recomputed under any filter. Screens 1, 3, 4 and 6 also carry a "Same months, same plants" switch (M20), turned on by default whenever 2025 is selected, with the plant count and an expandable list of the plants included and left out. Reason: 2025 is missing plants as well as December (707 plants have reported so far against 953 in 2024 for January–November), so a raw comparison with 2024 misleads.

- **G5 — Says what to change.** Every page ends with a "What we'd change & why" statement tied to the numbers shown.
- **G6 — Filters.** Viewers can filter by year, state, and fuel type. Filters apply to every figure on the page.

## Acceptance criteria

Expected values were checked against the live database on 2026-11-30, for the year and filters stated in each line. IDs are never reused.

### Screen 1 — Where the money goes
- **AC-1** (question 1): Given year 2024 with no other filter, when the screen opens, then the tiles show spend of $53.889B, energy bought of 20.891B MMBtu, and cost of $2.699 per MMBtu (priced deliveries only, 19.967B MMBtu).
- **AC-2** (question 1): Given 2024, when spend by fuel is shown, then natural gas is $37.551B (69.7%), coal $15.664B (29.1%), petroleum $0.594B (1.1%) and petroleum coke $0.079B (0.1%); by energy, gas is 67.9%, coal 31.8%, petroleum 0.2% and petroleum coke 0.1%.
- **AC-3** (question 1): Given any filter selection, when spend by fuel is shown, then the fuel amounts add up exactly to the spend tile and the shares add up to 100%.
- **AC-4** (question 2): Given 2024, when the top 10 state-and-fuel combinations are ranked, then the list is TX gas $5,479.3M (10.2%), FL gas $5,111.6M (9.5%), CA gas $2,213.8M (4.1%), PA gas $2,099.3M (3.9%), NC gas $1,990.5M (3.7%), LA gas $1,617.9M (3.0%), TX coal $1,456.8M (2.7%), OH gas $1,419.8M (2.6%), VA gas $1,411.8M (2.6%), NY gas $1,332.0M (2.5%), and the running total after the tenth is 44.8%.
- **AC-5** (question 2): Given 2024, when the cumulative share is shown, then the page states that 13 of 127 combinations make up half of spend and 35 make up 80%.
- **AC-6** (question 3): Given 2024, when the biggest above-the-going-rate combinations are ranked, then the top five are FL gas ($3.64 vs. $2.77, $1,223.2M), NC gas ($4.72 vs. $2.77, $823.8M), CA gas ($3.99 vs. $2.77, $678.2M), NC coal ($4.50 vs. $2.47, $327.3M) and GA coal ($4.14 vs. $2.47, $278.2M).
- **AC-7** (question 3): Given 2024, when the total is shown, then it is $5,599.8M across 55 combinations, labelled "where to look first, not a guaranteed saving."
- **AC-8** (questions 1–3): Given 2024, when the screen is shown, then it states that 0.924B MMBtu (4.4%) of energy bought has no cost reported.
- **AC-9** (questions 1–3): Given 2024 with state = TX and fuel = coal, when the screen is shown, then every figure covers only that selection and spend is $1,456.8M.
- **AC-45** (question 1): Given one fuel selected on Screen 1, when the screen is shown, then the tiles and headline lead with that fuel's spend, energy bought and cost per MMBtu, and the spend-by-fuel share chart is replaced by a one-line note that one fuel is selected, so no chart or sentence on the screen reports a 100% fuel or spend share.

### Screen 2 — Gas vs. coal, and prices
- **AC-10** (question 4): Given 2015–2024 with all states, when each fuel's share of energy is shown by year, then natural gas rises from 41.1% (2015) to 67.9% (2024) and coal falls from 57.9% to 31.8%.
- **AC-11** (question 4): Given the same selection, when the page names the year gas overtook coal, then it says 2018 (gas 50.7%, coal 48.5%), and gas stays ahead in every year after.
- **AC-12** (question 4): Given 2015 and 2024 compared by state, when the state counts are shown, then gas leads coal in 19 of 49 states in 2015 and 33 in 2024; coal still leads in 15 states in 2024 and 1 state has neither.
- **AC-13** (question 5): Given 2015 and 2024, when the price per MMBtu by fuel is shown, then coal goes $2.222 → $2.467 (up), natural gas $3.264 → $2.769 (down), petroleum $12.242 → $19.239 (up) and petroleum coke $1.836 → $2.961 (up).
- **AC-14** (question 5): Given the state view, when states are compared between 2015 and 2024, then the gas price is lower in 38 of the 47 states that have both years (higher in 8), and the coal price is higher in 25 of the 35 states that have both years (lower in 9).
- **AC-15** (question 6): Given 2015 and 2024, when the blended price is shown, then it goes $2.669 → $2.699 (up $0.030); the price effect is –$0.023 and the fuel-mix effect is +$0.053, and the two add exactly to the +$0.030 total.
- **AC-16** (questions 4–6): Given screen 2 or 5, when the year range is chosen, then it runs 2015–2024 only and 2025 is neither selectable nor drawn in any trend line; given any state selected, each year's fuel shares add up to 100%.

### Screen 3 — Suppliers
- **AC-17** (question 7): Given 2024, when the supplier ranking is shown, then "Unattributed spot gas" appears as its own line at 9.3% of all energy (20.891B MMBtu), and the ranking uses the 18.951B MMBtu delivered by named suppliers.
- **AC-18** (question 7): Given 2024, when the top five named suppliers are shown, then they are Peabody Coal Sales 5.22%, Calpine Energy 3.04%, Alliance Coal 2.73%, Florida Gas 2.66% and Kinder Morgan 2.39%, and the top-5 headline is 16.05%.
- **AC-19** (question 7): Given 2024, when the top-5 share is shown by fuel, then it is coal 37.5%, natural gas 17.8%, petroleum 54.1% and petroleum coke 100% (only 4 suppliers).
- **AC-20** (question 8): Given 2024 and 2015, when the concentration score (HHI) is shown by fuel, then 2024 is coal 443, gas 141, petroleum 998 and petroleum coke 6,688, against 2015 values of 391, 129, 419 and 1,149.
- **AC-21** (question 8): Given the same selection, when the trend is shown, then concentration is higher in 2024 than in 2015 for all four fuels, and the page notes that the number of named suppliers fell for coal (362 → 178), petroleum (212 → 152) and petroleum coke (12 → 4).
- **AC-22** (question 9): Given 2024, when the "bad year" test is shown, then the largest named supplier per fuel and its exposure are coal Peabody Coal Sales 988M MMBtu and $1,982M, gas Calpine Energy 577M MMBtu and $1,213M, petroleum Tesoro 13M MMBtu and $6M, and petroleum coke Koch Carbon 21M MMBtu and $63M.
- **AC-23** (question 9): Given 2024, when plants dependent on one supplier are listed, then the plants where one named supplier delivers more than half of that fuel's named energy are coal 152 of 200, gas 640 of 731, petroleum 250 of 257 and petroleum coke 4 of 4, and the page states that this excludes Unattributed energy and shows exposure only.
- **AC-24** (questions 7–9): Given any state or fuel filter, when supplier figures are shown, then Unattributed energy is excluded from the top-5 share and HHI and shown on its own line.

### Screen 4 — Contract vs. spot
- **AC-25** (question 10): Given 2024 with all states, when contract and spot price per MMBtu are shown by fuel, then coal is $2.486 contract vs. $2.276 spot, natural gas $2.778 vs. $2.772, petroleum $19.681 vs. $18.510 and petroleum coke $2.963 vs. $2.359; contract costs more than spot for all four fuels, gas by under a cent; tolling is shown beside them at $2.697 for gas (coal $3.622 and petroleum $21.984 rest on only 11 and 53 deliveries).
- **AC-26** (question 10): Given 2015–2024, when the years are counted in which contract was cheaper than spot, then it is coal 5 of 10, gas 2 of 10, petroleum 1 of 10 and petroleum coke 9 of 10; tolling gas was cheaper than both contract and spot gas in 8 of 10 years.
- **AC-27** (question 10): Given any selection, when contract and spot are compared, then tolling agreements (`T`) appear as a third group beside contract and spot in the fuel-level comparison, with a note that Meridian did not choose that price and that about a quarter (25.5%) of tolling deliveries have no cost reported; tolling is left out of the same-plant comparisons and the savings estimate; deliveries with no contract label are shown on their own line.
- **AC-28** (question 11): Given 2024 with the 10% rule, when same-plant comparisons are counted, then there are 62 and contract costs more in 31 of them; the page states the 10% rule.
- **AC-29** (question 11): Given 2024, when the biggest cases are listed, then the top five by dollars are H L Spurlock (KY, coal) $3.11 vs. $2.55, Cumberland (TN, coal) $3.34 vs. $2.20, E C Gaston (AL, coal) $6.66 vs. $5.61, Williams (SC, coal) $4.81 vs. $4.06 and CPV Towantic Energy Center (CT, gas) $3.92 vs. $2.87.
- **AC-30** (question 12): Given 2024, when the estimated saving is shown, then the total is $153.6M across the 31 plants, the top five being $35.4M, $22.9M, $19.8M, $11.2M and $10.2M in the order of AC-29; over 2015–2024 the same method gives $2,310.5M across 574 comparisons.
- **AC-31** (question 12): Given 2015–2024, when price swings are shown, then the year-over-year swing (standard deviation of % change) for contract vs. spot is coal 6.4% vs. 22.9%, gas 48.2% vs. 51.0%, petroleum 30.7% vs. 26.4% and petroleum coke 39.5% vs. 43.5%, and the page says spot carries price risk, most clearly for coal.

### Screen 5 — Fuel cost vs. customer prices
- **AC-32** (question 13): Given 2015–2024 with all states and all classes, when the national picture is shown, then the average customer price goes $103.47 → $124.58 per MWh (+20.4%) while the blended fuel cost goes $2.669 → $2.699 per MMBtu (+1.1%); across the 47 states with both measures in all ten years, the middle state's 2024 index (2015 = 100) is 104.2 for fuel cost and 121.4 for customer price.
- **AC-33** (question 13): Given the state view, when TX and FL are selected, then 2024 shows TX fuel-cost index 85.1 against customer-price index 112.1, and FL 89.3 against 119.4.
- **AC-34** (question 14): Given 2015–2024, when states are ranked by how closely fuel cost and customer price move together, then 46 states can be scored, 33 are positive, 18 are 0.5 or higher and 13 are negative; the strongest are KY 0.97, HI 0.96 and TN 0.92 and the weakest are WY –0.59, NE –0.58 and OH –0.55; the page labels this "indicative: nine yearly changes per state" and lists the states that can't be scored.
- **AC-35** (question 15): Given 2015–2024, when the fall-together rate is shown, then in 100 of 223 state-years where fuel cost fell, customer price also fell (44.8%); of the 20 states whose fuel cost was lower in 2024 than in 2015, customer price was higher in 19.
- **AC-36** (questions 13–15): Given any selection, when the screen is shown, then it states "association only," lists the states with no fuel data or an incomplete series (DC and Vermont have customer data but no fuel data), shows no 2025 because customer data ends in 2024, and recomputes both lines for a single class when one is chosen.

### Screen 6 — Do the numbers tie out
- **AC-37** (question 16): Given any selection, when the reconciliation screen is shown, then it shows the dashboard total for that selection (2024 with no filter: $53.889B, or about $56.658B all-in once the estimated value of unpriced deliveries is added, labelled an estimate) and the note "Compare this total with Finance's figure for the same years and scope before the review. Finance's number is not available to this dashboard."
- **AC-38** (question 16): Given a state or fuel filter is on, when the screen is shown, then the total and every bridge line are recomputed for that selection and the Finance note stays on screen.
- **AC-39** (question 17): Given 2024, when the bridge lines are shown, then they include unpriced deliveries (1,625 deliveries, 924M MMBtu, estimated value about $2,769M, labelled an estimate, making about $56.658B all-in), negative costs (66 deliveries netting –$23.7M, plus 74 zero entries, both already inside the $53.889B), no contract label (2 deliveries, 0.8M MMBtu) and unclassified fuel (0).
- **AC-40** (question 17): Given 2024, when scope differences are shown, then 2025 appears as January to November 2025 with 19,691 deliveries and $56.384B, labelled "Partial: Jan–Nov, preliminary" and kept out of full-year totals, and tolling agreements show $2.463B (1,420 deliveries), included in total spend and shown as a third group in the fuel-level contract-vs-spot comparison, but outside the same-plant comparisons.
- **AC-41** (question 18): Given 2024, when the limitations note is shown, then it states the unpriced share of energy by fuel (natural gas 4.4%, coal 4.3%, petroleum 37.0%, petroleum coke 0%), the Unattributed supplier amount ($4.963B of spend, 9.3% of energy), and that customer prices leave out about 19% of revenue ($99.7B of $520.3B). Each line names the screens it affects: unpriced energy, screens 1–6; Unattributed supplier, screens 3 and 6; customer revenue left out, screen 5. Under any filter each line is recomputed or says "cannot be known"; the customer revenue line says "cannot be known" when a fuel is chosen (customer sales aren't split by fuel) or the year is 2025 (no customer data).

### Every screen
- **AC-42** (all questions, rule G5): Given any of the six screens, when it is shown, then it ends with a "What we'd change & why" box that cites at least one figure shown on that screen.

### 2025 comparison (screens 1, 3, 4 and 6)
- **AC-43** (questions 1, 7, 10, 17): Given 2025 selected against 2024 with "Same months, same plants" on, when the tiles are shown, then 704 plants are included and, for January–November, spend goes $45.29B → $56.37B (+24.5%), energy bought 17.975B → 18.031B MMBtu (+0.3%) and cost per MMBtu $2.630 → $3.295 (+25.3%); with the switch off the page shows the raw January–November figures ($48.45B → $56.38B) labelled "plants differ between years."
- **AC-44** (questions 1, 7, 10, 17): Given the same selection, when the plant list is expanded, then it shows the 249 plants that reported in January–November 2024 but not yet in 2025 (6.4% of that 2024 energy, $3.17B of spend) and notes 3 plants that are new in 2025.

## Out of scope
- Forecasting next year's fuel prices
- Plant-level operations (outages, efficiency)
- Any view that doesn't support a decision above
- Energy sources that are not purchased fuel (nuclear, hydro, wind, solar): the database records fuel purchases only
- Years before 2015: the fuel data starts in 2015
- Outside data (market price feeds, weather, anything not in `meridian_power`), including Finance's figure: it is not on the dashboard, and the page tells Billy Bob what to compare it with
- Merging related supplier names by guesswork (for example "arch" and "arch coal sales"); the page states this as a limit instead
- A what-if or scenario tool (for example "shift 20% of coal contracts to spot"): the dashboard shows estimated savings under the 10% rule (AC-30) and nothing that depends on untested assumptions about how prices would react
- Naming specific replacement suppliers: the data shows who delivered, not who else could (AC-23); the recommendation boxes say whether and where to look
- Downloads, exports and emailed alerts or updates: Billy Bob presents from the screen, and the browser's own print-to-PDF covers handing someone a copy
