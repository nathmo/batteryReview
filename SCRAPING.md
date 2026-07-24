# Scraping convention (phase 2)

One **agent per supplier**. Each agent reads a vetted supplier, and **appends rows**
to the right CSV in `data/` — `cells.csv`, `bms.csv`, or `packs.csv`. Keep the header
row; never reorder or rename columns; quote any field containing a comma.

## Golden rules

1. **Datasheet values are recorded as-is.** A plain number means "the
   supplier/datasheet published this".
2. **Estimated values use the `ESTIMATED` marker.** If a value is *not* published
   and you infer it, write `ESTIMATED<number>` — e.g. `ESTIMATED22`,
   `ESTIMATED0.5`, `ESTIMATED-20`. The number still parses; the dashboard flags
   the field (`EstimatedFields`, `HasEstimate`) so estimates can be filtered out.
   Prefer leaving a cell **blank** over estimating, unless a chemistry-typical
   value genuinely helps (then mark it `ESTIMATED…`). **Never** estimate identity
   fields (Manufacturer, Model, Chemistry, FormFactor).
3. **Only list items that pass the gating criteria:** price publicly listed,
   ready-to-ship / in stock, reasonable MOQ for a one-off prototype.
4. **Always fill `Source`** (the product/datasheet URL you took the numbers from)
   and **`Notes`** (caveats, sub-variant, what was estimated and why).
5. **Prices in `Price_EUR`** with `Price_Date` (YYYY-MM) and `Price_Qty` (the
   quantity break that price applies to). If the store lists another currency,
   convert to EUR and say so in `Notes` (e.g. "39 USD → EUR @1.08, 2026-07").
6. **Capacity and current ratings need their test conditions** — fill
   `Capacity_TestRate_C` / `Capacity_TestTemp_C` whenever the datasheet gives them.
   A capacity with no stated rate is much weaker data — note it.
7. **One row = one distinct SKU.** A cell sold in a 4-pack is still one cell row
   (price per cell in `Price_EUR`, `Price_Qty=1` equivalent, note the pack in Notes).

## Column headers (append rows matching these exactly)

**`data/cells.csv`**
```
Manufacturer,Model,Chemistry,FormFactor,NominalVoltage_V,Capacity_Ah,Capacity_TestRate_C,Capacity_TestTemp_C,MaxContDischarge_A,MaxPulse_A,PulseDuration_s,MaxCharge_A,ChargeVoltage_V,CutoffVoltage_V,InternalResistance_mOhm,IR_Method,Capacity2_Ah,Capacity2_Rate_C,Mass_g,Diameter_mm,Length_mm,Width_mm,Height_mm,Thickness_mm,CycleLife_cycles,CycleLife_DoD_pct,CycleLife_EOL_pct,SelfDischarge_pct_month,OpTempMin_C,OpTempMax_C,ChargeTempMin_C,ChargeTempMax_C,Price_EUR,Price_Date,Price_Qty,Source,Notes
```

**`data/bms.csv`**
```
Manufacturer,Model,ChemistryCompat,MinSeries_S,MaxSeries_S,MaxContCurrent_A,PeakCurrent_A,PeakDuration_s,ShortCircuitTrip_A,TripDelay_ms,BalancingCurrent_mA,BalancingType,Mass_g,Price_EUR,Source,Notes
```

**`data/packs.csv`**
```
Manufacturer,Model,Chemistry,Config,NominalVoltage_V,Capacity_Ah,Energy_Wh,MaxContDischarge_A,MaxCharge_A,Mass_g,Length_mm,Width_mm,Height_mm,IncludesBMS,Price_EUR,Price_Date,Source,Notes
```

## Field notes

- **Chemistry** (cells/packs): one of `NMC, NCA, LFP, LCO, LMO, LTO, LiPo`.
- **FormFactor** (cells): `18650 / 21700 / 26650 / 32700 / 4680 / pouch / prismatic`.
  For cylindrical fill `Diameter_mm` + `Length_mm`; for pouch/prismatic fill
  `Width_mm` + `Height_mm` + `Thickness_mm` (leave the other set blank).
- **Currents**: `_A` in amps. If the datasheet gives a C-rate, convert
  (A = C-rate × Capacity_Ah) and note it. `MaxPulse_A` needs `PulseDuration_s`
  (a pulse rating with no duration is nearly useless — put the duration or leave both blank).
- **InternalResistance_mOhm** + **IR_Method** (`DCIR` or `ACIR-1kHz`) — the two
  methods aren't interchangeable, so always record which one.
- **Capacity2_Ah/_Rate_C** — optional second capacity point at a different C-rate;
  if present it lets the app fit the Peukert exponent instead of a chemistry default.
- **BMS `ChemistryCompat`**: `Li-ion`, `LFP`, or `Both` (matters — LFP charges to a
  different voltage). `MinSeries_S`/`MaxSeries_S`: for a fixed-S BMS set both equal.
  `ShortCircuitTrip_A` is the fault threshold (recorded for safety; the app never
  treats it as usable power).
- **Pack `Config`**: like `13S4P`; the app parses S and P from it.

## Example rows

Cell, mostly datasheet, IR estimated (chemistry-typical), sold as a 4-pack:
```
Molicel,INR21700-P28B,NMC,21700,3.6,2.8,0.2,25,35,ESTIMATED55,10,2.8,4.2,2.5,ESTIMATED16,DCIR,,,68,21.7,70.2,,,,,,,,-40,60,0,45,7.90,2026-07,1,https://example-supplier.eu/p28b,"Sold in 4-packs at 31.60; per-cell price shown. IR & pulse chemistry-typical estimates"
```

BMS, fixed 13S:
```
Daly,Smart BMS 13S 40A,Li-ion,13,13,40,80,10,200,ESTIMATED0.4,30,passive,150,35.00,https://example-supplier.eu/daly-13s,"48V Li-ion; trip delay not published"
```

## After appending — sanity check

Run the loader to confirm the new rows parse and estimates were flagged:
```bash
./.venv/Scripts/python.exe -c "import battery_lib as bl; d=bl.load_cells(); print(len(d), 'cells;', int(d.HasEstimate.sum()), 'with estimates'); print(d[d.HasEstimate][['Label','EstimatedFields']].to_string(index=False))"
```
Then `streamlit run streamlit_app.py` and confirm the new rows appear and the
"Hide rows with any estimated value" toggle removes the estimated ones.
