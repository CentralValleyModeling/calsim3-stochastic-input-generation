# CalSim Stochastic Input Generation

Generation of synthetic hydroclimate inputs for **CalSim 3.0** to support long-term stochastic water supply planning studies.

---
## Setup

### 1. Conda environment

> **Windows prerequisite**: [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the **C++ workload** is required to compile `pydsstools`.

```bash
conda env create -f environment.yml
conda activate csstochastic
```

---

### 2. Repository Structure

```
root/
|-- mod_forcing/
|   |-- inflows/              Run the rim-inflow model (SAC-SMA or VIC) on WGEN, check its forcing
|   `-- climate/              Point precip, basin-avg climate (T, PPT, VPD); reference ET and crop ET
|                             for CalSimHydro (_3_refet_f1_factors.py, _4_refet_product_et.py)
|
|-- mod_hydrology/
|   |-- calsimhydro/          Sac Valley: compile precip and pan evaporation, postprocess the runs
|   |-- calsimhydro_ee/       External Elements: compile precip, postprocess
|   |-- rim_inflow/           Rim-inflow SVs from the model's arcs
|   |-- water_year_types/     Sac 40-30-30, SJ 60-20-20 WYT classification
|   |-- delta_channel_depletion/  DETAW/DCD Delta
|   |-- small_watersheds/     SWS precipitation compilation and postprocessing
|   `-- tulare_gw_terms/      Tulare GW terms: WYT monthly average reconstruction
|
|-- mod_reservoir/
|   |-- evaporation/          Hargreaves-Samani for 95 reservoirs
|   `-- storage_curves/       WYT index-based curves, Mammoth Pool QM, Oroville Level 5
|
|-- mod_other/
|   |-- closure_terms/        Closure term calculation
|   |-- day_volume_fractions/ Day-volume fraction analysis and Product B generation
|   |-- instream_flows/       Feather River minimum instream flow, SJR restoration
|   |-- miscellaneous/        Misc SVs (extract baseline, NDOI accretion, WYT/hybrid/QM)
|   `-- upper_watershed/      Lower Yuba, Don Pedro: WYT/QM/hybrid reconstruction
|
|-- postprocessing/
|   |-- sv_compile/           Merge all module outputs -> DSS (one per single series, one per Product B chunk)
|   `-- calsim_runs/          Postprocess DSS from calsim runs
|
|-- utils/                    Shared utilities (paths, WGEN reader and calendar, DSS I/O, quantile mapping, WYT framework)
|-- inventory/                Master CalSim SV inventory spreadsheet
|-- report/                   Report: LaTeX source, figures and build script
|-- CHANGELOG.md              Changes by version (also printed in the report)
|-- config_default.json       Default config (data_dir = ./data)
`-- environment.yml           Conda environment spec
```

---

### 3. Data

Large files (WGEN, VIC, DSS) are git-ignored and live outside the repo on Box: https://cadwr.app.box.com/s/8dqqrbw86cutpbihpuktgmx8nni9vcv7

By default scripts expect data under `data/` at the repo root, split into `BASE/` (read-only inputs) and `GENERATED/` (script outputs). To use a different location, copy `config_default.json` to `config.json` and set `data_dir`; `config.json` overrides the defaults key by key.

#### Rim-inflow model

The default model requires a separate SAC-SMA checkout at `../SAC-SMA` and a conda environment named `sacsma` that imports the package from that checkout. Use the commit in `config_default.json` (`e19bf38` for v1.1) and keep the checkout clean. Set `inflow_repo` and `inflow_env` in `config.json` if your paths or environment differ. The `inflow_model` and `inflow_pin` settings select the model and commit. Run Historical_Unsplit before Product B to create the initial model state.

#### Acquiring the data

`data_management.py` downloads only the archives with links in `data_links.json`. Bulk downloads skip unpublished archives and count them separately. The command exits with code 1 if a download or extraction fails, or if you name an archive that is unknown, unpublished or excluded by a filter. `--dry-run` checks the selection without contacting Box.

Check the `[no link]` entries before running the pipeline. Obtain unlinked inputs separately from the project data provider, including `BASE/WGEN/Historical_Unsplit/`, `BASE/CIMIS/`, `BASE/PyCUP/` and any required loose files. Place them under `data_dir` as shown below. For unlinked inflow outputs, run the inflow steps in the production runbooks.

```bash
python data_management.py acquire                       # all linked archives
python data_management.py acquire --base-only           # BASE/ only
python data_management.py acquire GENERATED/mod_forcing/climate   # one module
python data_management.py acquire --dry-run             # preview without downloading
```

The `cadwr.box.com` enterprise instance requires authentication. Provide a Box Developer Token (from https://developer.box.com) via the `BOX_TOKEN` environment variable or `--token`. 

#### Expected data directory layout

```
data/                            (or wherever data_dir points)
|-- BASE/                        Read-only source data (download from Box)
|   |-- WGEN/
|   |   |-- Historical_Unsplit/   data_LAT_LON files, 1915-2018, temperature not detrended  (~14 GB)
|   |   |-- Product_A/1           meteo_LAT_LON files, 1915-2018  (~14 GB)
|   |   `-- Product_B/1           meteo_LAT_LON files, stamp years 1-1008, cut into 10 chunks by
|   |                             utils/wgen_calendar.py  (~130 GB)
|   |-- Historical_Climate_LTO/
|   |   `-- 1_Historical/        Observed climate with wind column  (~1 GB)
|   |-- CIMIS/cimis_eto_rasters/ Spatial CIMIS ETo rasters, read by reference ET step 6
|   |-- PyCUP/                   CUP+, imported by reference ET step 14
|   `-- CalSim3/
|       `-- __calsim_sv_default__.dss   CalSim3 baseline study-variable DSS
|
|-- GENERATED/                   Script outputs, mirroring module structure
|   |-- mod_forcing/
|   |   `-- climate/             Climate extraction outputs
|   `-- ...
|
`-- GENERATED_v1.0/              The v1.0 outputs, read-only
    `-- mod_forcing/vic/         VIC_Support_4.2.d (the VIC model), VIC fluxes and routed series
```

### 4. Run the pipeline

Run the commands in these runbooks from the repository root unless a step names another directory. Each runbook lists the script order, external model runs and validation steps:

- [Historical_Unsplit and Product A Validation Runbook](Product_A_Validation_Manifest.md): the two single series, delivered over WY 1922-2018.
- [Product B Production Runbook](Product_B_Production_Manifest.md): the 1000-year stochastic sequence, delivered as 10 chunks of 100 water years.

CalSimHydro's reference ETo and crop ET come from `mod_forcing/climate/_4_refet_product_et.py`, which runs after `mod_hydrology/calsimhydro/_1_compile_precip.py` because its step 13 reads that precipitation.

---

### 5. Documentation

The report in `report/` documents the methods, each module and the CalSim 3 runs. The v1.1 draft
replaces the Sphinx documentation in `docs/` at the `v1.0` tag. [CHANGELOG.md](CHANGELOG.md) lists what each
version changes; the report prints it after the contents, and a release's notes are its section.

`python report/build_report.py` builds `report/build/report.pdf` (git-ignored). It needs LuaLaTeX
from MiKTeX or TeX Live with a LaTeX kernel of 2026-11-01 or later, pandoc (in the environment), and
the Verdana Pro, Consolas and Cambria Math fonts. It takes about 2 minutes. While editing, `python report/build_report.py --draft` makes an untagged draft in about 20 s, and an editor that compiles `report/report.tex` under its own job name (Oleafly, Overleaf) gets the same draft. The figures come from RGB copies that `build_report.py` writes to `report/build/figures/`; run it once after adding or changing a figure, or an editor's draft embeds that figure's original, which is slower.
