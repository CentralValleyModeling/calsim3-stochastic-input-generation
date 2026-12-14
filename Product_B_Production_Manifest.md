# Product B Production - Execution Runbook

> **Scope:** the Product B pipeline -- 1000-year stochastic CalSim 3.0
> input generation, delivered as **10 chunks of 100 water years** each
> (October 1921 through September 2021 on each study's calendar). Skip January
> through September of WGEN stamp year 1 once. The ten chunks then follow one
> another without gaps. Use `ProductB_SV_n01.dss` through `ProductB_SV_n09.dss`
> and `ProductB_SV_n10_fixed.dss` for the studies (Tier 5).
>
> **Paths are logical.** Resolve them through `utils/paths.py`
> (`get_base_dir()` = `<data_dir>/BASE`, `get_module_generated_dir(...)` =
> `<data_dir>/GENERATED/<module>`). Data lives outside the repo and is
> git-ignored.
>
> Run the commands from the repository root after [setting up the model and data](SETUP.md#model-and-data).
> Run `DCD.py` from the study copy specified in Tier 4.
>
> **One climate set per call.** The module scripts take a required
> `--product historical|A|B`, a key of `utils.paths.CLIMATE_SETS`
> (`historical` is Historical_Unsplit), with no default; the Product B-only
> scripts (`*_postprocess_product_b.py`, `_2_generate_product_b.py`,
> `product_b_compilation.py`) take no `--product` flag. The inflow runner
> uses `--forcing`. A few scripts also have a `validation`,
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
    Historical_Unsplit first: SAC-SMA needs its start state for Product B.
    Reuse the historical run only if its start state and checked outputs are present at this pin.
        python mod_forcing/inflows/_1_build_forcing.py --forcing historical --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing historical
        python mod_forcing/inflows/_3_fit_subarc_refinement.py   (only if the fit is missing or the pin changed)
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing historical
        python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical
    Product B (SAC-SMA, 10 segments). Skip _3 and both _4 steps if subarc_refinement is off.
        python mod_forcing/inflows/_1_build_forcing.py --forcing B --cells all
        python mod_forcing/inflows/_2_run_product.py --forcing B
        python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing B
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
        Copy each DSS to DCD_Product_B with its chunk number (Tier 4, step 5 below).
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
        python mod_other/upper_watershed/_5_dnp_evaporation.py --calibrate  (once, shared with the single series)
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

        Optional flags for product_b_compilation.py:
          --chunks N [N ...]   Process specific chunks (default: all 10).
          --skip-comparison    Skip the comparison with the CalSim 3 baseline.
          --skip-dss           Write CSVs only. Deletes the selected chunks' existing DSS files
                               and sidecars, including the fixed n10 files if n10 is selected.
          --allow-missing      Retain baseline values for missing modules, series or months.
                               Invalid rows and duplicate months still stop the compile.
          --summary-figures    Regenerate figures from a previous compare CSV.

        Apply WRESL fixes 1, 2 and 11 to all studies, plus 12 to n02 only (Tier 5).
        -> [EXTERNAL] Run CalSim 3 and collect one DV DSS per chunk.
        Optional comparisons for the report:
        python postprocessing/calsim_runs/_productB_pickle_builder.py
        python postprocessing/calsim_runs/_productB_postproc.py
        python postprocessing/calsim_runs/_productB_postproc.py --benchmark-period 1949 2018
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
  the tracked `config_default.json` key by key).
- `inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx`
  (`MASTER` sheet) -- authoritative SV inventory; drives postprocessor
  filtering and the final compiler's expected/missing/constant-rept
  accounting (shared with Product A).
- `<module>/reference/qmap_pairs.csv` -- QM target/predictor pairs
  (shared with Product A; same file drives both pipelines).
- `mod_hydrology/rim_inflow/reference/CalSim3_inflow_mapping.csv` -- the
  method of each rim-inflow SV: model arc, anchor sum, pass-through QM
  (shared with Product A).
- `BASE/WGEN/resampled.dates_Product_B_1000yr.csv` supplies the historical dates for
  closure terms. Day-volume fractions use a separate donor year selected by annual flow.
- `.github/copilot-instructions.md` -- per-module script tables and the
  numbered-script convention enforced by `utils/check_scripts.py`.

`QMAP_SEED` in `utils/quantile_mapping.py` fixes the random seed for quantile mapping.
Compare the series by chunk, SV and month. Run timestamps can differ between builds.

---

## Tier 1 - Forcing (mod_forcing)

SAC-SMA needs `historical_livneh_unsplit.nc` under `data/inputs/forcing/` in its
own checkout. The Historical_Unsplit run saves the October 1, 1921 state there
under `artifacts/_local/` (`START_STATE` in `adapters/sacsma.py`). Copying just
the historical rim-inflow CSVs does not supply that state. Keep `forcing_identity.csv`
from `--cells all` for both sets. Each file and variable must pass at the input hash
recorded for the run.

For a restartable run, add `--run-dir <folder>` to `_2_run_product.py --forcing B`
on the first attempt and on restart. Choose an empty folder outside the runner's
output directory. Use the same model, version, forcing, input hashes and clean
status. If `run_folder.json` lacks `model_clean`, start in a new folder.

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| Historical_Unsplit | Run the historical steps in Section A, including the refinement when enabled, before running Product B. | the model checkout at the pin and its historical store | SAC-SMA start state for Product B and historical rim inflows for the second-stage absorb fits (`utils/qmap_fit.py`), shared with Product A |
| inflows/_1 | `python mod_forcing/inflows/_1_build_forcing.py --forcing B --cells all` | WGEN `Product_B` met files | the model's input (SAC-SMA: 10 segment stores, one per chunk) and its G2 check against BASE |
| inflows/_2 | `python mod_forcing/inflows/_2_run_product.py --forcing B` | the model checkout at the pin; the inputs above | the model's own `arc_inflow_monthly.csv` (chunk, date, WY, month, arc, taf, kind; each chunk labelled WY1922-2021), `run_manifest.json` (with G6: each segment starts from the model state the one before kept) |
| inflows/_4 | `python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing B` (with `subarc_refinement` on, the default) | `_2`'s flows; the parameters `_3_fit_subarc_refinement.py` fitted at this pin | `arc_inflow_monthly.csv` with the 139 sub-arcs refined over the 10 chunks taken in stamp order as one run, centered on the whole record; `run_manifest.json` with the refinement's record |
| climate/_1 | `python mod_forcing/climate/_1_pp_point_locations.py --product B` | WGEN met files; PP point reference | `_product_b_final/_pp_precip_productB_n01.csv` through `_n10.csv` |
| climate/_2 | `python mod_forcing/climate/_2_uhh_basin_averages.py --product B` | WGEN data and grid weights; Historical_Unsplit temperature and `reference/calsim_climate_sv.xlsx` for the WY1922-2018 VPD fit | basin-average precipitation, temperature and vapor pressure deficit (VPD); `_product_b_final/` SV CSVs |

---

## Tier 2 - Core Hydrology (mod_hydrology)

For each external model, compile the inputs, run all ten chunks and extract the
results to `_product_b_final/`. Use the same chunk number on all inputs and
outputs of a run. For comparisons, run the postprocessor again with `--compare-a`
after the Product A merged CSVs are available, then with `--plot`. Neither option
extracts the study inputs.

### CalSimHydro (746 vars)

1. `python mod_hydrology/calsimhydro/_1_compile_precip.py --product B`
   - Inputs: WGEN met files; WBA grid info
   - Outputs: daily WBA precipitation CSVs and `CS3_DailyPrecipitation_n01.dss` through `_n10.dss`, January 1920 through December 2021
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
4. [EXTERNAL] For each chunk, run CalSimHydro with the precipitation, ET and pan evaporation files above, then run Rebalance.
   - Put `CS3L2015V0Hydro_SV_nKK.DSS` and `RiceOutput_nKK.DSS` in `CalSimHydro_Runs/CalSimHydro_Product_B/` and `HydroRebalanceSJRdemands_nKK.DSS` in `CalSimHydro_Rebalance_Runs/Rebalance_Product_B/`. Replace `KK` with `01` through `10`.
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
   - Outputs: daily East-Side precipitation CSVs and `CS3_DailyPrecipitation_EE_n01.dss` through `_n10.dss`
2. [EXTERNAL] CalSimHydroEE model run (10 chunks)
   - Outputs: `CalSimHydroEE_Runs/CalSimHydroEE_Product_B/CalSimHydroEE_DP_EA_nKK.DSS`
3. `python mod_hydrology/calsimhydro_ee/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: external CSHydroEE DSS; master inventory
   - Outputs: `_product_b_final/_cshydroEE_productB_nKK.csv` and a summary CSV per chunk

### Rim Inflow (228 vars)

1. `python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product B`
   - Inputs: refined arc flows from `inflows/_4` by default, or `inflows/_2` with refinement off;
     the matching `run_manifest.json`, `CalSim3_inflow_mapping.csv` and CalSim 3 baseline DSS for the alias fits
   - Outputs: per-chunk rim inflows
     `output/_1_build_rim_inflow/Product_B/1/<PartB>_qmo_n{01..10}.csv`
     (consumed by several Tier 4 modules + the final compiler)

### Small Watersheds (210 vars)

1. `python mod_hydrology/small_watersheds/_1_compile_precip_sws.py --product B`
   - Inputs: WGEN met files and grid-cell areas by watershed
   - Outputs: `CVprecipWY1921_2021_n01.dat` through `_n10.dat`. Each file retains the template's WY1921 for initialization.
2. [EXTERNAL] Small Watersheds model run (10 chunks)
   - Outputs: `SmallWatersheds_Runs/SmallWatershed_Product_B/CVSWShed_FlowContribution3pcntWBA24_2013Init_2021_nKK.DSS`
3. `python mod_hydrology/small_watersheds/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: external SWS DSS; master inventory
   - Outputs: `_product_b_final/*.csv`

---

## Tier 3 - Water Year Types (mod_hydrology)

| Script | Command | Inputs | Outputs |
|---|---|---|---|
| water_year_types/_1 | `python mod_hydrology/water_year_types/_1_calc_WYTs.py --product B` | rim inflows (Sac: SRBB+OROV+YUBA+FOLS; SJ: ST+TU+ME+SJ) per chunk | WYT indices under `_1_calc_WYTs/Product_B/` (per chunk) |

The script starts each chunk's water year indices with the WY1921 CDEC values.
SAC-SMA carries its model state from one inflow segment to the next.

---

## Tier 4 - Dependent Modules

### Delta Channel Depletion (28 vars)

1. `python mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py --product B`
   - Inputs: WGEN met files; DCD station list
   - Outputs: `mm_pcp_nKK.csv` and `LODI_PT_nKK.csv` per chunk, including the September 30, 1921 initialization row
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
5. Copy each run's DSS from step 4 into `DeltaChannelDepletion_Runs/DCD_Product_B/` under the module's generated directory. Name the copies `CS3sv_DCD_PRISM_Dtrnd_n01.DSS` through `CS3sv_DCD_PRISM_Dtrnd_n10.DSS` to match the chunk numbers used in step 2.
6. `python mod_hydrology/delta_channel_depletion/_3_postprocess_product_b.py`
   - Optional: `--chunks 1 2 3`, `--compare-a`, `--plot`
   - Inputs: the DSS files from step 5 and the master inventory (CFS to TAF)
   - Outputs: `_product_b_final/_dcd_productB_nKK.csv` and a summary CSV per chunk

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
- Inputs: Product B rim inflows and the CalSim 3 baseline DSS. Each chunk uses baseline WY1921 Oroville inflow for the Feather River calculation and baseline San Joaquin restoration releases for October 1921 through February 1922.
- Outputs: `_product_b_final/*.csv` (MINFLOWFEATHER;
  REST_REQ_NP/REST_REQ_P) per chunk
- *Optional diagnostic:* both scripts also accept `--product validation`
  for a 3-way historical-comparison artifact (not a Product A or B
  output).

### Upper Watershed Modules (13 vars)

1. `python mod_other/upper_watershed/_0_load_sv.py` (optional inventory check)
   - Inputs: upper-watershed `*_SV.dss`; master inventory xlsx
   - Outputs: `output/_0_load_sv/all_dss_paths*.csv`, `matched_dss_to_inventory.csv`
2. `python mod_other/upper_watershed/_1_wyt_monthlyavg.py --product B`
3. `python mod_other/upper_watershed/_2_qmap.py --product B`
4. `python mod_other/upper_watershed/_3_hybrid.py --product B`
5. `python mod_other/upper_watershed/_4_pge_wy_allocation.py --product B`
6. `python mod_other/upper_watershed/_5_dnp_evaporation.py --calibrate` *(setup; run once to derive the hypsographic polynomial)*
7. `python mod_other/upper_watershed/_5_dnp_evaporation.py --product B`
- Inputs: CalSim 3 baseline DSS, Product B water year types, rim inflows and `reference/qmap_pairs.csv`.
  Step 7 needs `hypsographic_polynomial_coeffs.csv` from step 6, S_PEDRO_SV from step 2 and ER_PEDRO from Reservoir Evaporation for the same chunk.
- Outputs: `_product_b_final/*.csv` per chunk

### Closure Terms (13 vars)

1. `python mod_other/closure_terms/_1_ct_calculation.py --product B`
   - Inputs: CalSim baseline DSS (Part C = CLOSURE-TERM);
     `BASE/WGEN/resampled.dates_Product_B_1000yr.csv`
   - Outputs: `_product_b_final/<TERM>_productB_n{01..10}.csv`
     (13 closure terms x 10 chunks)

     The draft runs omit the January 1953 Verona value (-1,161 TAF) because the DSS
     reader treats values at or below -900 as missing. This affects 42 Product B months.
     Resolve the discrepancy before release. A complete calendar does not detect it.

- *Optional diagnostic:* `--diagnostics` runs the WGEN methodology
  analysis (weighted-mean vs 4-yr-block-stitched correlations, coverage
  boxplots, etc.); not a Product A or B output. Mutually exclusive with
  `--product B`.

### Day Volume Fractions (31 vars; Product B only)

1. `python mod_other/day_volume_fractions/_2_generate_product_b.py`
   - Inputs: baseline DSS (VOL-FRACTION and the flows in `reference/reference_inflows.csv`) and Product B rim inflows.
     Each water year uses the complete baseline year from WY1955 onward with the closest annual flow index.
   - Outputs: `_product_b_final/vol_fraction_productB_n{01..10}.csv`
     + WY-match diagnostics under `_2_generate_product_b/wy_matches_*.csv`

### Other Variables (Miscellaneous) (8 vars: 7 in the Other category, and I_JBP006 in Rim Inflow)

1. `python mod_other/miscellaneous/_0_extract_others.py` (optional baseline extract)
   - Inputs: CalSim baseline `__calsim_sv_default__.dss`
   - Outputs: baseline "Other" monthly series (module reference)
2. `python mod_other/miscellaneous/_1_wyt_monthlyavg.py --product B`
3. `python mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py --product B`
4. `python mod_other/miscellaneous/_3_hybrid.py --product B`
5. `python mod_other/miscellaneous/_4_qmap.py --product B`
- Inputs: CalSim 3 baseline DSS, Product B water year types, WGEN precipitation at Stockton, rim inflows and `reference/qmap_pairs.csv`
- Outputs: `_product_b_final/*.csv` per chunk

### Salinity

No Product B module. The 5 Salinity SVs use repeating historical
patterns auto-filled by the final compiler from the CalSim baseline
12-month repeat (`Constant_Rept = T` in the master inventory).

---

## Tier 5 - Final Compilation (postprocessing)

The compiler reads `_product_b_final/` for each module except rim inflows, where it
reads the `_qmo_nKK.csv` files and `run_manifest.json` in `Product_B/1/`. It checks
each selected chunk against the master inventory before replacing the compiled files.
Rows marked `Missing = T` or `Used in DCR = F` are optional. For `Constant/Rept = T`
series without module data, the compiler repeats the last complete baseline water year.
Each required series needs one numeric value per month from October 1921 through
September 2021. Reserve `--allow-missing` for deliberate gaps.

1. Run `python postprocessing/sv_compile/product_b_compilation.py`. Check
   `sv_coverage_by_chunk.csv` and `inventory_expected_missing.csv` in
   `GENERATED/postprocessing/sv_compile/product_b_compilation/`. The full v1.1
   compile has 1,597 series with 1,200 months in each of ten chunks. Two appear
   in `inventory_unexpected.csv`: FOLSOM_INFLOW (`Used in DCR = F`) and I_RUB002
   (`Missing = T`, delivered as zero). A subset compile replaces the shared diagnostics
   and `compiled_input_files/` for the selected set of chunks.
2. After each DSS compile that includes n10, run `python postprocessing/calsim_runs/infeasibilities/n10.py`.
   In `_product_b_compiled_sv/`, use `ProductB_SV_n01.dss` through `ProductB_SV_n09.dss`
   and `ProductB_SV_n10_fixed.dss`. The fixed copy restores the baseline through
   October 1921 to avoid an infeasible first month. November 1921 through September
   2021 retain n10's values.
3. [EXTERNAL] In each copy of `9.3.1_danube_hist`, replace `Mok_WS.wresl`,
   `Merced_Ops.wresl` and `UpperStanislaus_res_ops.wresl` (Fixes 1, 2 and 11).
   Replace `arcs-Reservoirs.wresl` (Fix 12) only for n02. Leave Fixes 3-10 out.
   See the [WRESL files and instructions](postprocessing/calsim_runs/infeasibilities/wresl_modifications/README.md).
   Run each study with its corresponding SV DSS.

### Optional comparisons with the CalSim 3 baseline

1. Put one decision-variable DSS per chunk in `GENERATED/postprocessing/calsim_runs/product_b/dv_out/`.
   Use `DCR2023_DV_9.3.1_Danube_Hist_v1.7_ProductB_n01.dss` through `_n10.dss`.
   Run `python postprocessing/calsim_runs/_productB_pickle_builder.py`. Check for all ten
   chunks: the builder warns about missing chunks and uses the first match per label.
2. Run `python postprocessing/calsim_runs/_productB_postproc.py` for WY1922-2021.
   For the Product A overlay, build the Product A cache first (single-series runbook, Tier 5).
3. Run `python postprocessing/calsim_runs/_productB_postproc.py --benchmark-period 1949 2018`
   for the complete water years in WGEN's historical sampling period. Only the baseline
   shortens. The two sets of workbooks and figures go to `product_b/output/` and
   `product_b/output/benchmark_WY1949_2018/`, respectively.
