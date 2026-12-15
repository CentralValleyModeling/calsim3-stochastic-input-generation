# Setup and local checks

Run commands from this repository's root in a shell with Git and conda available, unless a runbook specifies another directory. You can skip the model and data setup for the [fresh-clone checks](#on-a-fresh-clone) and the [report build](#build-the-report).

## Python environment

On Windows, install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the C++ workload, which is needed to compile `pydsstools`.

```bash
conda env create -f environment.yml
conda activate csstochastic
```

## Model and data

The pipeline reads [config_default.json](config_default.json). To override individual settings, put just those keys in a local `config.json`. Set `data_dir` to the folder containing `BASE/` and `GENERATED/`. The default is `data/`. Relative `data_dir` and `inflow_repo` paths start at this repository's root.

### Install SAC-SMA for v1.1

Request access to the private [SAC-SMA repository](https://github.com/CADWR-Climate-Change-Program/SAC-SMA) and install [Git LFS](https://git-lfs.com/) before cloning. The commands below assume a new checkout and a new `sacsma` environment.

If you already use SAC-SMA for development, keep that checkout and environment separate. Substitute a new folder for `../SAC-SMA` throughout, add `-n sacsma-v11` to the model's `conda env create` command and activate `sacsma-v11` instead of `sacsma`. Set `inflow_repo` and `inflow_env` in `config.json` to match.

```bash
git lfs install
git clone --no-checkout https://github.com/CADWR-Climate-Change-Program/SAC-SMA.git ../SAC-SMA
git -C ../SAC-SMA switch --detach e19bf38b65aeb3c14ee69e7daa8a74540b125b54
git -C ../SAC-SMA lfs pull
```

Keep the checkout at `inflow_pin` with no changes to tracked files. Git LFS supplies the model artifacts and the two NetCDF files in `../SAC-SMA/data/inputs/forcing/`: `historical_livneh_unsplit.nc` and `wgen_product_a.nc`. Each is about 1 GB. A small text pointer is not the data file. The pipeline checks these files against WGEN and builds the Product B files separately.

The pipeline uses Python 3.11. The pinned model has its own environment with Python 3.14 and a CUDA build of PyTorch. Install the model in editable mode so the `sacsma` command uses this checkout, then switch back to the pipeline environment.

```bash
conda env create -f ../SAC-SMA/environment.yml
conda activate sacsma
python -m pip install -e ../SAC-SMA
python -c "import sacsma; print(sacsma.__file__)"
conda activate csstochastic
```

### Obtain the data

The [project data on Box](https://cadwr.app.box.com/s/8dqqrbw86cutpbihpuktgmx8nni9vcv7) are not in Git. The automated download alone cannot reproduce v1.1. Preview [the archive list](data_links.json) and check the data root and `[no link]` entries. The preview does not contact Box.

```bash
python data_management.py acquire --dry-run
```

For downloads, set `BOX_TOKEN` in your environment to a [Box developer token](https://developer.box.com). Choose the command that matches what you need:

```bash
python data_management.py acquire --base-only                    # linked source archives
python data_management.py acquire GENERATED/mod_forcing/climate  # one output archive
python data_management.py acquire                                # all linked archives
```

Bulk downloads skip unpublished archives. Obtain the following unlinked inputs from the project data provider:

| Archive | Contents |
| --- | --- |
| `BASE/WGEN/Historical_Unsplit` | Historical weather for the first SAC-SMA run and downstream calibration |
| `BASE/CIMIS` | Spatial CIMIS rasters for the reference evapotranspiration adjustment |
| `BASE/PyCUP` | The `pycup` package for crop evapotranspiration |
| `BASE/_loose_files` | Files to unpack directly into `BASE/`, including `WGEN/resampled.dates_Product_B_1000yr.csv`. Product B closure terms require this file. It is separate from the Product B weather archive. |
| `BASE/PRISM` | Optional precipitation comparisons only |

`[exists]` means the destination contains at least one file. The downloader does not check completeness or version. To replace an incomplete download, back up local changes and use `--force` with the specific archive key. Extraction can overwrite files but does not remove stale files. The loose-file archive refreshes whenever selected and linked.

Failed downloads and extractions return exit code 1, as do explicit requests for unknown, unpublished or filtered-out archives. Generate missing inflow outputs by following the runbooks below.

### Default layout

Sizes below are approximate, in decimal GB, for the unpacked weather files. Allow additional space for downloads, model runs and generated outputs.

```
data/                            (or wherever data_dir points)
|-- BASE/                        Read-only source data
|   |-- WGEN/
|   |   |-- Historical_Unsplit/   data_LAT_LON, 1915-2018 (14.9 GB)
|   |   |-- Product_A/1/          meteo_LAT_LON, 1915-2018 (15.7 GB)
|   |   |-- Product_B/1/          meteo_LAT_LON, stamp years 1-1008 (141 GB)
|   |   `-- resampled.dates_Product_B_1000yr.csv
|   |-- Historical_Climate_LTO/
|   |   `-- 1_Historical/        Observed climate with wind (4.2 GB)
|   |-- CIMIS/cimis_eto_rasters/ Spatial CIMIS ETo rasters, read by reference ET step 6
|   |-- PRISM/                   Optional precipitation comparisons
|   |-- PyCUP/                   CUP+, imported by reference ET step 14
|   `-- CalSim3/
|       |-- CSHydro_Existing/
|       |-- ReservoirEvaporationSpreadsheets/
|       |-- Studies/
|       |-- UpperWatershedModules/
|       `-- __calsim_sv_default__.dss   CalSim 3 baseline study-variable DSS
|
|-- GENERATED/                   Script outputs, mirroring module structure
|   |-- mod_forcing/
|   |   |-- inflows/             Model runs and forcing checks
|   |   `-- climate/             Climate extraction outputs
|   `-- ...
|
`-- GENERATED_v1.0/              The v1.0 outputs, read-only
    `-- mod_forcing/vic/         VIC_Support_4.2.d (the VIC model), VIC fluxes and routed series
```

### Optional: use VIC instead of SAC-SMA

Currently under development

## Generate the inputs

The conda environment does not install CalSimHydro, Rebalance, CalSimHydroEE, Small Watersheds, DETAW or Delta Channel Depletion. Arrange access to these external models and the CalSim 3 study for the 2023 Delivery Capability Report (DCR 2023) before starting. Work in study copies, not in `BASE/`.

Start with the [Historical_Unsplit and Product A runbook](Product_A_Validation_Manifest.md). Run Historical_Unsplit first to fit the downstream quantile maps and create the SAC-SMA start state for [Product B](Product_B_Production_Manifest.md). The runbooks identify each external run and the files to pass to the next step.

## Local checks

### On a fresh clone

Activate `csstochastic` and run these checks. Neither requires the model checkout, Box downloads or generated inputs.

```bash
python utils/check_scripts.py
python -s -W error::RuntimeWarning -m unittest discover -s tests
```

GitHub Actions runs the script check on pushes and pull requests. It checks conventions, runs pyflakes and flags scripts missing from the checker's lists. Run the regression tests locally.

### After generating the delivery files

Run `python utils/check_outputs.py` before compiling Historical_Unsplit and Product A. Use `--product historical` or `--product A` to check just one set. The Product B compiler checks each required series against the 1,200 months in its chunk.

## Build the report

The repository includes the report figures. You can build the PDF without downloading the model data or rerunning any models. Install LuaLaTeX (MiKTeX or TeX Live) with a LaTeX kernel dated 2026-11-01 or later and the Verdana Pro, Consolas and Cambria Math fonts. The `csstochastic` environment includes pandoc.

```bash
python report/build_report.py          # tagged PDF: report/build/report.pdf
python report/build_report.py --draft  # untagged editing copy: report/build/draft/report.pdf
```

The build script converts [CHANGELOG.md](CHANGELOG.md) for the report and caches RGB figures in `report/build/figures/`. Run it after changing figures, even if you usually compile `report/report.tex` in an editor. Git ignores the build directory.
