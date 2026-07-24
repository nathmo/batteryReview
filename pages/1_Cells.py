"""Cells page — compare bare Li-ion cells on energy, power and cost.

The two data-driven tabs (Configurable explorer, Rankings) share three ideas
from ``ui_helpers``: per-spec range sliders to keep only comparable cells, a
numerator / denominator (± √) *composite* metric for any axis or score, and a
full-row hover so the tooltip shows every field. Clicking a point opens that
cell's detail page in a new tab.
"""

import plotly.express as px
import streamlit as st

import battery_lib as bl
import ui_helpers as ui

st.set_page_config(page_title="Cells", page_icon="🔋", layout="wide")
st.title("🔋 Cell comparison")


def _clicked_id(event):
    """Row index of the clicked point, or None. Uses customdata[0] (= the cell's
    dataframe index), which Streamlit returns in the selection payload."""
    selection = (event or {}).get("selection") or {}
    points = selection.get("points") or []
    if not points:
        return None
    cd = points[0].get("customdata")
    if not cd:
        return None
    try:
        return int(cd[0])
    except (TypeError, ValueError):
        return None


def _open_detail_link(rid, cells):
    """Prominent 'open in new tab' link for a clicked cell. Streamlit reruns on
    the click (breaking the browser gesture chain), so a real anchor the user
    clicks is the reliable way to reach a new tab — no popup-blocker fight."""
    if rid is None or rid not in cells.index:
        return
    label = cells.loc[rid, "Label"]
    st.markdown(
        f'<a href="Cell_Detail?cell={rid}" target="_blank" rel="noopener '
        f'noreferrer" style="font-size:1.05rem;font-weight:600;">'
        f"↗ Open the full detail page for {label} in a new tab</a>",
        unsafe_allow_html=True,
    )


# --- Sidebar: pulse duration drives the pulse-power metrics ----------------
st.sidebar.header("Model")
pulse_s = st.sidebar.slider(
    "Pulse duration (s)", 0.1, 60.0, 10.0, 0.1,
    help="Moves along the current-vs-time curve. Shorter pulse → higher "
         "allowable current (thermal transient), capped by the voltage-sag "
         "ceiling (V_nom − V_cutoff)/R.",
)

cells = bl.load_cells(pulse_s=pulse_s)
# Some scraped cells have no published chemistry/form factor — keep them
# visible under an explicit "(unknown)" bucket instead of silently dropping.
for _col in ("Chemistry", "FormFactor"):
    cells[_col] = cells[_col].fillna("(unknown)")

# --- Sidebar: categorical filters ------------------------------------------
st.sidebar.header("Filters")


def _multiselect(col, label):
    opts = sorted(x for x in cells[col].dropna().unique())
    return st.sidebar.multiselect(label, opts, default=opts)


chems = _multiselect("Chemistry", "Chemistry")
forms = _multiselect("FormFactor", "Form factor")
makers = _multiselect("Manufacturer", "Manufacturer")
hide_missing = st.sidebar.checkbox("Hide rows missing Wh/kg", value=False)
hide_est = st.sidebar.checkbox(
    "Hide rows with any estimated value", value=False,
    help="Estimated (non-datasheet) values are scraped as ESTIMATED<n>; "
         "this drops any cell carrying one.")

flt = cells[
    cells["Chemistry"].isin(chems)
    & cells["FormFactor"].isin(forms)
    & cells["Manufacturer"].isin(makers)
]
if hide_missing:
    flt = flt[flt["Wh_per_kg"].notna()]
if hide_est:
    flt = flt[~flt["HasEstimate"]]

if flt.empty:
    st.warning("No cells match the current filters.")
    st.stop()

# Numeric columns available for the configurable widgets, plus the full-row
# hover field order (Label first, then everything else).
NUMERIC = list(flt.select_dtypes("number").columns)
CATEG = ["Chemistry", "Manufacturer", "FormFactor"]
HOVER_COLS = ["Label"] + [c for c in flt.columns if c != "Label"]

tab_overview, tab_explore, tab_rank, tab_data = st.tabs(
    ["Overview", "Configurable explorer", "Rankings", "Data"]
)

with tab_overview:
    st.caption("The two headline trade-offs. Point size = capacity (Ah).")
    c1, c2 = st.columns(2)
    with c1:
        d, scol = ui.safe_size(flt, "Capacity_Ah")
        fig = px.scatter(
            d, x="Wh_per_kg", y="W_per_kg_cont", color="Chemistry",
            size=scol, hover_name="Label", size_max=28,
            labels={"Wh_per_kg": "Specific energy (Wh/kg)",
                    "W_per_kg_cont": "Continuous specific power (W/kg)"},
            title="Energy vs power density",
        )
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        d, scol = ui.safe_size(flt, "Energy_Wh")
        fig = px.scatter(
            d, x="Wh_per_L", y="EUR_per_kWh", color="Chemistry",
            size=scol, hover_name="Label", size_max=28,
            labels={"Wh_per_L": "Energy density (Wh/L)",
                    "EUR_per_kWh": "Cost (€/kWh)"},
            title="Energy density vs cost",
        )
        st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Pulse metrics computed at **{pulse_s:g} s**. "
               "Cells without a datasheet pulse rating fall back to their "
               "continuous rating.")

with tab_explore:
    st.caption("Put any metric — or a composite numerator/denominator (± √) — "
               "on either axis. Hover shows the whole row; click a point to "
               "open that cell's detail page in a new tab.")

    fdf = ui.spec_range_filters(
        flt, NUMERIC, key="expl_filter",
        label="Restrict to ranges (only compare cells inside every range)",
        help="Pick any specs, then drag each slider to keep only cells in "
             "that band.")
    if fdf.empty:
        st.warning("No cells left after the range filters.")
        st.stop()

    xcol, ycol = st.columns(2)
    xvals, xname = ui.composite_axis(
        fdf, NUMERIC, key="expl_x", label="X axis", default_num="Wh_per_kg",
        container=xcol)
    yvals, yname = ui.composite_axis(
        fdf, NUMERIC, key="expl_y", label="Y axis",
        default_num="W_per_kg_pulse", container=ycol)

    o1, o2, o3, o4 = st.columns(4)
    color = o1.selectbox("Colour", CATEG, index=0, key="expl_color")
    size = o2.selectbox("Size", [ui.NONE] + NUMERIC, index=0, key="expl_size")
    log_x = o3.checkbox("log X", value=False, key="expl_logx")
    log_y = o4.checkbox("log Y", value=False, key="expl_logy")

    plot_df = fdf.copy()
    plot_df["_x"] = xvals
    plot_df["_y"] = yvals
    plot_df["_id"] = plot_df.index
    plot_df["_hover"] = ui.hover_text(plot_df, HOVER_COLS)
    plot_df = plot_df.dropna(subset=["_x", "_y"])

    if plot_df.empty:
        st.warning("No cells have a value for both chosen axes.")
    else:
        plot_df, scol = ui.safe_size(plot_df, size)
        fig = px.scatter(
            plot_df, x="_x", y="_y", color=color, size=scol, size_max=28,
            custom_data=["_id", "_hover"], log_x=log_x, log_y=log_y,
        )
        fig.update_traces(hovertemplate="%{customdata[1]}<extra></extra>")
        fig.update_layout(xaxis_title=xname, yaxis_title=yname)
        event = st.plotly_chart(
            fig, use_container_width=True, on_select="rerun",
            key="explore_scatter")
        _open_detail_link(_clicked_id(event), cells)

with tab_rank:
    st.caption("Rank by any metric or a composite score (numerator/denominator, "
               "each optionally under a √). Click a bar to open its detail page.")

    rdf = ui.spec_range_filters(
        flt, NUMERIC, key="rank_filter",
        label="Restrict to ranges before ranking")
    if rdf.empty:
        st.warning("No cells left after the range filters.")
        st.stop()

    score, sname = ui.composite_axis(
        rdf, NUMERIC, key="rank_score", label="Score", default_num="Wh_per_kg")

    o1, o2 = st.columns(2)
    ascending = o1.radio("Order", ["Highest first", "Lowest first"],
                         key="rank_order") == "Lowest first"
    rdf = rdf.copy()
    rdf["_score"] = score
    rdf["_id"] = rdf.index
    rdf["_hover"] = ui.hover_text(rdf, HOVER_COLS)
    ranked = rdf.dropna(subset=["_score"]).sort_values(
        "_score", ascending=ascending)

    if ranked.empty:
        st.warning("No cells have a value for the chosen score.")
    else:
        max_n = len(ranked)
        top_n = (o2.slider("Show top", 3, max_n, min(15, max_n))
                 if max_n > 3 else max_n)
        ranked = ranked.head(top_n)
        fig = px.bar(
            ranked, x="_score", y="Label", orientation="h", color="Chemistry",
            custom_data=["_id", "_hover"], labels={"_score": sname},
        )
        fig.update_traces(hovertemplate="%{customdata[1]}<extra></extra>")
        fig.update_layout(yaxis={"categoryorder": "total ascending"},
                          xaxis_title=sname)
        event = st.plotly_chart(
            fig, use_container_width=True, on_select="rerun",
            key="rank_bar")
        _open_detail_link(_clicked_id(event), cells)

with tab_data:
    st.dataframe(flt, use_container_width=True, hide_index=True)
    st.download_button(
        "Download filtered CSV", flt.to_csv(index=False).encode("utf-8"),
        "cells_filtered.csv", "text/csv",
    )
