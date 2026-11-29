# Changelog

## v1.1 (in progress)

### Delivered sets

- Historical_Unsplit, the climate record without the temperature detrending, is a third delivered set. Scripts take `--product historical|A|B` (`utils.paths.CLIMATE_SETS`), and closure terms and day-volume fractions build Product B only.
- Figures and the CalSim 3 run caches name the baseline "CalSim 3 baseline" (`utils.paths.BASELINE_LABEL`).
- Historical_Unsplit and Product A cover WY1922-2018 (`utils.paths.DELIVERY_WY`), from the first water year of the CalSim 3 baseline. v1.0 delivered Product A over WY1972-2018.
- `utils/wgen.py` reads every set. It corrects Historical_Unsplit's precipitation by 1/10th on 289 grid-cell days where the record has artifacts that appear 10 times too large (`mod_hydrology/rim_inflow/reference/prcp_x10_artifacts.csv`).
- Each module writes the Historical_Unsplit and Product A delivery CSVs to `_historical_unsplit_validation/` and `_product_a_validation/`. `utils/check_outputs.py` checks them, and `single_series_compilation.py --product historical|A` compiles each into one DSS.

### Rim inflows

- `mod_forcing/inflows/` runs any rainfall-runoff model that simulates monthly flow on the CalSim 3 rim-inflow arcs, through an adapter in `mod_forcing/inflows/adapters/`. The config names the model (`inflow_model`), its folder, its environment and its pinned version (`inflow_pin`).
- The `sacsma` adapter runs SAC-SMA's dPL-CalSim model, pinned by a git commit. v1.1 delivers its flows.
- The sub-arc refinement re-divides the flow of each multi-arc system among its sub-arcs (139 in all) with a model fitted to the CalSim 3 baseline's arcs; each system's water-year volume stays the model's (`mod_forcing/inflows/_4_apply_subarc_refinement.py`). `_3_fit_subarc_refinement.py` fits it once per pin on the model's Historical_Unsplit flows, and `--climate-response` also holds the arcs' response to climate near the model's. The config key `subarc_refinement` (on by default) makes the rim-inflow builder read the refined flows.
- The `vic` adapter runs VIC under WSL, pinned by the sha256 of its files.
- A run counts only if the model is at its pin and unmodified, its climate input matches BASE on every cell, and it passes the adapter's checks; `run_manifest.json` records each. The rim-inflow builder, the absorb fits and both compilers stop on any other run (`utils.paths.require_pinned_run`).
- `mod_hydrology/rim_inflow/_1_build_rim_inflow.py` builds the rim-inflow SVs from the model's arcs without bias correction, and sums arcs into the UNIMP anchors.
- No quantile map corrects the model's flows. v1.0's maps, fitted on detrended Product A, removed the effect of warming on runoff.
- A model may run Product B's 1,008 stamp years in segments, each starting from the state the last one ended with.
- UNIMP_SRBB is the sum of its 8 tributary arcs and the Sacramento valley node I_SRBB_VAL (v1.0 incorrectly scaled the tributaries up to UNIMP_SRBB, which overstated I_SHSTA by 20%).
- Four SVs that CalSim 3 derives from another inflow are quantile-mapped from the model's series of that inflow, with maps fitted between the two CalSim 3 series over WY1950-2018: FOLSM_INFLOW (and FOLSOM_INFLOW) from UNIMP_FOLS, I_EBTML from I_WLF013, I_MELON_FCST from UNIMP_ST and I_MLRTN_IMP from I_MLRTN. I422 copies I_LOSVQ, which it equals in every CalSim 3 month.

### Quantile mapping for other system variables

- Every quantile map for developing other state variable inputs is fitted on WY1950-2018, for all climate sets (`utils/qmap_fit.py`).
- Pass maps (MAMMOTH_STORAGE, C_NFA048_SV, C_SFY007_SV, C_DER001_SV, C_MFY044_SV) are fitted from a CalSim 3 predictor to the CalSim 3 target and applied to the hydrology model's flows, so they keep the hydrology model's bias. These variables are assumed to have a direct hydrological relationship with the quantile-mapped basis flow.
- Absorb maps (TULE_WET_INDX, C_CBD001HIST, C_KLR005HIST) are fitted from the model's flows on the historical non-detrended climate set (WGEN Historical_Unsplit) to the CalSim 3 target, so they remove the model's bias.

### Reference ET and pan evaporation

- CalSimHydro's reference ETo is Hargreaves-Samani calculated directly from the climate set, and corrected per grid cell and month by `F1` factors fitted to Spatial CIMIS on the historical non-detrended climate (WGEN Historical_Unsplit) over 2004-2018 (`mod_forcing/climate/_3_refet_f1_factors.py`). Products A and B use the same factor table.
- pyCUP models crop ET (`mod_forcing/climate/_4_refet_product_et.py`).
- `CS3_ET.dss` keeps CalSim 3's bare-soil and urban ET, which do not depend on climate.
- `mod_hydrology/calsimhydro/_2b_compile_pan_evap.py` builds Gerber pan evaporation from Hargreaves-Samani ETo at the eight Gerber cells, with one quantile map onto the CalSim 3 pan record fitted on historical non-detrended climate over WY1921-2018.

### Basin climate inputs

- Basin, WBA and small-watershed averages weight each grid cell by its area inside the polygon, and CalSimHydroEE areas and DCD stations take the simple mean of their cells (`utils.wgen.weighted_daily`).
- Each basin's UHH VPD map has one fit, on historical non-detrended temperature against CalSim 3 VPD over WY1922-2018, applied to every climate set. v1.0 fitted a map per product.

### Product B calendar

- `utils/wgen_calendar.py` dates Product B by WGEN's calendar, which has a leap year every fourth year and no century exception. v1.0 used Gregorian dates from 2025-01-01, which by chunk n10 put about a quarter of the days in the wrong month. Its daily CalSimHydro, CalSimHydroEE and DETAW files also started each chunk a day early.
- Day-volume fractions resample the donor February's days onto the target's, so every month sums to 1. Under v1.0's donors, 394 of the 1,000 Februaries took a donor of another length and put fraction on days past the end of the month; under the SAC-SMA donors, 371 take a donor of another length.

### Delta channel depletion

- `_1b_prepare_dcd_run.py` writes a set's climate inputs and Sacramento Valley water year types into a DETAW-DCD run folder, and `_1c_build_cs3sv_dss.py` builds `CS3sv_DCD_PRISM_Dtrnd.dss` from the finished run. They replace the aggregate and merge scripts.
- Every run uses the planning study's land use in every year. A Product B run folder needs rows 2019-2021 added to `GW_RATES_CALSIM3.TXT`.
- `_1_compile_precip_DETAW.py` writes `mm_pcp.csv` and `LODI_PT.csv` (for DETAW).
- `_1c_build_cs3sv_dss.py` checks if DETAW successfully ran the climate set, since DCD.py will rerun its kernel on old output if DETAW fails.

### Stops in place of stale output

- Product B scripts stop on a missing input or a WGEN file with the wrong number of days, where several v1.0 scripts warned, exited with code 0 and kept the old output.
- Single-series quantile mapping stops on a mapping error.
- The compilers stop on an SV with two rows for one month and, without `--allow-missing`, on a module or Product B chunk without CSVs.
- Each compile clears its output folders first.
- `calsimhydro/_3_postprocess_single.py` stops on a missing DSS or an empty extract, and `calsimhydro_ee/_2_postprocess_single.py` on an SV that is zero in the set's run but not in CalSimHydroEE's historical run.
- `utils.dss_io.open_dss` raises on a missing file unless passed `create=True`.

### Module validation on historical non-detrended climate

Each module compares a single set with a reference over WY1922-2018, flows in TAF/yr:

- `_2_uhh_basin_averages.py --validate-outputs`: basin precipitation, temperature and VPD against CalSim 3. On historical non-detrended climate (WGEN Historical_Unsplit) the VPD comparison is in-sample, since the VPD maps are fitted on it.
- `calsimhydro/_3_postprocess_single.py`: each Part C against CalSim 3.
- `delta_channel_depletion/_2_postprocess_single.py`: each SV against the planning study run. v1.0's chart summed monthly cfs under a TAF label.
- The `_2_postprocess_single.py` of CalSimHydroEE and of small watersheds: each SV against CalSim 3.
- `_2_compare_wyts.py`: water year indices and types against CDEC.
- `_2_run_reservoir_evap.py`: mean annual evaporation against the baseline `ER_` SVs.
- `_1_min_flow_feather.py`, `_2_DeltaAccretionForNDOI.py` and `_4_pge_wy_allocation.py`: their SVs against CalSim 3.

### Code, data and config

- `_1_calc_WYTs.py` computes a single series' water year types over WY1916-2018 from CDEC's WY1915 index.
- The single-series postprocessors are `_N_postprocess_single.py --product historical|A` (v1.0: `_N_postprocess_product_a.py`) and read the external runs from `<Model>_<set>_1921-2018`. The Product B postprocessors read `<Model>_Product_B`. Miscellaneous and upper_watershed tag their Product B files `productB`, like the other modules.
- Removed: the VIC quantile-map scripts of `mod_hydrology/rim_inflow`, `utils/calculate_correlations_finder.py`, CalSimHydro's `_2_compile_et.py` and `_0_compare_et_cshydro_vic.py`, and `mod_forcing/vic`, whose wind append and routing are in the VIC adapter and whose GridInfo weights are in `mod_forcing/climate/reference/GridInfo/`.
- Quantile-map and hybrid scripts run through `utils/qmap_driver.py` and `utils/hybrid_driver.py`, and every DSS read through `utils/dss_io.py`.
- `GENERATED_v1.0` holds the v1.0 outputs, read-only (`utils.paths.get_archive_dir()`).
- `config.json` overrides `config_default.json` key by key and stops on an unknown key. New keys: `archive_dir`, `generated_dir`, `inflow_model`, `inflow_repo`, `inflow_env`, `inflow_pin`, `subarc_refinement`. `CSSTOCHASTIC_CONFIG` names another config file.
- `environment.yml` adds geopandas and pandoc (for the report's changelog), and `data_management.py` syncs `BASE/CIMIS` and `BASE/PyCUP` for the reference ET.
- The documentation is a LaTeX report in `report/`, which `report/build_report.py` builds into a tagged PDF that each GitHub release carries. It replaces the Sphinx site and its GitHub Pages deployment.
- `CHANGELOG.md` holds this changelog. The report prints it after the contents, and each release's notes are its section of the file.

### CalSim 3 runs

- `postprocessing/calsim_runs/_single_pickle_builder.py` and `_single_postproc.py` (v1.0: `_productA_*`) compare the Historical_Unsplit and Product A runs with the baseline over WY1972-2018, WY1922-2018, WY1922-1971 and the 1987-1992 drought. Results: Chapters 7 and 9 of the report.
- `single_series_compilation.py` box-plots monthly R2 and normalized NSE (`1 / (2 - NSE)`) by input category. `--stats-period` limits the statistics to part of the delivery period, and `--archive` draws them from the v1.0 Product A compile (WY1972-2018).
- The compilers' statistics use a storage SV's end-of-September value. v1.0 summed storage over the water year, 12 times its mean.
- `_productB_postproc.py` overlays Product A through WY2018. `--benchmark-period 1949 2018` compares the chunks with the baseline over the water years WGEN resamples. Results: Chapter 10 of the report.
- The Product B study needs WRESL Fixes 1, 2, 11 and 12 (`postprocessing/calsim_runs/infeasibilities/wresl_modifications/`); v1.0 also needed 3 to 10. Fix 11 floors the Lyons water available at zero (chunk n10, June 2006). Fix 12 takes Echo Lake's area from the secant through zero storage in months where the evaporation at zero storage would exceed inflow plus storage (chunk n02, July 2008).
- The diagnostics of the report's Appendix E read the v1.0 Product B data from a 1.9 MB extract that `build_v10_extract.py` writes from `GENERATED_v1.0`.
- Chapter 8 of the report traces the Historical_Unsplit run's differences from the baseline to their inputs with four swap runs.

## v1.0 (2026-07-23)

- First release of Products A and B, with rim inflows and CalSimHydro ET from VIC, quantile-mapped to CalSim 3. Its report is attached to the v1.0 release.
