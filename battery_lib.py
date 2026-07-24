"""Shared helpers for the commercial battery review dashboard.

Everything the Streamlit pages need lives here: robust CSV loading, the
current-vs-time (pulse) model, per-cell derived metrics, and the pack
synthesiser that turns ``cell + BMS + config`` into a comparable pack.

Design notes (see README for the full rationale):
  * Current capability is a *curve*, not a scalar. We model three tiers
    (continuous / pulse@duration / fault-trip) and interpolate the
    thermally-limited region between them.
  * The internal-resistance (Rint) model gives the voltage-sag pulse
    ceiling ``(V_nom - V_cutoff) / R`` for free.
  * ``ShortCircuitTrip_A`` is a protection threshold and is NEVER counted
    as usable power.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

# --------------------------------------------------------------------------
# Numeric parsing (mirrors the motor repo's _first_number / _max_number)
# --------------------------------------------------------------------------

_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _first_number(value) -> float:
    """First decimal number found in a messy string, else NaN.

    Handles bare numbers, unit suffixes ("3.6 V"), and ranges ("12-48"
    -> 12). Empty / non-numeric -> NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return math.nan
    m = _NUM_RE.search(str(value))
    return float(m.group()) if m else math.nan


def _max_number(value) -> float:
    """Largest number in a string ("12-48" -> 48), else NaN."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return math.nan
    nums = _NUM_RE.findall(str(value))
    return max(float(n) for n in nums) if nums else math.nan


def _numify(df: pd.DataFrame, columns) -> None:
    """In place: coerce the given columns to float via _first_number.

    Values scraped as ``ESTIMATED<number>`` (our convention for a value that
    is NOT from the datasheet) still parse to their number here, because
    _first_number extracts the first numeric substring. Call _attach_estimates
    *before* this to record which fields were estimates.
    """
    for col in columns:
        if col in df.columns:
            df[col] = df[col].map(_first_number)


def _is_estimated(value) -> bool:
    """True if a raw cell was scraped with the ESTIMATED marker."""
    return isinstance(value, str) and "ESTIMATED" in value.upper()


def _attach_estimates(df: pd.DataFrame, columns) -> None:
    """In place (before _numify): add ``EstimatedFields`` (comma-joined names
    of the columns whose value was an estimate) and ``HasEstimate`` (bool).

    This is what makes ``ESTIMATED22``-style values "easy to filter out later":
    the dashboard can hide or down-weight any row carrying an estimate.
    """
    cols = [c for c in columns if c in df.columns]

    def _row_fields(row):
        return ", ".join(c for c in cols if _is_estimated(row.get(c)))

    fields = df.apply(_row_fields, axis=1)
    df["EstimatedFields"] = fields
    df["HasEstimate"] = fields.str.len() > 0


# --------------------------------------------------------------------------
# Pulse / transient current model
# --------------------------------------------------------------------------

def thermal_pulse_current(cont_a: float, pulse_a: float, pulse_s: float,
                          target_s: float) -> float:
    """Allowable current for a pulse of ``target_s`` seconds.

    Adiabatic-above-continuous thermal budget: heat above the steady state
    is stored in the part's thermal mass until Tmax. With
    ``I(t)^2 = I_cont^2 + A / t`` calibrated on the datasheet pulse point,

        I(t) = sqrt( I_cont^2 + (I_pulse^2 - I_cont^2) * (t_pulse / t) )

    which returns I_pulse at t = t_pulse and decays to I_cont as t -> inf.
    If no pulse point is known, capability is just the continuous rating.
    """
    if cont_a is None or math.isnan(cont_a):
        return math.nan
    if (pulse_a is None or math.isnan(pulse_a)
            or pulse_s is None or math.isnan(pulse_s) or pulse_s <= 0):
        return cont_a
    if target_s is None or target_s <= 0:
        return pulse_a
    extra = (pulse_a ** 2 - cont_a ** 2) * (pulse_s / target_s)
    inside = cont_a ** 2 + extra
    return math.sqrt(inside) if inside > 0 else cont_a


# --------------------------------------------------------------------------
# Peukert (optional capacity-at-rate)
# --------------------------------------------------------------------------

# Rough per-chemistry defaults (Li-ion is close to ideal, k~1).
PEUKERT_DEFAULT = {
    "NMC": 1.05, "NCA": 1.04, "LFP": 1.05, "LCO": 1.06,
    "LMO": 1.05, "LTO": 1.02, "LIPO": 1.03,
}


def fit_peukert(c1_ah, rate1_c, c2_ah, rate2_c):
    """Fit the Peukert exponent from two (capacity, C-rate) points.

    Currents scale as rate*capacity; C_p = I^k * t is constant, so
    ``k = 1 + ln(C1/C2) / ln(I2/I1)``. Returns NaN if data is insufficient.
    """
    vals = [c1_ah, rate1_c, c2_ah, rate2_c]
    if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in vals):
        return math.nan
    i1, i2 = rate1_c * c1_ah, rate2_c * c2_ah
    if i1 <= 0 or i2 <= 0 or i1 == i2 or c2_ah <= 0:
        return math.nan
    try:
        return 1.0 + math.log(c1_ah / c2_ah) / math.log(i2 / i1)
    except (ValueError, ZeroDivisionError):
        return math.nan


def peukert_capacity(rated_ah, rated_rate_c, target_rate_c, k):
    """Usable capacity at ``target_rate_c`` given a Peukert exponent k."""
    if any(v is None or (isinstance(v, float) and math.isnan(v))
           for v in (rated_ah, rated_rate_c, target_rate_c, k)):
        return rated_ah
    if target_rate_c <= 0:
        return rated_ah
    return rated_ah * (rated_rate_c / target_rate_c) ** (k - 1.0)


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------

def cell_volume_l(row) -> float:
    """Cell volume in litres from cylindrical or prismatic/pouch dims."""
    d = row.get("Diameter_mm")
    length = row.get("Length_mm")
    if d and not math.isnan(d) and length and not math.isnan(length):
        return math.pi * (d / 2.0) ** 2 * length / 1e6
    w, h, t = row.get("Width_mm"), row.get("Height_mm"), row.get("Thickness_mm")
    if all(x and not math.isnan(x) for x in (w, h, t)):
        return w * h * t / 1e6
    return math.nan


# --------------------------------------------------------------------------
# Loaders + per-cell derived metrics
# --------------------------------------------------------------------------

_CELL_NUMERIC = [
    "Price_EUR", "Price_Qty", "NominalVoltage_V", "Capacity_Ah",
    "Capacity_TestRate_C", "Capacity_TestTemp_C", "MaxContDischarge_A",
    "MaxPulse_A", "PulseDuration_s", "MaxCharge_A", "ChargeVoltage_V",
    "CutoffVoltage_V", "InternalResistance_mOhm", "Capacity2_Ah",
    "Capacity2_Rate_C", "Mass_g", "Diameter_mm", "Length_mm",
    "Width_mm", "Height_mm", "Thickness_mm", "CycleLife_cycles",
    "CycleLife_DoD_pct", "CycleLife_EOL_pct", "SelfDischarge_pct_month",
    "OpTempMin_C", "OpTempMax_C", "ChargeTempMin_C", "ChargeTempMax_C",
]

_BMS_NUMERIC = [
    "Price_EUR", "MinSeries_S", "MaxSeries_S", "MaxContCurrent_A",
    "PeakCurrent_A", "PeakDuration_s", "ShortCircuitTrip_A", "TripDelay_ms",
    "BalancingCurrent_mA", "Mass_g",
]

_PACK_NUMERIC = [
    "NominalVoltage_V", "Capacity_Ah", "Energy_Wh", "MaxContDischarge_A",
    "MaxCharge_A", "Mass_g", "Length_mm", "Width_mm", "Height_mm",
    "Price_EUR",
]


def load_cells(path: Path | None = None, pulse_s: float = 10.0) -> pd.DataFrame:
    df = pd.read_csv(path or DATA_DIR / "cells.csv", dtype=str, keep_default_na=True)
    df.columns = [c.strip() for c in df.columns]
    _attach_estimates(df, _CELL_NUMERIC)
    _numify(df, _CELL_NUMERIC)
    return add_cell_metrics(df, pulse_s=pulse_s)


def load_bms(path: Path | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or DATA_DIR / "bms.csv", dtype=str, keep_default_na=True)
    df.columns = [c.strip() for c in df.columns]
    _attach_estimates(df, _BMS_NUMERIC)
    _numify(df, _BMS_NUMERIC)
    return df


def load_packs(path: Path | None = None) -> pd.DataFrame:
    df = pd.read_csv(path or DATA_DIR / "packs.csv", dtype=str, keep_default_na=True)
    df.columns = [c.strip() for c in df.columns]
    _attach_estimates(df, _PACK_NUMERIC)
    _numify(df, _PACK_NUMERIC)
    return df


def add_cell_metrics(df: pd.DataFrame, pulse_s: float = 10.0) -> pd.DataFrame:
    """Add every derived per-cell column. Vectorisation is unnecessary at
    review-dataset sizes, so we compute row-wise for clarity."""
    df = df.copy()
    rows = [_cell_metrics_row(r, pulse_s) for _, r in df.iterrows()]
    metrics = pd.DataFrame(rows, index=df.index)
    return pd.concat([df, metrics], axis=1)


def _cell_metrics_row(row, pulse_s: float) -> dict:
    v_nom = row.get("NominalVoltage_V", math.nan)
    cap = row.get("Capacity_Ah", math.nan)
    mass_kg = row.get("Mass_g", math.nan) / 1000.0 if row.get("Mass_g") else math.nan
    vol_l = cell_volume_l(row)
    r_ohm = (row.get("InternalResistance_mOhm", math.nan) / 1000.0
             if row.get("InternalResistance_mOhm") else math.nan)
    cutoff = row.get("CutoffVoltage_V", math.nan)
    cont_a = row.get("MaxContDischarge_A", math.nan)
    pulse_a = row.get("MaxPulse_A", math.nan)
    pulse_dur = row.get("PulseDuration_s", math.nan)

    energy_wh = v_nom * cap if _ok(v_nom, cap) else math.nan

    # Voltage-sag pulse ceiling from the Rint model.
    i_vlim = ((v_nom - cutoff) / r_ohm
              if _ok(v_nom, cutoff, r_ohm) and r_ohm > 0 else math.nan)

    # Usable pulse current at the requested duration.
    i_pulse = thermal_pulse_current(cont_a, pulse_a, pulse_dur, pulse_s)
    if not math.isnan(i_vlim):
        i_pulse = min(i_pulse, i_vlim) if not math.isnan(i_pulse) else i_vlim

    p_cont = v_nom * cont_a if _ok(v_nom, cont_a) else math.nan
    p_pulse = v_nom * i_pulse if _ok(v_nom, i_pulse) else math.nan

    price = row.get("Price_EUR", math.nan)

    # Peukert exponent: fit from two points if available, else chemistry default.
    k = fit_peukert(cap, row.get("Capacity_TestRate_C"),
                    row.get("Capacity2_Ah"), row.get("Capacity2_Rate_C"))
    if math.isnan(k):
        chem = str(row.get("Chemistry", "")).upper()
        k = PEUKERT_DEFAULT.get(chem, math.nan)

    return {
        "Label": f"{row.get('Manufacturer', '?')} — {row.get('Model', '?')}",
        "Volume_L": vol_l,
        "Energy_Wh": energy_wh,
        "R_ohm": r_ohm,
        "I_vlim_A": i_vlim,
        "I_pulse_A": i_pulse,
        "P_cont_W": p_cont,
        "P_pulse_W": p_pulse,
        "Wh_per_kg": _div(energy_wh, mass_kg),
        "Wh_per_L": _div(energy_wh, vol_l),
        "W_per_kg_cont": _div(p_cont, mass_kg),
        "W_per_L_cont": _div(p_cont, vol_l),
        "W_per_kg_pulse": _div(p_pulse, mass_kg),
        "W_per_L_pulse": _div(p_pulse, vol_l),
        "EUR_per_kWh": _div(price, _div(energy_wh, 1000.0)),
        "EUR_per_kW": _div(price, _div(p_cont, 1000.0)),
        "Wh_per_EUR": _div(energy_wh, price),
        "Peukert_k": k,
    }


# --------------------------------------------------------------------------
# Pack synthesis
# --------------------------------------------------------------------------

def bms_capability(bms_row, target_s: float) -> float:
    """BMS usable current at a pulse duration.

    Interpolate the thermal curve between continuous and the published peak,
    but never extrapolate *above* the published peak: we lack MOSFET safe-
    operating-area data, so the datasheet peak is the honest ceiling. The
    ShortCircuitTrip is a protection threshold (the pack disconnects there),
    so it is deliberately NOT used as usable power.
    """
    cont = bms_row.get("MaxContCurrent_A", math.nan)
    peak = bms_row.get("PeakCurrent_A", math.nan)
    peak_dur = bms_row.get("PeakDuration_s", math.nan)
    i = thermal_pulse_current(cont, peak, peak_dur, target_s)
    if not math.isnan(peak) and not math.isnan(i):
        i = min(i, peak)
    return i


def parse_config(config: str):
    """'13S4P' -> (13, 4). Returns (nan, nan) if unparseable."""
    if not config or not isinstance(config, str):
        return math.nan, math.nan
    m = re.search(r"(\d+)\s*[sS]\s*(\d+)\s*[pP]", config)
    if m:
        return int(m.group(1)), int(m.group(2))
    ms = re.search(r"(\d+)\s*[sS]", config)
    mp = re.search(r"(\d+)\s*[pP]", config)
    return (int(ms.group(1)) if ms else math.nan,
            int(mp.group(1)) if mp else math.nan)


def synthesize_packs(cells: pd.DataFrame, bms: pd.DataFrame, *,
                     target_v: float, tol_pct: float = 10.0,
                     mp_values=(1, 2, 4), pulse_s: float = 10.0,
                     mass_overhead: float = 1.15, packing_factor: float = 0.75,
                     assembly_eur: float = 20.0) -> pd.DataFrame:
    """Build every valid ``cell x BMS x (nS, mP)`` pack near a target voltage.

    A combination is valid only when the BMS supports the series count and
    the chemistry matches -- this is exactly where the BMS constraint bites,
    so a great cell with no compatible BMS simply yields no pack.
    """
    lo, hi = target_v * (1 - tol_pct / 100.0), target_v * (1 + tol_pct / 100.0)
    out = []
    for _, c in cells.iterrows():
        v_cell = c.get("NominalVoltage_V", math.nan)
        if math.isnan(v_cell) or v_cell <= 0:
            continue
        chem = str(c.get("Chemistry", "")).upper()
        for _, b in bms.iterrows():
            if not _chem_ok(chem, b.get("ChemistryCompat")):
                continue
            s_min = b.get("MinSeries_S", math.nan)
            s_max = b.get("MaxSeries_S", math.nan)
            for n_s in _series_in_window(v_cell, lo, hi):
                if not math.isnan(s_min) and n_s < s_min:
                    continue
                if not math.isnan(s_max) and n_s > s_max:
                    continue
                for m_p in mp_values:
                    out.append(_synth_row(
                        c, b, n_s, m_p, pulse_s,
                        mass_overhead, packing_factor, assembly_eur))
    return pd.DataFrame(out)


def synthesize_packs_grid(cells: pd.DataFrame, bms: pd.DataFrame, *,
                          series_values, mp_values, pulse_s: float = 10.0,
                          mass_overhead: float = 1.15,
                          packing_factor: float = 0.75,
                          assembly_eur: float = 20.0,
                          enforce_bms_series: bool = True) -> pd.DataFrame:
    """Build packs at an *explicit* set of series counts (nS) and parallel
    counts (mP), instead of solving for a target voltage.

    This is the "I know I want 13S4P, show me the voltage and specs" entry
    point. ``enforce_bms_series`` keeps the BMS series-count constraint (a BMS
    is skipped for an nS it can't support); turn it off to see every
    combination regardless.
    """
    out = []
    for _, c in cells.iterrows():
        v_cell = c.get("NominalVoltage_V", math.nan)
        if math.isnan(v_cell) or v_cell <= 0:
            continue
        chem = str(c.get("Chemistry", "")).upper()
        for _, b in bms.iterrows():
            if not _chem_ok(chem, b.get("ChemistryCompat")):
                continue
            s_min = b.get("MinSeries_S", math.nan)
            s_max = b.get("MaxSeries_S", math.nan)
            for n_s in series_values:
                if enforce_bms_series:
                    if not math.isnan(s_min) and n_s < s_min:
                        continue
                    if not math.isnan(s_max) and n_s > s_max:
                        continue
                for m_p in mp_values:
                    out.append(_synth_row(
                        c, b, n_s, m_p, pulse_s,
                        mass_overhead, packing_factor, assembly_eur))
    return pd.DataFrame(out)


def _series_in_window(v_cell, lo, hi):
    n_lo = max(1, math.ceil(lo / v_cell))
    n_hi = math.floor(hi / v_cell)
    return range(n_lo, n_hi + 1)


def _synth_row(c, b, n_s, m_p, pulse_s, mass_overhead, packing_factor,
               assembly_eur) -> dict:
    v = n_s * c.get("NominalVoltage_V")
    cap = m_p * c.get("Capacity_Ah")
    energy = v * cap
    cell_vol = cell_volume_l(c)
    mass_g = (n_s * m_p * c.get("Mass_g", math.nan)
              + _or0(b.get("Mass_g"))) * mass_overhead
    mass_kg = mass_g / 1000.0 if not math.isnan(mass_g) else math.nan
    vol_l = (n_s * m_p * cell_vol / packing_factor
             if not math.isnan(cell_vol) and packing_factor > 0 else math.nan)
    cost = (n_s * m_p * c.get("Price_EUR", math.nan)
            + _or0(b.get("Price_EUR")) + assembly_eur)

    # Continuous current: min of cell array and BMS.
    i_cont = _safe_min(m_p * c.get("MaxContDischarge_A", math.nan),
                       b.get("MaxContCurrent_A", math.nan))
    # Pulse-@-duration current: the binding limit can cross over vs continuous.
    # Cell side is capped by the per-cell voltage-sag ceiling (which scales to
    # mP * I_vlim_cell at the pack), BMS side by its published peak.
    cell_pulse = thermal_pulse_current(
        c.get("MaxContDischarge_A", math.nan), c.get("MaxPulse_A", math.nan),
        c.get("PulseDuration_s", math.nan), pulse_s)
    r_cell = (c.get("InternalResistance_mOhm", math.nan) / 1000.0
              if c.get("InternalResistance_mOhm") else math.nan)
    v_cell, cutoff = c.get("NominalVoltage_V"), c.get("CutoffVoltage_V")
    if _ok(v_cell, cutoff, r_cell) and r_cell > 0:
        i_vlim_cell = (v_cell - cutoff) / r_cell
        cell_pulse = (min(cell_pulse, i_vlim_cell)
                      if _ok(cell_pulse) else i_vlim_cell)
    i_pulse = _safe_min(m_p * cell_pulse, bms_capability(b, pulse_s))

    p_cont = v * i_cont if _ok(v, i_cont) else math.nan
    p_pulse = v * i_pulse if _ok(v, i_pulse) else math.nan

    # A synthesised pack inherits the estimate provenance of its cell + BMS.
    est_parts = []
    if c.get("EstimatedFields"):
        est_parts.append(f"cell[{c.get('EstimatedFields')}]")
    if b.get("EstimatedFields"):
        est_parts.append(f"bms[{b.get('EstimatedFields')}]")
    est_fields = "; ".join(est_parts)

    return {
        "Label": f"{c.get('Manufacturer', '?')} {c.get('Model', '?')} "
                 f"{n_s}S{m_p}P + {b.get('Model', 'BMS')}",
        "Source_kind": "synthesized",
        "Cell": f"{c.get('Manufacturer', '?')} {c.get('Model', '?')}",
        "BMS": b.get("Model", "?"),
        "HasEstimate": bool(est_fields),
        "EstimatedFields": est_fields,
        "Chemistry": c.get("Chemistry"),
        "Config": f"{n_s}S{m_p}P",
        "Series_S": n_s,
        "Parallel_P": m_p,
        "NominalVoltage_V": v,
        "Capacity_Ah": cap,
        "Energy_Wh": energy,
        "Mass_g": mass_g,
        "Volume_L": vol_l,
        "Cost_EUR": cost,
        "I_cont_A": i_cont,
        "I_pulse_A": i_pulse,
        "P_cont_W": p_cont,
        "P_pulse_W": p_pulse,
        "Wh_per_kg": _div(energy, mass_kg),
        "Wh_per_L": _div(energy, vol_l),
        "W_per_kg_cont": _div(p_cont, mass_kg),
        "W_per_kg_pulse": _div(p_pulse, mass_kg),
        "W_per_L_cont": _div(p_cont, vol_l),
        "W_per_L_pulse": _div(p_pulse, vol_l),
        "EUR_per_kWh": _div(cost, _div(energy, 1000.0)),
        "EUR_per_kW": _div(cost, _div(p_cont, 1000.0)),
        # Raw cell + BMS ratings kept so pack_current_curve() can rebuild the
        # full current-vs-duration curve later (see the Pack Builder curve view).
        "Cell_Vnom_V": v_cell,
        "Cell_Cutoff_V": cutoff,
        "Cell_R_ohm": r_cell,
        "Cell_Cont_A": c.get("MaxContDischarge_A", math.nan),
        "Cell_Pulse_A": c.get("MaxPulse_A", math.nan),
        "Cell_PulseDur_s": c.get("PulseDuration_s", math.nan),
        "BMS_Cont_A": b.get("MaxContCurrent_A", math.nan),
        "BMS_Peak_A": b.get("PeakCurrent_A", math.nan),
        "BMS_PeakDur_s": b.get("PeakDuration_s", math.nan),
        "BMS_Trip_A": b.get("ShortCircuitTrip_A", math.nan),
    }


# Internal reconstruction fields — not meant for the axis / filter menus.
PACK_CURVE_FIELDS = (
    "Cell_Vnom_V", "Cell_Cutoff_V", "Cell_R_ohm", "Cell_Cont_A",
    "Cell_Pulse_A", "Cell_PulseDur_s", "BMS_Cont_A", "BMS_Peak_A",
    "BMS_PeakDur_s", "BMS_Trip_A",
)


def pack_current_curve(row, durations):
    """Pack discharge current as a function of pulse duration, using the same
    model as ``synthesize_packs`` (cell thermal + voltage-sag ceiling on one
    side, BMS thermal + published-peak ceiling on the other; the pack takes the
    lower of the two).

    Returns a dict of equal-length lists ``t / cell_limit / bms_limit /
    effective`` plus scalars ``i_cont`` (continuous asymptote) and ``trip_A``
    (BMS short-circuit protection threshold — a boundary, never usable power).
    Commercial packs lack cell/BMS internals, so their effective curve is the
    flat continuous rating.
    """
    durations = list(durations)
    m_p = row.get("Parallel_P", math.nan)
    cell_cont = row.get("Cell_Cont_A", math.nan)
    cell_pulse = row.get("Cell_Pulse_A", math.nan)
    cell_pdur = row.get("Cell_PulseDur_s", math.nan)
    v_cell = row.get("Cell_Vnom_V", math.nan)
    cutoff = row.get("Cell_Cutoff_V", math.nan)
    r_cell = row.get("Cell_R_ohm", math.nan)
    i_vlim_cell = ((v_cell - cutoff) / r_cell
                   if _ok(v_cell, cutoff, r_cell) and r_cell > 0 else math.nan)
    bms_cont = row.get("BMS_Cont_A", math.nan)
    bms_peak = row.get("BMS_Peak_A", math.nan)
    bms_pdur = row.get("BMS_PeakDur_s", math.nan)
    i_cont = row.get("I_cont_A", math.nan)

    cell_arr, bms_arr, eff_arr = [], [], []
    for t in durations:
        cp = thermal_pulse_current(cell_cont, cell_pulse, cell_pdur, t)
        if not math.isnan(i_vlim_cell):
            cp = min(cp, i_vlim_cell) if not math.isnan(cp) else i_vlim_cell
        pack_cell = m_p * cp if _ok(m_p, cp) else math.nan
        bp = thermal_pulse_current(bms_cont, bms_peak, bms_pdur, t)
        if not math.isnan(bms_peak) and not math.isnan(bp):
            bp = min(bp, bms_peak)
        cell_arr.append(pack_cell)
        bms_arr.append(bp)
        eff_arr.append(_safe_min(pack_cell, bp))

    # Commercial (or otherwise dataless) pack: fall back to a flat continuous
    # line so the curve view still places it for comparison.
    if not any(_ok(v) for v in eff_arr) and _ok(i_cont):
        eff_arr = [i_cont] * len(durations)

    return {
        "t": durations, "cell_limit": cell_arr, "bms_limit": bms_arr,
        "effective": eff_arr, "i_cont": i_cont,
        "trip_A": row.get("BMS_Trip_A", math.nan),
    }


def commercial_packs_normalized(packs: pd.DataFrame) -> pd.DataFrame:
    """Reshape commercial packs to the same schema as synthesised packs."""
    out = []
    for _, p in packs.iterrows():
        n_s, m_p = parse_config(p.get("Config", ""))
        v = p.get("NominalVoltage_V", math.nan)
        cap = p.get("Capacity_Ah", math.nan)
        energy = p.get("Energy_Wh", math.nan)
        if math.isnan(energy):
            energy = v * cap if _ok(v, cap) else math.nan
        mass_kg = p.get("Mass_g", math.nan) / 1000.0 if p.get("Mass_g") else math.nan
        vol_l = _pack_volume_l(p)
        cost = p.get("Price_EUR", math.nan)
        i_cont = p.get("MaxContDischarge_A", math.nan)
        p_cont = v * i_cont if _ok(v, i_cont) else math.nan
        out.append({
            "Label": f"{p.get('Manufacturer', '?')} — {p.get('Model', '?')}",
            "Source_kind": "commercial",
            "Cell": None, "BMS": None,
            "HasEstimate": bool(p.get("EstimatedFields")),
            "EstimatedFields": p.get("EstimatedFields") or "",
            "Chemistry": p.get("Chemistry"),
            "Config": p.get("Config"),
            "Series_S": n_s, "Parallel_P": m_p,
            "NominalVoltage_V": v, "Capacity_Ah": cap, "Energy_Wh": energy,
            "Mass_g": p.get("Mass_g", math.nan), "Volume_L": vol_l,
            "Cost_EUR": cost,
            "I_cont_A": i_cont, "I_pulse_A": math.nan,
            "P_cont_W": p_cont, "P_pulse_W": math.nan,
            "Wh_per_kg": _div(energy, mass_kg),
            "Wh_per_L": _div(energy, vol_l),
            "W_per_kg_cont": _div(p_cont, mass_kg),
            "W_per_kg_pulse": math.nan,
            "W_per_L_cont": _div(p_cont, vol_l),
            "W_per_L_pulse": math.nan,
            "EUR_per_kWh": _div(cost, _div(energy, 1000.0)),
            "EUR_per_kW": _div(cost, _div(p_cont, 1000.0)),
        })
    return pd.DataFrame(out)


def _pack_volume_l(p) -> float:
    l, w, h = p.get("Length_mm"), p.get("Width_mm"), p.get("Height_mm")
    if all(x and not math.isnan(x) for x in (l, w, h)):
        return l * w * h / 1e6
    return math.nan


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def _ok(*vals) -> bool:
    return all(v is not None and not (isinstance(v, float) and math.isnan(v))
               for v in vals)


def _div(a, b):
    if not _ok(a, b) or b == 0:
        return math.nan
    return a / b


def _safe_min(*vals):
    clean = [v for v in vals if _ok(v)]
    return min(clean) if clean else math.nan


def _or0(v):
    """An additive term that should contribute nothing when unlisted: NaN/None
    -> 0. ``Series.get(key, 0.0)`` still returns NaN when the column exists but
    the row is blank, so we guard the value itself, not just the key — otherwise
    one missing BMS mass/price poisons the pack's whole per-kg / cost family."""
    return v if _ok(v) else 0.0


def _chem_ok(cell_chem: str, bms_compat) -> bool:
    """LFP cells need an LFP-capable BMS (different charge voltage)."""
    if bms_compat is None or (isinstance(bms_compat, float) and math.isnan(bms_compat)):
        return True
    compat = str(bms_compat).upper()
    if "BOTH" in compat:
        return True
    if cell_chem == "LFP":
        return "LFP" in compat
    return "LI-ION" in compat or "LIION" in compat or "NMC" in compat or "NCA" in compat
