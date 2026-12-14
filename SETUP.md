# Setup and local checks

Run commands from the repository root unless a runbook specifies another directory.

## Python environment

On Windows, install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the C++ workload to compile `pydsstools`.

```bash
conda env create -f environment.yml
conda activate csstochastic
```

## Model and data

Use a separate SAC-SMA checkout at `../SAC-SMA` and a `sacsma` conda environment that imports the package from that checkout. Keep the checkout clean at the commit specified by `inflow_pin` in [config_default.json](config_default.json) (`e19bf38` for v1.1). Set `inflow_repo` and `inflow_env` if your checkout or environment has a different name.

Check that `data/inputs/forcing/` in the SAC-SMA checkout contains `historical_livneh_unsplit.nc` and `wgen_product_a.nc`. The pipeline checks these files against the weather records and builds the Product B files separately.

By default, this project's data folder is `data/` at the repository root. To change a setting, create a local `config.json` with just the keys you want to override. Set `data_dir` to the folder containing `BASE/` and `GENERATED/`. A relative `data_dir` starts at the repository root.

To run VIC instead, set `CSSTOCHASTIC_CONFIG` to the path of a separate override file. This file replaces `config.json`, so include any custom `data_dir`. Give VIC its own `generated_dir` to keep forcing checks and outputs separate. Set `inflow_model` to `vic`, `inflow_repo` to the model folder, `inflow_env` to the WSL distribution and `inflow_pin` to the [VIC adapter's model file hash](mod_forcing/inflows/adapters/vic.py).

### Obtain the data

The [project data on Box](https://cadwr.app.box.com/s/8dqqrbw86cutpbihpuktgmx8nni9vcv7) are not in Git. Preview [the archive list](data_links.json) and confirm the data root before downloading. The preview does not contact Box.

```bash
python data_management.py acquire --dry-run
```

For downloads, set `BOX_TOKEN` in your environment to a [Box developer token](https://developer.box.com). Choose the command that matches what you need:

```bash
python data_management.py acquire --base-only                    # linked source archives
python data_management.py acquire GENERATED/mod_forcing/climate  # one output archive
python data_management.py acquire                                # all linked archives
```

Bulk downloads skip unpublished archives. Review the `[no link]` entries even if the command succeeds. Obtain unlinked inputs separately from the project data provider, including Historical_Unsplit, CIMIS, PyCUP and any required loose files. Generate missing inflow outputs using the runbooks below. A failed download or extraction returns exit code 1, as does requesting an unknown, unpublished or filtered-out archive by name.

### Default layout

```
data/                            (or wherever data_dir points)
|-- BASE/                        Read-only source data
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
|   |   |-- inflows/             Model runs and forcing checks
|   |   `-- climate/             Climate extraction outputs
|   `-- ...
|
`-- GENERATED_v1.0/              The v1.0 outputs, read-only
    `-- mod_forcing/vic/         VIC_Support_4.2.d (the VIC model), VIC fluxes and routed series
```

## Generate the inputs

Start with [Historical_Unsplit and Product A](Product_A_Validation_Manifest.md). Run Historical_Unsplit first to fit the downstream quantile maps and create the SAC-SMA start state for [Product B](Product_B_Production_Manifest.md). Each runbook lists the external models, required study files and validation steps in execution order.

## Local checks

Run these from the `csstochastic` environment. Neither command runs the models.

```bash
python utils/check_scripts.py
python -s -W error::RuntimeWarning -m unittest discover -s tests
```

GitHub Actions runs the script check on pushes and pull requests. It checks conventions, runs pyflakes and flags scripts missing from the checker's lists. Run the regression tests locally.

After generating the single-series delivery CSVs, run `python utils/check_outputs.py` before compilation. Use `--product historical` or `--product A` for just one set. The Product B compiler checks each required series against the 1,200 months in its chunk.

## Build the report

Install LuaLaTeX (MiKTeX or TeX Live) with a LaTeX kernel dated 2026-11-01 or later and the Verdana Pro, Consolas and Cambria Math fonts. The conda environment includes pandoc.

```bash
python report/build_report.py          # tagged PDF: report/build/report.pdf
python report/build_report.py --draft  # untagged editing copy: report/build/draft/report.pdf
```

The build script converts [CHANGELOG.md](CHANGELOG.md) for the report and caches RGB figures in `report/build/figures/`. Run it after changing figures, even if you usually compile `report/report.tex` in an editor. Git ignores the build directory. The earlier Sphinx documentation is available at the [v1.0 tag](https://github.com/CentralValleyModeling/calsim3-stochastic-input-generation/tree/v1.0/docs).
