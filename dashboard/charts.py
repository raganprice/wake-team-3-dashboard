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
    """
    if kind == "percent":  # a share the spec checks to two decimals: 16.05%
        return f"{float(value):.2%}"
    div, places = {"B": (1e9, 3), "M": (1e6, 1), "": (1, 3)}[unit]
    dollar = "$" if kind == "money" else ""
    sign = "-" if float(value) < 0 else ""
    return f"{sign}{dollar}{abs(float(value)) / div:,.{places}f}{unit}"


def safe(text: str) -> str:
    """Text with its dollar signs kept as dollars: Streamlit reads a pair of $ as math."""
    return text.replace("$", r"\$")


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
            column.metric(tile["label"], tile["value"], tile.get("delta"), delta_color="off",
                          delta_arrow=tile.get("arrow", "auto"))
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
        column.metric(tile["label"], fmt(tile["value"], tile["kind"]), delta, delta_color="off",
                      delta_arrow=arrow)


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
    fig.update_xaxes(title=None, showgrid=False)
    fig.update_yaxes(title=None, tickformat=d3, gridcolor=GRID)
    if pd.api.types.is_integer_dtype(data[date]):  # years: whole numbers only
        fig.update_xaxes(dtick=1, tickformat="d")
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
    st.info(safe(f"**What we'd change & why:** {text}"))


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
