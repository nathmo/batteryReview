"""Cells page — compare bare Li-ion cells on energy, power and cost."""

import plotly.express as px
import streamlit as st

import battery_lib as bl

st.set_page_config(page_title="Cells", page_icon="🔋", layout="wide")
st.title("🔋 Cell comparison")

# --- Sidebar: pulse duration drives the pulse-power metrics ----------------
st.sidebar.header("Model")
pulse_s = st.sidebar.slider(
    "Pulse duration (s)", 0.1, 60.0, 10.0, 0.1,
    help="Moves along the current-vs-time curve. Shorter pulse → higher "
         "allowable current (thermal transient), capped by the voltage-sag "
         "ceiling (V_nom − V_cutoff)/R.",
)

cells = bl.load_cells(pulse_s=pulse_s)

# --- Sidebar: filters ------------------------------------------------------
st.sidebar.header("Filters")


def _multiselect(col, label):
    opts = sorted(x for x in cells[col].dropna().unique())
    return st.sidebar.multiselect(label, opts, default=opts)


chems = _multiselect("Chemistry", "Chemistry")
forms = _multiselect("FormFactor", "Form factor")
makers = _multiselect("Manufacturer", "Manufacturer")

mass_lo, mass_hi = float(cells["Mass_g"].min()), float(cells["Mass_g"].max())
mass_range = st.sidebar.slider("Mass range (g)", mass_lo, mass_hi,
                               (mass_lo, mass_hi))
hide_missing = st.sidebar.checkbox("Hide rows missing Wh/kg", value=False)

flt = cells[
    cells["Chemistry"].isin(chems)
    & cells["FormFactor"].isin(forms)
    & cells["Manufacturer"].isin(makers)
    & cells["Mass_g"].between(*mass_range)
]
if hide_missing:
    flt = flt[flt["Wh_per_kg"].notna()]

if flt.empty:
    st.warning("No cells match the current filters.")
    st.stop()

# Numeric columns available for the configurable widgets.
NUMERIC = [c for c in flt.select_dtypes("number").columns]
CATEG = ["Chemistry", "Manufacturer", "FormFactor"]

tab_overview, tab_explore, tab_rank, tab_data = st.tabs(
    ["Overview", "Configurable explorer", "Rankings", "Data"]
)

with tab_overview:
    st.caption("The two headline trade-offs. Point size = capacity (Ah).")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.scatter(
            flt, x="Wh_per_kg", y="W_per_kg_cont", color="Chemistry",
            size="Capacity_Ah", hover_name="Label", size_max=28,
            labels={"Wh_per_kg": "Specific energy (Wh/kg)",
                    "W_per_kg_cont": "Continuous specific power (W/kg)"},
            title="Energy vs power density",
        )
        st.plotly_chart(fig, use_container_width=True)
    with c2:
        fig = px.scatter(
            flt, x="Wh_per_L", y="EUR_per_kWh", color="Chemistry",
            size="Energy_Wh", hover_name="Label", size_max=28,
            labels={"Wh_per_L": "Energy density (Wh/L)",
                    "EUR_per_kWh": "Cost (€/kWh)"},
            title="Energy density vs cost",
        )
        st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Pulse metrics computed at **{pulse_s:g} s**. "
               "Cells without a datasheet pulse rating fall back to their "
               "continuous rating.")

with tab_explore:
    st.caption("Put any metric on any axis.")
    a, b, c, d = st.columns(4)
    x = a.selectbox("X axis", NUMERIC, index=NUMERIC.index("Wh_per_kg"))
    y = b.selectbox("Y axis", NUMERIC,
                    index=NUMERIC.index("W_per_kg_pulse"))
    color = c.selectbox("Colour", CATEG, index=0)
    size = d.selectbox("Size", ["(none)"] + NUMERIC, index=0)
    logx, logy = st.columns(2)
    log_x = logx.checkbox("log X", value=False)
    log_y = logy.checkbox("log Y", value=False)
    fig = px.scatter(
        flt, x=x, y=y, color=color, hover_name="Label",
        size=None if size == "(none)" else size, size_max=28,
        log_x=log_x, log_y=log_y,
    )
    st.plotly_chart(fig, use_container_width=True)

with tab_rank:
    m1, m2, m3 = st.columns(3)
    metric = m1.selectbox("Rank by", NUMERIC,
                          index=NUMERIC.index("Wh_per_kg"))
    ascending = m2.radio("Order", ["Highest first", "Lowest first"]) \
        == "Lowest first"
    top_n = m3.slider("Show top", 3, len(flt), min(10, len(flt)))
    ranked = flt.dropna(subset=[metric]).sort_values(metric, ascending=ascending) \
        .head(top_n)
    fig = px.bar(ranked, x=metric, y="Label", orientation="h",
                 color="Chemistry", hover_name="Label")
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    st.plotly_chart(fig, use_container_width=True)

with tab_data:
    st.dataframe(flt, use_container_width=True, hide_index=True)
    st.download_button(
        "Download filtered CSV", flt.to_csv(index=False).encode("utf-8"),
        "cells_filtered.csv", "text/csv",
    )
