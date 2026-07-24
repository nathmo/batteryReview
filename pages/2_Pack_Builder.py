"""Pack Builder — synthesise packs from cell + BMS + config and compare them
against commercial packs.

The BMS constraint lives here: a cell + BMS + (nS, mP) combination is only
synthesised when the BMS supports that series count and the chemistry matches.
Two ways to drive it:
  * **Target voltage** — solve for the series counts that land near a voltage.
  * **Explicit S × P** — you name the series/parallel counts; the page shows
    the resulting pack voltage and full specs.

Beyond the configurable scatter (any composite metric on either axis, full-row
hover, per-spec range filters), a current-vs-duration view draws each pack's
cell-limited and BMS-limited curves and overlays other packs for comparison.
"""

import re

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import battery_lib as bl
import ui_helpers as ui


def _seller(url):
    """Short domain from a Source URL, to disambiguate the same cell/BMS model
    sold by several suppliers."""
    m = re.search(r"https?://([^/]+)", str(url))
    return m.group(1).replace("www.", "") if m else "?"


def _fmt_num(v):
    """Compact number for the out-of-range warning; em dash for missing."""
    return "—" if pd.isna(v) else f"{v:,.4g}"


def _warn_out_of_range_builds(df, filt_meta, max_list=15):
    """Built (synthesised) packs bypass the range sliders, so warn when one is
    kept despite falling outside the selected range, naming the offending
    spec(s), the pack's value, and the allowed band per pack."""
    constraints = filt_meta["constraints"]
    keep_missing = filt_meta["keep_missing"]
    if not constraints:
        return
    built = df[df["Source_kind"] == "synthesized"]
    if built.empty:
        return

    viols = {i: [] for i in built.index}
    for col, lo, hi in constraints:
        vals = pd.to_numeric(built[col], errors="coerce")
        for i in built.index[(vals < lo) | (vals > hi)]:
            viols[i].append(f"{col} {_fmt_num(vals[i])} "
                            f"(range {_fmt_num(lo)}–{_fmt_num(hi)})")
        if not keep_missing:
            for i in built.index[vals.isna()]:
                viols[i].append(f"{col} (no value)")

    flagged = [(built.loc[i, "Label"], v) for i, v in viols.items() if v]
    if not flagged:
        return

    lines = [f"- **{label}** — {'; '.join(v)}" for label, v in flagged[:max_list]]
    extra = len(flagged) - len(lines)
    if extra > 0:
        lines.append(f"- …and {extra} more built pack(s) out of range.")
    st.warning(
        f"{len(flagged)} of your built packs fall outside the selected range "
        "but are shown anyway:\n\n" + "\n".join(lines))


st.set_page_config(page_title="Pack Builder", page_icon="🧱", layout="wide")
st.title("🧱 Pack Builder")

cells = bl.load_cells()
bms = bl.load_bms()
packs = bl.load_packs()

# --- Sidebar: configuration mode -------------------------------------------
st.sidebar.header("Configuration")
mode = st.sidebar.radio(
    "Build packs by", ["Target voltage", "Explicit S × P"],
    help="Target voltage solves for the series counts near a voltage. "
         "Explicit lets you name the series/parallel counts directly.")

target_v = tol_pct = None
series_values = None
enforce_bms_series = True
if mode == "Target voltage":
    target_v = st.sidebar.number_input(
        "Nominal voltage (V)", 3.0, 900.0, 48.0, 1.0)
    tol_pct = st.sidebar.slider("Voltage tolerance (±%)", 0.0, 30.0, 10.0, 1.0)
    mp_default = [1, 2, 4]
else:
    series_values = st.sidebar.multiselect(
        "Series counts (S)", list(range(1, 41)), default=[13],
        help="Pack voltage = S × cell nominal voltage (shown per cell below).")
    enforce_bms_series = st.sidebar.checkbox(
        "Only keep BMS that support the series count", value=True,
        help="Off = show every combination even if no BMS covers that S.")
    mp_default = [1]

pulse_s = st.sidebar.slider("Pulse duration (s)", 0.1, 60.0, 10.0, 0.1)

st.sidebar.header("Parallel counts (mP) to try")
mp_values = st.sidebar.multiselect("mP", [1, 2, 3, 4, 6, 8, 10],
                                   default=mp_default)

st.sidebar.header("Synthesis overhead")
mass_overhead = st.sidebar.slider("Mass overhead ×", 1.0, 1.5, 1.15, 0.01,
                                  help="Case, wiring, welds vs bare cells+BMS.")
packing_factor = st.sidebar.slider("Volumetric packing factor", 0.4, 0.95, 0.75,
                                   0.01, help="Cylindrical cells never fill "
                                   "100% of a box; ~0.75 typical.")
assembly_eur = st.sidebar.slider("Assembly cost (€)", 0.0, 200.0, 20.0, 5.0)

# Index-based selection: many suppliers sell the same model, so Model alone is
# ambiguous — key each option by its row index and show the seller in the label.
cells = cells.reset_index(drop=True)
bms = bms.reset_index(drop=True)
cell_label = {i: f"{cells.loc[i, 'Label']} · {_seller(cells.loc[i, 'Source'])}"
              for i in cells.index}
bms_label = {i: f"{bms.loc[i, 'Manufacturer']} {bms.loc[i, 'Model']} · "
                f"{_seller(bms.loc[i, 'Source'])}" for i in bms.index}

st.sidebar.header("Component pools")
st.sidebar.caption(f"{len(cells)} cells, {len(bms)} BMS available")
cell_sel = st.sidebar.multiselect("Cells (pick a few)", list(cells.index),
                                  default=[], format_func=lambda i: cell_label[i])
bms_sel_idx = st.sidebar.multiselect("BMS", list(bms.index),
                                     default=list(bms.index),
                                     format_func=lambda i: bms_label[i])
cells_sel = cells.loc[cell_sel]
bms_sel = bms.loc[bms_sel_idx]

# --- Synthesise + merge with commercial ------------------------------------
CAP = 3000
commercial = bl.commercial_packs_normalized(packs)
if len(cells_sel) and len(bms_sel):
    if mode == "Target voltage":
        synth = bl.synthesize_packs(
            cells_sel, bms_sel, target_v=target_v, tol_pct=tol_pct,
            mp_values=tuple(mp_values) or (1,), pulse_s=pulse_s,
            mass_overhead=mass_overhead, packing_factor=packing_factor,
            assembly_eur=assembly_eur,
        )
    else:
        synth = bl.synthesize_packs_grid(
            cells_sel, bms_sel, series_values=series_values or [],
            mp_values=tuple(mp_values) or (1,), pulse_s=pulse_s,
            mass_overhead=mass_overhead, packing_factor=packing_factor,
            assembly_eur=assembly_eur, enforce_bms_series=enforce_bms_series,
        )
    if len(synth) > CAP:
        st.warning(f"{len(synth):,} cell×BMS×config combinations from your "
                   f"selection — showing the first {CAP:,}. Narrow the cell or "
                   "BMS pool, or reduce parallel counts, for a cleaner view.")
        synth = synth.head(CAP)
else:
    synth = pd.DataFrame()

c1, c2 = st.columns(2)
c1.metric("Synthesised packs", len(synth))
c2.metric("Commercial packs", len(commercial))

if not len(cells_sel):
    st.info("Pick one or more **cells** in the sidebar to synthesize packs "
            "(commercial packs are shown regardless).")
elif synth.empty:
    if mode == "Target voltage":
        st.info(
            f"No selected **cell + BMS** combination can build a {target_v:g} V "
            f"(±{tol_pct:g}%) pack. That is the BMS constraint at work — widen "
            "the tolerance, add a BMS covering the needed series count, or "
            "lower the target voltage."
        )
    else:
        st.info(
            "No pack for the chosen series/parallel counts. Either no selected "
            "BMS supports that series count (untick the BMS-series constraint "
            "to see them anyway), or the chemistry doesn't match."
        )

# In explicit mode, surface the resulting voltage + specs up front — that is the
# whole point of picking S/P instead of a voltage.
if mode == "Explicit S × P" and not synth.empty:
    st.subheader("Pack summary (from your S × P)")
    summary_cols = ["Label", "Config", "NominalVoltage_V", "Capacity_Ah",
                    "Energy_Wh", "Mass_g", "Volume_L", "I_cont_A", "I_pulse_A",
                    "Cost_EUR"]
    st.dataframe(synth[[c for c in summary_cols if c in synth.columns]],
                 use_container_width=True, hide_index=True)

merged = pd.concat([synth, commercial], ignore_index=True)
if merged.empty:
    st.stop()

# Numeric columns for the menus, minus the internal curve-reconstruction fields.
NUMERIC = [c for c in merged.select_dtypes("number").columns
           if c not in bl.PACK_CURVE_FIELDS]
HOVER_COLS = ["Label"] + [c for c in merged.columns
                          if c != "Label" and c not in bl.PACK_CURVE_FIELDS]

# --- Filters ---------------------------------------------------------------
st.subheader("Filter")
kinds = st.multiselect("Show", ["synthesized", "commercial"],
                       default=["synthesized", "commercial"])
filtered = merged[merged["Source_kind"].isin(kinds)]
if st.checkbox("Hide rows with any estimated value (cell/BMS/pack)",
               value=False):
    filtered = filtered[~filtered["HasEstimate"]]

# Synthesised packs are the ones you are actively building, so the range
# sliders only trim the *commercial* reference set — a built pack is always
# kept, with a warning naming any spec that falls outside the selected range.
in_range, filt_meta = ui.spec_range_filters(
    filtered, NUMERIC, key="pack_filter",
    label="Restrict to ranges (e.g. Cost_EUR, NominalVoltage_V, Energy_Wh) — "
          "applies to commercial packs; your built packs are always kept",
    return_constraints=True)

is_synth = filtered["Source_kind"] == "synthesized"
filtered = filtered[is_synth | filtered.index.isin(in_range.index)]

_warn_out_of_range_builds(filtered, filt_meta)

if filtered.empty:
    st.warning("No packs match the current filters.")
    st.stop()

# --- Configurable plot -----------------------------------------------------
st.subheader("Configurable plot")
xcol, ycol = st.columns(2)
xvals, xname = ui.composite_axis(
    filtered, NUMERIC, key="pack_x", label="X axis", default_num="Wh_per_kg",
    container=xcol)
yvals, yname = ui.composite_axis(
    filtered, NUMERIC, key="pack_y", label="Y axis",
    default_num="W_per_kg_cont", container=ycol)

o1, o2, o3, o4 = st.columns(4)
color = o1.selectbox("Colour", ["Source_kind", "Chemistry", "Config", "Cell",
                                "BMS"], index=0, key="pack_color")
size = o2.selectbox("Size", [ui.NONE] + NUMERIC, index=0, key="pack_size")
log_x = o3.checkbox("log X", value=False, key="pack_logx")
log_y = o4.checkbox("log Y", value=False, key="pack_logy")

plot_df = filtered.copy()
plot_df["_x"] = xvals
plot_df["_y"] = yvals
plot_df["_hover"] = ui.hover_text(plot_df, HOVER_COLS)
plot_df = plot_df.dropna(subset=["_x", "_y"])

if plot_df.empty:
    st.warning("No packs have a value for both chosen axes.")
else:
    plot_df, scol = ui.safe_size(plot_df, size)
    fig = px.scatter(
        plot_df, x="_x", y="_y", color=color, symbol="Source_kind",
        size=scol, size_max=26, custom_data=["_hover"],
        log_x=log_x, log_y=log_y,
    )
    fig.update_traces(hovertemplate="%{customdata[0]}<extra></extra>")
    fig.update_layout(xaxis_title=xname, yaxis_title=yname)
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        f"Continuous vs pulse power at **{pulse_s:g} s**: the binding limit can "
        "cross over — the BMS often caps continuous current while the cells cap "
        "short bursts (or vice versa). `ShortCircuitTrip_A` is never included "
        "in any power figure."
    )

# --- Current-vs-duration curve (with limits + comparison overlay) ----------
st.subheader("Current capability vs pulse duration")
st.caption("Each pack's discharge current as the pulse gets shorter. For the "
           "first (primary) pack the cell-limited and BMS-limited curves are "
           "drawn separately so you can see which one binds; extra packs are "
           "overlaid faintly for comparison.")

curve_labels = {i: filtered.loc[i, "Label"] for i in filtered.index}
default_curve = list(filtered.index[:2])
curve_sel = st.multiselect(
    "Packs to plot (first = primary, shown with its cell/BMS breakdown)",
    list(filtered.index), default=default_curve,
    format_func=lambda i: curve_labels[i])

if not curve_sel:
    st.info("Select at least one pack above to draw its current curve.")
else:
    durations = np.logspace(np.log10(0.1), np.log10(60), 60)
    palette = px.colors.qualitative.Plotly
    fig = go.Figure()
    for rank, i in enumerate(curve_sel):
        row = filtered.loc[i]
        c = bl.pack_current_curve(row, durations)
        color_i = palette[rank % len(palette)]
        primary = rank == 0
        label = curve_labels[i]

        fig.add_trace(go.Scatter(
            x=c["t"], y=c["effective"], mode="lines",
            name=f"{label} — effective" if primary else label,
            line=dict(color=color_i, width=3 if primary else 2),
            opacity=1.0 if primary else 0.4, connectgaps=False))

        if primary:
            if any(bl._ok(v) for v in c["cell_limit"]):
                fig.add_trace(go.Scatter(
                    x=c["t"], y=c["cell_limit"], mode="lines",
                    name="cell-limited (mP × cell)",
                    line=dict(color=color_i, width=1, dash="dot"),
                    opacity=0.7, connectgaps=False))
            if any(bl._ok(v) for v in c["bms_limit"]):
                fig.add_trace(go.Scatter(
                    x=c["t"], y=c["bms_limit"], mode="lines",
                    name="BMS-limited",
                    line=dict(color=color_i, width=1, dash="dash"),
                    opacity=0.7, connectgaps=False))
            if bl._ok(c["i_cont"]):
                fig.add_hline(y=c["i_cont"], line_dash="dot",
                              line_color="green",
                              annotation_text="Continuous",
                              annotation_position="right")
            if bl._ok(c["trip_A"]):
                fig.add_hline(y=c["trip_A"], line_dash="dash",
                              line_color="red",
                              annotation_text="BMS short-circuit trip "
                                               "(protection, not usable)",
                              annotation_position="right")

    fig.update_layout(
        xaxis=dict(title="Pulse duration (s)", type="log"),
        yaxis=dict(title="Allowable pack current (A)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)

# --- Table + download ------------------------------------------------------
st.subheader("Data")
show_cols = [c for c in filtered.columns if c not in bl.PACK_CURVE_FIELDS]
st.dataframe(filtered[show_cols], use_container_width=True, hide_index=True)
st.download_button(
    "Download filtered CSV", filtered.to_csv(index=False).encode("utf-8"),
    "packs_filtered.csv", "text/csv",
)
