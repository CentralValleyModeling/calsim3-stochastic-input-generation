# Product B Production - Execution Runbook

> **Scope:** the Product B pipeline -- 1000-year stochastic CalSim 3.0
> input generation, delivered as **10 chunks of 100 water years** each
> (`ProductB_SV_n01.dss` .. `ProductB_SV_n10.dss`, canonical window
> Oct 1921 -- Sep 2021 per chunk; the first 9 months of each chunk are
> skipped so each chunk starts in October / water-year aligned).
>
> **Paths are logical.** Resolve them through `utils/paths.py`
> (`get_base_dir()` = `<data_dir>/BASE`, `get_module_generated_dir(...)` =
> `<data_dir>/GENERATED/<module>`). Data lives outside the repo and is
> git-ignored.
>
> **All commands run from the repo root.**
>
> **One climate set per call.** The module scripts take a required
> `--product historical|A|B`, a key of `utils.paths.CLIMATE_SETS`
> (`historical` is Historical_Unsplit), with no default; the Product B-only
> scripts (`*_postprocess_product_b.py`, `_2_generate_product_b.py`,
> `product_b_compilation.py`) take none. No script runs two sets in one
> call. A few scripts also have a `validation`,
> `--calibrate` or `--diagnostics` mode for non-product artifacts.
> Historical_Unsplit and Product A follow `Product_A_Validation_Manifest.md`.
>
> **Tier structure mirrors the input generation section of the report's Methods chapter (`report/02-methods.tex`):**
> Tier 1 Forcing -> Tier 2 Core Hydrology -> Tier 3 Water Year Types ->
> Tier 4 Dependent Modules -> Tier 5 Final Compilation. Each external-run
> model is presented as a contiguous block:
> compile precip/ET -> [EXTERNAL] model run -> postprocess. Delta Channel
> Depletion sits in Tier 4 because its runs take the chunks' water year types.
>
> **Per-script details** (CLI flags / methodology) live in each script's
> standardized header docstring. Convention is enforced by
> `utils/check_scripts.py` and CI.

---

## A. End-to-end ordering (quick reference)

```
Tier 1  FORCING (mod_forcing)
    Rim-inflow model (config inflow_*; SAC-SMA, in 10 segments):
        python mod_forcing/inflows/_1_build_forcing.py --forcing B --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing B
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing B   (subarc_refinement on)
    Historical run of the same model, which the absorb fits of the second stage read, and the
    sub-arc refinement's fit (once per pin; skip if Product A already ran them at this pin):
        python mod_forcing/inflows/_1_build_forcing.py --forcing historical --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing historical
        python mod_forcing/inflows/_3_fit_subarc_refinement.py
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing historical
        python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical
    Climate:
        python mod_forcing/climate/_1_pp_point_locations.py --product B
        python mod_forcing/climate/_2_uhh_basin_averages.py --product B

Tier 2  CORE HYDROLOGY (mod_hydrology)
    CalSimHydro:
        python mod_hydrology/calsimhydro/_1_compile_precip.py --product B
        python mod_forcing/climate/_3_refet_f1_factors.py --step all          (setup; once, on Historical_Unsplit)
        python mod_forcing/climate/_4_refet_product_et.py --product B         (after _1: step 13 reads its precip)
        python mod_hydrology/calsimhydro/_2b_compile_pan_evap.py --product B
        -> [EXTERNAL] CalSimHydro model run (10 chunks)
        python mod_hydrology/calsimhydro/_4_postprocess_product_b.py
    CalSimHydroEE:
        python mod_hydrology/calsimhydro_ee/_1_compile_precip_EE.py --product B
        -> [EXTERNAL] CalSimHydroEE model run (10 chunks)
        python mod_hydrology/calsimhydro_ee/_3_postprocess_product_b.py
    Rim Inflow:
        python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product B
    Small Watersheds:
        python mod_hydrology/small_watersheds/_1_compile_precip_sws.py --product B
        -> [EXTERNAL] Small Watersheds model run (10 chunks)
        python mod_hydrology/small_watersheds/_3_postprocess_product_b.py

Tier 3  WATER YEAR TYPES (mod_hydrology)
        python mod_hydrology/water_year_types/_1_calc_WYTs.py --product B

Tier 4  DEPENDENT MODULES
    Delta Channel Depletion (its runs take the chunks' Sacramento year types):
        python mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py --product B
        python mod_hydrology/delta_channel_depletion/_1b_prepare_dcd_run.py --product B --chunk N --run-dir <run>
        -> [EXTERNAL] DETAW/DCD model run (10 chunks)
        python mod_hydrology/delta_channel_depletion/_1c_build_cs3sv_dss.py --run-dir <run>  (per chunk)
        python mod_hydrology/delta_channel_depletion/_3_postprocess_product_b.py
    Reservoir Evaporation:
        python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product B
    Reservoir Storage Curves:
        python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product B
        python mod_reservoir/storage_curves/_2_qmap.py --product B
        python mod_reservoir/storage_curves/_3_oroville_daily_precip.py --product B
        python mod_reservoir/storage_curves/_4_oroville_level5.py --product B
    Tulare Groundwater Terms:
        python mod_hydrology/tulare_gw_terms/_1_wyt_monthlyavg.py --product B
    Instream Flows:
        python mod_other/instream_flows/_1_min_flow_feather.py --product B
        python mod_other/instream_flows/_2_sjr_rest_req.py --product B
    Upper Watershed Modules:
        python mod_other/upper_watershed/_1_wyt_monthlyavg.py --product B
        python mod_other/upper_watershed/_2_qmap.py --product B
        python mod_other/upper_watershed/_3_hybrid.py --product B
        python mod_other/upper_watershed/_4_pge_wy_allocation.py --product B
        python mod_other/upper_watershed/_5_dnp_evaporation.py --product B
    Closure Terms:
        python mod_other/closure_terms/_1_ct_calculation.py --product B
    Day Volume Fractions:
        python mod_other/day_volume_fractions/_2_generate_product_b.py
    Other Variables (Miscellaneous):
        python mod_other/miscellaneous/_1_wyt_monthlyavg.py --product B
        python mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py --product B
        python mod_other/miscellaneous/_3_hybrid.py --product B
        python mod_other/miscellaneous/_4_qmap.py --product B

Tier 5  FINAL COMPILATION (postprocessing)
        python postprocessing/sv_compile/product_b_compilation.py
        -> ProductB_SV_n01.dss ... ProductB_SV_n10.dss  (10 x 100 WY)

        python postprocessing/calsim_runs/infeasibilities/n10.py
        -> ProductB_SV_n10_fixed.dss  (REQUIRED n10 cold-start fix: restores
           baseline SV values for months <= Oct 1921 so the first simulation
           timestep is feasible; preserves the Nov 1921 - Sep 2021 stochastic
           sequence. Use the _fixed file as the n10 input to CalSim. Re-run
           whenever ProductB_SV_n10.dss is recompiled (the compile deletes
           the stale _fixed file). n10 is the only chunk
           with an SV-side fix; the others are addressed via WRESL model code.)

        Optional CLI flags:
          --chunks N [N ...]   Process specific chunks (default: all 10).
          --skip-comparison    Skip the comparison with the CalSim 3 baseline.
          --skip-dss           Skip DSS file generation (CSV only).
          --allow-missing      Compile even if a module or chunk has no CSVs
                               (the baseline then fills its SVs).
          --summary-figures    Regenerate figures from a previous compare CSV.

        (optional, post external CalSim 3.0 run consuming the SV DSS files:
         python postprocessing/calsim_runs/_productB_pickle_builder.py
         python postprocessing/calsim_runs/_productB_postproc.py)
```

Final-compiler module scan order (authoritative -- `MODULE_CONFIG_B` in
`product_b_compilation.py`):
calsimhydro -> calsimhydro_ee -> evaporation -> rim_inflow ->
delta_channel_depletion -> small_watersheds -> storage_curves ->
instream_flows -> tulare_gw_terms -> climate -> miscellaneous ->
upper_watershed -> closure_terms -> day_volume_fractions.

Salinity has no Product B module: the final compiler auto-fills the 5
Salinity SVs from the CalSim baseline 12-month repeat via the Constant/
Rept pathway (`Constant_Rept = T` in the master inventory).

---

## B. Reference & config files

- `utils/paths.py` -- data-dir resolution (`config.json` overrides
  `config_default.json`; both git-ignored / tracked-default).
- `inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx`
  (`MASTER` sheet) -- authoritative SV inventory; drives postprocessor
  filtering and the final compiler's expected/missing/constant-rept
  accounting (shared with Product A).
- `<module>/reference/qmap_pairs.csv` -- QM target/predictor pairs
  (shared with Product A; same file drives both pipelines).
- `mod_hydrology/rim_inflow/reference/CalSim3_inflow_mapping.csv` -- the
  method of each rim-inflow SV: model arc, anchor sum, pass-through QM
  (shared with Product A).
- `BASE/WGEN/resampled.dates_Product_B_1000yr.csv` -- WGEN day-to-history
  mapping consumed by closure_terms and day_volume_fractions.
- `.github/copilot-instructions.md` -- per-module script tables and the
  numbered-script convention enforced by `utils/check_scripts.py`.

Quantile mapping is **deterministic / reproducible** (global `QMAP_SEED`
in `utils/quantile_mapping.py`); the full Product B pipeline is
byte-identical run-to-run on identical inputs.

---

## Tier 1 - Forcing (mod_forcing)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| inflows/_1 | `python mod_forcing/inflows/_1_build_forcing.py --forcing B --cells all` | WGEN `Product_B` met files | the model's input (SAC-SMA: 10 segment stores, one per chunk) and its G2 check against BASE |
| inflows/_2 historical | `python mod_forcing/inflows/_1_build_forcing.py --forcing historical --cells all` (G2 on the store at the pin), `python mod_forcing/inflows/_2_run_product.py --forcing historical`, then `python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical` | the model checkout at the pin; its historical store | the historical rim inflows the absorb fits of the second stage read (`utils/qmap_fit.py`); they refuse a run from another pin. Once per pin, shared with Product A |
| inflows/_2 | `python mod_forcing/inflows/_2_run_product.py --forcing B` | the model checkout at the pin; the inputs above | the model's own `arc_inflow_monthly.csv` (chunk, date, WY, month, arc, taf, kind; each chunk labelled WY1922-2021), `run_manifest.json` (with G6: each segment starts from the model state the one before kept) |
| inflows/_4 | `python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing B` (with `subarc_refinement` on, the default) | `_2`'s flows; the parameters `_3_fit_subarc_refinement.py` fitted at this pin | `arc_inflow_monthly.csv` with the 139 sub-arcs refined over the 10 chunks taken in stamp order as one run, centered on the whole record; `run_manifest.json` with the refinement's record |
| climate/_1 | `python mod_forcing/climate/_1_pp_point_locations.py --product B` | WGEN met files; PP point reference | per-location monthly precip CSVs (per chunk) |
| climate/_2 | `python mod_forcing/climate/_2_uhh_basin_averages.py --product B` | WGEN met files; CS3 baseline DSS (UHH precip); grid weights | basin-average precip/Tmax/Tmin/VPD + `_product_b_final/` SV CSVs |

---

## Tier 2 - Core Hydrology (mod_hydrology)

Each external-run model is a contiguous block: compile inputs ->
[EXTERNAL] model run (10 chunks) -> postprocess scenario DSS into per-
chunk CSVs under `_product_b_final/`.

### CalSimHydro (746 vars)

1. `python mod_hydrology/calsimhydro/_1_compile_precip.py --product B`
   - Inputs: WGEN met files; WBA grid info
   - Outputs: daily WBA precip CSVs per chunk
2. `python mod_forcing/climate/_4_refet_product_et.py --product B`, after
   `python mod_forcing/climate/_3_refet_f1_factors.py --step all` (once, on Historical_Unsplit)
   - Inputs: WGEN Product B climate; the F1 table of `_3_refet_f1_factors.py`; step 13
     reads the per-chunk precipitation of step 1
   - Outputs: `_2_compile_et/Product_B/CS3_RefETo_n01.dss` ... `_n10.dss` (step 11) and
     `CS3_ET_n01.dss` ... `_n10.dss` (step 14, with the bare soil and urban climatologies of
     the existing input), each Jan 1920 - Dec 2021
3. `python mod_hydrology/calsimhydro/_2b_compile_pan_evap.py --product B`
   - Inputs: WGEN temperature of Historical_Unsplit (the QM fit) and Product B
   - Outputs: `_2_compile_et/Product_B/CS3_PanEvap_n01.dss` ... `_n10.dss`
4. [EXTERNAL] CalSimHydro model run (10 chunks) -- manual; consumes
   the precip, ET and pan evaporation above.
   - Outputs: `CalSimHydro_Runs/CalSimHydro_Product_B/
     CS3L2015V0Hydro_SV_n{01..10}.DSS`, `RiceOutput_n{01..10}.DSS`,
     `CalSimHydro_Rebalance_Runs/Rebalance_Product_B/
     HydroRebalanceSJRdemands_n{01..10}.DSS`
5. `python mod_hydrology/calsimhydro/_4_postprocess_product_b.py`
   - Optional: `--sources cshydro rebalance rice`, `--chunks 1 2 3`,
     `--compare-a`, `--plot`
   - Inputs: external CalSimHydro Product B scenario DSS; master
     inventory
   - Outputs: per-chunk + summary CSVs +
     `output/_4_postprocess_product_b/_product_b_final/*.csv`

### CalSimHydroEE (17 vars)

1. `python mod_hydrology/calsimhydro_ee/_1_compile_precip_EE.py --product B`
   - Inputs: WGEN met files; East-Side grid info
   - Outputs: daily East-Side precip CSVs per chunk
2. [EXTERNAL] CalSimHydroEE model run (10 chunks)
   - Outputs: `CalSimHydroEE_Runs/CalSimHydroEE_Product_B/
     CalSimHydroEE_DP_EA_n{01..10}.DSS`
3. `python mod_hydrology/calsimhydro_ee/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: external CSHydroEE DSS; master inventory
   - Outputs: `_cshydroEE_productB_n{01..10}.csv`
     (+ merged/summary/boxplots) and `_product_b_final/*.csv`

### Rim Inflow (228 vars)

1. `python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product B`
   - Inputs: the arc flows of inflows/_2 (only from a run at the pin);
     `CalSim3_inflow_mapping.csv`; CS3 baseline DSS (pass-through QM fits)
   - Outputs: per-chunk rim inflows
     `output/_1_build_rim_inflow/Product_B/1/<PartB>_qmo_n{01..10}.csv`
     (consumed by several Tier 4 modules + the final compiler)

### Small Watersheds (210 vars)

1. `python mod_hydrology/small_watersheds/_1_compile_precip_sws.py --product B`
   - Inputs: WGEN met files; SWS station list
   - Outputs: monthly SWS precip per chunk (in/mo)
2. [EXTERNAL] Small Watersheds model run (10 chunks)
   - Outputs: `SmallWatersheds_Runs/SmallWatershed_Product_B/
     CVSWShed_FlowContribution3pcntWBA24_2013Init_2021_n{01..10}.DSS`
3. `python mod_hydrology/small_watersheds/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: external SWS DSS; master inventory
   - Outputs: `_product_b_final/*.csv`

---

## Tier 3 - Water Year Types (mod_hydrology)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| water_year_types/_1 | `python mod_hydrology/water_year_types/_1_calc_WYTs.py --product B` | rim inflows (Sac: SRBB+OROV+YUBA+FOLS; SJ: ST+TU+ME+SJ) per chunk | WYT indices under `_1_calc_WYTs/Product_B/` (per chunk) |

---

## Tier 4 - Dependent Modules

### Delta Channel Depletion (28 vars)

1. `python mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py --product B`
   - Inputs: WGEN met files; DCD station list
   - Outputs: daily DCD-station precip per chunk
2. `python mod_hydrology/delta_channel_depletion/_1b_prepare_dcd_run.py --product B --chunk N --run-dir <run>`, per chunk
   - Inputs: the chunk's DCD-station climate data; water_year_types `_SacWYT_nKK.csv` (Tier 3);
     a copy of `DCD_Calsim3_PlanningStudy_1921-2018` with rows 2019-2021 at 0.40 added to
     `DCD/NODCU/GW_RATES_CALSIM3.TXT`
   - Outputs: the run's climate data, Landuse and WYTYPES, WY1922-2021
   - Empties `DETAW/Output` and `DCD/Output/CALSIM3`, so DCD.py cannot reuse an earlier run's output
3. [EXTERNAL] DETAW/DCD model run (10 chunks): `python DCD.py` in `<run>/DCD`
4. `python mod_hydrology/delta_channel_depletion/_1c_build_cs3sv_dss.py --run-dir <run>`, per chunk
   - Outputs: `<run>/DCD/Output/CALSIM3/CS3sv_DCD_PRISM_Dtrnd.dss` (DSS 6)
   - Stops unless DETAW's precipitation output matches the run's climate data and calendar, and the
     node and island records end at the calendar's last month
5. `python mod_hydrology/delta_channel_depletion/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: `DeltaChannelDepletion_Runs/DCD_Product_B/
     CS3sv_DCD_PRISM_Dtrnd_n{01..10}.DSS`; master inventory (CFS->TAF)
   - Outputs: `_dcd_productB_n{01..10}.csv` and
     `_product_b_final/*.csv`

### Reservoir Evaporation (95 vars)

1. `python mod_reservoir/evaporation/_0_extract_reservoir_database.py --extract` *(setup; run once when the parameter spreadsheet changes)*
   - Inputs: reservoir-parameter Excel workbook
   - Outputs: `reference/reservoir_parameters.json` (95 reservoirs)
2. `python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product B`
   - Inputs: WGEN Product B Tmax and Tmin at the cell nearest each reservoir (`utils.wgen`);
     `reservoir_parameters.json`
   - Outputs: per-reservoir monthly evap CSVs per chunk +
     `_product_b_final/*.csv`

### Reservoir Storage Curves (7 vars)

1. `python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product B`
   - Inputs: WYT indices (water_year_types/_1 Product B);
     `reference/reservoir_schedule_monthly.csv`, `reference/reservoir_schedule_wyt.csv`
   - Outputs: `_product_b_final/` S_FOLSMLEVEL2, S_PEDROLEVEL4,
     S_SHSTALEVEL2, S_TRNTYLEVEL2 and S_TRNTYLEVEL3 per chunk
2. `python mod_reservoir/storage_curves/_2_qmap.py --product B`
   - Inputs: CS3 baseline DSS; rim inflows (rim_inflow/_1 --product B); `reference/qmap_pairs.csv`
   - Outputs: intermediate detail CSVs in `_2_qmap/product_b/` +
     `_product_b_final/*.csv` per chunk
3. `python mod_reservoir/storage_curves/_3_oroville_daily_precip.py --product B`
   - Inputs: WGEN Product B met files; `CS3_8RI_OROVI_GridInfo.txt`
     (mod_forcing/climate/reference/GridInfo)
   - Outputs: `_3_oroville_daily_precip/oroville_daily_precip_productB_n01.csv` ... n10
4. `python mod_reservoir/storage_curves/_4_oroville_level5.py --product B`
   - Inputs: Oroville daily precipitation (storage_curves/_3 Product B)
   - Outputs: `_product_b_final/S_OROVLLEVEL5_productB_n01.csv` ... n10

### Tulare Groundwater Terms (14 vars)

1. `python mod_hydrology/tulare_gw_terms/_1_wyt_monthlyavg.py --product B`
   - Inputs: WYT indices (water_year_types/_1 Product B)
   - Outputs: `_1_wyt_monthlyavg/_product_b_final/*.csv` per chunk

### Instream Flows (3 vars)

1. `python mod_other/instream_flows/_1_min_flow_feather.py --product B`
2. `python mod_other/instream_flows/_2_sjr_rest_req.py --product B`
- Inputs: rim inflows (rim_inflow/_1 --product B)
- Outputs: `_product_b_final/*.csv` (MINFLOWFEATHER;
  REST_REQ_NP/REST_REQ_P) per chunk
- *Optional diagnostic:* both scripts also accept `--product validation`
  for a 3-way historical-comparison artifact (not a Product A or B
  output).

### Upper Watershed Modules (13 vars)

1. `python mod_other/upper_watershed/_0_load_sv.py` *(setup; run once when upstream SV inventories change)*
   - Inputs: upper-watershed `*_SV.dss`; master inventory xlsx
   - Outputs: `output/_0_load_sv/all_dss_paths*.csv`, `matched_dss_to_inventory.csv`
2. `python mod_other/upper_watershed/_1_wyt_monthlyavg.py --product B`
3. `python mod_other/upper_watershed/_2_qmap.py --product B`
4. `python mod_other/upper_watershed/_3_hybrid.py --product B`
5. `python mod_other/upper_watershed/_4_pge_wy_allocation.py --product B`
6. `python mod_other/upper_watershed/_5_dnp_evaporation.py --calibrate` *(setup; run once to derive the hypsographic polynomial)*
7. `python mod_other/upper_watershed/_5_dnp_evaporation.py --product B`
- Inputs: upper_watershed/_0 SV reference; WYT indices Product B;
  rim_inflow/_1 --product B rim CSV; `reference/qmap_pairs.csv`
- Outputs: `_product_b_final/*.csv` per chunk

### Closure Terms (13 vars)

1. `python mod_other/closure_terms/_1_ct_calculation.py --product B`
   - Inputs: CalSim baseline DSS (Part C = CLOSURE-TERM);
     `BASE/WGEN/resampled.dates_Product_B_1000yr.csv`
   - Outputs: `_product_b_final/<TERM>_productB_n{01..10}.csv`
     (13 closure terms x 10 chunks)
- *Optional diagnostic:* `--diagnostics` runs the WGEN methodology
  analysis (weighted-mean vs 4-yr-block-stitched correlations, coverage
  boxplots, etc.); not a Product A or B output. Mutually exclusive with
  `--product B`.

### Day Volume Fractions (31 vars; Product B only)

1. `python mod_other/day_volume_fractions/_2_generate_product_b.py`
   - Inputs: CalSim baseline DSS (VOL-FRACTION); reference inflows;
     rim_inflow/_1 --product B chunks
   - Outputs: `_product_b_final/vol_fraction_productB_n{01..10}.csv`
     + WY-match diagnostics under `_2_generate_product_b/wy_matches_*.csv`

### Other Variables (Miscellaneous) (8 vars: 7 in the Other category, and I_JBP006 in Rim Inflow)

1. `python mod_other/miscellaneous/_0_extract_others.py` *(setup; run once when the CalSim baseline changes)*
   - Inputs: CalSim baseline `__calsim_sv_default__.dss`
   - Outputs: baseline "Other" monthly series (module reference)
2. `python mod_other/miscellaneous/_1_wyt_monthlyavg.py --product B`
3. `python mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py --product B`
4. `python mod_other/miscellaneous/_3_hybrid.py --product B`
5. `python mod_other/miscellaneous/_4_qmap.py --product B`
- Inputs: miscellaneous/_0 baseline; WYT indices Product B;
  rim_inflow/_1 --product B rim CSV; `reference/qmap_pairs.csv`
- Outputs: `_product_b_final/*.csv` per chunk

### Salinity

No Product B module. The 5 Salinity SVs use repeating historical
patterns auto-filled by the final compiler from the CalSim baseline
12-month repeat (`Constant_Rept = T` in the master inventory).

---

## Tier 5 - Final Compilation (postprocessing)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| sv_compile (final) | `python postprocessing/sv_compile/product_b_compilation.py` (`--chunks N`; `--skip-comparison`; `--skip-dss`; `--summary-figures`) | every module's `_product_b_final/*.csv`; CS3 baseline DSS; master inventory | `ProductB_SV_n{01..10}.dss` (10 chunks; canonical window Oct 1921 - Sep 2021 / WY 1922-2021; first 9 months of each chunk skipped for water-year alignment); inventory cross-reference CSVs; `product_b_vs_calsim_base_comparison.csv` + per-category `figures/` |
| n10 cold-start fix | `python postprocessing/calsim_runs/infeasibilities/n10.py` | compiled `ProductB_SV_n10.dss`; CalSim baseline DSS | `ProductB_SV_n10_fixed.dss` -- baseline SV values restored for months <= Oct 1921, curing the n10 first-timestep LP infeasibility caused by an extreme cold-start stochastic draw (in October 1921 the n10 rim inflows are 4 to 44 times the baseline's: I_CSM035 44x, UNIMP_SRBB 4.0x, Oroville 10.6x, Yuba 17.7x, Folsom 22.8x); Nov 1921 - Sep 2021 stochastic sequence preserved. **Required:** use `_n10_fixed.dss` (not the raw `_n10.dss`) as the n10 input to CalSim, and re-run this script whenever n10 is recompiled. Only n10 needs an SV-side fix; other chunks are handled by WRESL model-code changes. |
| (optional) calsim_runs | `python postprocessing/calsim_runs/_productB_pickle_builder.py`; `python postprocessing/calsim_runs/_productB_postproc.py` | external CalSim 3.0 run results consuming `ProductB_SV_n{01..10}.dss` | Product B run pickle cache (per-chunk values / diffs / units pkls) |

The final compiler auto-fills inventory "Constant/Rept" SVs from the
baseline 12-month repeat (same logic as the Product A compiler).
