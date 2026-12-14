# Changelog

## v1.1 (in progress)

### Climate and inflows

- Historical_Unsplit adds a WY1922-2018 validation series without temperature detrending. Product A expands from WY1972-2018 to the same period. Both use CDEC's WY1921 indices to initialize water year types.
- The WGEN reader divides 289 suspect Historical_Unsplit precipitation values by ten. Basin averages now weight grid cells by area within the basin.
- SAC-SMA dPL-Calibrated (commit `e19bf38`) replaces VIC for rim inflows. The pipeline no longer quantile-maps modeled runoff to the baseline. The default refinement redistributes flow among 139 sub-arcs while preserving each system's water-year volume.
- `UNIMP_SRBB` now includes `I_SRBB_VAL` instead of scaling up tributary flows. For variables derived from rim inflows, the WY1950-2018 maps use baseline flows to retain model bias or Historical_Unsplit flows to correct it.
- The study retains the DCR 2023 baseline but uses the DCR 2025 evapotranspiration method: Hargreaves-Samani reference ET adjusted to Spatial CIMIS and PyCUP crop ET. This changes seasonal irrigation demand.

### Reproducing the inputs

- Replace `sacsma_*` settings in `config.json` with the `inflow_*` keys in `config_default.json`. VIC remains optional under WSL. Run Historical_Unsplit first and apply the sub-arc fit for the selected model version to each set.
- Before a run or reuse, the pipeline checks each file and variable against the latest full forcing check, including the input hashes. Restarts require the same model version, inputs and clean status. Both DSS compilers check the model pin and run status in `run_manifest.json`.
- `data_management.py acquire` returns exit code 1 for failed downloads or extractions and unavailable archives requested by name. Bulk requests skip unpublished archives.
- `utils/check_outputs.py` fails on missing or empty delivery folders. Run it before compiling Historical_Unsplit or Product A. Both compilers reject duplicate months and, by default, missing module CSVs. Annual storage statistics now use end-of-September storage.
- The PDF report replaces the Sphinx site. The v1.0 outputs remain read-only in `GENERATED_v1.0`.

### Product B

- Product B follows WGEN's leap years. The ten consecutive 100-year chunks start in October of stamp year 1. February day-volume fractions sum to one even when the donor and target months differ in length.
- The compiler checks all 1,200 months of each required series before replacing a chunk. Use `--allow-missing` only to retain baseline values for deliberate gaps.
- For DETAW-DCD, add rows for 2019-2021 at 0.40 to `GW_RATES_CALSIM3.TXT`. The new scripts clear old output and verify the run's precipitation and dates.
- After each n10 compile, rerun `n10.py` and use `ProductB_SV_n10_fixed.dss` to restore baseline inputs for October 1921.
- All ten CalSim 3 runs completed with WRESL Fixes 1, 2 and 11. None used Fixes 3-10. The Lyons Reservoir guard (Fix 11) never bound. Only n02 used Fix 12, which changed the Echo Lake area calculation in July 2008.
- The draft compares Product B with the full baseline (WY1922-2021) and the complete water years in the WGEN resampling period (WY1949-2018).
- Open before release: the DSS reader treated the January 1953 Verona closure term (-1,161 TAF) as missing. This affected 42 Product B input months. The effect on simulated operations is unknown.

## v1.0 (2026-07-23)

- First release of Products A and B, with rim inflows and CalSimHydro ET from VIC, quantile-mapped to CalSim 3. Its documentation is the Sphinx site in `docs/` at the `v1.0` tag.
