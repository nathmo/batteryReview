"""Cell detail — the full datasheet + derived model for a single cell.

Reached from the Cells page: clicking a point opens ``Cell_Detail?cell=<index>``
in a new tab. Falls back to a picker when opened without a query parameter.
Shows every field, the derived metrics, and the cell's own current-vs-duration
curve (the same thermal + voltage-sag model used across the app).
"""

import math

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import battery_lib as bl

st.set_page_config(page_title="Cell detail", page_icon="🔬", layout="wide")

# Columns added by add_cell_metrics() — everything else is a raw datasheet field.
_DERIVED = {
    "Label", "Volume_L", "Energy_Wh", "R_ohm", "I_vlim_A", "I_pulse_A",
    "P_cont_W", "P_pulse_W", "Wh_per_kg", "Wh_per_L", "W_per_kg_cont",
    "W_per_L_cont", "W_per_kg_pulse", "W_per_L_pulse", "EUR_per_kWh",
    "EUR_per_kW", "Wh_per_EUR", "Peukert_k",
}
_PROVENANCE = {"EstimatedFields", "HasEstimate"}


def _fmt(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    if isinstance(v, float):
        return f"{v:,.4g}"
    return str(v)


def _kv_table(row, cols):
    data = [{"Field": c, "Value": _fmt(row[c])} for c in cols if c in row]
    return pd.DataFrame(data)


# --- Pick the cell ---------------------------------------------------------
pulse_s = st.sidebar.slider(
    "Pulse duration (s)", 0.1, 60.0, 10.0, 0.1,
    help="Sets the duration for the pulse-power metrics and the marker on the "
         "current curve below.")

cells = bl.load_cells(pulse_s=pulse_s).reset_index(drop=True)

qp = st.query_params.get("cell")
default_idx = 0
if qp is not None:
    try:
        cand = int(qp)
        if 0 <= cand < len(cells):
            default_idx = cand
    except (TypeError, ValueError):
        pass

idx = st.selectbox(
    "Cell", list(cells.index), index=default_idx,
    format_func=lambda i: f"{cells.loc[i, 'Label']}  ·  "
                          f"{cells.loc[i, 'Chemistry']}")
# Keep the URL in sync so this tab is shareable / refresh-safe.
st.query_params["cell"] = str(idx)

row = cells.loc[idx]

st.title(f"🔬 {row['Label']}")
st.caption(f"{_fmt(row.get('Chemistry'))} · {_fmt(row.get('FormFactor'))}")
if row.get("HasEstimate"):
    st.warning(f"Contains estimated (non-datasheet) values: "
               f"{row.get('EstimatedFields')}")

# --- Headline metrics ------------------------------------------------------
# Per-kg (intensive) figures are grouped together in the top row, and absolute
# (extensive) power figures in the row below — keeping "specific power" next
# to "specific energy" instead of next to "pulse power" avoids the two being
# read as directly comparable numbers (they're in different units: W/kg vs W).
m = st.columns(5)
m[0].metric("Nominal voltage", f"{_fmt(row.get('NominalVoltage_V'))} V")
m[1].metric("Capacity", f"{_fmt(row.get('Capacity_Ah'))} Ah")
m[2].metric("Energy", f"{_fmt(row.get('Energy_Wh'))} Wh")
m[3].metric("Specific energy", f"{_fmt(row.get('Wh_per_kg'))} Wh/kg")
m[4].metric("Cont. specific power", f"{_fmt(row.get('W_per_kg_cont'))} W/kg")
m2 = st.columns(3)
m2[0].metric("Cont. power", f"{_fmt(row.get('P_cont_W'))} W")
m2[1].metric(f"Pulse power @ {pulse_s:g}s", f"{_fmt(row.get('P_pulse_W'))} W")
m2[2].metric("€ / kWh", _fmt(row.get("EUR_per_kWh")))

# --- Current-vs-duration curve ---------------------------------------------
st.subheader("Current capability vs pulse duration")

cont_a = row.get("MaxContDischarge_A", math.nan)
pulse_a = row.get("MaxPulse_A", math.nan)
pulse_dur = row.get("PulseDuration_s", math.nan)
i_vlim = row.get("I_vlim_A", math.nan)

if math.isnan(cont_a):
    st.info("No continuous-current rating for this cell — nothing to plot.")
else:
    durations = np.logspace(np.log10(0.1), np.log10(60), 60)
    curve = []
    for t in durations:
        ci = bl.thermal_pulse_current(cont_a, pulse_a, pulse_dur, float(t))
        if not math.isnan(i_vlim):
            ci = min(ci, i_vlim) if not math.isnan(ci) else i_vlim
        curve.append(ci)

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=durations, y=curve, mode="lines", name="Allowable current",
        line=dict(width=3)))
    fig.add_hline(y=cont_a, line_dash="dot", line_color="green",
                  annotation_text="Continuous", annotation_position="right")
    if not math.isnan(i_vlim):
        fig.add_hline(y=i_vlim, line_dash="dash", line_color="red",
                      annotation_text="Voltage-sag ceiling (V_nom−V_cut)/R",
                      annotation_position="right")
    if not math.isnan(pulse_a) and not math.isnan(pulse_dur):
        fig.add_trace(go.Scatter(
            x=[pulse_dur], y=[pulse_a], mode="markers",
            name="Datasheet pulse point",
            marker=dict(size=11, symbol="star", color="orange")))
    # Marker at the currently-selected pulse duration.
    sel_i = bl.thermal_pulse_current(cont_a, pulse_a, pulse_dur, pulse_s)
    if not math.isnan(i_vlim):
        sel_i = min(sel_i, i_vlim) if not math.isnan(sel_i) else i_vlim
    fig.add_trace(go.Scatter(
        x=[pulse_s], y=[sel_i], mode="markers",
        name=f"@ {pulse_s:g}s → {sel_i:,.1f} A",
        marker=dict(size=12, symbol="circle-open", color="black",
                    line=dict(width=3))))
    fig.update_layout(
        xaxis=dict(title="Pulse duration (s)", type="log"),
        yaxis=dict(title="Allowable current (A)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Adiabatic-above-continuous thermal model, capped by the "
               "voltage-sag ceiling. `ShortCircuitTrip` is a protection event "
               "and is never plotted as usable current.")

# --- All fields ------------------------------------------------------------
raw_cols = [c for c in cells.columns
            if c not in _DERIVED and c not in _PROVENANCE
            and c not in ("Source", "Notes")]
derived_cols = [c for c in cells.columns if c in _DERIVED and c != "Label"]

left, right = st.columns(2)
with left:
    st.subheader("Datasheet fields")
    st.dataframe(_kv_table(row, raw_cols), use_container_width=True,
                 hide_index=True)
with right:
    st.subheader("Derived metrics")
    st.dataframe(_kv_table(row, derived_cols), use_container_width=True,
                 hide_index=True)

src = row.get("Source")
if isinstance(src, str) and src.strip():
    st.markdown(f"**Source:** [{src}]({src})")
notes = row.get("Notes")
if isinstance(notes, str) and notes.strip():
    st.markdown("**Notes**")
    st.write(notes)

st.divider()
st.markdown("[← Back to the Cells comparison](Cells)")
