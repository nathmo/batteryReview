"""Reusable Streamlit UI building blocks shared by the Cells and Pack pages.

Four composable pieces the pages need in more than one place:

  * ``composite_axis``    — build a numerator / (optional) denominator metric
    from any two numeric columns, with an independent √ box on each side. Used
    for plot axes *and* for a ranking score, so the same "custom metric" idea
    works everywhere.
  * ``spec_range_filters`` — pick any numeric specs and restrict rows to a
    slider range on each, so a comparison only keeps cells/packs "in the
    ballpark".
  * ``hover_text``        — a formatted <br>-joined tooltip dump of *every*
    field of a row (not just the plotted x/y), for ``customdata`` hovertemplates.
  * ``safe_size``         — NaN-safe marker-size column (Plotly rejects NaN
    sizes).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import streamlit as st

NONE = "(none)"


def _index_of(options, value, fallback=0):
    """Position of ``value`` in ``options``, or ``fallback`` if absent."""
    try:
        return options.index(value)
    except ValueError:
        return fallback if fallback < len(options) else 0


def _sqrt_series(s: pd.Series) -> pd.Series:
    """Elementwise √, with negatives → NaN (these metrics are physical)."""
    return np.sqrt(s.where(s >= 0))


# --------------------------------------------------------------------------
# Composite metric (numerator / denominator, each optionally under a √)
# --------------------------------------------------------------------------

def composite_axis(df, numeric_cols, *, key, label,
                   default_num, default_den=NONE, container=None):
    """Render a numerator / (optional) denominator picker with a per-side √ box
    and return ``(values: pd.Series, name: str)``.

        metric = f(numerator) / f(denominator)

    where ``f`` is √ when that side's box is ticked, identity otherwise. If the
    denominator is ``(none)`` the metric is just ``f(numerator)``. Division by
    zero or a missing operand yields NaN (Plotly simply skips those points).
    """
    c = container or st
    c.markdown(f"**{label}**")

    numeric_cols = list(numeric_cols)
    den_opts = [NONE] + numeric_cols

    n_col, n_sq = c.columns([4, 1])
    num = n_col.selectbox(
        "numerator", numeric_cols, index=_index_of(numeric_cols, default_num),
        key=f"{key}_num", label_visibility="collapsed")
    sq_num = n_sq.checkbox("√", key=f"{key}_snum", help=f"Take √ of {num}")

    d_col, d_sq = c.columns([4, 1])
    den = d_col.selectbox(
        "denominator", den_opts, index=_index_of(den_opts, default_den),
        key=f"{key}_den", label_visibility="collapsed")
    sq_den = d_sq.checkbox("√", key=f"{key}_sden",
                           help="Take √ of the denominator")

    num_s = pd.to_numeric(df[num], errors="coerce")
    num_name = f"√{num}" if sq_num else num
    if sq_num:
        num_s = _sqrt_series(num_s)

    if den == NONE:
        return num_s, num_name

    den_s = pd.to_numeric(df[den], errors="coerce")
    den_name = f"√{den}" if sq_den else den
    if sq_den:
        den_s = _sqrt_series(den_s)

    with np.errstate(divide="ignore", invalid="ignore"):
        vals = num_s / den_s.replace(0, np.nan)
    return vals, f"{num_name} / {den_name}"


# --------------------------------------------------------------------------
# Per-spec range filters
# --------------------------------------------------------------------------

def spec_range_filters(df, numeric_cols, *, key, label="Restrict to ranges",
                       help=None, keep_missing_default=True, n_cols=3,
                       return_constraints=False):
    """Multiselect of numeric specs, then a min/max slider per chosen spec.

    Returns the filtered DataFrame. Rows whose value for a constrained spec is
    missing are kept or dropped per the "keep missing" toggle (kept by default,
    so a sparse dataset isn't silently emptied).

    With ``return_constraints=True`` returns ``(out, meta)`` instead, where
    ``meta`` is ``{"constraints": [(col, lo, hi), ...], "keep_missing": bool}``
    describing the active sliders — so a caller can explain *why* a specific row
    is out of range (and keep it anyway) rather than silently dropping it.
    """
    st.markdown(f"**{label}**")
    chosen = st.multiselect("Specs to constrain", numeric_cols, default=[],
                            key=f"{key}_cols", help=help)
    keep_missing = st.checkbox(
        "Keep rows missing a constrained value",
        value=keep_missing_default, key=f"{key}_keep")

    out = df
    constraints = []
    if chosen:
        cols = st.columns(min(n_cols, len(chosen)))
        for i, col in enumerate(chosen):
            series = pd.to_numeric(df[col], errors="coerce").dropna()
            if series.empty:
                cols[i % len(cols)].caption(f"{col}: no numeric values")
                continue
            lo, hi = float(series.min()), float(series.max())
            if lo == hi:
                hi = lo + 1.0
            sel_lo, sel_hi = cols[i % len(cols)].slider(
                col, lo, hi, (lo, hi), key=f"{key}_{col}")
            constraints.append((col, sel_lo, sel_hi))
            vals = pd.to_numeric(out[col], errors="coerce")
            mask = vals.between(sel_lo, sel_hi)
            if keep_missing:
                mask = mask | vals.isna()
            out = out[mask]

    if return_constraints:
        return out, {"constraints": constraints, "keep_missing": keep_missing}
    return out


# --------------------------------------------------------------------------
# Full-row hover text + NaN-safe marker size
# --------------------------------------------------------------------------

def _fmt_value(v, unit="", maxlen=200):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, float):
        s = f"{v:,.4g}"
    else:
        s = str(v).strip()
        if not s or s.lower() == "nan":
            return None
        if len(s) > maxlen:
            s = s[:maxlen] + "…"
    return f"{s}{unit}"


def hover_text(df, fields, *, units=None, maxlen=200) -> pd.Series:
    """A ``<br>``-joined "<b>field</b>: value" dump of the given fields, one
    string per row — feed it into ``customdata`` and a hovertemplate so the
    tooltip shows the *whole* row, not just the plotted coordinates.

    NaN / blank fields are skipped; long text (Notes) is truncated.
    """
    units = units or {}
    present = [f for f in fields if f in df.columns]

    def _row(row):
        parts = []
        for f in present:
            shown = _fmt_value(row[f], units.get(f, ""), maxlen)
            if shown is not None:
                parts.append(f"<b>{f}</b>: {shown}")
        return "<br>".join(parts)

    return df.apply(_row, axis=1)


def safe_size(df, col):
    """Return ``(df, size_col_name)`` with NaN marker sizes filled so Plotly
    won't reject them. ``size_col_name`` is None if the column is unusable."""
    if col is None or col == NONE:
        return df, None
    s = pd.to_numeric(df[col], errors="coerce")
    if not s.notna().any():
        return df, None
    d = df.copy()
    floor = s.min()
    d["_size"] = s.fillna(floor).clip(lower=0)
    return d, "_size"
