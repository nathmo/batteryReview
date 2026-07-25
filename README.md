# batteryReview

A Streamlit dashboard for comparing commercial **Li-ion cells and packs**

Access it [here :](https://batteryreview.streamlit.app/)

data CSVs where filled from the supplier I could find, if a cell or pack or BMS is missing, make a pull request :)

the app computes the derived
metrics (energy/power density, €/kWh), models the current-vs-time (pulse) curve,
and **synthesises packs** from `cell + BMS + config` so you can compare "what I
could build" against real commercial packs.

Beware, the repo might contain error, double check your result and use at your own risk ^^

![
  screenshot of the dashboard plot for illustration
](image.png)
## Run

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Deploys as-is on Streamlit Community Cloud (entrypoint `streamlit_app.py`).

## Layout

| File | Purpose |
|---|---|
| `streamlit_app.py` | Home / methodology |
| `pages/1_Cells.py` | cell comparison + configurable explorer + rankings |
| `pages/2_Pack_Builder.py` | pack synthesis + multi-parameter filter + configurable plot |
| `battery_lib.py` | parsing, derived metrics, pulse model, pack synthesis |
| `data/cells.csv` | bare cells (**the main scraping target**) |
| `data/bms.csv` | BMS modules (defines which pack configs are buildable) |
| `data/packs.csv` | commercial packs (reality-check comparison) |
| `SCRAPING.md` | data-entry convention for filling the CSVs (one agent per supplier) |

Units are encoded in the column-name suffixes (`_V`, `_Ah`, `_A`, `_g`, `_mm`,
`_mOhm`, `_EUR`, …). Empty cells are allowed. Every row carries a `Source`
(product/datasheet URL) and `Notes` (caveats). The data is scraped from the
vetted suppliers in [SUPPLIERS.md](SUPPLIERS.md) (currently ~440 distinct cell
models, ~54 BMS, ~110 packs). Cells are deduped to one row per model (cheapest
listing that carries voltage+capacity); BMS and packs still keep per-listing rows,
so their `Source` domain identifies the shop. **Roughly half of cell rows carry at least one
`ESTIMATED` field, and bot-blocked sites were filled via search — verify against
datasheets before trusting a ranking.**

**Datasheet vs estimated values.** A plain number is a datasheet value. A value
that was inferred rather than published is written `ESTIMATED<number>` (e.g.
`ESTIMATED22`); the number still parses, and the app derives `HasEstimate` /
`EstimatedFields` per row so estimates can be hidden (the "Hide rows with any
estimated value" toggle on each page). See [SCRAPING.md](SCRAPING.md) for the full
data-entry convention.

## Modeling

Fidelity target: **nameplate + derived densities + Rint (internal resistance) +
optional Peukert**. Thermal params (heat capacity, thermal resistance) are out of
scope for v1 — I²R heat via Rint is the practical proxy.

### Current is a curve, not a number

The direct analog of the motor repo's three torque tiers (rated / peak /
max-momentary). Three tiers, each with a **duration stamp**:

- **Continuous** — thermal steady state (`MaxContDischarge_A` / `MaxContCurrent_A`).
- **Pulse @ t** — thermal transient; the part stores `I²·R·t` in its heat mass
  until Tmax. Interpolated as `I(t) = √(I_cont² + (I_pulse² − I_cont²)·t_pulse/t)`,
  which returns the datasheet pulse point at `t = t_pulse` and decays to
  continuous as `t → ∞`.
- **Fault** — `ShortCircuitTrip_A` + `TripDelay_ms`. A protection event, recorded
  for safety and fusing, **never counted as usable power** (the pack disconnects
  there, it doesn't deliver it).

The Rint model also gives the **voltage-sag pulse ceiling** `(V_nom − V_cutoff)/R`
for free — a cell's real pulse ceiling is the min of thermal, voltage-sag, and
datasheet limits.

### Pack synthesis and the BMS constraint

For a cell `C`, BMS `B`, config `(nS, mP)`:

- **Valid only if** `B.MinSeries_S ≤ nS ≤ B.MaxSeries_S` and the chemistry matches
  (LFP needs an LFP-capable BMS — different charge voltage). This is where the BMS
  constraint bites: a great cell with no compatible BMS simply produces no pack.
- `V = nS·V_cell`, `Cap = mP·Cap_cell`, `Energy = V·Cap`.
- `R_pack = R_cell·nS/mP`; `I_cont = min(mP·I_cell, I_bms)`.
- Pulse capability crosses over with duration:
  `I_pulse(t) = min(mP·cell_pulse(t), bms_pulse(t))` — the BMS often binds
  continuous while the cells bind short bursts.
- Mass/volume/cost apply adjustable overheads (packaging factor, assembly cost).

Synthesised packs and commercial packs land on the **same** configurable plot, so
"what I could build" sits next to "what I can buy".

## Data schema

### `data/cells.csv`

| Column | Unit / values |
|---|---|
| `Manufacturer`, `Model` | text |
| `Chemistry` | NMC / NCA / LFP / LCO / LMO / LTO / LiPo |
| `FormFactor` | 18650 / 21700 / 4680 / pouch / prismatic |
| `NominalVoltage_V`, `ChargeVoltage_V`, `CutoffVoltage_V` | V |
| `Capacity_Ah` + `Capacity_TestRate_C` + `Capacity_TestTemp_C` | **rating with its test conditions** |
| `MaxContDischarge_A`, `MaxPulse_A` + `PulseDuration_s`, `MaxCharge_A` | A (+ s) |
| `InternalResistance_mOhm` + `IR_Method` | mΩ, DCIR / ACIR-1kHz |
| `Capacity2_Ah` + `Capacity2_Rate_C` | optional 2nd point to fit Peukert |
| `Mass_g` | g |
| `Diameter_mm`, `Length_mm` *or* `Width_mm`, `Height_mm`, `Thickness_mm` | mm (→ volume) |
| `CycleLife_cycles` + `CycleLife_DoD_pct` + `CycleLife_EOL_pct` | optional |
| `SelfDischarge_pct_month`, `OpTempMin/Max_C`, `ChargeTempMin/Max_C` | optional |
| `Price_EUR` + `Price_Date` + `Price_Qty` | € at a date and quantity break |
| `Source`, `Notes` | provenance |

### `data/bms.csv`

`Manufacturer, Model, ChemistryCompat` (Li-ion / LFP / Both), `MinSeries_S,
MaxSeries_S, MaxContCurrent_A, PeakCurrent_A, PeakDuration_s, ShortCircuitTrip_A,
TripDelay_ms, BalancingCurrent_mA, BalancingType, Mass_g, Price_EUR, Source, Notes`.

### `data/packs.csv`

`Manufacturer, Model, Chemistry, Config` (e.g. `13S4P`), `NominalVoltage_V,
Capacity_Ah, Energy_Wh, MaxContDischarge_A, MaxCharge_A, Mass_g, Length_mm,
Width_mm, Height_mm, IncludesBMS, Price_EUR, Price_Date, Source, Notes`.

## Terminology traps (read before ranking)

- **Ratings are meaningless without test conditions.** "5.0 Ah @ 0.2C, 25 °C" ≠
  a cell rated at 1C — keep the condition columns.
- **$/kWh needs a date + quantity break** — prices rot.
- **Peukert exponent** is rarely published; fit it from two capacity points when
  available, else a per-chemistry default is used.

## Sources

Manufacturer datasheets per row (`Source` column): Samsung SDI, Molicel, Murata,
LG Energy Solution, EVE (cells); Daly, JBD/Jiabaida, ANT (BMS). Replace the seed
rows with your own scraped, verified values.
