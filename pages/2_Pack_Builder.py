"""Pack Builder — synthesise packs from cell + BMS + config and compare them
against commercial packs.

The BMS constraint lives here: a cell + BMS + (nS, mP) combination is only
synthesised when the BMS supports that series count and the chemistry matches.
A great cell with no compatible BMS therefore yields no pack at the target
voltage — no hard exclusion needed, the constraint emerges from the data.
"""

import pandas as pd
import plotly.express as px
import streamlit as st

import battery_lib as bl

st.set_page_config(page_title="Pack Builder", page_icon="🧱", layout="wide")
st.title("🧱 Pack Builder")

cells = bl.load_cells()
bms = bl.load_bms()
packs = bl.load_packs()

# --- Sidebar: synthesis parameters -----------------------------------------
st.sidebar.header("Target system")
target_v = st.sidebar.number_input("Nominal voltage (V)", 3.0, 900.0, 48.0, 1.0)
tol_pct = st.sidebar.slider("Voltage tolerance (±%)", 0.0, 30.0, 10.0, 1.0)
pulse_s = st.sidebar.slider("Pulse duration (s)", 0.1, 60.0, 10.0, 0.1)

st.sidebar.header("Parallel counts (mP) to try")
mp_values = st.sidebar.multiselect("mP", [1, 2, 3, 4, 6, 8, 10],
                                   default=[1, 2, 4])

st.sidebar.header("Synthesis overhead")
mass_overhead = st.sidebar.slider("Mass overhead ×", 1.0, 1.5, 1.15, 0.01,
                                  help="Case, wiring, welds vs bare cells+BMS.")
packing_factor = st.sidebar.slider("Volumetric packing factor", 0.4, 0.95, 0.75,
                                   0.01, help="Cylindrical cells never fill "
                                   "100% of a box; ~0.75 typical.")
assembly_eur = st.sidebar.slider("Assembly cost (€)", 0.0, 200.0, 20.0, 5.0)

st.sidebar.header("Component pools")
cell_pool = st.sidebar.multiselect(
    "Cells", cells["Model"].tolist(), default=cells["Model"].tolist())
bms_pool = st.sidebar.multiselect(
    "BMS", bms["Model"].tolist(), default=bms["Model"].tolist())

cells_sel = cells[cells["Model"].isin(cell_pool)]
bms_sel = bms[bms["Model"].isin(bms_pool)]

# --- Synthesise + merge with commercial ------------------------------------
synth = bl.synthesize_packs(
    cells_sel, bms_sel, target_v=target_v, tol_pct=tol_pct,
    mp_values=tuple(mp_values) or (1,), pulse_s=pulse_s,
    mass_overhead=mass_overhead, packing_factor=packing_factor,
    assembly_eur=assembly_eur,
)
commercial = bl.commercial_packs_normalized(packs)

c1, c2 = st.columns(2)
c1.metric("Synthesised packs", len(synth))
c2.metric("Commercial packs", len(commercial))

if synth.empty:
    st.info(
        f"No **cell + BMS** combination in the selected pools can build a "
        f"{target_v:g} V (±{tol_pct:g}%) pack. That is the BMS constraint at "
        "work — widen the tolerance, add a BMS covering the needed series "
        "count, or lower the target voltage."
    )

merged = pd.concat([synth, commercial], ignore_index=True)
if merged.empty:
    st.stop()

# --- Multi-parameter filter panel ------------------------------------------
st.subheader("Filter")
NUMERIC = [c for c in merged.select_dtypes("number").columns]
kinds = st.multiselect("Show", ["synthesized", "commercial"],
                       default=["synthesized", "commercial"])
filtered = merged[merged["Source_kind"].isin(kinds)]

filter_cols = st.multiselect(
    "Add numeric filters (e.g. Cost_EUR < X and NominalVoltage_V > Y)",
    NUMERIC, default=[])
keep_missing = st.checkbox("Keep rows missing a filtered metric", value=True)

for col in filter_cols:
    series = filtered[col].dropna()
    if series.empty:
        continue
    lo, hi = float(series.min()), float(series.max())
    if lo == hi:
        hi = lo + 1.0
    sel_lo, sel_hi = st.slider(col, lo, hi, (lo, hi))
    mask = filtered[col].between(sel_lo, sel_hi)
    if keep_missing:
        mask = mask | filtered[col].isna()
    filtered = filtered[mask]

if filtered.empty:
    st.warning("No packs match the current filters.")
    st.stop()

# --- The one fully-configurable plot ---------------------------------------
st.subheader("Configurable plot")
a, b, c, d = st.columns(4)
x = a.selectbox("X axis", NUMERIC, index=NUMERIC.index("Wh_per_kg"))
y = b.selectbox("Y axis", NUMERIC, index=NUMERIC.index("W_per_kg_cont"))
color = c.selectbox("Colour", ["Source_kind", "Chemistry", "Config", "Cell",
                               "BMS"], index=0)
size = d.selectbox("Size", ["(none)"] + NUMERIC, index=0)
logx, logy = st.columns(2)
log_x = logx.checkbox("log X", value=False)
log_y = logy.checkbox("log Y", value=False)

fig = px.scatter(
    filtered, x=x, y=y, color=color, hover_name="Label",
    symbol="Source_kind",
    size=None if size == "(none)" else size, size_max=26,
    log_x=log_x, log_y=log_y,
)
st.plotly_chart(fig, use_container_width=True)
st.caption(
    f"Continuous vs pulse power at **{pulse_s:g} s**: the binding limit can "
    "cross over — the BMS often caps continuous current while the cells cap "
    "short bursts (or vice versa). Try plotting `W_per_kg_cont` vs "
    "`W_per_kg_pulse`. `ShortCircuitTrip_A` is never included in any power figure."
)

# --- Table + download ------------------------------------------------------
st.subheader("Data")
st.dataframe(filtered, use_container_width=True, hide_index=True)
st.download_button(
    "Download filtered CSV", filtered.to_csv(index=False).encode("utf-8"),
    "packs_filtered.csv", "text/csv",
)
