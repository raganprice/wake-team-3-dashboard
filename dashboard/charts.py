"""Every headline, number tile, and chart on the dashboard, in one house style.

design.md states the style rules in words; this module is where they live in
code. Views call these helpers instead of drawing charts directly, so a view
built by any teammate, in any session, looks like the rest of the dashboard.
To change the look, change the rule in design.md and the matching line here
(and the theme in .streamlit/config.toml), never one view at a time.
In Make it yours the look is the team's to change: change it here and in
design.md in the same commit.

Number kinds: "money" ($1,234, or $5.65 under $10), "count" (1,234),
"percent" (12.3%, from a fraction such as 0.123), "score" (0.97, a
correlation from -1 to 1), "price" ($2.699, dollars per MMBtu to the three
decimals spec.md checks).
"""

import re

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# The accent marks what the headline is about; everything else is neutral.
# Red is kept for a loss or a miss. The accent matches primaryColor in
# .streamlit/config.toml.
# Control room palette (Make it yours, 2026-12-06): amber on navy.
ACCENT = "#F5A623"
NEUTRAL = "#5C6B82"
NEGATIVE = "#E5534B"
TEXT = "#E3E9F2"
GRID = "#22304A"

# d3 formats for chart labels, Python formats for headline numbers. Money
# under $10 keeps its cents: a $5.65 average order must not read as $6.
_D3 = {"money": "$,.0f", "count": ",.0f", "percent": ".1%", "cents": "$,.2f", "score": ".2f",
       "price": "$,.3f", "index": ".1f"}
_PY = {
    "money": "${:,.0f}", "count": "{:,.0f}", "percent": "{:.1%}", "cents": "${:,.2f}",
    "score": "{:.2f}", "price": "${:,.3f}",
    "index": "{:.1f}",  # an index (start year = 100): 121.4
}


# The control room look beyond the theme: monospace numbers, the circuit
# label and the breaker-panel menu on every screen, the cover's cards and
# power line, and the action panel. Decoration never touches a chart.
CONTROL_ROOM_CSS = """
<style>
[data-testid="stMetricValue"], .cr-eyebrow, .cr-move {
  font-family: 'IBM Plex Mono', monospace !important;
}
.cr-eyebrow { color: #F5A623; letter-spacing: .14em; font-size: .8rem; }
/* Make it yours: the dashboard's name and tagline, cover only. */
.cr-wordmark { font-family: 'IBM Plex Mono', monospace; font-weight: 600; font-size: 2.6rem;
  letter-spacing: .06em; text-transform: uppercase; margin: 0; line-height: 1.1; }
.cr-tagline { color: #F5A623; font-size: 1.05rem; margin: .2rem 0 .6rem; }
.cr-move { color: #F5A623; letter-spacing: .12em; font-size: .78rem; font-weight: 600; }
[data-testid="stVerticalBlockBorderWrapper"]:has(.cr-move) {
  border-top: 3px solid #F5A623 !important;
}
.cr-banner svg { width: 100%; height: 110px; display: block; }
.cr-banner .wire { fill: none; stroke: #3A4A66; stroke-width: 1.5; }
.cr-banner .tw { fill: none; stroke: #4A5B78; stroke-width: 2; }
.cr-banner .pulse { fill: none; stroke: #F5A623; stroke-width: 3; filter: url(#glow);
  stroke-dasharray: 70 2100; stroke-dashoffset: 2170; animation: cr-run 3.2s linear infinite; }
.cr-banner .p1 { animation-delay: 1.1s; } .cr-banner .p2 { animation-delay: 2.2s; }
.cr-banner .bolt { fill: #FFD27A; filter: url(#glow); opacity: 0;
  animation: cr-flash 7s steps(1) infinite; }
@keyframes cr-run { to { stroke-dashoffset: 0; } }
@keyframes cr-flash { 0%, 91% { opacity: 0; } 92% { opacity: 1; } 93% { opacity: .2; }
  94% { opacity: 1; } 96%, 100% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .cr-banner .pulse, .cr-banner .bolt { animation: none; }
}
.cr-lamp { display: inline-block; width: .55rem; height: .55rem; border-radius: 50%;
  background: #F5A623; box-shadow: 0 0 6px 2px rgba(245,166,35,.55); margin-right: .5rem; }
/* The sidebar menu as a breaker panel: a screwed-down housing, one breaker
   per screen, the screen on view switched ON with its lever up and lit. */
[data-testid="stSidebar"] [data-testid="stRadio"] > label { display: none; }
[data-testid="stSidebar"] [role="radiogroup"] {
  position: relative; gap: .4rem; padding: 2.1rem .7rem 1rem;
  border: 1px solid #33425C; border-radius: 6px;
  background:
    radial-gradient(circle at 10px 10px, #5C6B82 2.5px, transparent 3.5px),
    radial-gradient(circle at calc(100% - 10px) 10px, #5C6B82 2.5px, transparent 3.5px),
    radial-gradient(circle at 10px calc(100% - 10px), #5C6B82 2.5px, transparent 3.5px),
    radial-gradient(circle at calc(100% - 10px) calc(100% - 10px), #5C6B82 2.5px, transparent 3.5px),
    linear-gradient(180deg, #1B2538, #121A2B);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06), 0 4px 14px rgba(0,0,0,.45); }
[data-testid="stSidebar"] [role="radiogroup"]::before {
  content: "MAIN PANEL · MERIDIAN POWER"; position: absolute; top: .7rem; left: 0; right: 0;
  text-align: center; font-family: 'IBM Plex Mono', monospace; font-size: .68rem;
  letter-spacing: .16em; color: #8A99B2; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] {
  width: 100%; margin: 0; padding: .45rem .6rem; background: #0E1626;
  border: 1px solid #22304A; border-radius: 3px; box-shadow: inset 0 1px 2px rgba(0,0,0,.5);
  font-family: 'IBM Plex Mono', monospace; font-size: .8rem; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div { display: flex; align-items: center; gap: .6rem; width: 100%; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div::after {
  content: "OFF"; margin-left: auto; padding-left: .4rem; font-size: .66rem;
  letter-spacing: .12em; color: #5C6B82; }
[data-testid="stSidebar"] [data-testid="stRadioOption"]:is([data-selected="true"], :has(input:checked)) { border-color: #F5A623; background: #1A2238; }
[data-testid="stSidebar"] [data-testid="stRadioOption"]:is([data-selected="true"], :has(input:checked)) > div::after { content: "ON"; color: #F5A623; text-shadow: 0 0 6px rgba(245,166,35,.6); }
/* The breaker switch: a slot with a lever, down when off, up and lit when on. */
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {
  display: flex !important; flex-direction: column; justify-content: flex-end;
  width: .8rem !important; min-width: .8rem !important; height: 1.35rem !important;
  margin: 0 !important; padding: 2px !important; border-radius: 2px !important;
  background: #070C16 !important; border: 1px solid #3A4A66 !important; box-shadow: none !important; }
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child > div {
  display: block !important; width: 100% !important; height: 45% !important;
  border-radius: 1px !important; background: #5C6B82 !important; transform: none !important;
  opacity: 1 !important; }
[data-testid="stSidebar"] [data-testid="stRadioOption"]:is([data-selected="true"], :has(input:checked)) > div > div:first-child { justify-content: flex-start; border-color: #F5A623 !important; }
[data-testid="stSidebar"] [data-testid="stRadioOption"]:is([data-selected="true"], :has(input:checked)) > div > div:first-child > div {
  background: #F5A623 !important; box-shadow: 0 0 6px 2px rgba(245,166,35,.55); }
.cr-tag { margin-left: .9rem; padding: .12rem .5rem; border: 1px solid #F5A623;
  border-radius: 3px; background: #1E1A10; letter-spacing: .1em; }
/* Headline tiles as panel gauges: recessed, monospace, a lit amber top edge. */
[data-testid="stMain"] [data-testid="stMetric"] {
  background: #0E1626; border: 1px solid #22304A; border-top: 2px solid #F5A623;
  border-radius: 4px; padding: .7rem .9rem; box-shadow: inset 0 1px 3px rgba(0,0,0,.5); }
[data-testid="stMain"] [data-testid="stMetricLabel"] {
  font-family: 'IBM Plex Mono', monospace; text-transform: uppercase;
  letter-spacing: .08em; font-size: .72rem; color: #8A99B2; }
/* On the cover the card is the panel already: its number stands bare. */
[data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"]:has(.cr-move) [data-testid="stMetric"] {
  background: none; border: none; box-shadow: none; padding: 0; }
/* "Next circuit": a plug on the right slides into a socket on the button's
   edge on hover, and the button glows. */
.st-key-nav_next button {
  position: relative; justify-content: flex-start; padding-right: 4.6rem;
  overflow: hidden; transition: box-shadow .35s ease; }
.st-key-nav_next button::after {
  content: ""; position: absolute; right: 1.55rem; top: 50%; width: 2.2rem; height: 1.1rem;
  transform: translate(0, -50%); transition: transform .35s ease; z-index: 1;
  background: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 20'><path d='M0 10H12' stroke='%230B1220' stroke-width='2.5'/><rect x='12' y='3' width='14' height='14' rx='2.5' fill='%230B1220'/><rect x='26' y='6' width='9' height='2.6' rx='1' fill='%230B1220'/><rect x='26' y='11.4' width='9' height='2.6' rx='1' fill='%230B1220'/></svg>") no-repeat center / contain; }
.st-key-nav_next button::before {
  content: ""; position: absolute; right: 0; top: 50%; width: .8rem; height: 1.5rem;
  transform: translateY(-50%); z-index: 2; transition: filter .35s ease;
  background: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 14 26'><rect width='14' height='26' rx='2.5' fill='%230B1220'/><rect x='2' y='8' width='8' height='2.6' rx='1' fill='%233A4A66'/><rect x='2' y='15.4' width='8' height='2.6' rx='1' fill='%233A4A66'/></svg>") no-repeat center / contain; }
.st-key-nav_next button:hover { box-shadow: 0 0 16px 2px rgba(245,166,35,.5); }
.st-key-nav_next button:hover::after { transform: translate(.62rem, -50%); }
.st-key-nav_next button:hover::before {
  filter: drop-shadow(0 0 4px rgba(245,166,35,.9));
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 14 26'><rect width='14' height='26' rx='2.5' fill='%230B1220'/><rect x='2' y='8' width='8' height='2.6' rx='1' fill='%23FFE3A3'/><rect x='2' y='15.4' width='8' height='2.6' rx='1' fill='%23FFE3A3'/></svg>"); }
@media (prefers-reduced-motion: reduce) {
  .st-key-nav_next button::after { transition: none; }
  .st-key-nav_next button:hover::after { transform: translate(0, -50%); }
}
/* Tabs as readout selectors: monospace labels, the open one lit amber. */
[data-testid="stTabs"] [role="tab"] p {
  font-family: 'IBM Plex Mono', monospace; font-size: .82rem; letter-spacing: .03em; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p { color: #F5A623; }
/* "What we'd change & why": an action panel with an amber edge. */
[class*="st-key-cr_action"] [data-testid="stAlertContainer"] {
  background: #1E1A10 !important; border-left: 4px solid #F5A623; color: #F3E6C8; }
</style>
"""


def control_room() -> None:
    """Load the control room styles; call once per page, before any screen."""
    st.markdown(CONTROL_ROOM_CSS, unsafe_allow_html=True)
    st.markdown(tile_wrap_css(), unsafe_allow_html=True)


def tile_wrap_css() -> str:
    """The style rules that show every tile's number and label in full.

    Streamlit cuts a long tile value or label to one line ending in "…"
    ("4 of 4 fu…", "ENERGY WITH NO COST REP…"). These rules let the text
    inside each tile's value and label wrap onto a second line instead, with
    nothing hidden. control_room() loads them on every page, the cover too.
    """
    return """<style>
/* Reach every layer inside the value, label and comparison line: Streamlit
   puts its one-line cut on an inner wrapper, not the part itself. */
[data-testid="stMetricValue"] div, [data-testid="stMetricValue"] p,
[data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p,
[data-testid="stMetricDelta"] div, [data-testid="stMetricDelta"] p {
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; overflow-wrap: break-word; }
</style>"""


def circuit_label(number: int, name: str, move: str | None = None) -> None:
    """The small label that opens each screen: a lit lamp, the circuit's name
    and, on a screen that proves one of the cover's moves, which one."""
    tag = f"<span class='cr-tag'>⚡ BACKS {move.upper()}</span>" if move else ""
    st.markdown(f"<p class='cr-eyebrow'><span class='cr-lamp'></span>"
                f"CIRCUIT {number:02d} · {name.upper()}{tag}</p>", unsafe_allow_html=True)


def _kind(kind: str, largest: float) -> str:
    return "cents" if kind == "money" and abs(largest) < 10 else kind


def _short(value: float, kind: str) -> str | None:
    """Money and counts of a million or more, shortened: $53.9B, $153.6M, 20.9B."""
    if kind not in ("money", "count") or abs(value) < 1e6:
        return None
    div, unit = (1e9, "B") if abs(value) >= 1e9 else (1e6, "M")
    sign = "-" if value < 0 else ""
    dollar = "$" if kind == "money" else ""
    return f"{sign}{dollar}{abs(value) / div:,.1f}{unit}"


def fmt(value, kind: str) -> str:
    """One number written the house way, for headlines and captions."""
    value = float(value)
    return _short(value, kind) or _PY[_kind(kind, value)].format(value)


def exact(value, kind: str, unit: str) -> str:
    """A figure at the precision spec.md checks, for captions and tables.

    unit "B": billions to three decimals ($53.889B, 20.891B); "M": millions
    to one decimal ($5,479.3M); "": three decimals ($2.699 per MMBtu).
    A small amount steps down so it never reads as zero: under 0.1B it is
    given in M (4.2M), under 1M as a plain number (498,235).
    """
    if kind == "percent":  # a share the spec checks to two decimals: 16.05%
        return f"{float(value):.2%}"
    if unit == "B" and abs(float(value)) < 1e8:
        unit = "M"
    if unit == "M" and abs(float(value)) < 1e6:
        return fmt(value, kind)
    div, places = {"B": (1e9, 3), "M": (1e6, 1), "": (1, 3)}[unit]
    dollar = "$" if kind == "money" else ""
    sign = "-" if float(value) < 0 else ""
    return f"{sign}{dollar}{abs(float(value)) / div:,.{places}f}{unit}"


def safe(text: str | None) -> str | None:
    """Text with its dollar signs kept as dollars: Streamlit reads a pair of $ as math.

    No text (a tile with no comparison) passes through as None. A $ that is
    already escaped stays as it is, so text escaped twice still reads right.
    """
    return re.sub(r"(?<!\\)\$", r"\\$", text) if text else text


def takeaway(text: str) -> None:
    """The sentence that opens a screen: its main takeaway, with the number."""
    st.title(safe(text))


def headline(takeaway: str, note: str = "") -> None:
    """A section's headline: the takeaway as a sentence, then what it measures.

    takeaway: the answer, with its number ("The South earns 35% of sales").
    note: the metric, its period, and its filters, from the spec.
    """
    st.subheader(safe(takeaway))
    if note:
        st.caption(safe(note))


def kpi_row(tiles: list[dict]) -> None:
    """A row of headline numbers, each against a comparison.

    Each tile is {"label", "value", "kind"} plus, optionally, "delta" (the
    change against the comparison, same kind, written to the same precision
    as the value) and "versus" (what it is compared with, such as "vs last
    year"). A tile that compares two shares passes "was" instead, the earlier
    value and its words ({"value": 0.411, "when": "in 2015"}): a change
    between shares written with % would read as percent growth.

    A tile with kind "text" shows its value as written ("1,046 of 1,192"),
    and its delta, if any, as written too. Give it "arrow": "off" when the
    delta is a comparison rather than a change.
    """
    for column, tile in zip(st.columns(len(tiles)), tiles):
        if tile["kind"] == "text":
            column.metric(tile["label"], tile["value"], safe(tile.get("delta")),
                          delta_color="off", delta_arrow=tile.get("arrow", "auto"))
            continue
        delta, arrow = None, "auto"
        if tile.get("was") is not None:
            before = tile["was"]["value"]
            if tile["value"] == before:  # no change: say so, with no arrow
                arrow, wording = "off", "unchanged from"
            else:
                arrow = "up" if tile["value"] > before else "down"
                wording = f"{arrow} from"
            delta = f"{wording} {fmt(before, tile['kind'])} {tile['was']['when']}"
        elif tile.get("delta") is not None:
            change = float(tile["delta"])
            sign = "+" if change >= 0 else "-"
            value = float(tile["value"])
            precision = _kind(tile["kind"], value)
            delta = sign + (_short(abs(change), tile["kind"])
                            or _PY[precision].format(abs(change)))
            if tile.get("versus"):
                delta += f" {tile['versus']}"
        # Comparisons stay neutral gray: color is kept for the accent and for a loss.
        column.metric(tile["label"], fmt(tile["value"], tile["kind"]),
                      safe(delta), delta_color="off", delta_arrow=arrow)


def ranked_bar(
    df: pd.DataFrame,
    label: str,
    value: str,
    kind: str = "money",
    highlight: str | None = None,
    top: int = 10,
    labels: str | None = None,
    smallest: bool = False,
) -> go.Figure:
    """Items ranked by size: horizontal bars, largest at the top.

    The highlighted item (the largest, unless named) gets the accent color;
    the rest stay neutral. Each bar carries its value, so the chart needs no
    axis numbers or gridlines. `labels` names a column of ready-written bar
    labels, for figures such as signed changes ("+$0.030"). `smallest` ranks
    the lowest values instead, lowest at the top (such as the weakest scores).
    """
    data = df.nsmallest(top, value) if smallest else df.nlargest(top, value)
    focus = highlight if highlight is not None else data.iloc[0][label]
    colors = [ACCENT if item == focus else NEUTRAL for item in data[label]]
    d3 = _D3[_kind(kind, data[value].abs().max())]
    fig = px.bar(data, x=value, y=label, orientation="h")
    precision = _kind(kind, data[value].abs().max())
    written = (list(data[labels]) if labels
               else [_short(v, kind) or _PY[precision].format(v) for v in data[value]])
    fig.update_traces(
        marker_color=colors,
        text=written,
        texttemplate="%{text}",
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{text}<extra></extra>",
    )
    order = "total descending" if smallest else "total ascending"  # first item at the top
    fig.update_yaxes(categoryorder=order, title=None)
    fig.update_xaxes(visible=False, rangemode="tozero")
    low, high = min(data[value].min(), 0), max(data[value].max(), 0)
    if low < 0:  # leave room for the labels outside bars that point left
        room = 0.3 * (high - low)
        fig.update_xaxes(range=[low - room, high + room])
    return _house(fig, height=max(240, 34 * len(data) + 60))


def trend_line(
    df: pd.DataFrame,
    date: str,
    value: str,
    kind: str = "money",
    series: str | None = None,
    highlight: str | None = None,
) -> go.Figure:
    """Change over time: a line in the accent color, the latest value labeled.

    With `series`, one line per group: the highlighted group (the first,
    unless named) in the accent, the rest neutral, and each line labeled
    with its name and latest value, so color never carries the meaning alone.
    """
    data = df.sort_values(date)
    d3 = _D3[_kind(kind, data[value].abs().max())]
    if series is None:
        fig = px.line(data, x=date, y=value)
        fig.update_traces(
            line={"color": ACCENT, "width": 3},
            hovertemplate=f"%{{x}}: %{{y:{d3}}}<extra></extra>",
        )
        last = data.iloc[-1]
        fig.add_annotation(
            x=last[date], y=last[value], text=fmt(last[value], kind),
            showarrow=False, xanchor="left", xshift=8, font={"color": ACCENT, "size": 14},
        )
    else:
        focus = highlight if highlight is not None else data[series].iloc[0]
        fig = px.line(data, x=date, y=value, color=series)
        for trace in fig.data:
            color = ACCENT if trace.name == focus else NEUTRAL
            trace.update(
                line={"color": color, "width": 3 if color == ACCENT else 2},
                hovertemplate=f"{trace.name} %{{x}}: %{{y:{d3}}}<extra></extra>",
            )
        ends = data.groupby(series, sort=False).tail(1).sort_values(value)
        span = (data[value].max() - data[value].min()) or 1
        taken = None  # height, in pixels, of the label below
        for _, last in ends.iterrows():
            name = last[series]
            # Lines that end close together get their labels stacked, not overprinted.
            at = (last[value] - data[value].min()) / span * 270
            placed = at if taken is None else max(at, taken + 17)
            taken = placed
            color = ACCENT if name == focus else TEXT
            fig.add_annotation(
                x=last[date], y=last[value], text=f"{name} {fmt(last[value], kind)}",
                showarrow=False, xanchor="left", xshift=8, yshift=placed - at,
                font={"color": color, "size": 14},
            )
    if data[date].nunique() == 1:  # one date: a line has nothing to join, so show points
        fig.update_traces(mode="lines+markers", marker={"size": 10})
    fig.update_xaxes(title=None, showgrid=False)
    fig.update_yaxes(title=None, tickformat=d3, gridcolor=GRID)
    if pd.api.types.is_integer_dtype(data[date]):  # years: whole numbers only
        # A fixed range: left alone, the axis stretches to fit the line labels
        # and shows an empty next year.
        fig.update_xaxes(dtick=1, tickformat="d",
                         range=[data[date].min() - 0.2, data[date].max() + 0.2])
    fig = _house(fig, height=320)
    if series is not None:
        fig.update_layout(margin={"r": 180})  # room for the line labels
    return fig


def show(fig: go.Figure) -> None:
    """Put a chart on the page, full width, without the toolbar."""
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def missing_data(text: str) -> None:
    """The missing-data line that sits above the change box on every screen."""
    st.caption(safe(f"Missing data: {text}"))


def change_box(text: str) -> None:
    """The box that ends every screen: what we'd change, citing a figure shown above."""
    # Keyed so the control room styles can light it as an action panel.
    with st.container(key=f"cr_action_{abs(hash(text))}"):
        st.info(safe(f"**What we'd change & why:** {text}"), icon=":material/bolt:")


def nothing_to_show(what: str = "these filters") -> None:
    """The note shown when a filter leaves no rows."""
    st.info(f"No data for {what}. Widen the filters to see results.")


def _house(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 0, "r": 60, "t": 10, "b": 0},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font={"color": TEXT, "size": 14, "family": "IBM Plex Sans, sans-serif"},
        showlegend=False,
    )
    return fig
