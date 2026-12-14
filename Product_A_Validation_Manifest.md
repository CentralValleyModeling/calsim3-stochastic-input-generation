# Historical_Unsplit and Product A Validation - Execution Runbook

> **Scope:** the pipeline of the two single series, Historical_Unsplit
> (`--product historical`, WGEN `Historical_Unsplit`) and Product A
> (`--product A`, WGEN `Product_A/1`). Each is delivered and compared with
> CalSim 3 over WY 1922-2018 (`utils.paths.DELIVERY_WY`; the CalSim 3 baseline
> starts in October 1921). A module whose run covers less delivers the water
> years it has, and the compiler lists those study variables (SVs) in `paths_partial_window.csv`.
> Each SV has one continuous monthly series. Maps based on rim inflows use WY1950-2018
> (`utils/qmap_fit.py`). The vapor pressure deficit and pan evaporation maps use longer records.
>
> **Paths are logical.** Resolve them through `utils/paths.py`
> (`get_base_dir()` = `<data_dir>/BASE`, `get_module_generated_dir(...)` =
> `<data_dir>/GENERATED/<module>`). Data lives outside the repo and is
> git-ignored.
>
> Run the commands from the repository root after [setting up the model and data](SETUP.md#model-and-data).
> Run the external `DCD.py` from the study copy specified in Tier 4.
> Section A lists the inflow steps for both sets. For Historical_Unsplit, use
> `--product historical` in place of `--product A` in the remaining steps. Skip
> the second rim-inflow build: Tier 1 already built the historical series.
> Run shared setup steps once. The delivery check and both CalSim 3 postprocessing
> scripts default to both sets. For Product B, see `Product_B_Production_Manifest.md`.
>
> **Delivery files.** Each module writes its SVs for the compiler to
> `<module output>/_historical_unsplit_validation/*_historicalUnsplit_<first WY>_<last WY>.csv`
> or `<module output>/_product_a_validation/*_productA_<first WY>_<last WY>.csv`
> (`utils.csv_io.write_delivery_csv`, `utils.paths.delivery_dirs`).
> `python utils/check_outputs.py` requires a CSV in every module's delivery folder.
> It checks names, spans and duplicates and matches files across the two sets.
> Use `--product historical` or `--product A` to check just one set.
>
> **Tier structure mirrors the input generation section of the report's Methods chapter (`report/02-methods.tex`):**
> Tier 1 Forcing -> Tier 2 Core Hydrology -> Tier 3 Water Year Types ->
> Tier 4 Dependent Modules -> Tier 5 Final Compilation. Each external-run
> model is presented as a contiguous block:
> compile precip/ET -> [EXTERNAL] model run -> postprocess. Delta Channel
> Depletion sits in Tier 4 because its run takes the set's water year types.
>
> **Per-script details** (CLI flags / methodology) live in each script's
> standardized header docstring. Convention is enforced by
> `utils/check_scripts.py` and CI.

---

## A. End-to-end ordering (quick reference)

```
Tier 1  FORCING (mod_forcing)
    Build Historical_Unsplit first for the absorb fits. Use the tracked sub-arc fit
    for the pinned model. With subarc_refinement off, skip _3 and both _4 steps.
        python mod_forcing/inflows/_1_build_forcing.py --forcing historical --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing historical
        python mod_forcing/inflows/_3_fit_subarc_refinement.py                (only for a missing fit or a new pin)
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing historical
        python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical
        python mod_forcing/inflows/_1_build_forcing.py --forcing A --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing A
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing A
    Climate:
        python mod_forcing/climate/_1_pp_point_locations.py --product A
        python mod_forcing/climate/_2_uhh_basin_averages.py --product A

Tier 2  CORE HYDROLOGY (mod_hydrology)
    CalSimHydro:
        python mod_hydrology/calsimhydro/_1_compile_precip.py --product A --clip_period 1920-10-01 2018-09-30
        python mod_forcing/climate/_3_refet_f1_factors.py --step all          (setup; once, on Historical_Unsplit)
        python mod_forcing/climate/_4_refet_product_et.py --product A         (after _1: step 13 reads its precip)
        python mod_hydrology/calsimhydro/_2b_compile_pan_evap.py --product A
        -> [EXTERNAL] CalSimHydro model run
        python mod_hydrology/calsimhydro/_3_postprocess_single.py --product A --sources cshydro rebalance rice
    CalSimHydroEE:
        python mod_hydrology/calsimhydro_ee/_1_compile_precip_EE.py --product A
        -> [EXTERNAL] CalSimHydroEE model run
        python mod_hydrology/calsimhydro_ee/_2_postprocess_single.py --product A
    Rim Inflow:
        python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product A
    Small Watersheds:
        python mod_hydrology/small_watersheds/_1_compile_precip_sws.py --product A
        -> [EXTERNAL] Small Watersheds model run
        python mod_hydrology/small_watersheds/_2_postprocess_single.py --product A

Tier 3  WATER YEAR TYPES (mod_hydrology)
        python mod_hydrology/water_year_types/_1_calc_WYTs.py --product A

Tier 4  DEPENDENT MODULES
    Delta Channel Depletion (its run takes the set's Sacramento year types):
        python mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py --product A
        python mod_hydrology/delta_channel_depletion/_1b_prepare_dcd_run.py --product A --run-dir <run>
        -> [EXTERNAL] DETAW/DCD model run
        python mod_hydrology/delta_channel_depletion/_1c_build_cs3sv_dss.py --run-dir <run>
        python mod_hydrology/delta_channel_depletion/_2_postprocess_single.py --product A
    Reservoir Evaporation:
        python mod_reservoir/evaporation/_0_extract_reservoir_database.py --extract   (only if the workbooks changed)
        python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product A
    Reservoir Storage Curves:
        python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product A
        python mod_reservoir/storage_curves/_2_qmap.py --product A
        python mod_reservoir/storage_curves/_3_oroville_daily_precip.py --product A
        python mod_reservoir/storage_curves/_4_oroville_level5.py --product A
    Tulare Groundwater Terms:
        python mod_hydrology/tulare_gw_terms/_1_wyt_monthlyavg.py --product A
    Instream Flows:
        python mod_other/instream_flows/_1_min_flow_feather.py --product A
        python mod_other/instream_flows/_2_sjr_rest_req.py --product A
    Upper Watershed Modules:
        python mod_other/upper_watershed/_0_load_sv.py                              (optional inventory check)
        python mod_other/upper_watershed/_1_wyt_monthlyavg.py --product A
        python mod_other/upper_watershed/_2_qmap.py --product A
        python mod_other/upper_watershed/_3_hybrid.py --product A
        python mod_other/upper_watershed/_4_pge_wy_allocation.py --product A
        python mod_other/upper_watershed/_5_dnp_evaporation.py --calibrate          (setup; run once)
        python mod_other/upper_watershed/_5_dnp_evaporation.py --product A
    Other Variables (Miscellaneous):
        python mod_other/miscellaneous/_0_extract_others.py                          (optional baseline extract)
        python mod_other/miscellaneous/_1_wyt_monthlyavg.py --product A
        python mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py --product A
        python mod_other/miscellaneous/_3_hybrid.py --product A
        python mod_other/miscellaneous/_4_qmap.py --product A

Tier 5  FINAL COMPILATION (postprocessing)
        python utils/check_outputs.py      (both sets; use --product A or --product historical for one)
        python postprocessing/sv_compile/single_series_compilation.py --product A
        -> product_a_validation/ProductA_Historical_Validation_SV.dss  (WY 1922-2018)
           (--product historical: historical_unsplit_validation/HistoricalUnsplit_Historical_Validation_SV.dss)

        (optional, after the external CalSim 3.0 runs on both SV DSS:
         python postprocessing/calsim_runs/_single_pickle_builder.py
         python postprocessing/calsim_runs/_single_postproc.py)
```

Final-compiler module scan order (authoritative: `utils.paths.DELIVERY_ROOTS`):
calsimhydro -> calsimhydro_ee -> evaporation -> rim_inflow ->
delta_channel_depletion -> small_watersheds -> storage_curves ->
instream_flows -> tulare_gw_terms -> climate -> miscellaneous ->
upper_watershed. An SV that two modules deliver stops the compile.

---

## B. Reference & config files

- `utils/paths.py` -- data-dir resolution (`config.json` overrides
  the tracked `config_default.json` key by key); the climate sets
  (`CLIMATE_SETS`), the delivery folders and tags (`DELIVERY`, `DELIVERY_ROOTS`).
- `inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx`
  (`MASTER` sheet) -- authoritative SV inventory; drives postprocessor
  filtering and the final compiler's expected/missing/constant-rept
  accounting.
- `<module>/reference/qmap_pairs.csv` -- QM target/predictor pairs.
- `mod_hydrology/rim_inflow/reference/CalSim3_inflow_mapping.csv` -- the
  method of each rim-inflow SV: model arc, anchor sum, pass-through QM.
- `.github/copilot-instructions.md` -- per-module script tables and the
  numbered-script convention enforced by `utils/check_scripts.py`.

`QMAP_SEED` in `utils/quantile_mapping.py` fixes the random seed for quantile mapping.
Compare the series by SV and month. Run timestamps can differ between builds.

---

## Tier 1 - Forcing (mod_forcing)

For SAC-SMA, check that `data/inputs/forcing/` in the separate model checkout holds
`historical_livneh_unsplit.nc` and `wgen_product_a.nc`. The first step checks these
files against WGEN. Keep `forcing_identity.csv` from `--cells all` with the generated
outputs. The runner and downstream readers require a pass for each input file and
variable at the recorded file hash. A sample cannot replace this check.

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| inflows/_1 | `python mod_forcing/inflows/_1_build_forcing.py --forcing A --cells all` | WGEN met files of the set (VIC: and the LTO wind) | the model's input where its folder does not hold it (VIC: a forcing file per cell) and its G2 check against BASE |
| inflows/_2 | `python mod_forcing/inflows/_2_run_product.py --forcing A` | clean model checkout at the pin; the checked inputs above | `arc_inflow_monthly.csv` and `run_manifest.json`. For Historical_Unsplit, SAC-SMA also checks that the run reproduces its reference flows (G1). |
| inflows/_3 | `python mod_forcing/inflows/_3_fit_subarc_refinement.py`, once per pin | `_2`'s Historical_Unsplit flows; the baseline's arc series (with `--climate-response`, also the model at the pin, run at 16 climate points) | the tracked parameters of the sub-arc refinement (`mod_forcing/inflows/reference/subarc_refinement/`) |
| inflows/_4 | `python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing A` (with `subarc_refinement` on, the default) | `_2`'s flows; the parameters | `arc_inflow_monthly.csv` with the 139 sub-arcs refined (`model_taf` the model's flow) and `run_manifest.json` with the refinement's record; the rim-inflow builder reads these |
| inflows, historical | `--forcing historical` for `_1`, `_2` and, when enabled, `_4`, then `python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical` | as above, on Historical_Unsplit | Historical_Unsplit rim inflows for the absorb fits of all three sets (`utils/qmap_fit.py`) |
| climate/_1 | `python mod_forcing/climate/_1_pp_point_locations.py --product A` | WGEN met files; PP point reference | per-location monthly precip CSVs + the set's `_pp_precip` delivery CSV |
| climate/_2 | `python mod_forcing/climate/_2_uhh_basin_averages.py --product A` | WGEN data and grid weights; Historical_Unsplit temperature and `reference/calsim_climate_sv.xlsx` for the WY1922-2018 VPD fit | basin-average precipitation, temperature and vapor pressure deficit (VPD); the set's `_uhh_*` delivery CSVs |

To compare the basin outputs with CalSim 3, rerun `climate/_2` with `--validate-outputs` and the same `--product`.

---

## Tier 2 - Core Hydrology (mod_hydrology)

Each external-run model is a contiguous block: compile inputs ->
[EXTERNAL] model run -> postprocess the set's run DSS into delivery CSVs. The
runs live in `<Model>_<set>_1921-2018` folders (`<set>`: `Historical_Unsplit`,
`Product_A`).

### CalSimHydro (746 vars)

1. `python mod_hydrology/calsimhydro/_1_compile_precip.py --product A --clip_period 1920-10-01 2018-09-30`
   - Inputs: WGEN met files; WBA grid info
   - Outputs: daily WBA precipitation CSVs under `_1_compile_precip/<set>/pcp/` and `CS3_DailyPrecipitation.dss` over the specified dates
2. `python mod_forcing/climate/_4_refet_product_et.py --product A`, after
   `python mod_forcing/climate/_3_refet_f1_factors.py --step all` (once, on Historical_Unsplit)
   - Inputs: WGEN climate of the set; the F1 table of `_3_refet_f1_factors.py` (fit on
     CIMIS ETo 2004-2018); step 13 reads the precipitation of step 1
   - Outputs: `_2_compile_et/Product_A/CS3_RefETo.dss` (step 11) and `CS3_ET.dss`
     (step 14, with the bare soil and urban climatologies of the existing input)
3. `python mod_hydrology/calsimhydro/_2b_compile_pan_evap.py --product A`
   - Inputs: the set's temperature and the WY1921-2018 fit of Historical_Unsplit reference ET to the Gerber pan record
   - Output: `_2_compile_et/<set>/CS3_PanEvap.dss` for WBA 02
4. [EXTERNAL] Run CalSimHydro with the precipitation, ET and pan evaporation files above, then run Rebalance.
   - Outputs: `CalSimHydro_Runs/CalSimHydro_<set>_1921-2018/CS3L2015V0Hydro_SV.dss` and `RiceOutput.dss` in the same folder. Put `HydroRebalanceSJRdemands.dss` under `CalSimHydro_Rebalance_Runs/Rebalance_<set>_1921-2018/DSS/`. The comparison also reads `Rebalance_Historical_1921-2018`.
5. `python mod_hydrology/calsimhydro/_3_postprocess_single.py --product A --sources cshydro rebalance rice`
   - Inputs: the set's CalSimHydro and Rebalance DSS; master inventory
   - Outputs: merged CSVs under `_3_postprocess_single/<set>/<source>/` (rebalance also summary CSV and boxplots against its baseline) + `_cshydro_<sv|rebalance|rice>_productA_<span>.csv`, the run's water years within WY 1922-2018

### CalSimHydroEE (17 vars)

1. `python mod_hydrology/calsimhydro_ee/_1_compile_precip_EE.py --product A`
   - Inputs: WGEN met files; East-Side grid info
   - Outputs: daily East-Side precipitation CSVs and `CS3_DailyPrecipitation_EE.dss`
2. [EXTERNAL] CalSimHydroEE model run
   - Inputs: the precip above; the merge config `LTOhis_ExteriorElement_DP_mg.csv`, which must end at 201809 (one that ends at 202109 leaves the DP_EA records zero)
   - Outputs: `CalSimHydroEE_Runs/CalSimHydroEE_<set>_1921-2018/CalSimHydroEE_DP_EA.dss` (+ `CalSimHydroEE_Historical_1921-2018`, the baseline run)
3. `python mod_hydrology/calsimhydro_ee/_2_postprocess_single.py --product A`
   - Inputs: the set's CSHydroEE DSS; master inventory
   - Outputs: `_cshydroEE_productA_<span>.csv`, the run's water years within WY 1922-2018 (+ merged/summary/boxplots under `_2_postprocess_single/<set>/`)
   - Stops on an SV that is zero in the set's run but not in `CalSimHydroEE_Historical_1921-2018`

### Rim Inflow (228 vars)

1. `python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product A`
   - Inputs: refined arc flows from `inflows/_4` by default, or `inflows/_2` with refinement off; the matching `run_manifest.json`, `CalSim3_inflow_mapping.csv` and CalSim 3 baseline DSS for the alias fits
   - Outputs: `_riminflow_productA_1922_2018.csv` and `calsim_qmap_validation_TS.csv` (every water year of the model run; SAC-SMA: WY 1922-2018)

### Small Watersheds (210 vars)

1. `python mod_hydrology/small_watersheds/_1_compile_precip_sws.py --product A`
   - Inputs: WGEN met files and grid-cell areas by watershed
   - Output: `CVprecipWY1921_2021.dat` with monthly precipitation in inches
2. [EXTERNAL] Small Watersheds model run
   - Outputs: `SmallWatersheds_Runs/SmallWatershed_<set>_1921-2018/CVSWShed_FlowContribution3pcntWBA24_2013Init_2021.dss`. The comparison reads the same file under `SmallWatershed_Historical_1921-2018`.
3. `python mod_hydrology/small_watersheds/_2_postprocess_single.py --product A`
   - Inputs: the set's SWS DSS; master inventory
   - Outputs: `_smallwatersheds_productA_1922_2018.csv` (+ merged/summary/boxplots under `_2_postprocess_single/<set>/`)

---

## Tier 3 - Water Year Types (mod_hydrology)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| water_year_types/_1 | `python mod_hydrology/water_year_types/_1_calc_WYTs.py --product A` | rim inflows (Sac: SRBB+OROV+YUBA+FOLS; SJ: ST+TU+ME+SJ) | WYT indices under `_1_calc_WYTs/<set>/` |

The water year type calculation starts in WY1922 with the WY1921 CDEC indices for these SAC-SMA runs. To compare indices
and classifications with CDEC, run `python mod_hydrology/water_year_types/_2_compare_wyts.py --product A --compare-set`.

---

## Tier 4 - Dependent Modules

### Delta Channel Depletion (28 vars)

1. `python mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py --product A`
   - Inputs: WGEN met files; DCD station list
   - Outputs: `mm_pcp.csv` and `LODI_PT.csv` (station precipitation and Lodi temperature)
2. `python mod_hydrology/delta_channel_depletion/_1b_prepare_dcd_run.py --product A --run-dir <run>`
   - Inputs: the set's DCD-station climate data; `_SacWYT.csv` (Tier 3); a copy of `DCD_Calsim3_PlanningStudy_1921-2018` under the module's generated directory as `DeltaChannelDepletion_Runs/DCD_<set>_1921-2018`. Use the copy as `<run>`.
   - Outputs: the run's climate data, Landuse TYPE and WYTYPES, WY1922-2018
   - Empties `DETAW/Output` and `DCD/Output/CALSIM3`, so DCD.py cannot reuse an earlier run's output
3. [EXTERNAL] DETAW/DCD model run: `python DCD.py` in `<run>/DCD`
4. `python mod_hydrology/delta_channel_depletion/_1c_build_cs3sv_dss.py --run-dir <run>`
   - Outputs: `DCD_<set>_1921-2018/DCD/Output/CALSIM3/CS3sv_DCD_PRISM_Dtrnd.dss` (DSS 6; the postprocessor also reads the baseline run `DCD_Calsim3_PlanningStudy_1921-2018`)
   - Stops unless DETAW's precipitation output matches the run's climate data and calendar, and the node and island records end at the calendar's last month
5. `python mod_hydrology/delta_channel_depletion/_2_postprocess_single.py --product A`
   - Inputs: the set's DCD DSS; master inventory (CFS->TAF)
   - Outputs: `_dcd_productA_1922_2018.csv` (+ merged/summary/boxplots under `_2_postprocess_single/<set>/`)

### Reservoir Evaporation (95 vars)

1. `python mod_reservoir/evaporation/_0_extract_reservoir_database.py --extract` *(setup; run once when the parameter spreadsheet changes)*
   - Inputs: reservoir-parameter Excel workbook
   - Outputs: `reference/reservoir_parameters.json` (95 reservoirs)
2. `python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product A`
   - Inputs: WGEN temperature of the set; `reservoir_parameters.json`
   - Outputs: per-reservoir monthly evap CSVs under `_2_run_reservoir_evap/<set>/` + `_reservoir_evaporation_productA_1922_2018.csv`

### Reservoir Storage Curves (7 vars)

1. `python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product A`
2. `python mod_reservoir/storage_curves/_2_qmap.py --product A`
3. `python mod_reservoir/storage_curves/_3_oroville_daily_precip.py --product A`
4. `python mod_reservoir/storage_curves/_4_oroville_level5.py --product A`
- Inputs: CS3 baseline DSS; rim/precip; `reference/qmap_pairs.csv`
- Outputs: storage curves (`_4_oroville_level5/<set>/`) + the set's delivery CSVs

### Tulare Groundwater Terms (14 vars)

1. `python mod_hydrology/tulare_gw_terms/_1_wyt_monthlyavg.py --product A`
   - Inputs: WYT indices (water_year_types/_1)
   - Outputs: `_1_wyt_monthlyavg/_product_a_validation/*.csv`

### Instream Flows (3 vars)

1. `python mod_other/instream_flows/_1_min_flow_feather.py --product A`
2. `python mod_other/instream_flows/_2_sjr_rest_req.py --product A`
- Inputs: rim inflows of the set (`calsim_qmap_validation_TS.csv`) and the CalSim 3 baseline DSS. The Feather River calculation uses WY1921 Oroville inflow. The San Joaquin restoration series keep baseline releases for October 1921 through February 1922.
- Outputs: the set's delivery CSVs (MINFLOWFEATHER; REST_REQ_NP/REST_REQ_P)
- *Optional diagnostic:* both scripts also accept `--product validation` for a 3-way historical-comparison artifact (no set's output).

### Upper Watershed Modules (13 vars)

1. `python mod_other/upper_watershed/_0_load_sv.py` (optional inventory check)
   - Inputs: upper-watershed `*_SV.dss`; master inventory xlsx
   - Outputs: `output/_0_load_sv/all_dss_paths*.csv`, `matched_dss_to_inventory.csv`
2. `python mod_other/upper_watershed/_1_wyt_monthlyavg.py --product A`
3. `python mod_other/upper_watershed/_2_qmap.py --product A`
4. `python mod_other/upper_watershed/_3_hybrid.py --product A`
5. `python mod_other/upper_watershed/_4_pge_wy_allocation.py --product A`
6. `python mod_other/upper_watershed/_5_dnp_evaporation.py --calibrate` *(setup; run once to derive the hypsographic polynomial)*
7. `python mod_other/upper_watershed/_5_dnp_evaporation.py --product A`
- Inputs: CalSim 3 baseline DSS, WYT indices, rim inflows and `reference/qmap_pairs.csv`. Step 7 needs the coefficients from step 6, S_PEDRO_SV from step 2 and ER_PEDRO from Reservoir Evaporation.
- Outputs: one delivery CSV per Part B, including `_e_pedro_sv_evaporation_productA_1922_2018.csv`

### Other Variables (Miscellaneous) (8 vars: 7 in the Other category, and I_JBP006 in Rim Inflow)

1. `python mod_other/miscellaneous/_0_extract_others.py` (optional baseline extract)
   - Inputs: CalSim baseline `__calsim_sv_default__.dss`
   - Outputs: baseline "Other" monthly series (module reference)
2. `python mod_other/miscellaneous/_1_wyt_monthlyavg.py --product A`
3. `python mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py --product A`
4. `python mod_other/miscellaneous/_3_hybrid.py --product A`
5. `python mod_other/miscellaneous/_4_qmap.py --product A`
- Inputs: CalSim 3 baseline DSS, WYT indices, WGEN precipitation at Stockton, rim inflows and `reference/qmap_pairs.csv`
- Outputs: one delivery CSV per Part B (incl. `TULE_WET_INDX_productA_1922_2018.csv`); `_4_qmap/<historical_unsplit|product_a>/` detail + figures

### Closure Terms, Day Volume Fractions, Salinity

Neither set needs a separate script. The compiler leaves the 31 day-volume
fractions and 18 closure terms in the baseline DSS unchanged. It repeats the
baseline pattern for the other eight closure terms and the five salinity SVs
(`Constant/Rept = T`). Only Product B resamples closure terms and day-volume fractions.

---

## Tier 5 - Final Compilation (postprocessing)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| delivery check | `python utils/check_outputs.py` (`--product historical` or `A` for one set) | every module's delivery folder for the selected sets | Exit 1 for missing folders, folders without CSVs, misnamed files, gaps, duplicate months or SVs from two modules. When checking both sets, unmatched files also fail. |
| sv_compile (final) | `python postprocessing/sv_compile/single_series_compilation.py --product A` (`--compute-stats`; `--stats-report`; `--no-term-plots`; `--summary-tables`; `--stats-period`; `--archive`; `--allow-missing`) | the set's delivery folders (`utils.paths.delivery_dirs`); CS3 baseline DSS; master inventory | `product_a_validation/ProductA_Historical_Validation_SV.dss` (`historical_unsplit_validation/HistoricalUnsplit_Historical_Validation_SV.dss`; WY 1922-2018; overwrite window Oct 31 1921 - Sep 30 2018); diagnostic CSVs (incl. `paths_partial_window.csv`) + per-category R2/NSE figures |
| (optional) calsim_runs | `python postprocessing/calsim_runs/_single_pickle_builder.py` (`--product historical` or `A` for one set); `python postprocessing/calsim_runs/_single_postproc.py` | the baseline DV DSS and `calsim_runs/<historical_unsplit\|product_a>/dv_out/DCR2023_DV_9.3.1_Danube_Hist_v1.7_<HistoricalUnsplit\|ProductA>.dss`, the external CalSim 3.0 runs on the two SV DSS | per set, `calsim_runs/<historical_unsplit\|product_a>/pickle_files/` (a cache of the baseline and the set's run) and `<set>/output/annual_WY_summary.xlsx` (sheets Primary_WY1972_2018, Full_Validation_WY1922_2018, WY1922_1971 and Drought_WY1987_1992) and `figures/<period>/<metric>.png` (full period and drought) |

Close the master workbook before compiling. For each set, check `paths_partial_window.csv`
and `inventory_expected_missing.csv` under `GENERATED/postprocessing/sv_compile/`
in `historical_unsplit_validation/` or `product_a_validation/`.
Both have no data rows in the v1.1 runs. `inventory_unexpected.csv` lists two delivered
rim inflows outside the required inventory: FOLSOM_INFLOW (`Used in DCR = F`) and
I_RUB002 (`Missing = T`, delivered as zero).

For one external run, pass the same `--product` to both `_single_pickle_builder.py`
and `_single_postproc.py`. Without it, the scripts expect both sets.
