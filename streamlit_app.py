"""Commercial Battery Review — Home.

Run with:  streamlit run streamlit_app.py
A companion to the highTorqueDensityMotorReview dashboard, for batteries.
"""

import streamlit as st

import battery_lib as bl

st.set_page_config(page_title="Battery Review", page_icon="🔋", layout="wide")

st.title("🔋 Commercial Battery Review")

st.markdown(
    """
A data-driven comparison of commercial Li-ion cells and packs — the battery
counterpart to [highTorqueDensityMotorReview](https://github.com/nathmo/highTorqueDensityMotorReview).

**Two views** (see the sidebar):

- **Cells** — compare bare cells on energy density (Wh/kg, Wh/L), power density
  (W/kg continuous *and* pulse), and cost ($/kWh). One fully-configurable plot
  lets you put any metric on any axis.
- **Pack Builder** — a great cell only becomes a usable pack if a **BMS** in the
  library supports its series count and current. This page *synthesises* packs
  from `cell + BMS + config` for a target system voltage, and drops them onto the
  same chart as real commercial packs so you can compare "what I could build" vs
  "what I can buy".
"""
)

col1, col2, col3 = st.columns(3)
try:
    cells = bl.load_cells()
    bms = bl.load_bms()
    packs = bl.load_packs()
    col1.metric("Cells", len(cells))
    col2.metric("BMS modules", len(bms))
    col3.metric("Commercial packs", len(packs))
except Exception as exc:  # noqa: BLE001 - surface any data error to the user
    st.error(f"Could not load data: {exc}")

st.divider()

st.subheader("How to read the numbers (terminology traps)")
st.markdown(
    """
- **Capacity / current ratings are meaningless without their test conditions.**
  A cell rated "5.0 Ah @ 0.2C, 25 °C" is not comparable to one rated at 1C. The
  dataset keeps `Capacity_TestRate_C` / `Capacity_TestTemp_C` for exactly this.
- **Current is a curve, not a number.** We model three tiers — *continuous*
  (thermal steady state), *pulse @ duration* (thermal transient), and *fault trip*
  (`ShortCircuitTrip_A`, a protection event **never counted as usable power**).
  Use the pulse-duration slider on each page to move along that curve.
- **Internal resistance (Rint)** gives the voltage-sag pulse ceiling
  `(V_nom − V_cutoff) / R` for free, and the I²R heat under load.
- **$/kWh needs a date + quantity break** to be comparable — prices rot.
- **LFP has a very flat OCV–SoC curve**, which is why LFP state-of-charge is hard
  to gauge; it doesn't affect these rankings but is worth knowing.

Every row carries a `Source` (datasheet URL) and `Notes` (caveats). The seed data
shipped here is *approximate* — verify against datasheets before trusting a ranking.
"""
)

st.caption(
    "Model fidelity: nameplate + derived densities + Rint + optional Peukert. "
    "Scope: Li-ion family (NMC, NCA, LFP, LCO, LMO, LTO, LiPo)."
)
