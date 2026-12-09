# Design

How the dashboard looks: each screen as drawn, and the style rules every
chart follows. `/dashkit:design` draws the screens from `spec.md` and builds
`mockup.py`; `/dashkit:review-dashboard` checks the finished app against this
file. The rules live in code in `dashboard/charts.py` and
`.streamlit/config.toml`; change a rule here and there together. Once the
dashboard is finished, the team makes the look its own in Make it yours
(`/dashkit:make-it-yours`).

---

## Screens

### Charts (agreed 2026-11-30, Kylie Judy, Design Lead)

All numbers are 2024 with no filter, from the acceptance criteria in `spec.md`.

| Screen | # | Framed question | Chart | Why |
|---|---|---|---|---|
| 1 Where the money goes | 1 | Fuel share of spend and of energy | Percentage bars, spend and energy side by side | Four parts of a whole; spend 69.7% gas vs. energy 67.9% reads at a glance |
| 1 | 2 | Top 10 state-and-fuel by spend | Ranked bars | Items ranked by size; headline gives the 44.8% running total |
| 1 | 3 | Paying above the going rate | Ranked bars of $ above (top 10), plus a table of prices | Ranked by dollars; table gives exact prices ($3.64 vs. $2.77) |
| 2 Gas vs. coal, and prices | 4 | Has gas overtaken coal? | Line of fuel share by year, plus a table by state | Change over time; the 2018 crossover is visible |
| 2 | 5 | Price vs. 2015, by fuel | Ranked bars of % change, plus a table by state | Ranked by size; table answers "in each state" |
| 2 | 6 | Price vs. fuel-mix effect | Ranked bars: price effect, mix effect, total | Three items by size (–$0.023, +$0.053, +$0.030) |
| 3 Suppliers | 7 | Top suppliers | Percentage bars, top 10; Unattributed on its own line | Ranked shares; spec requires the separate line |
| 3 | 8 | How concentrated, and rising? | Line of the concentration score for coal, gas and petroleum, 2015–2024, plus a table of all four fuels | Petroleum coke (6,688) would flatten the others; the headline names it separately |
| 3 | 9 | If the top supplier had a bad year | Table: fuel, supplier, energy, spend, dependent plants | Exact values he will quote |
| 4 Contract vs. spot | 10 | Is contract cheaper than spot? | Ranked bars of the contract-minus-spot gap by fuel, plus a table of contract, spot and tolling prices | Petroleum (~$19) would flatten side-by-side price bars; the gap answers the question directly |
| 4 | 11 | Plants paying more on contract | Table, top 10 by dollars | Exact plants and prices to look up |
| 4 | 12 | Saving, and price swings | Ranked bars of saving by plant; table of swings (contract vs. spot) | Ranked by size; exact swing figures |
| 5 Fuel cost vs. customer prices | 13 | Indexed change since 2015 | Line, two series (fuel cost, customer price), 2015 = 100 | Change over time |
| 5 | 14 | Where they move together | Ranked bars of the 5 strongest and 5 weakest states; all 46 in an expandable table | 46 bars is too many to read in five seconds |
| 5 | 15 | Fall-together rate | Table by state | Exact rates; headline gives 44.8% |
| 6 Do the numbers tie out | 16 | Dashboard total | Tiles plus the Finance note | One number to compare |
| 6 | 17 | What makes up a difference | Table of bridge lines with amounts | Exact values, line by line |
| 6 | 18 | What can't be known | Table: gap, amount, screens affected | Exact values |

**Headline tiles**

| Screen | Tiles |
|---|---|
| 1 | Spend $53.889B · energy 20.891B MMBtu · $2.699 per MMBtu · energy with no cost reported 4.4% (each against last year) |
| 2 | Gas share 67.9% (41.1% in 2015) · coal share 31.8% (57.9%) · blended $2.699 ($2.669) · states where gas leads coal 33 (19 in 2015) |
| 3 | Top-5 share 16.05% (16.28% in 2023) · Unattributed 9.3% (8.2%) · plants relying on one supplier 1,046 of 1,192 (-45 vs 2023) · named suppliers 684 (910 in 2015) |
| 4 | Contract costlier in 31 of 62 comparisons · estimated saving $153.6M (2024) · $2,310.5M over 10 years · coal spot swing 22.9% vs. 6.4% on contract |
| 5 | Customer price +20.4% · fuel cost +1.1% (both vs 2015) · fell together in 44.8% of years (vs 22.0% when fuel cost rose); a chosen state adds its move-together score against the middle scored state's (TX 0.49 vs 0.43) |
| 6 | Total $53.889B ($64.715B in 2023) · about $56.658B all-in, estimate ($68.104B) · unpriced deliveries about $2,769M, estimate ($3,388.5M) · Unattributed spend $4.963B ($5.899B) |

### Drawings

Signed off on all six screens in `mockup.py` by Kylie Judy (Design Lead,
standing in for the stakeholder), 2026-11-30.

Every screen: the takeaway is computed from the data under the filters chosen;
every section headline states its number; a missing-data line sits above the
"What we'd change & why" box; 2025, where selectable, is labelled "Partial:
Jan–Nov, preliminary". Numbers shown are 2024 with no filter.

#### Cover — Load Dispatch: your three moves (Make it yours, 2026-12-06)

```
SIDEBAR (breaker panel)     | MERIDIAN POWER · FUEL PROCUREMENT CONTROL ROOM · DATABASE meridian_power
 ● Cover: your three moves  | LOAD DISPATCH
 ○ 01 Where the money goes  | Every fuel dollar, routed where it should go.   (amber)
 ○ 02 … ○ 06 (switches,     | ~~~ power line: towers, current pulses (cover only; still under
   ON/OFF readouts)         |     reduced motion) ~~~
                            | Three moves for next year's fuel plan  (2024, last full year)
                            | [MOVE 1 Contracts      ] [MOVE 2 Suppliers      ] [MOVE 3 Where to look]
                            | [$153.6M, 31 plants;   ] [$2.0B on Peabody;     ] [FL gas $3.640 vs    ]
                            | [reopen, don't drop    ] [152 of 200 coal plants] [$2.769, $1.2B above ]
                            | [See the proof: 04     ] [See the proof: 03     ] [See the proof: 01   ]
                            | Say it in the meeting: the 60-second script
                            | [Download the one-page brief (HTML)]
                            | The brief: Billy Bob's email, word for word
                            | [Next ⏚ 01]
```

#### Every screen's frame (Make it yours, 2026-12-06)

The drawings below show each screen's questions in order; since Make it
yours, each question sits in its own tab, labelled with its key number, so
nothing the change box cites is hidden behind a closed tab. Only the first tab
is open when a screen loads: a figure or name the change box cites must be in
the box itself, a tile, a tab label or the first tab, and the missing-data line
names a tab rather than pointing "above" (#86).

```
CIRCUIT 0n · SCREEN NAME  (lamp)  ⚡ BACKS MOVE n  (Screens 1, 3, 4)
Takeaway sentence
[gauge tile] [gauge tile] [gauge tile] [gauge tile]
(Same months, same plants block, when 2025 is chosen)
[ Question A · key number ][ Question B · key number ][ Question C · key number ]
  headline, chart and table of the open tab
Missing data: …
⚡ WHAT WE'D CHANGE & WHY: …   (amber action panel; last content on the screen)
[← The three moves]                                    [Next ⏚ 0n+1]
```

| Screen | Tabs |
|---|---|
| 1 | Spend by fuel · lead fuel's share · Top 10 pairs · share of spend · Above the going rate · $ |
| 2 | Gas vs coal · gas share in end year · Fuel prices · gas % change · Price or mix · net change per MMBtu |
| 3 | Top suppliers · top-5 share · Concentration · fuels rising · If the largest supplier fails · MMBtu |
| 4 | Contract vs spot · fuels where contract is dearer · Plants paying more on contract · count · Saving at spot · $ |
| 5 | Price vs fuel cost · both % changes · Move together · states · Fall together · rate |
| 6 | Compare with Finance · total · Bridge · unpriced estimate · What can't be known · unattributed share |

#### Screen 1 — Where the money goes

```
SIDEBAR                     | Natural gas is 69.7% of fuel spend; 10 state-and-fuel pairs carry
Year        [2024 v]        | 44.8% of it, and $5.6B was paid above the going rate.
State       [All    v]      |
Fuel        [All    v]      | [Spend $53.889B] [Energy 20.891B MMBtu] [$2.699/MMBtu] [No cost 4.4%]
[ ] Same months, same plants|
    (on when 2025 chosen)   | Gas is 69.7% of spend and 67.9% of energy bought
                            |   Q1 · percentage bars: spend | energy, by fuel
                            | 10 state-and-fuel pairs make up 44.8% of spend
                            |   Q2 · ranked bars, top 10 (13 pairs make half, 35 make 80%)
                            | $5,599.8M paid above the going rate, led by FL gas ($1,223.2M)
                            |   Q3 · ranked bars, top 10 · table of prices · "where to look
                            |        first, not a guaranteed saving"
                            | Exact figures: $53.889B; 20.891B MMBtu; $2.699 per MMBtu
                            |   (a small amount in M or plain: 498,235, never 0.000B)
                            | Missing data: 0.924B MMBtu (4.4%) has no cost reported
                            | WHAT WE'D CHANGE & WHY: start price reviews with FL, NC and CA gas,
                            |   $2.7B of the $5.6B above the going rate.
```

With one fuel chosen (AC-45), every fuel share would be 100%, so the screen
leads with that fuel's own figures instead:

- Headline: "Coal: $15.7B of fuel spend and 6.6B MMBtu bought, at $2.47 per
  MMBtu where cost was reported; $1.8B was paid above the going rate."
- First tab, "Spend by fuel · Coal only, $15.7B": a one-line note that one
  fuel is selected, in place of the share bars and share table.
- Where the pairs listed are all of the fuel's spend (TX coal), the pairs tab
  shows amounts, with no 100% share or running total.

#### Screen 2 — Gas vs. coal, and prices

```
SIDEBAR                     | Gas overtook coal in 2018 and is now 67.9% of energy; the blended
Start year  [2015 v]        | price rose 3 cents since 2015, all from the shift in fuel mix.
End year    [2024 v]        |
  (2015–2024 only)          | [Gas 67.9% vs 41.1%] [Coal 31.8% vs 57.9%] [Blended $2.699 vs $2.669]
State       [All    v]      | [Gas leads coal in 33 states vs 19]
                            |
                            | Gas has led coal every year since 2018 (50.7% vs 48.5%)
                            |   Q4 · line of fuel share by year · table: gas leads in 33 states
                            |        (19 in 2015)
                            | Gas got 15.2% cheaper since 2015; coal, petroleum and coke rose
                            |   Q5 · ranked bars of % change by fuel · table by state
                            | Mix added $0.053, prices took away $0.023: net +$0.030
                            |   Q6 · ranked bars: price effect, mix effect, total
                            | Missing data: energy with no cost reported, by year
                            | WHAT WE'D CHANGE & WHY: keep leaning on gas, which is cheaper than
                            |   in 2015 in 38 of 47 states; review coal contracts in the 25
                            |   states where coal rose.
```

#### Screen 3 — Suppliers

```
SIDEBAR                     | Concentration rose for all four fuels since 2015, and 1,046 of
Year        [2024 v]        | 1,192 plant-and-fuel pairs get more than half from one supplier.
State       [All    v]      |
Fuel        [All    v]      | [Top-5 share 16.05%, down from 16.28% in 2023] [Unattributed 9.3%,
[ ] Same months, same plants| up from 8.2%] [1,046 of 1,192 single-supplier, -45 vs 2023]
                            | [Named suppliers 684, down from 910 in 2015]
                            |
                            | The top 5 named suppliers hold 16.05%, led by Peabody (5.22%)
                            |   Q7 · percentage bars, top 10 · "Unattributed spot gas 9.3%"
                            |        on its own line · line: top-5 share by fuel (coal 37.5%,
                            |        gas 17.8%, petroleum 54.1%, coke 100.0%, only 4 suppliers)
                            | Petroleum coke is down to 4 suppliers (score 6,688)
                            |   Q8 · line for coal, gas, petroleum, 2015–2024 · table of all
                            |        four · note: named suppliers fell (coal 362 → 178)
                            | If Peabody had a bad year, 988M MMBtu and $1,982M of coal is exposed
                            |   Q9 · table: fuel, largest supplier, energy, spend, plants
                            |        relying on one · "exposure only"
                            | Missing data: Unattributed 9.3% of energy; similar names not merged
                            | WHAT WE'D CHANGE & WHY: bring in a second supplier at plants that
                            |   rely on one, starting with coal (152 of 200 plants), where
                            |   Peabody alone delivered 988.0M MMBtu of coal (its 990.2M in
                            |   the ranking is all fuels).
```

#### Screen 4 — Contract vs. spot

```
SIDEBAR                     | Contract cost more than spot for all four fuels in 2024; buying 31
Year        [2024 v]        | plants' contract volumes at spot would have saved about $153.6M.
State       [All    v]      |
Fuel        [All    v]      | [Contract costlier 31 of 62] [Saving $153.6M] [$2,310.5M over 10
[ ] Same months, same plants| years] [Coal spot swing 22.9% vs 6.4%]
                            |
                            | Contract cost more than spot for every fuel; gas by under a cent
                            |   Q10 · ranked bars of contract-minus-spot gap by fuel (gas amber) · table of
                            |         contract, spot, tolling · years contract was cheaper,
                            |         2015–2024, one line per fuel and tolling gas, under
                            |         the table · tolling and unknown-label notes
                            | 31 plants paid more on contract, led by H L Spurlock ($3.11 vs $2.55)
                            |   Q11 · table, top 10 by dollars · the 10% rule stated
                            | $153.6M estimated saving; spot coal swings 3.6 times as much
                            |   Q12 · ranked bars of saving by plant · table of price swings
                            |   a fuel drives swing wording only with 5+ of 9 yearly changes on
                            |   both sides; spot within 5% of contract reads "about the same"
                            | Missing data: energy with no cost; no contract label (2 deliveries,
                            |   MMBtu); tolling with no cost
                            | WHAT WE'D CHANGE & WHY: renegotiate the coal contracts at H L
                            |   Spurlock ($35.4M), Cumberland ($22.9M), E C Gaston ($19.8M) and
                            |   Williams ($11.2M) and the gas contract at CPV Towantic ($10.2M):
                            |   $99.5M of $153.6M; keep coal on contract, where spot swings
                            |   22.9% a year against 6.4%. Each plant carries its own saving,
                            |   so the box does not lean on the closed Plants tab (#86).
```

#### Screen 5 — Fuel cost vs. customer prices

```
SIDEBAR                     | Nationally, customer prices rose 20.4% since 2015 while fuel cost
Start year  [2015 v]        | rose 1.1%; the two have moved apart (association only).
End year    [2024 v]        |
State       [All    v]      | [Customer price per MWh (national average) $124.58 +20.4% vs 2015]
Customer    [All    v]      | [Fuel cost per MMBtu (national average) $2.699 +1.1% vs 2015]
                            | [Fell together, all states 44.8% vs 22.0% when fuel cost rose]
                            | (a chosen state adds [Move-together score 0.49 vs 0.43 for the
                            |  middle scored state]; "33 of 46" has no fair comparison, so it
                            |  leads the Move together tab's label instead of a tile, #87)
  class                     |
                            | In the middle state of the 47, the customer price index reached
                            |   121.4 against 104.2 for fuel cost
                            |   Q13 · line: fuel cost and customer price, 2015 = 100
                            | KY, HI and TN move together most; WY, NE and OH least
                            |   Q14 · ranked bars, 5 strongest and 5 weakest · all 46 in an
                            |         expander · "indicative: nine yearly changes per state"
                            | When fuel cost fell, customer price also fell 44.8% of the time
                            |   Q15 · table by state
                            | Missing data: DC and VT have no fuel data; customer prices leave
                            |   out about 19% of revenue; no 2025
                            | WHAT WE'D CHANGE & WHY: don't point to fuel when explaining price
                            |   rises: nationally, customer prices are up 20.4% since 2015
                            |   while fuel cost is up 1.1% (the middle state of the 47:
                            |   customer prices up 21.4%, fuel cost up 4.2%), and across all
                            |   states, when fuel cost fell, customer prices fell only 44.8%
                            |   of the time.
                            | Every figure says whose it is: "national", "middle state" or
                            |   "all states" (or the chosen state's name).
```

#### Screen 6 — Do the numbers tie out

```
SIDEBAR                     | The dashboard's 2024 fuel spend is $53.889B; deliveries with no
Year        [2024 v]        | cost reported would add about $2.8B (estimate).
State       [All    v]      |
Fuel        [All    v]      | [Total $53.889B, -16.7% vs 2023] [~$56.658B all-in, est., -16.8%]
[ ] Same months, same plants| [Unpriced ~$2,769M, est., -18.3%] [Unattributed spend $4.963B, -15.9%]
                            |
                            | Compare $53.889B with Finance's figure for the same scope
                            |   Q16 · tiles · note: "Finance's number is not available to
                            |         this dashboard"
                            | Unpriced deliveries would add about $2,769M (estimate)
                            |   Q17 · table of bridge lines with amounts
                            | Petroleum is 37.0% unpriced; everything else under 5%
                            |   Q18 · table: gap, amount, screens affected
                            | Missing data: the "What can't be known" tab above lists each gap,
                            |   its amount and the screens it affects (#86)
                            | WHAT WE'D CHANGE & WHY: check $53.889B against Finance before the
                            |   review; if it differs, start with the unpriced deliveries (about $2,769M).
```

---

## Make it yours

We turned the dashboard into Billy Bob's own power control panel, so it feels
built for Meridian Power and nobody else. The breaker-switch menu, plug-in
"Next" buttons, circuit labels and the moving power line on the cover all
carry that theme. It also opens on his three moves for next year. Every
screen breaks its questions into tabs that show the key number up front.
Billy Bob can download a one-page brief and use a 60-second script to make
the case in his meeting. We named it **Load Dispatch: every fuel dollar,
routed where it should go.** (Kylie Judy, Design Lead, 2026-12-06.)

---

## Style rules

These are the house style. Until Make it yours, change a rule only for a
reason the stakeholder gives; in Make it yours the look is the team's to
change, with this file updated in the same commit.

### Page

- Each screen opens with one sentence stating the main takeaway, then a row
  of three or four headline numbers (`charts.kpi_row`), each shown against a
  comparison: last year, a target, or the average. A number with no fair
  comparison is replaced or dropped, not kept bare; when the year has none
  (2015 is the first year, 2025 is partial), the tile says so (#87).
- Then one section per framed question, in the order the stakeholder's
  decision needs them, each in its own tab (`question_tabs` in
  `streamlit_app.py`) whose label carries the section's key number. The
  takeaway, tiles, missing-data line and change box stay outside the tabs.
- Each screen opens with its circuit label and ends with the navigation row
  ("← The three moves" and the plug **Next** button), below the change box.
- Filters sit in the sidebar and apply to the whole screen. Their defaults
  show the most recent complete period.
- The cover page, where the app opens, is the exception to the rules above:
  it shows the database's name and the stakeholder brief, word for word, and
  needs no takeaway, headline numbers, or filters. Ours carries the name
  **Load Dispatch** and its tagline, the three moves with links to their
  proof, the meeting script, and the one-page brief download.

### Choosing a chart

| The question compares | Chart | Helper |
|---|---|---|
| Items ranked by size | Horizontal bars, largest at the top | `charts.ranked_bar` |
| Change over time | A line | `charts.trend_line` |
| Shares of a whole (up to five parts) | Horizontal bars of percentages, not a pie | `charts.ranked_bar(kind="percent")` |
| Exact values someone will look up | A table | `st.dataframe` |

Anything else (a distribution, two measures against each other): agree on
the chart with the team before building it, and add a row here.

### Words

- Every section's headline states its takeaway with the number, computed
  from the data: "The South earns 35% of sales", not "Sales by region"
  (`charts.headline`).
- Under the headline, one caption: the metric, its period, and its filters,
  as `spec.md` defines them.
- Labels in plain words, never column names: "Revenue", not
  `total_revenue`. Sentence case.

### Numbers

- Money in whole dollars ($1,234), with cents under $10 ($5.65); counts
  with separators (1,234); percentages to one decimal (12.3%); scores from
  -1 to 1 (a correlation) to two decimals (0.97).
- Money and counts of a million or more are shortened to one decimal with
  M or B ($53.9B, $153.6M, 20.9B MMBtu), so tiles and bar labels stay short
  (changed at the mockup sign-off, 2026-11-30, Kylie Judy for the
  stakeholder: whole-dollar billions crowded the tile row). Headlines may
  give more precision where the spec's checked figure needs it ($53.889B).
- An exact figure never rounds away to zero: under 0.1B it is given in M
  (4.2M), under 1M as a plain number (498,235), never "0.000B" (review F13,
  #84).
- Nothing on a tile is cut off: on every screen and the cover, a tile's
  number and label show in full, wrapping onto a second line rather than
  ending in "…". Labels stay short (about 30 characters at most) so most fit
  on one line (Issue #80, from the dashboard review).
- Tile comparisons are neutral gray, never green or red by default.
- Bars start at zero.

### Color

- Control room palette: navy background `#0B1220`, panels `#131D31`, text
  `#E3E9F2`. One accent, amber `#F5A623`, for what the headline is about;
  slate gray `#5C6B82` for everything else; red `#E5534B` only for a loss or
  a miss. Fonts: IBM Plex Sans, and IBM Plex Mono for numbers and labels.
- A category keeps the same color on every chart: natural gas is amber on
  Screen 4's gap bars, as on Screens 1–2.
- Color never carries a meaning alone: the headline or a label says it too.
- Nothing decorative on a chart: no 3-D, no background images, gridlines
  only where reading a value needs them. Decoration (power line, breaker
  switches, plug buttons, lamps) lives only on the cover and the page
  chrome, never on a chart.

### When there is nothing to show

- A filter that leaves no rows shows a short note (`charts.nothing_to_show`)
  in place of an error or an empty chart.
