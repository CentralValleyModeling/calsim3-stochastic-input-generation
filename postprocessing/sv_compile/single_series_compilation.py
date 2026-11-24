"""
Single-Series SV Compiler
=========================
Compiles the delivery CSVs of Historical_Unsplit (``--product historical``) or Product A
(``--product A``) into one CalSim SV DSS: the CalSim 3 baseline with every delivered SV
replaced over ``utils.paths.DELIVERY_WY`` (Oct 1921 to Sep 2018), cross-checked against the
master inventory and compared with the baseline.

1. Reads each module's delivery folder of the set (``utils.paths.delivery_dirs``, in that
   order). Stops when a module has no CSVs, or a CSV lacks one of the columns Part B, Part C,
   Year, Month and Value, unless ``--allow-missing`` (the baseline then keeps the module's
   SVs); stops when no module has CSVs, and, when rim inflows are delivered, unless their
   run comes from the configured model at its pin (``utils.paths.require_pinned_run``).
2. Writes per module a DSS of the baseline records of its SVs with its values over the
   window; a NaN keeps the baseline value. Stops when a module has two rows for one SV and
   month, or when two modules provide one SV. An SV absent from the baseline is reported.
3. Fills each Constant/Rept SV of the inventory that no module provides with the baseline's
   last complete water year, repeated over the window.
4. Copies the CSVs to compiled_input_files/<module>/, then the baseline to the compiled DSS,
   and writes the module layers onto it.
5. Cross-references the inventory (sheet MASTER): expected SVs modified or missing, and
   modified SVs it does not expect; SVs flagged Missing = T or Used in DCR = F are skipped.
6. Writes the diagnostics, then the statistics of every modified SV against the baseline,
   their report and the figures.

A compile waits until the inventory workbook is closed in Excel.

Inputs
------
- Delivery CSVs (Part B, Part C, Year, Month, Value) of each module in
  <generated>/<module output>/_historical_unsplit_validation/ or _product_a_validation/
  (``utils.paths.DELIVERY_ROOTS``); the rim inflows' in
  <generated>/mod_hydrology/rim_inflow/output/_1_build_rim_inflow/<wgen folder>/, beside the
  run_manifest.json of their run
- <base>/CalSim3/__calsim_sv_default__.dss
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx

Outputs
-------
In <generated>/postprocessing/sv_compile/<historical_unsplit|product_a>_validation/, <tag>
historicalUnsplit or productA:

- <HistoricalUnsplit|ProductA>_Historical_Validation_SV.dss: the compiled DSS
- compiled_input_files/<module>/*.csv: copies of this compile's source CSVs
- <module>__<tag>.dss, _constant_rept__<tag>.dss: the layers
- paths_modified.csv, paths_unchanged.csv, paths_not_in_baseline.csv, paths_partial_window.csv
  (SVs that cover part of the window; the baseline fills the rest)
- inventory_expected_modified.csv, inventory_expected_missing.csv, inventory_constant_rept.csv,
  inventory_skipped_missing.csv, inventory_skipped_not_in_dcr.csv, inventory_unexpected.csv
- compilation_summary.txt
- modification_statistics.csv: per SV, monthly and annual R2, NSE, means and changes of the
  compiled values against the baseline; a water year takes the end-of-September value of a
  storage SV (Part C STORAGE, STORAGE-LEVEL or STORAGE-FORECAST), the mean of a rate,
  concentration, temperature or dimensionless SV and the sum of any other, as its
  Ann_Aggregation column says; modification_statistics_report.txt: by input category
- figures/r2_monthly_by_category.png, nnse_monthly_by_category.png (monthly time step; NSE
  normalized to 1 / (2 - NSE)), pctchange_monthly_by_category.png, annual_scatter/<category>.png
  (each SV's mean annual set value against the baseline's, log axes). A category's scatter
  plots share their axes across both sets, their stats_*/ periods and v1.0, from every
  modification_statistics.csv there, so new statistics of one set call for a --stats-report
  of the other
- figures/all-terms*/<category>/<B>__<C>*.png: monthly, annual and monthly-average figures per
  SV, in separate folders for regular, Constant/Rept and constant terms
- summary_tables.csv (``--summary-tables``): R2, NSE and annual means by category
- stats_WY<first>_<last>/ (``--stats-period``): modification_statistics.csv, and with
  ``--stats-report`` its report and figures, over those water years
- stats_v1.0/ (``--archive``): modification_statistics.csv of the v1.0 Product A compile
  (WY1972-2018), from its compiled DSS and paths_modified.csv in
  <archive>/postprocessing/sv_compile/product_a_validation/, with its report and summary figures

Dependencies
------------
utils.dss_io, utils.paths, utils.wgen_calendar; numpy, pandas, matplotlib, openpyxl, pydsstools

Usage
-----
    python postprocessing/sv_compile/single_series_compilation.py --product historical
    python postprocessing/sv_compile/single_series_compilation.py --product A --compute-stats --stats-report
    python postprocessing/sv_compile/single_series_compilation.py --product A --compute-stats --stats-report --no-term-plots --stats-period 1972 2018
    python postprocessing/sv_compile/single_series_compilation.py --product A --compute-stats --stats-report --archive

``--compute-stats`` recomputes modification_statistics.csv from the compiled DSS and
paths_modified.csv of an earlier compile (with ``--stats-report`` also the report and
figures); ``--stats-report`` alone redraws the report and figures from
modification_statistics.csv; ``--summary-tables`` writes summary_tables.csv from it. Each
skips the compile and only reads the compiled DSS. ``--stats-period FIRST_WY LAST_WY``
limits these three to those water years and keeps their files in stats_WY<first>_<last>/,
apart from the full-window ones. ``--archive`` points ``--compute-stats`` and
``--stats-report`` at the v1.0 Product A compile in the archive, which they only read, and
keeps their files in stats_v1.0/ for comparison with stats_WY1972_2018/, without the per-SV
figures. ``--no-term-plots`` leaves out the per-SV figures. A compile clears
compiled_input_files/, and drawing a figure set clears its folders (annual_scatter/,
all-terms*/) first.
"""

import os
import sys
import time
import shutil
import argparse
import atexit
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from collections import OrderedDict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import dss_io
from utils.paths import (DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dirs, get_archive_dir,
                         get_base_dir, get_module_generated_dir, get_inventory_dir,
                         get_rim_inflow_outputs, remove_tree, require_pinned_run)
from utils.wgen_calendar import water_year

# Suppress noisy warnings from empty slices (e.g. all-NaN columns in stats)
warnings.filterwarnings("ignore", message="Mean of empty slice")
warnings.filterwarnings("ignore", message="All-NaN slice encountered")
from pydsstools.core import TimeSeriesContainer


# -- CLI arguments ------------------------------------------------------------
_parser = argparse.ArgumentParser(
    description="Historical Validation of a single climate series - DSS Compilation",
)
_parser.add_argument(
    "--product", choices=list(DELIVERY), required=True,
    help="Climate set: historical (Historical_Unsplit) or A.",
)
_parser.add_argument(
    "--compute-stats", action="store_true", default=False,
    help="Skip compilation; compute per-path modification statistics from "
         "an existing compiled DSS and paths_modified.csv.",
)
_parser.add_argument(
    "--stats-report", action="store_true", default=False,
    help="Generate summary report and figures from modification_statistics.csv. "
         "Can be combined with --compute-stats or run standalone.",
)
_parser.add_argument(
    "--no-term-plots", action="store_true", default=False,
    help="Skip per-variable diagnostic plots (time series + scatter). "
         "By default these are generated as part of the stats report.",
)
_parser.add_argument(
    "--summary-tables", action="store_true", default=False,
    help="Write summary_tables.csv (R2, NSE and annual means by category) from "
         "modification_statistics.csv and exit.",
)
_parser.add_argument(
    "--stats-period", nargs=2, type=int, metavar=("FIRST_WY", "LAST_WY"), default=None,
    help="With --compute-stats, --stats-report or --summary-tables: compare over these "
         "water years only and read and write in stats_WY<FIRST>_<LAST>/.",
)
_parser.add_argument(
    "--archive", action="store_true", default=False,
    help="With --product A and --compute-stats or --stats-report: compute the statistics, or "
         "draw the report and summary figures, of the v1.0 compile in the archive "
         "(WY1972-2018), in stats_v1.0/.",
)
_parser.add_argument(
    "--allow-missing", action="store_true", default=False,
    help="Compile even if a module has no CSVs or lacks a column; the baseline then keeps "
         "its SVs. Without it the script stops.",
)
CLI_ARGS = _parser.parse_args()
PRODUCT = CLI_ARGS.product
SET_NAME = CLIMATE_SETS[PRODUCT]["name"]      # Historical_Unsplit, Product_A
SET_LABEL = CLIMATE_SETS[PRODUCT]["label"]    # figure and table label
SET_TAG = DELIVERY[PRODUCT]["tag"]            # historicalUnsplit, productA


# ------------------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------------------
_base = get_base_dir()
_gen  = get_module_generated_dir("postprocessing/sv_compile")

BASELINE_DSS = _base / "CalSim3" / "__calsim_sv_default__.dss"
OUTPUT_DIR   = _gen / f"{CLIMATE_SETS[PRODUCT]['slug']}_validation"
OUTPUT_DSS   = OUTPUT_DIR / f"{SET_NAME.replace('_', '')}_Historical_Validation_SV.dss"
COMPILED_CSV = OUTPUT_DIR / "compiled_input_files"

INVENTORY_XLSX = get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx"

DSS_PATTERN = "/*/*/*/*/1MON/*"

# Overwrite window (inclusive end-of-month timestamps): utils.paths.DELIVERY_WY
OVERWRITE_START = pd.Timestamp(DELIVERY_WY[0] - 1, 10, 31)
OVERWRITE_END   = pd.Timestamp(DELIVERY_WY[1],  9, 30)
WINDOW_MONTHS   = 12 * (DELIVERY_WY[1] - DELIVERY_WY[0] + 1)

# Statistics window and folder: the overwrite window in OUTPUT_DIR, --stats-period in its own
# folder so the full-window statistics stay as they are, or the v1.0 statistics (--archive).
# STATS_COMPILE holds the compiled DSS and paths_modified.csv the statistics compare.
#: The v1.0 Product A compile (read only), and the water years it replaced.
ARCHIVE_COMPILE = get_archive_dir() / "postprocessing" / "sv_compile" / "product_a_validation"
ARCHIVE_WY = (1972, 2018)
STATS_COMPILE = OUTPUT_DIR
if CLI_ARGS.archive:
    if (PRODUCT != "A" or not (CLI_ARGS.compute_stats or CLI_ARGS.stats_report)
            or CLI_ARGS.summary_tables or CLI_ARGS.stats_period):
        sys.exit("ERROR: --archive takes only --product A, --compute-stats and --stats-report.")
    STATS_WY = ARCHIVE_WY
    STATS_DIR = OUTPUT_DIR / "stats_v1.0"
    STATS_COMPILE = ARCHIVE_COMPILE
    SET_LABEL = f"{SET_LABEL} v1.0"
    # The per-SV figures are drawn for this version's compile only
    CLI_ARGS.no_term_plots = True
elif CLI_ARGS.stats_period is None:
    STATS_WY  = DELIVERY_WY
    STATS_DIR = OUTPUT_DIR
else:
    STATS_WY = tuple(CLI_ARGS.stats_period)
    if not (CLI_ARGS.compute_stats or CLI_ARGS.stats_report or CLI_ARGS.summary_tables):
        sys.exit("ERROR: --stats-period needs --compute-stats, --stats-report or --summary-tables.")
    if not DELIVERY_WY[0] <= STATS_WY[0] <= STATS_WY[1] <= DELIVERY_WY[1]:
        sys.exit(f"ERROR: --stats-period must lie within WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}.")
    STATS_DIR = OUTPUT_DIR / f"stats_WY{STATS_WY[0]}_{STATS_WY[1]}"
STATS_START = pd.Timestamp(STATS_WY[0] - 1, 10, 31)
STATS_END   = pd.Timestamp(STATS_WY[1],  9, 30)
STATS_DSS   = STATS_COMPILE / OUTPUT_DSS.name

# -- Junction for long DSS paths -----------------------------------------------
# Every GENERATED DSS path of this script is under OUTPUT_DIR, so one junction to it
# (utils.dss_io) shortens them all. BASELINE_DSS (under BASE/) is short enough as-is.

_DSS_LINK = None
if dss_io.needs_junction(OUTPUT_DSS):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    _DSS_LINK = dss_io.create_junction(OUTPUT_DIR)
    atexit.register(dss_io.remove_junction, _DSS_LINK)


def _dss_str(path):
    """Return a DSS-safe string path, shortened via junction if active."""
    s = str(path)
    if _DSS_LINK is None or not dss_io.needs_junction(s):
        return s
    try:
        rel = Path(path).relative_to(OUTPUT_DIR)
        return str(_DSS_LINK / rel)
    except ValueError:
        return s

# -- Module definitions -------------------------------------------------------
# module label -> inventory Input_Category name
INPUT_CATEGORY = {
    "calsimhydro": "CalSimHydro",
    "calsimhydro_ee": "CalSimHydroEE",
    "evaporation": "Reservoir Evaporation",
    "rim_inflow": "Rim Inflow",
    "delta_channel_depletion": "Delta Channel Depletion",
    "small_watersheds": "Small Watersheds",
    "storage_curves": "Reservoir Storage Curves",
    "instream_flows": "Instream Flows",
    "tulare_gw_terms": "Tulare Groundwater Terms",
    "climate": "Climate",
    "miscellaneous": "Other",
    "upper_watershed": "Upper Watershed Modules",
}
# label -> (the set's delivery dir, utils.paths.delivery_dirs; inventory Input_Category name)
MODULE_CONFIG = OrderedDict((label, (folder, INPUT_CATEGORY[label]))
                            for label, folder in delivery_dirs(PRODUCT).items())

# Inventory categories that are NOT expected to have validation modules
CATEGORIES_WITHOUT_VALIDATION = {"Closure Terms", "Day-Volume Fraction", "Salinity"}


# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------
def excel_to_part(name: str) -> str:
    """Normalise a Part B/C value to upper-case, spaces -> underscores."""
    return str(name).upper().replace(" ", "_")


def ym_to_eom(year: int, month: int) -> pd.Timestamp:
    """Year + Month -> end-of-month timestamp."""
    return pd.Timestamp(year=int(year), month=int(month), day=1).to_period("M").to_timestamp("M")


def dss_eom(ts_pytimes) -> pd.DatetimeIndex:
    """Convert DSS monthly timestamps to end-of-month (shifted back one month)."""
    return (pd.to_datetime(ts_pytimes).to_period("M") - 1).to_timestamp("M")


#: Part C of the storage SVs, whose water-year value is the end-of-September storage
STORAGE_PART_C = {"STORAGE", "STORAGE-LEVEL", "STORAGE-FORECAST"}
#: Units averaged over a water year (rates, concentrations, temperatures, dimensionless);
#: an SV in any other unit sums over it
MEAN_UNITS = {"CFS", "MG/L", "FAHRENHE", "KPA", "NONE", "DAYS"}


def annual_aggregation(part_c: str, units: str) -> str:
    """Water-year aggregation of an SV, the Ann_Aggregation of the statistics: "end_of_sep"
    for a storage Part C, "mean" for a unit of MEAN_UNITS, else "sum"."""
    if str(part_c).upper() in STORAGE_PART_C:
        return "end_of_sep"
    return "mean" if any(u in str(units).upper() for u in MEAN_UNITS) else "sum"


def water_year_values(df_wy: pd.DataFrame, agg: str) -> pd.DataFrame:
    """One row per water year of ``df_wy`` (complete water years in month order, indexed by
    water year): the September row for "end_of_sep", else the mean or sum of the months."""
    grouped = df_wy.groupby(level=0)
    return grouped.tail(1).copy() if agg == "end_of_sep" else grouped.agg(agg)


def safe_write_ts(dss_out, pathname: str, ts_obj):
    """Write a TimeSeriesContainer, tolerating API differences."""
    ts_obj.pathname = pathname
    if hasattr(dss_out, "put_ts"):
        dss_out.put_ts(ts_obj)
    elif hasattr(dss_out, "write_ts"):
        dss_out.write_ts(ts_obj)


def path_key(pathname: str) -> tuple:
    """(Part B, Part C) upper-cased from a DSS pathname."""
    parts = pathname.strip("/").split("/")
    return (parts[1].upper(), parts[2].upper())


def is_data_csv(filepath: str) -> bool:
    """Return True if *filepath* looks like a data CSV (not a report/diagnostic)."""
    name = os.path.basename(filepath).lower()
    if "parts_not_found" in name or "replaced_months_report" in name:
        return False
    return name.endswith(".csv")


def collect_data_csvs(src_dir: Path) -> list:
    """Return sorted list of data-CSV paths (excluding reports) in *src_dir*."""
    if not src_dir.is_dir():
        return []
    csvs = sorted(src_dir.glob("*.csv"))
    return [c for c in csvs if is_data_csv(str(c))]


import functools

@functools.lru_cache(maxsize=1)
def read_master_inventory() -> pd.DataFrame:
    """Return the MASTER sheet of the inventory workbook with columns Part_B, Part_C,
    Input_Category, Missing, Constant_Rept and Used_in_DCR. Missing and Constant_Rept are True
    for T; Used_in_DCR is False only for F (a blank counts as True). Exits when the workbook is
    open in Excel."""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(str(INVENTORY_XLSX), read_only=True, data_only=True)
    except PermissionError:
        sys.exit(
            "ERROR: Cannot read the master inventory - the file may be open in Excel.\n"
            "  Close the file and re-run the script:\n"
            f"  {INVENTORY_XLSX}"
        )
    ws = wb["MASTER"]
    rows = list(ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True))
    wb.close()
    records = []
    for r in rows:
        b, c, cat = r[2], r[3], r[8]   # columns C, D, I (0-indexed: 2, 3, 8)
        if b and c and cat:
            records.append({
                "Part_B":          str(b).upper().replace(" ", "_"),
                "Part_C":          str(c).upper().replace(" ", "_"),
                "Input_Category":  str(cat).strip(),
                "Missing":         str(r[10]).strip().upper() == "T",
                "Constant_Rept":   str(r[11]).strip().upper() == "T",
                "Used_in_DCR":     str(r[12]).strip().upper() != "F",  # T or blank -> True
            })
    return pd.DataFrame(records)


def _extract_wy_pattern(ser_clean):
    """Return ``(pattern, complete)``: ``pattern`` maps month (1-12) to the value of the last
    complete water year of ``ser_clean``, or, without one, to the last value of each calendar
    month (some months may then be absent); ``complete`` is True when all 12 months are."""
    WY_MONTHS = [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9]

    wy = water_year(ser_clean.index.year, ser_clean.index.month)

    # The last complete water year
    for year in sorted(set(wy), reverse=True):
        wy_slice = ser_clean[wy == year]
        months_present = set(wy_slice.index.month)
        if months_present == set(WY_MONTHS):
            pattern = {}
            for dt, val in zip(wy_slice.index, wy_slice.values):
                pattern[dt.month] = val
            return pattern, True

    # Fallback: last occurrence of each month across the entire series
    pattern = {}
    for m in WY_MONTHS:
        month_vals = ser_clean[ser_clean.index.month == m]
        if not month_vals.empty:
            pattern[m] = month_vals.iloc[-1]

    return pattern, len(pattern) == 12


def build_constant_rept_overrides(
    dss_in, baseline_bucket, part_key, overwrite_start, overwrite_end
):
    """Return ``{pathname: values}`` for a Constant/Rept SV: each baseline block of
    ``part_key`` with the months of the overwrite window set to one 12-month pattern
    (``_extract_wy_pattern``) of all its blocks merged. Empty when the SV is not in the
    baseline."""
    if part_key not in baseline_bucket:
        return {}

    # -- Step 1: Read all D-part blocks and merge into one unified series --
    block_data = []  # list of (pathname, eom_pd, ts_vals)
    merged = {}      # {datetime: value} across all blocks
    for pathname in baseline_bucket[part_key]:
        ts = dss_in.read_ts(pathname, trim_missing=False)
        eom_idx = dss_eom(ts.pytimes)
        eom_pd  = pd.DatetimeIndex(eom_idx)
        ts_vals = np.array(ts.values, dtype=float).copy()
        block_data.append((pathname, eom_pd, ts_vals))
        for i, dt in enumerate(eom_pd):
            if ts_vals[i] > -900:
                merged[dt] = ts_vals[i]

    if not merged:
        return {pn: tv for pn, _, tv in block_data}

    # -- Step 2: Extract ONE pattern from the merged series ---------------
    merged_dates = sorted(merged.keys())
    merged_ser = pd.Series(
        [merged[d] for d in merged_dates],
        index=pd.DatetimeIndex(merged_dates),
    )
    pattern, complete = _extract_wy_pattern(merged_ser)

    if not complete:
        missing_months = sorted(set(range(1, 13)) - set(pattern.keys()))
        month_names = {1:"Jan",2:"Feb",3:"Mar",4:"Apr",5:"May",6:"Jun",
                       7:"Jul",8:"Aug",9:"Sep",10:"Oct",11:"Nov",12:"Dec"}
        missing_str = ", ".join(month_names[m] for m in missing_months)
        print(f"  WARNING: Constant/Rept pattern for {part_key} is missing "
              f"months: {missing_str}")

    # -- Step 3: Apply the single pattern to every block ------------------
    result = {}
    for pathname, eom_pd, ts_vals in block_data:
        mask = (eom_pd >= overwrite_start) & (eom_pd <= overwrite_end)
        for i in np.where(mask)[0]:
            m = eom_pd[i].month
            if m in pattern:
                ts_vals[i] = pattern[m]
        result[pathname] = ts_vals

    return result


def generate_per_variable_plots(stats_csv: Path, cached_series: dict = None):
    """Draw three figures, <B>__<C>.png, per SV of ``stats_csv`` that is not all zero: the
    monthly time series and scatter with R2 / NSE (figures/all-terms/<category>/), the
    water-year series (``annual_aggregation``) and scatter with R2 / NSE
    (all-terms-annual/<category>/), and the 12-month climatology bars and scatter
    (all-terms-mavg/<category>/).

    An SV whose set values are one constant goes to the -constant folders
    (all-terms-constant/, all-terms-annual-constant/, all-terms-mavg-constant/), any other SV
    flagged Constant/Rept in the inventory to the -constant-rept folders. ``cached_series``
    (from ``compute_modification_statistics``) spares reading the DSS files again.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    FIG_W     = 6.5      # inches - maximum width
    FIG_H     = 2.5      # inches - height (controls scatter squareness)
    FONT_SIZE = 7

    plt.rcParams.update({
        "font.size":        FONT_SIZE,
        "axes.titlesize":   FONT_SIZE,
        "axes.labelsize":   FONT_SIZE,
        "xtick.labelsize":  FONT_SIZE,
        "ytick.labelsize":  FONT_SIZE,
        "legend.fontsize":  FONT_SIZE,
        "figure.dpi":       300,
        "savefig.dpi":      300,
        "figure.facecolor": "white",
    })

    _MONTH_LABELS = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar",
                     "Apr", "May", "Jun", "Jul", "Aug", "Sep"]
    _MONTH_NUMS   = [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9]

    # -- Output directories -----------------------------------------------
    # Regular reconstructed terms
    dir_monthly = stats_csv.parent / "figures" / "all-terms"
    dir_annual  = stats_csv.parent / "figures" / "all-terms-annual"
    dir_mavg    = stats_csv.parent / "figures" / "all-terms-mavg"
    # 12-month repeating pattern (Constant/Rept = T)
    dir_monthly_rept = stats_csv.parent / "figures" / "all-terms-constant-rept"
    dir_annual_rept  = stats_csv.parent / "figures" / "all-terms-annual-constant-rept"
    dir_mavg_rept    = stats_csv.parent / "figures" / "all-terms-mavg-constant-rept"
    # Single constant value (zero or otherwise)
    dir_monthly_const = stats_csv.parent / "figures" / "all-terms-constant"
    dir_annual_const  = stats_csv.parent / "figures" / "all-terms-annual-constant"
    dir_mavg_const    = stats_csv.parent / "figures" / "all-terms-mavg-constant"
    for d in (dir_monthly, dir_annual, dir_mavg,
              dir_monthly_rept, dir_annual_rept, dir_mavg_rept,
              dir_monthly_const, dir_annual_const, dir_mavg_const):
        remove_tree(d)
        d.mkdir(parents=True)

    # -- R2 / NSE / Category lookup from the stats CSV --------------------
    stats_df = pd.read_csv(stats_csv)

    inv = read_master_inventory()
    cat_map = {}
    rept_map = {}   # (Part_B, Part_C) -> bool  (Constant/Rept flag)
    for _, r in inv.iterrows():
        cat_map[(r["Part_B"], r["Part_C"])] = r["Input_Category"]
        rept_map[(r["Part_B"], r["Part_C"])] = bool(r.get("Constant_Rept", False))

    # Input_Category -> figure subfolder: the module label
    _cat_to_folder = {}
    for label, (_rel, inv_cat) in MODULE_CONFIG.items():
        _cat_to_folder[inv_cat] = label          # e.g. "CalSimHydro" -> "calsimhydro"
    # A category without a module gets a name with its directory number
    _NO_VALIDATION_FOLDER = {
        "Closure Terms":      "_07_ClosureTerms",
        "Day-Volume Fraction": "_09_DayVolumeFraction",
        "Salinity":           "_12_Salinity",
    }
    for cat_name in CATEGORIES_WITHOUT_VALIDATION:
        if cat_name not in _cat_to_folder:
            _cat_to_folder[cat_name] = _NO_VALIDATION_FOLDER.get(
                cat_name, f"_XX_{cat_name.replace(' ', '')}"
            )

    stats_lookup = {}
    for _, row in stats_df.iterrows():
        k = (row["Part_B"], row["Part_C"])
        # Skip all-zero paths - nothing useful to plot
        if row.get("AllZero", False):
            continue
        stats_lookup[k] = {
            "R2":       row.get("R2-Monthly", np.nan),
            "NSE":      row.get("NSE-Monthly", np.nan),
            "R2_Ann":   row.get("R2-Ann", np.nan),
            "NSE_Ann":  row.get("NSE-Ann", np.nan),
            "Units":    row.get("Units", ""),
            "Category": cat_map.get(k, "Unknown"),
        }

    # -- Catalog baseline DSS ---------------------------------------------
    with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as _dss:
        _bp = _dss.getPathnameList(DSS_PATTERN)
    baseline_bucket = {}
    for p in _bp:
        k = path_key(p)
        baseline_bucket.setdefault(k, []).append(p)

    # -- Helper: plot time-series + scatter panel -------------------------
    def _plot_ts_scatter(b_x, b_y, m_x, m_y, title, units, r2_val, nse_val,
                         out_path, x_is_date=True):
        """Shared plotting logic for monthly / annual figures."""
        fig = plt.figure(figsize=(FIG_W, FIG_H))
        gs  = fig.add_gridspec(1, 2,
                                width_ratios=[FIG_W - FIG_H, FIG_H],
                                wspace=0.25)
        ax_ts = fig.add_subplot(gs[0])
        ax_sc = fig.add_subplot(gs[1])

        # Left: time series
        ax_ts.plot(b_x, b_y, color="#1f77b4", lw=0.5, label="Baseline", alpha=0.8)
        ax_ts.plot(m_x, m_y, color="#d62728", lw=0.5, label=SET_LABEL, alpha=0.8)
        ax_ts.set_ylabel(units if units else "Value")
        ax_ts.set_title(title)
        ax_ts.legend(loc="best", framealpha=0.7)
        if x_is_date:
            for lbl in ax_ts.get_xticklabels():
                lbl.set_rotation(30)
                lbl.set_ha("right")

        # Right: scatter
        all_v  = np.concatenate([np.asarray(b_y), np.asarray(m_y)])
        vmin   = np.nanmin(all_v)
        vmax_v = np.nanmax(all_v)
        margin = (vmax_v - vmin) * 0.05 if vmax_v != vmin else 1.0
        lims   = [vmin - margin, vmax_v + margin]

        ax_sc.scatter(b_y, m_y, s=6, alpha=0.45, color="#1f77b4", edgecolors="none")
        ax_sc.plot(lims, lims, "k--", lw=0.8, alpha=0.5)
        ax_sc.set_xlim(lims)
        ax_sc.set_ylim(lims)
        ax_sc.set_box_aspect(1)

        ax_sc.xaxis.set_major_locator(MaxNLocator(nbins=5))
        fig.canvas.draw()
        xticks = ax_sc.get_xticks()
        ax_sc.set_xticks(xticks)
        ax_sc.set_yticks(xticks)
        ax_sc.set_xlim(lims)
        ax_sc.set_ylim(lims)

        ax_sc.set_xlabel(f"Baseline ({units})" if units else "Baseline")
        ax_sc.set_ylabel(f"{SET_LABEL} ({units})" if units else SET_LABEL)

        r2_str  = f"$R^2$ = {r2_val:.3f}"  if np.isfinite(r2_val)  else "$R^2$ = n/a"
        nse_str = f"NSE = {nse_val:.3f}" if np.isfinite(nse_val) else "NSE = n/a"
        ax_sc.text(0.05, 0.95, f"{r2_str}\n{nse_str}",
                   transform=ax_sc.transAxes, va="top", ha="left",
                   fontsize=FONT_SIZE,
                   bbox=dict(boxstyle="round,pad=0.3",
                             facecolor="white", alpha=0.85,
                             edgecolor="gray", linewidth=0.5))

        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)

    # -- Helper: monthly-average bar + scatter ----------------------------
    def _plot_mavg(b_mavg, m_mavg, title, units, out_path):
        """12-month climatology bar chart + scatter."""
        fig = plt.figure(figsize=(FIG_W, FIG_H))
        gs  = fig.add_gridspec(1, 2,
                                width_ratios=[FIG_W - FIG_H, FIG_H],
                                wspace=0.25)
        ax_bar = fig.add_subplot(gs[0])
        ax_sc  = fig.add_subplot(gs[1])

        x_pos = np.arange(12)
        w = 0.35
        ax_bar.bar(x_pos - w/2, b_mavg, w, color="#1f77b4", alpha=0.8, label="Baseline")
        ax_bar.bar(x_pos + w/2, m_mavg, w, color="#d62728", alpha=0.8, label=SET_LABEL)
        ax_bar.set_xticks(x_pos)
        ax_bar.set_xticklabels(_MONTH_LABELS)
        ax_bar.set_ylabel(units if units else "Value")
        ax_bar.set_title(title)
        ax_bar.legend(loc="best", framealpha=0.7)

        # Scatter
        all_v  = np.concatenate([b_mavg, m_mavg])
        vmin   = np.nanmin(all_v)
        vmax_v = np.nanmax(all_v)
        margin = (vmax_v - vmin) * 0.05 if vmax_v != vmin else 1.0
        lims   = [vmin - margin, vmax_v + margin]

        ax_sc.scatter(b_mavg, m_mavg, s=12, alpha=0.7, color="#1f77b4", edgecolors="none")
        ax_sc.plot(lims, lims, "k--", lw=0.8, alpha=0.5)
        ax_sc.set_xlim(lims)
        ax_sc.set_ylim(lims)
        ax_sc.set_box_aspect(1)

        from matplotlib.ticker import MaxNLocator as _MNL
        ax_sc.xaxis.set_major_locator(_MNL(nbins=5))
        fig.canvas.draw()
        xticks = ax_sc.get_xticks()
        ax_sc.set_xticks(xticks)
        ax_sc.set_yticks(xticks)
        ax_sc.set_xlim(lims)
        ax_sc.set_ylim(lims)

        ax_sc.set_xlabel(f"Baseline ({units})" if units else "Baseline")
        ax_sc.set_ylabel(f"{SET_LABEL} ({units})" if units else SET_LABEL)

        fig.savefig(out_path, bbox_inches="tight")
        plt.close(fig)

    # -- Helper: classify a term ------------------------------------------
    def _classify_term(pk, m_ser):
        """Return 'constant' when the modified series is one value (std ~ 0, all-zero
        included), else 'constant-rept' for an inventory Constant/Rept SV, else 'regular'."""
        if rept_map.get(pk, False):
            if m_ser.std() < 1e-10:
                return "constant"
            return "constant-rept"
        if m_ser.std() < 1e-10:
            return "constant"
        return "regular"

    # Map classification -> (monthly_dir, annual_dir, mavg_dir)
    _CLASS_DIRS = {
        "regular":       (dir_monthly,       dir_annual,       dir_mavg),
        "constant-rept": (dir_monthly_rept,  dir_annual_rept,  dir_mavg_rept),
        "constant":      (dir_monthly_const, dir_annual_const, dir_mavg_const),
    }

    # -- Generate figures per variable ------------------------------------
    n_plotted = 0
    n_by_class = {"regular": 0, "constant-rept": 0, "constant": 0}
    all_keys  = sorted(stats_lookup.keys())

    # If cached_series is available, use it directly (no DSS reads needed).
    # Otherwise, fall back to reading DSS files.
    _use_cache = cached_series is not None and len(cached_series) > 0

    def _iter_series():
        """Yield (pk, b_ser, m_ser, units) for each variable."""
        if _use_cache:
            for pk in all_keys:
                entry = cached_series.get(pk)
                if entry is None:
                    continue
                yield pk, entry["b_ser"], entry["m_ser"], entry["units"]
        else:
            # Fallback: open DSS and merge blocks (slow path)
            with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as dss_base, \
                 dss_io.open_dss(_dss_str(OUTPUT_DSS), version=6, catalog_flag=True, use_junction=False) as dss_mod:
                for pk in all_keys:
                    if pk not in baseline_bucket:
                        continue
                    base_dict, mod_dict = {}, {}
                    for pathname in baseline_bucket[pk]:
                        try:
                            ts_b = dss_base.read_ts(pathname, trim_missing=False)
                            ts_m = dss_mod.read_ts(pathname, trim_missing=False)
                        except Exception:
                            continue
                        eom = dss_eom(ts_b.pytimes)
                        bv  = np.array(ts_b.values, dtype=float)
                        mv  = np.array(ts_m.values, dtype=float)
                        for i, dt in enumerate(eom):
                            if bv[i] > -900:
                                base_dict[dt] = bv[i]
                            if mv[i] > -900:
                                mod_dict[dt] = mv[i]
                    if not base_dict or not mod_dict:
                        continue
                    common = sorted(set(base_dict) & set(mod_dict))
                    common = [d for d in common
                              if STATS_START <= d <= STATS_END]
                    if not common:
                        continue
                    idx   = pd.DatetimeIndex(common)
                    b_ser = pd.Series([base_dict[d] for d in common], index=idx)
                    m_ser = pd.Series([mod_dict[d]  for d in common], index=idx)
                    units = stats_lookup.get(pk, {}).get("Units", "")
                    yield pk, b_ser, m_ser, units

    if _use_cache:
        print("    (using cached series - DSS reads skipped)")

    for pk, b_ser, m_ser, units in _iter_series():
        info     = stats_lookup.get(pk, {})
        r2_val   = info.get("R2",  np.nan)
        nse_val  = info.get("NSE", np.nan)
        r2_ann   = info.get("R2_Ann",  np.nan)
        nse_ann  = info.get("NSE_Ann", np.nan)
        category = info.get("Category", "Unknown")

        classification = _classify_term(pk, m_ser)
        _dir_m, _dir_a, _dir_v = _CLASS_DIRS[classification]
        n_by_class[classification] += 1

        cat_folder = _cat_to_folder.get(category, f"_XX_{category}")
        cat_safe = cat_folder.replace("/", "_").replace("\\", "_").strip()

        # -- 1) Monthly time-series + scatter -------------------------
        cat_dir_m = _dir_m / cat_safe
        cat_dir_m.mkdir(parents=True, exist_ok=True)
        fname_m = f"{pk[0]}__{pk[1]}.png".replace("/", "_")
        _plot_ts_scatter(
            b_ser.index, b_ser.values, m_ser.index, m_ser.values,
            f"{pk[0]} / {pk[1]}", units, r2_val, nse_val,
            cat_dir_m / fname_m, x_is_date=True,
        )

        # -- 2) Annual time-series + scatter --------------------------
        idx = b_ser.index
        wy_labels = water_year(idx.year, idx.month)
        df_wy = pd.DataFrame({"base": b_ser.values, "mod": m_ser.values},
                             index=wy_labels)
        wy_counts = df_wy.groupby(level=0).size()
        complete  = wy_counts[wy_counts == 12].index
        df_wy     = df_wy.loc[df_wy.index.isin(complete)]

        if not df_wy.empty:
            ann = water_year_values(df_wy, annual_aggregation(pk[1], units))

            cat_dir_a = _dir_a / cat_safe
            cat_dir_a.mkdir(parents=True, exist_ok=True)
            fname_a = f"{pk[0]}__{pk[1]}.png".replace("/", "_")
            _plot_ts_scatter(
                ann.index.values, ann["base"].values,
                ann.index.values, ann["mod"].values,
                f"{pk[0]} / {pk[1]}  (WY Annual)", units, r2_ann, nse_ann,
                cat_dir_a / fname_a, x_is_date=False,
            )

        # -- 3) Monthly average climatology ---------------------------
        b_mavg = np.array([b_ser[b_ser.index.month == m].mean()
                           for m in _MONTH_NUMS])
        m_mavg = np.array([m_ser[m_ser.index.month == m].mean()
                           for m in _MONTH_NUMS])

        if np.any(np.isfinite(b_mavg)):
            cat_dir_v = _dir_v / cat_safe
            cat_dir_v.mkdir(parents=True, exist_ok=True)
            fname_v = f"{pk[0]}__{pk[1]}.png".replace("/", "_")
            _plot_mavg(b_mavg, m_mavg,
                       f"{pk[0]} / {pk[1]}  (Monthly Avg)", units,
                       cat_dir_v / fname_v)

        n_plotted += 1
        if n_plotted % 100 == 0:
            print(f"    ... {n_plotted} variables plotted")

    print(f"  Per-variable plots:  {n_plotted} variables")
    print(f"    regular:       {n_by_class['regular']:>4d}  -> all-terms/")
    print(f"    constant-rept: {n_by_class['constant-rept']:>4d}  -> all-terms-constant-rept/")
    print(f"    constant:      {n_by_class['constant']:>4d}  -> all-terms-constant/")
    return n_plotted


def generate_stats_report(stats_csv: Path, cached_series: dict = None):
    """Write modification_statistics_report.txt and the figures of ``stats_csv``, by inventory
    category, into its folder (the per-SV figures unless ``--no-term-plots``); return the
    report path."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _FS = 7
    plt.rcParams.update({
        "font.size":        _FS,
        "axes.titlesize":   _FS,
        "axes.labelsize":   _FS,
        "xtick.labelsize":  _FS,
        "ytick.labelsize":  _FS,
        "legend.fontsize":  _FS,
        "figure.dpi":       300,
        "savefig.dpi":      300,
        "figure.facecolor": "white",
    })

    out_dir = stats_csv.parent
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(exist_ok=True)

    # -- Load stats & join inventory category -----------------------------
    df = pd.read_csv(stats_csv)
    inv = read_master_inventory()

    # Build (Part_B, Part_C) -> Input_Category lookup  &  Constant_Rept flag
    cat_map = {}
    rept_map = {}
    for _, r in inv.iterrows():
        cat_map[(r["Part_B"], r["Part_C"])]  = r["Input_Category"]
        rept_map[(r["Part_B"], r["Part_C"])] = r.get("Constant_Rept", False)

    df["Input_Category"] = df.apply(
        lambda r: cat_map.get((r["Part_B"], r["Part_C"]), "Unknown"), axis=1
    )
    df["Constant_Rept"] = df.apply(
        lambda r: rept_map.get((r["Part_B"], r["Part_C"]), False), axis=1
    )

    # Exclude paths flagged as all-zero / trivial (both baseline & modified ~ 0)
    n_allzero = 0
    if "AllZero" in df.columns:
        n_allzero = df["AllZero"].sum()
        df = df[~df["AllZero"]].copy()

    # Drop categories whose monthly AbsChange averages are all zero or NaN (Constant/Rept only,
    # for instance)
    _abs_cols = [f"AbsChange-{m}-Avg" for m in
                 ["Oct","Nov","Dec","Jan","Feb","Mar",
                  "Apr","May","Jun","Jul","Aug","Sep"]
                 if f"AbsChange-{m}-Avg" in df.columns]
    if _abs_cols:
        _grp = df.groupby("Input_Category")[_abs_cols].apply(
            lambda g: g.abs().sum().sum()
        )
        _active_cats = _grp[_grp > 0].index.tolist()
        df = df[df["Input_Category"].isin(_active_cats)].copy()

    # Report order: by directory number, the categories without a module included
    _ALL_CATS_ORDERED = [
        # 05          06              07                08
        "CalSimHydro", "CalSimHydroEE", "Closure Terms", "Reservoir Evaporation",
        # 09                   10            11
        "Day-Volume Fraction", "Rim Inflow", "Delta Channel Depletion",
        # 12         13                  14
        "Salinity", "Small Watersheds", "Reservoir Storage Curves",
        # 15              16                        17
        "Instream Flows", "Tulare Groundwater Terms", "Climate",
        # 18      19
        "Other", "Upper Watershed Modules",
    ]
    _present = set(df["Input_Category"].unique())
    cat_order = [c for c in _ALL_CATS_ORDERED if c in _present]
    cat_order += sorted(_present - set(cat_order))
    n_total = len(df)

    # Subset excluding Constant/Rept terms - used for summary figures only
    df_plots = df[~df["Constant_Rept"]].copy()
    n_rept = n_total - len(df_plots)
    # Figure order: the categories with rows left, by parent module so that each module's
    # bracket is contiguous
    _present_plots = set(df_plots["Input_Category"].unique())
    _CATS_GROUPED_BY_MODULE = [
        # mod_hydrology
        "CalSimHydro", "CalSimHydroEE", "Rim Inflow",
        "Delta Channel Depletion", "Small Watersheds",
        "Tulare Groundwater Terms",
        # mod_reservoir
        "Reservoir Evaporation", "Reservoir Storage Curves",
        # mod_forcing
        "Climate",
        # mod_other
        "Closure Terms", "Day-Volume Fraction", "Salinity",
        "Instream Flows", "Other", "Upper Watershed Modules",
    ]
    cat_order_plots = [c for c in _CATS_GROUPED_BY_MODULE if c in _present_plots]
    cat_order_plots += sorted(_present_plots - set(cat_order_plots))

    _MONTHS = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar",
               "Apr", "May", "Jun", "Jul", "Aug", "Sep"]

    # ----------------------------------------------------------------------
    # 1.  Text report
    # ----------------------------------------------------------------------
    lines = []
    lines.append("=" * 72)
    lines.append("  Modification Statistics - Summary Report")
    lines.append("=" * 72)
    lines.append("")
    lines.append(f"  Water years:           WY{STATS_WY[0]}-{STATS_WY[1]}")
    lines.append(f"  Total paths analysed:  {n_total}")
    if n_allzero:
        lines.append(f"  Excluded (all-zero):   {n_allzero}")
    if n_rept:
        lines.append(f"  Constant/Rept terms:   {n_rept}  (excluded from summary figures)")
    lines.append(f"  Input categories:      {len(cat_order)}")
    lines.append("")

    for cat in cat_order:
        sub = df[df["Input_Category"] == cat]
        n = len(sub)
        lines.append("-" * 72)
        lines.append(f"  {cat}  ({n} path{'s' if n != 1 else ''})")
        lines.append("-" * 72)

        # Overall quality metrics
        r2m  = sub["R2-Monthly"].dropna()
        nsem = sub["NSE-Monthly"].dropna()
        r2a  = sub["R2-Ann"].dropna()
        nsea = sub["NSE-Ann"].dropna()

        lines.append("")
        lines.append("  Goodness-of-fit                   Median     Mean      Min       Max")
        for label, s in [("R2 (monthly)", r2m), ("NSE (monthly)", nsem),
                         ("R2 (annual)", r2a), ("NSE (annual)", nsea)]:
            if s.empty:
                lines.append(f"    {label:28s}     -         -         -         -")
            else:
                lines.append(f"    {label:28s} {s.median():9.4f} {s.mean():9.4f} "
                             f"{s.min():9.4f} {s.max():9.4f}")

        # Monthly median percent change (across paths in this category)
        lines.append("")
        lines.append("  Median % change by month (across paths):")
        line_vals = "    "
        for m in _MONTHS:
            col = f"PctChange-{m}-Avg"
            if col in sub.columns:
                v = sub[col].median()
                line_vals += f"{m}: {v:+7.1f}%  "
            else:
                line_vals += f"{m}:     -  "
        lines.append(line_vals)

        # Annual summary
        if "AbsChange-Ann-Avg" in sub.columns:
            ann_chg = sub["AbsChange-Ann-Avg"].dropna()
            ann_pct = sub["PctChange-Ann-Avg"].dropna()
            lines.append("")
            lines.append("  Annual change (WY):  "
                         f"abs median = {ann_chg.median():+.2f}  "
                         f"| pct median = {ann_pct.median():+.1f}%  "
                         f"| range [{ann_pct.min():+.1f}%, {ann_pct.max():+.1f}%]")

        # Worst paths (lowest NSE-Monthly)
        if not nsem.empty:
            worst = sub.nsmallest(min(5, n), "NSE-Monthly")[
                ["Part_B", "Part_C", "R2-Monthly", "NSE-Monthly"]
            ]
            lines.append("")
            lines.append("  Lowest NSE-Monthly paths:")
            for _, w in worst.iterrows():
                lines.append(f"    {w['Part_B']:30s} {w['Part_C']:20s}  "
                             f"R2={w['R2-Monthly']:.4f}  NSE={w['NSE-Monthly']:.4f}")

        # Paths excluded from box plots (NaN R2-Monthly -> constant, zero, or missing)
        nan_r2 = sub[sub["R2-Monthly"].isna()][["Part_B", "Part_C"]]
        if not nan_r2.empty:
            lines.append("")
            lines.append("  Excluded from box plots (NaN R2-Monthly - constant/zero/missing):")
            for _, w in nan_r2.iterrows():
                lines.append(f"    {w['Part_B']:30s} {w['Part_C']:20s}")

        lines.append("")

    rpt_path = out_dir / "modification_statistics_report.txt"
    rpt_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Report:  {rpt_path.name}")

    # ----------------------------------------------------------------------
    # 2.  Figures
    # ----------------------------------------------------------------------
    plt.rcParams.update({"figure.dpi": 300, "font.size": 7,
                         "axes.titlesize": 7, "axes.labelsize": 7,
                         "xtick.labelsize": 7, "ytick.labelsize": 7,
                         "legend.fontsize": 7, "figure.facecolor": "white"})

    n_cats = len(cat_order_plots)

    # -- Module group mapping for bracket annotations ------------------
    _CAT_TO_MODULE_GROUP = {
        "CalSimHydro":              "mod_hydrology",
        "CalSimHydroEE":            "mod_hydrology",
        "Rim Inflow":               "mod_hydrology",
        "Delta Channel Depletion":  "mod_hydrology",
        "Small Watersheds":         "mod_hydrology",
        "Tulare Groundwater Terms": "mod_hydrology",
        "Reservoir Evaporation":    "mod_reservoir",
        "Reservoir Storage Curves": "mod_reservoir",
        "Climate":                  "mod_forcing",
        "Instream Flows":           "mod_other",
        "Other":                    "mod_other",
        "Upper Watershed Modules":  "mod_other",
        "Closure Terms":            "mod_other",
        "Day-Volume Fraction":      "mod_other",
        "Salinity":                 "mod_other",
    }

    def _add_module_group_brackets(ax, fig, categories):
        """Draw module-group brackets below vertical x-tick labels."""
        # Build contiguous groups in display order
        groups = []
        prev_group = None
        for i, cat in enumerate(categories):
            grp = _CAT_TO_MODULE_GROUP.get(cat, "")
            if grp == prev_group and groups:
                groups[-1]["end"] = i
            else:
                groups.append({"name": grp, "start": i, "end": i})
                prev_group = grp

        # Draw brackets in axes fraction coordinates below the x-axis
        fig.canvas.draw()  # force layout so tick positions are computed
        trans = ax.get_xaxis_transform()  # x = data, y = axes fraction
        bracket_y  = -0.48   # vertical position below tick labels
        tick_y     = -0.44   # top of bracket ticks
        label_y    = -0.54   # label position below bracket

        for g in groups:
            if not g["name"]:
                continue
            x_start = g["start"] + 1  # boxplot positions are 1-indexed
            x_end   = g["end"] + 1
            x_mid   = (x_start + x_end) / 2.0

            # Horizontal bracket line
            ax.plot([x_start - 0.3, x_end + 0.3], [bracket_y, bracket_y],
                    transform=trans, color="0.3", lw=0.8, clip_on=False)
            # Left tick
            ax.plot([x_start - 0.3, x_start - 0.3], [tick_y, bracket_y],
                    transform=trans, color="0.3", lw=0.8, clip_on=False)
            # Right tick
            ax.plot([x_end + 0.3, x_end + 0.3], [tick_y, bracket_y],
                    transform=trans, color="0.3", lw=0.8, clip_on=False)
            # Group label
            ax.text(x_mid, label_y, g["name"],
                    transform=trans, ha="center", va="top",
                    fontsize=6, fontstyle="italic", color="0.3",
                    clip_on=False)

    # -- R2 and normalized NSE at the monthly time step, by category
    #    NNSE = 1 / (2 - NSE) maps NSE in (-inf, 1] onto (0, 1], so no box is clipped;
    #    NNSE = 0.5 is NSE = 0, the skill of the baseline mean.
    #    (Constant/Rept terms and SVs without a monthly R2 excluded; a finite R2 implies a finite NSE)
    for col, title, fname in [
        ("R2-Monthly",  "R2 (Monthly)",   "r2_monthly_by_category.png"),
        ("NSE-Monthly", "NNSE (Monthly)", "nnse_monthly_by_category.png"),
    ]:
        is_nse = col.startswith("NSE")
        fig, ax = plt.subplots(figsize=(min(7, 0.65 * n_cats + 2), 5.0))
        box_data = []
        for c in cat_order_plots:
            v = df_plots.loc[(df_plots["Input_Category"] == c) & df_plots["R2-Monthly"].notna(),
                             col].to_numpy(dtype=float)
            box_data.append(1.0 / (2.0 - v) if is_nse else v)
        # Break long category names onto two lines for readability
        _LABEL_BREAKS = {
            "Delta Channel Depletion":  "Delta Channel\nDepletion",
            "Tulare Groundwater Terms": "Tulare Groundwater\nTerms",
            "Reservoir Evaporation":    "Reservoir\nEvaporation",
            "Reservoir Storage Curves": "Reservoir\nStorage Curves",
            "Upper Watershed Modules":  "Upper Watershed\nModules",
            "Instream Flows":           "Instream\nFlows",
            "Small Watersheds":         "Small\nWatersheds",
        }
        box_labels = [f"{_LABEL_BREAKS.get(c, c)}\n(n={len(bd)})"
                      for c, bd in zip(cat_order_plots, box_data)]
        bp = ax.boxplot(box_data, vert=True, patch_artist=True, widths=0.6)
        for patch in bp["boxes"]:
            patch.set_facecolor("#5B9BD5")
            patch.set_alpha(0.7)
        ax.set_xticklabels(box_labels, rotation=90, ha="center")
        ax.set_ylabel("NNSE = 1 / (2 - NSE)" if is_nse else title)
        ax.set_title(f"{title} by Input Category  (excl. Constant/Rept)")

        if is_nse:
            ax.set_ylim(0.0, 1.02)
            ax.axhline(0.5, color="red", ls="--", lw=0.6, alpha=0.5)
            ax.axhline(1.0, color="red", ls="--", lw=0.6, alpha=0.5)
            # NSE values on the right axis, at their NNSE positions
            nse_ticks = [-3.0, -1.0, 0.0, 0.5, 0.8, 1.0]
            ax_nse = ax.twinx()
            ax_nse.set_ylim(ax.get_ylim())
            ax_nse.set_yticks([1.0 / (2.0 - t) for t in nse_ticks])
            ax_nse.set_yticklabels([f"{t:g}" for t in nse_ticks])
            ax_nse.set_ylabel("NSE")
        else:
            ax.axhline(0.0, color="red", ls="--", lw=0.6, alpha=0.5)
            ax.axhline(1.0, color="green", ls="--", lw=0.6, alpha=0.5)

        _add_module_group_brackets(ax, fig, cat_order_plots)
        fig.subplots_adjust(bottom=0.40)
        fig.savefig(fig_dir / fname, bbox_inches="tight")
        plt.close(fig)
        print(f"  Figure:  figures/{fname}")

    # -- Monthly % change heat map by category (Constant/Rept terms excluded)
    pct_cols = [f"PctChange-{m}-Avg" for m in _MONTHS]
    existing_cols = [c for c in pct_cols if c in df_plots.columns]
    if existing_cols:
        heat = df_plots.groupby("Input_Category")[existing_cols].median()
        heat = heat.reindex(cat_order_plots)
        heat.columns = [c.split("-")[1] for c in heat.columns]

        fig_h = max(2.5, 0.4 * n_cats)
        fig, ax = plt.subplots(figsize=(6.5, fig_h))
        im = ax.imshow(heat.values, aspect="auto", cmap="RdBu",
                        vmin=-25, vmax=25)
        ax.set_xticks(range(len(heat.columns)))
        ax.set_xticklabels(heat.columns)
        ax.set_yticks(range(len(heat.index)))
        # Build labels with per-category non-NaN counts for % change
        _heat_counts = df_plots.groupby("Input_Category")[existing_cols].apply(
            lambda g: g.dropna(how="all").shape[0]
        )
        heat_labels = [f"{c} (n={_heat_counts.get(c, 0)})" for c in cat_order_plots]
        ax.set_yticklabels(heat_labels)
        # Annotate cells
        for i in range(heat.shape[0]):
            for j in range(heat.shape[1]):
                v = heat.iloc[i, j]
                if np.isfinite(v):
                    txt = f"{v:+.0f}" if abs(v) >= 1 else f"{v:+.1f}"
                    ax.text(j, i, txt, ha="center", va="center",
                            fontsize=5, color="black" if abs(v) < 60 else "white")
        fig.colorbar(im, ax=ax, label="Median % Change")
        ax.set_title("Median Monthly % Change (Mod vs Base) by Category  (excl. Constant/Rept)")
        fig.tight_layout()
        fig.savefig(fig_dir / "pctchange_monthly_by_category.png", bbox_inches="tight")
        plt.close(fig)
        print("  Figure:  figures/pctchange_monthly_by_category.png")

    # -- Scatter of each SV's mean annual set value against the baseline's, one per category
    #    and unit (Constant/Rept terms excluded)
    _scatter_dir = fig_dir / "annual_scatter"
    remove_tree(_scatter_dir)
    _scatter_dir.mkdir()

    _has_cols = ("Base-Ann-Avg" in df_plots.columns and
                 "Mod-Ann-Avg" in df_plots.columns)
    if _has_cols:

        def _shared_scatter_limits():
            """Log-axis limits per (category, unit): the smallest and largest positive mean of
            the plotted SVs in the statistics of every set and period in sv_compile, this one
            included, widened by a factor 1.5."""
            cols = {"Part_B", "Part_C", "Units", "Base-Ann-Avg", "Mod-Ann-Avg"}
            frames = []
            for prod in DELIVERY:
                set_dir = _gen / f"{CLIMATE_SETS[prod]['slug']}_validation"
                for csv in [set_dir / "modification_statistics.csv",
                            *sorted(set_dir.glob("stats_*/modification_statistics.csv"))]:
                    if csv.exists():
                        frames.append(pd.read_csv(csv, usecols=lambda c: c in cols))
            s = pd.concat(frames, ignore_index=True)
            keys = list(zip(s["Part_B"], s["Part_C"]))
            s["Input_Category"] = [cat_map.get(k, "Unknown") for k in keys]
            s = s[[not rept_map.get(k, False) for k in keys]]
            s = s.assign(Units=s["Units"].fillna(""))
            v = pd.concat([s[["Input_Category", "Units"]].assign(v=s["Base-Ann-Avg"]),
                           s[["Input_Category", "Units"]].assign(v=s["Mod-Ann-Avg"])])
            v = v[np.isfinite(v["v"]) & (v["v"] > 0)]
            g = v.groupby(["Input_Category", "Units"])["v"]
            return {k: (lo / 1.5, hi * 1.5) for k, lo, hi in zip(g.min().index, g.min(), g.max())}

        _limits = _shared_scatter_limits()

        def _scatter_base_vs_mod(sub, title, out_path, limits):
            """Scatter: Mean Annual Baseline (x) vs Mean Annual of the set (y).
            Log axes over ``limits``, 1:1 line plus +/-10% reference lines, and the equation and
            R2 of the least-squares line through the plotted values. An SV whose baseline or set
            mean is zero or negative has no place on them; the title counts those left out."""
            x = sub["Base-Ann-Avg"].values.astype(float)
            y = sub["Mod-Ann-Avg"].values.astype(float)
            mask = np.isfinite(x) & np.isfinite(y)
            x, y = x[mask], y[mask]
            positive = (x > 0) & (y > 0)
            n_left_out = int((~positive).sum())
            x, y = x[positive], y[positive]
            if len(x) == 0:
                return
            fig, ax = plt.subplots(figsize=(6.5, 4.0))
            ax.set_xscale("log")
            ax.set_yscale("log")

            ax.scatter(x, y, s=8, alpha=0.55,
                       color="#1f77b4", edgecolors="none", zorder=2)

            # -- Reference lines --------------------------------------
            ref_lo, ref_hi = limits or (float(min(x.min(), y.min())) / 1.5,
                                        float(max(x.max(), y.max())) * 1.5)
            ref = np.array([ref_lo, ref_hi])

            # 1:1 line
            ax.plot(ref, ref, "k-", lw=0.8, alpha=0.5, zorder=1, label="1:1")
            # +/-10 % deviation lines
            ax.plot(ref, ref * 1.10, color="#d62728", ls="--", lw=0.7,
                    alpha=0.6, zorder=1, label=r"$\pm$10%")
            ax.plot(ref, ref * 0.90, color="#d62728", ls="--", lw=0.7,
                    alpha=0.6, zorder=1)

            # Equation and R2 of the least-squares line y = slope * x + intercept through the
            # plotted values (the line itself is not drawn)
            if len(x) >= 3 and np.ptp(x) > 0:
                slope, intercept = np.polyfit(x, y, 1)
                ss_tot = float(((y - y.mean()) ** 2).sum())
                ss_res = float(((y - (slope * x + intercept)) ** 2).sum())
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else np.nan
                sign = "-" if intercept < 0 else "+"
                ax.text(0.98, 0.04,
                        rf"$y = {slope:.3f}\,x {sign} {abs(intercept):.3g}$" "\n"
                        rf"$R^2 = {r2:.3f}$",
                        transform=ax.transAxes, ha="right", va="bottom",
                        bbox=dict(boxstyle="round", fc="white", ec="0.7", alpha=0.85))

            ax.set_xlabel("Mean Annual Baseline")
            ax.set_ylabel(f"Mean Annual {SET_LABEL}")
            left_out = f"; {n_left_out} zero or negative not shown" if n_left_out else ""
            ax.set_title(f"{title} (n={len(x)}{left_out})")
            ax.legend(loc="upper left", framealpha=0.7)

            ax.set_xlim(ref_lo, ref_hi)
            ax.set_ylim(ref_lo, ref_hi)

            ax.grid(True, which="major", ls="-", lw=0.4, alpha=0.3)
            ax.grid(True, which="minor", ls="-", lw=0.3, alpha=0.12)

            fig.savefig(out_path, bbox_inches="tight")
            plt.close(fig)

        # One per category, split by units
        _n_scatter = 0
        for cat in cat_order_plots:
            cat_sub = df_plots[df_plots["Input_Category"] == cat]
            safe_cat = cat.replace(" ", "_").replace("/", "_")
            _units_in_cat = sorted(cat_sub["Units"].dropna().unique())
            for unit in (_units_in_cat or [""]):
                unit_sub = cat_sub[cat_sub["Units"] == unit] if unit else cat_sub
                safe_unit = unit.replace("/", "_").replace(" ", "_")
                suffix = f"_{safe_unit}" if len(_units_in_cat) > 1 else ""
                unit_label = f" [{unit}]" if unit else ""
                _scatter_base_vs_mod(
                    unit_sub,
                    f"{cat}{unit_label} - Baseline vs {SET_LABEL}",
                    _scatter_dir / f"{safe_cat}{suffix}.png",
                    _limits.get((cat, unit)),
                )
                _n_scatter += 1

        print("  Scatter plots:  figures/annual_scatter/  "
              f"({_n_scatter} plots across {len(cat_order_plots)} categories)")

    # ----------------------------------------------------------------------
    # 3.  Per-variable diagnostic plots
    # ----------------------------------------------------------------------
    print("  Generating per-variable diagnostic plots ...")
    if not CLI_ARGS.no_term_plots:
        generate_per_variable_plots(stats_csv, cached_series=cached_series)
    else:
        print("    (skipped - --no-term-plots flag set)")

    return rpt_path


def generate_summary_tables(stats_csv: Path):
    """Write summary_tables.csv beside ``stats_csv``: sections separated by blank rows, each
    with the monthly R2 and NSE, the baseline and set annual means and their absolute and
    percent differences.

    - CalSimHydro, CalSimHydroEE, ResEvap, DCD, SWS, Tulare GW, Climate: by Part C, R2 and NSE
      averaged, annual means summed (averaged for Climate and ResEvap).
    - Rim - Unimpaired: one row per UNIMP_* flow.
    - Rim - Total: the summed annual means and mean R2 and NSE of the rim SVs left after
      excluding the UNIMP flows and their equivalents, UHH duplicates and special terms.
    - Rim - Total Detail: every Rim Inflow Part B, INCLUDED or EXCLUDED with the reason.
    - ResCurves, Instream Flows, Miscellaneous, Upper Watershed: by Part B, without the
      Constant/Rept SVs and those with a monthly R2 of NaN or 0.9999 and above.
    """
    df = pd.read_csv(stats_csv)
    inv = read_master_inventory()

    # Identify inventory constant/rept (Part_B, Part_C) keys
    const_keys = set(
        zip(inv.loc[inv["Constant_Rept"], "Part_B"],
            inv.loc[inv["Constant_Rept"], "Part_C"])
    )

    # Columns for every summary table
    METRIC_COLS = ["R2-Monthly", "NSE-Monthly"]
    ANN_COLS    = ["Base-Ann-Avg", "Mod-Ann-Avg"]
    DST_METRICS = ["R2 (Monthly)", "NSE (Monthly)"]
    DST_ANN     = ["Historical (Ann Avg)", f"{SET_LABEL} (Ann Avg)"]
    rename_map  = dict(zip(METRIC_COLS + ANN_COLS, DST_METRICS + DST_ANN))

    def _add_diffs(tbl):
        """Append Abs Diff and Pct Diff columns in-place."""
        h = tbl["Historical (Ann Avg)"]
        p = tbl[f"{SET_LABEL} (Ann Avg)"]
        tbl["Abs Diff (Ann Avg)"] = p - h
        tbl["Pct Diff (Ann Avg)"] = ((p - h) / h.replace(0, np.nan)) * 100.0
        return tbl

    output_csv = stats_csv.parent / "summary_tables.csv"
    sections = []   # list of (section_name, DataFrame) - written sequentially

    def _append_section(name, tbl):
        """Add a titled section DataFrame to the sections list."""
        # Reset index so all identifier columns become regular columns
        tbl = tbl.reset_index()
        tbl.insert(0, "Section", name)
        sections.append(tbl)

    # ==================================================================
    # Part-C-grouped categories
    # ==================================================================
    partc_cats = [
        ("CalSimHydro",              "CalSimHydro"),
        ("CalSimHydroEE",            "CalSimHydroEE"),
        ("Reservoir Evaporation",    "ResEvap"),
        ("Delta Channel Depletion",  "DCD"),
        ("Small Watersheds",         "SWS"),
        ("Tulare Groundwater Terms", "Tulare GW"),
        ("Climate",                  "Climate"),
    ]
    # Climate and ResEvap use mean for annual columns; everything else uses sum.
    mean_ann_cats = {"Climate", "Reservoir Evaporation"}

    for cat_name, section_name in partc_cats:
        sub = df[df["Input_Category"] == cat_name]
        if sub.empty:
            continue
        use_mean = cat_name in mean_ann_cats
        grp = sub.groupby("Part_C")
        tbl = pd.DataFrame(index=grp.groups.keys())
        for src, dst in zip(METRIC_COLS, DST_METRICS):
            tbl[dst] = grp[src].mean()
        ann_func = "mean" if use_mean else "sum"
        for src, dst in zip(ANN_COLS, DST_ANN):
            tbl[dst] = grp[src].agg(ann_func)
        tbl["Count"] = grp[METRIC_COLS[0]].count()
        _add_diffs(tbl)
        tbl.index.name = "Part C"
        _append_section(section_name, tbl)

    # ==================================================================
    # Rim Inflow - Individual Unimpaired
    # ==================================================================
    rim = df[df["Input_Category"] == "Rim Inflow"].copy()
    unimp_terms = [
        "UNIMP_FOLS", "UNIMP_ME", "UNIMP_OROV",
        "UNIMP_SJ", "UNIMP_SRBB", "UNIMP_ST", "UNIMP_TRIN",
        "UNIMP_TU", "UNIMP_YUBA",
    ]
    unimp_df = (
        rim[rim["Part_B"].isin(unimp_terms)]
        [["Part_B"] + METRIC_COLS + ANN_COLS]
        .rename(columns=rename_map)
        .set_index("Part_B")
        .reindex(unimp_terms)          # keep canonical order
    )
    _add_diffs(unimp_df)
    unimp_df.index.name = "Part B"
    _append_section("Rim - Unimpaired", unimp_df)

    # ==================================================================
    # Rim Inflow - Grand Total of I_* nodes
    # ==================================================================
    # Exclude the UNIMP_* flows (UNIMP_SHAS and UNIMP_WH too), the UHH duplicates and the
    # special terms.
    unimp_equivalent_i = {
        "I_MELON",   # = UNIMP_ST (may not exist in current data)
    }
    exclude_pb = (
        set(unimp_terms)
        | {"UNIMP_SHAS", "UNIMP_WH"}   # not on unimpaired sheet but still excluded from total
        | {pb for pb in rim["Part_B"].unique() if "_UHH" in pb}
        | {"FOLSM_INFLOW", "FOLSOM_INFLOW", "I_MELON_FCST", "I_MLRTN_IMP"}
        | unimp_equivalent_i
    )
    total_mask = ~rim["Part_B"].isin(exclude_pb)
    total_sub = rim[total_mask]
    n_total = len(total_sub)

    total_row = pd.DataFrame({
        "R2 (Monthly)":         [total_sub["R2-Monthly"].mean()],
        "NSE (Monthly)":        [total_sub["NSE-Monthly"].mean()],
        "Historical (Ann Avg)": [total_sub["Base-Ann-Avg"].sum()],
        f"{SET_LABEL} (Ann Avg)":  [total_sub["Mod-Ann-Avg"].sum()],
    }, index=["TOTAL"])
    total_row["Count"] = n_total
    _add_diffs(total_row)
    total_row.index.name = "Rim Inflow"
    _append_section("Rim - Total", total_row)

    # ==================================================================
    # Rim Inflow - Included / Excluded detail for grand total validation
    # ==================================================================
    all_rim_pb = sorted(rim["Part_B"].unique())
    detail_records = []
    _unimp_excl_only = {"UNIMP_SHAS", "UNIMP_WH"}   # excluded from total, not on unimpaired sheet
    for pb in all_rim_pb:
        if pb in exclude_pb:
            if "_UHH" in pb:
                reason = "UHH duplicate"
            elif pb in unimp_equivalent_i:
                reason = "UNIMP equivalent (" + pb + ")"
            elif pb in _unimp_excl_only:
                reason = "Unimpaired flow (excluded, not on separate sheet)"
            elif pb in set(unimp_terms):
                reason = "Unimpaired flow (separate sheet)"
            else:
                reason = "Special / non-standard"
            detail_records.append({"Part_B": pb, "Status": "EXCLUDED",
                                   "Reason": reason})
        else:
            detail_records.append({"Part_B": pb, "Status": "INCLUDED",
                                   "Reason": ""})
    detail_df = pd.DataFrame(detail_records)
    _append_section("Rim - Total Detail", detail_df)

    # ==================================================================
    # Part-B tables (non-constant only)
    # ==================================================================
    partb_cats = [
        ("Reservoir Storage Curves",  "ResCurves"),
        ("Instream Flows",            "Instream Flows"),
        ("Other",                     "Miscellaneous"),
        ("Upper Watershed Modules",   "Upper Watershed"),
    ]
    for cat_name, section_name in partb_cats:
        sub = df[df["Input_Category"] == cat_name].copy()
        if sub.empty:
            continue
        # Drop constant/rept per inventory flags
        sub["_const_key"] = list(zip(sub["Part_B"], sub["Part_C"]))
        sub = sub[~sub["_const_key"].isin(const_keys)]
        # Safety net: also drop rows where R2 rounds to 1.0 or is NaN
        # (indistinguishable base vs. mod -> effectively constant)
        sub = sub[sub["R2-Monthly"].notna() & (sub["R2-Monthly"] < 0.9999)]
        tbl = (
            sub[["Part_B", "Part_C"] + METRIC_COLS + ANN_COLS]
            .rename(columns=rename_map)
            .set_index(["Part_B", "Part_C"])
            .sort_index()
        )
        _add_diffs(tbl)
        _append_section(section_name, tbl)

    # Write all sections to a single CSV, separated by blank rows
    rows = []
    all_cols = ["Section"] + list(dict.fromkeys(
        col for tbl in sections for col in tbl.columns if col != "Section"
    ))
    for tbl in sections:
        for _, row in tbl.iterrows():
            rows.append({c: row.get(c, "") for c in all_cols})
        rows.append({c: "" for c in all_cols})   # blank separator

    out_df = pd.DataFrame(rows, columns=all_cols)
    out_df.to_csv(str(output_csv), index=False)

    print(f"  Summary tables written to: {output_csv}")
    return output_csv


def compute_modification_statistics(all_modified_keys, baseline_bucket):
    """Compare the compiled DSS (STATS_DSS) with the baseline for every modified SV over
    STATS_WY and write STATS_DIR/modification_statistics.csv; a water year aggregates as
    ``annual_aggregation`` says.

    Returns ``(n_paths, cached_series)``, ``cached_series`` being
    ``{(Part_B, Part_C): {"b_ser": pd.Series, "m_ser": pd.Series, "units": str}}`` for
    ``generate_per_variable_plots``.
    """
    _MONTHS_WY = [
        ("Oct", 10), ("Nov", 11), ("Dec", 12),
        ("Jan", 1),  ("Feb", 2),  ("Mar", 3),
        ("Apr", 4),  ("May", 5),  ("Jun", 6),
        ("Jul", 7),  ("Aug", 8),  ("Sep", 9),
    ]

    import warnings

    def _r2(obs, sim):
        if len(obs) < 2:
            return np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            c = np.corrcoef(obs, sim)[0, 1]
        return c ** 2 if np.isfinite(c) else np.nan

    def _nse(obs, sim):
        if len(obs) < 2:
            return np.nan
        ss_res = np.sum((sim - obs) ** 2)
        ss_tot = np.sum((obs - np.mean(obs)) ** 2)
        return 1.0 - ss_res / ss_tot if ss_tot > 0 else np.nan

    stat_rows = []
    cached_series = {}   # (B,C) -> {"b_ser", "m_ser", "units"}
    n_read_errors = 0

    # Look up Input_Category for each (Part_B, Part_C)
    _inv = read_master_inventory()
    _cat_lookup = {}
    for _, _ir in _inv.iterrows():
        _cat_lookup[(_ir["Part_B"], _ir["Part_C"])] = _ir["Input_Category"]

    with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as dss_base_r, \
         dss_io.open_dss(_dss_str(STATS_DSS), version=6, catalog_flag=True) as dss_mod_r:

        for pk in sorted(all_modified_keys):
            if pk not in baseline_bucket:
                continue

            # Merge ALL D-part blocks for this (B,C) into single series
            base_dict = {}
            mod_dict  = {}
            units     = ""
            for pathname in baseline_bucket[pk]:
                try:
                    ts_base = dss_base_r.read_ts(pathname, trim_missing=False)
                    ts_mod  = dss_mod_r.read_ts(pathname, trim_missing=False)
                except Exception:
                    n_read_errors += 1
                    continue
                eom = dss_eom(ts_base.pytimes)
                b_vals = np.array(ts_base.values, dtype=float)
                m_vals = np.array(ts_mod.values, dtype=float)
                if not units:
                    units = (ts_base.units or "").strip().upper()
                for i, dt in enumerate(eom):
                    if b_vals[i] > -900:
                        base_dict[dt] = b_vals[i]
                    if m_vals[i] > -900:
                        mod_dict[dt] = m_vals[i]

            if not base_dict or not mod_dict:
                continue

            # Aligned series within the statistics window
            all_dates = sorted(set(base_dict.keys()) & set(mod_dict.keys()))
            all_dates = [d for d in all_dates
                         if STATS_START <= d <= STATS_END]
            if not all_dates:
                continue

            eom_v = pd.DatetimeIndex(all_dates)
            b_v = pd.Series([base_dict[d] for d in all_dates], index=eom_v)
            m_v = pd.Series([mod_dict[d] for d in all_dates], index=eom_v)

            # Cache the merged series for later use by plot generation
            cached_series[pk] = {"b_ser": b_v, "m_ser": m_v, "units": units}

            chg = m_v - b_v
            pct = (chg / b_v.replace(0, np.nan)) * 100.0

            # Flag paths where both baseline & modified are effectively zero
            _ZERO_TOL = 1e-6
            all_zero = (np.max(np.abs(b_v.values)) < _ZERO_TOL and
                        np.max(np.abs(m_v.values)) < _ZERO_TOL)

            row = {"Part_B": pk[0], "Part_C": pk[1], "Units": units,
                   "Pathname": baseline_bucket[pk][0],
                   "Input_Category": _cat_lookup.get(pk, "Unknown"),
                   "AllZero": all_zero}

            for mname, mnum in _MONTHS_WY:
                mm = b_v.index.month == mnum
                if mm.sum() == 0:
                    continue
                bm = b_v[mm]; mv = m_v[mm]; cm = chg[mm]; pm = pct[mm]
                row[f"Base-{mname}-Avg"]      = bm.mean()
                row[f"Base-{mname}-Min"]      = bm.min()
                row[f"Base-{mname}-Max"]      = bm.max()
                row[f"Mod-{mname}-Avg"]       = mv.mean()
                row[f"Mod-{mname}-Min"]       = mv.min()
                row[f"Mod-{mname}-Max"]       = mv.max()
                row[f"AbsChange-{mname}-Avg"] = cm.mean()
                row[f"AbsChange-{mname}-Min"] = cm.min()
                row[f"AbsChange-{mname}-Max"] = cm.max()
                row[f"PctChange-{mname}-Avg"] = pm.mean()
                row[f"PctChange-{mname}-Min"] = pm.min()
                row[f"PctChange-{mname}-Max"] = pm.max()

            row["R2-Monthly"]  = _r2(b_v.values, m_v.values)
            row["NSE-Monthly"] = _nse(b_v.values, m_v.values)

            wy_labels = water_year(eom_v.year, eom_v.month)
            df_wy = pd.DataFrame({"base": b_v.values, "mod": m_v.values},
                                 index=wy_labels)
            wy_counts = df_wy.groupby(level=0).size()
            complete  = wy_counts[wy_counts == 12].index
            df_wy     = df_wy.loc[df_wy.index.isin(complete)]

            if not df_wy.empty:
                agg = annual_aggregation(pk[1], units)
                ann = water_year_values(df_wy, agg)
                ann["change"] = ann["mod"] - ann["base"]
                ann["pct"]    = (ann["change"]
                                 / ann["base"].replace(0, np.nan)) * 100.0
                row["Base-Ann-Avg"]      = ann["base"].mean()
                row["Base-Ann-Min"]      = ann["base"].min()
                row["Base-Ann-Max"]      = ann["base"].max()
                row["Mod-Ann-Avg"]       = ann["mod"].mean()
                row["Mod-Ann-Min"]       = ann["mod"].min()
                row["Mod-Ann-Max"]       = ann["mod"].max()
                row["AbsChange-Ann-Avg"] = ann["change"].mean()
                row["AbsChange-Ann-Min"] = ann["change"].min()
                row["AbsChange-Ann-Max"] = ann["change"].max()
                row["PctChange-Ann-Avg"] = ann["pct"].mean()
                row["PctChange-Ann-Min"] = ann["pct"].min()
                row["PctChange-Ann-Max"] = ann["pct"].max()
                row["R2-Ann"]            = _r2(ann["base"].values,
                                               ann["mod"].values)
                row["NSE-Ann"]           = _nse(ann["base"].values,
                                                ann["mod"].values)
                row["Ann_Aggregation"]   = agg

            stat_rows.append(row)

    _id_cols = ["Part_B", "Part_C", "Units", "Input_Category", "Pathname"]
    _metric_cols = []
    for mname, _ in _MONTHS_WY:
        for metric in ["Base", "Mod", "AbsChange", "PctChange"]:
            for stat in ["Avg", "Min", "Max"]:
                _metric_cols.append(f"{metric}-{mname}-{stat}")
    _metric_cols += ["R2-Monthly", "NSE-Monthly"]
    for metric in ["Base", "Mod", "AbsChange", "PctChange"]:
        for stat in ["Avg", "Min", "Max"]:
            _metric_cols.append(f"{metric}-Ann-{stat}")
    _metric_cols += ["R2-Ann", "NSE-Ann", "Ann_Aggregation"]

    stats_df = pd.DataFrame(stat_rows)
    ordered  = [c for c in _id_cols + _metric_cols if c in stats_df.columns]
    stats_df = stats_df[ordered]

    STATS_DIR.mkdir(parents=True, exist_ok=True)
    fp = STATS_DIR / "modification_statistics.csv"
    stats_df.to_csv(fp, index=False)

    if n_read_errors:
        print(f"    (note: {n_read_errors} individual DSS block reads failed)")

    return len(stats_df), cached_series


# ------------------------------------------------------------------------------
# STEP 0 - Pre-flight
# ------------------------------------------------------------------------------

# -- Compute-stats-only mode --------------------------------------------------
if CLI_ARGS.compute_stats:
    print("=" * 72)
    print(f"  {SET_LABEL} Historical Validation - Compute Statistics Only")
    print("=" * 72)

    if not STATS_DSS.exists():
        sys.exit(
            "ERROR: Compiled DSS not found - run the full compilation first.\n"
            f"  Expected: {STATS_DSS}"
        )
    if not BASELINE_DSS.exists():
        sys.exit(f"ERROR: Baseline DSS not found:\n  {BASELINE_DSS}")

    paths_mod_csv = STATS_COMPILE / "paths_modified.csv"
    if not paths_mod_csv.exists():
        sys.exit(
            "ERROR: paths_modified.csv not found - run the full compilation first.\n"
            f"  Expected: {paths_mod_csv}"
        )

    # Reconstruct all_modified_keys from the diagnostic CSV
    _pm = pd.read_csv(paths_mod_csv)
    all_modified_keys = set(
        zip(_pm["Part B"].str.upper(), _pm["Part C"].str.upper())
    )
    print(f"  Modified (Part B,C) from paths_modified.csv: {len(all_modified_keys):,}")

    # Reconstruct baseline_bucket from the baseline DSS
    print("  Cataloging baseline DSS ...")
    with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as _dss_b:
        _bp = _dss_b.getPathnameList(DSS_PATTERN)
    baseline_bucket = {}
    for p in _bp:
        k = path_key(p)
        baseline_bucket.setdefault(k, []).append(p)
    print(f"  Baseline unique (Part B, Part C): {len(baseline_bucket):,}")
    print()

    # Run stats and exit
    print("Computing baseline vs. modified statistics ...")
    t_stats = time.time()
    n_stats, _cached = compute_modification_statistics(all_modified_keys, baseline_bucket)
    fp = STATS_DIR / "modification_statistics.csv"
    print(f"  {fp.name:45s}  {n_stats:>6,} paths  WY{STATS_WY[0]}-{STATS_WY[1]}  "
          f"({time.time()-t_stats:.1f}s)")
    print()

    if CLI_ARGS.stats_report:
        print("Generating summary report & figures ...")
        generate_stats_report(fp, cached_series=_cached)

    print(f"\nDone.  Outputs in: {STATS_DIR}")
    sys.exit(0)


# -- Stats-report-only mode (no compilation, no stats recompute) --------------
if CLI_ARGS.stats_report:
    print("=" * 72)
    print(f"  {SET_LABEL} Historical Validation - Generate Stats Report")
    print("=" * 72)

    stats_csv = STATS_DIR / "modification_statistics.csv"
    if not stats_csv.exists():
        sys.exit(
            "ERROR: modification_statistics.csv not found - "
            f"run --compute-stats first.\n  Expected: {stats_csv}"
        )

    print("Generating summary report & figures ...")
    generate_stats_report(stats_csv)
    print(f"\nDone.  Outputs in: {STATS_DIR}")
    sys.exit(0)


# -- Summary-tables-only mode -------------------------------------------------
if CLI_ARGS.summary_tables:
    print("=" * 72)
    print(f"  {SET_LABEL} Historical Validation - Summary Tables")
    print("=" * 72)

    stats_csv = STATS_DIR / "modification_statistics.csv"
    if not stats_csv.exists():
        sys.exit(
            "ERROR: modification_statistics.csv not found - "
            f"run --compute-stats first.\n  Expected: {stats_csv}"
        )

    generate_summary_tables(stats_csv)
    print(f"\nDone.  Outputs in: {STATS_DIR}")
    sys.exit(0)


print("=" * 72)
print(f"  {SET_LABEL} Historical Validation - DSS Compilation")
print("=" * 72)

if not BASELINE_DSS.exists():
    sys.exit(f"ERROR: Baseline DSS not found:\n  {BASELINE_DSS}")
if not INVENTORY_XLSX.exists():
    sys.exit(f"ERROR: Master inventory not found:\n  {INVENTORY_XLSX}")

# Warn early if the inventory Excel is locked (open in Excel) so the user
# can close it and press Enter to continue - before the long run begins.
while True:
    try:
        with open(INVENTORY_XLSX, "r+b"):
            pass
        break  # file is accessible
    except PermissionError:
        print(
            "\nWARNING: The master inventory appears to be open in Excel.\n"
            f"  {INVENTORY_XLSX}\n"
            "  Close the file, then press Enter to continue (or Ctrl+C to abort)..."
        )
        try:
            input()
        except KeyboardInterrupt:
            sys.exit("\nAborted.")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# -- Locate source CSVs per module --------------------------------------------
REQUIRED_COLUMNS = {"Part B", "Part C", "Year", "Month", "Value"}
available_modules = OrderedDict()   # label -> list[Path] of data CSVs
missing_modules   = []
module_csv_mtimes = OrderedDict()   # label -> {csv_name: mtime_str}
column_gaps       = OrderedDict()   # label -> {csv_name: columns it lacks}

for label, (src_dir, _inv_cat) in MODULE_CONFIG.items():
    csvs = collect_data_csvs(src_dir)
    if csvs:
        available_modules[label] = csvs
        mtimes = {}
        for c in csvs:
            mt = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(c)))
            mtimes[c.name] = mt
        module_csv_mtimes[label] = mtimes
        most_recent = max(mtimes.values())
        print(f"  [OK]   {label:40s}  {len(csvs)} CSV(s)  (latest: {most_recent})")
        for c in csvs:
            print(f"           {c.name:50s}  modified: {mtimes[c.name]}")
            lacks = REQUIRED_COLUMNS - {h.strip() for h in pd.read_csv(c, nrows=0).columns}
            if lacks:
                column_gaps.setdefault(label, {})[c.name] = sorted(lacks)
                print(f"           lacks columns {sorted(lacks)}")
    else:
        missing_modules.append(label)
        print(f"  [SKIP] {label:40s}  (no data CSVs found)")

if not available_modules:
    sys.exit("ERROR: No data CSVs found in any module. Nothing to compile.")
if (missing_modules or column_gaps) and not CLI_ARGS.allow_missing:
    sys.exit("ERROR: modules without CSVs, or with CSVs that lack columns (above); the "
             "baseline would keep their SVs. Regenerate them, or pass --allow-missing to "
             "compile anyway.")

print(f"\nModules available: {len(available_modules)} / {len(MODULE_CONFIG)}")
if missing_modules:
    print(f"Modules skipped:  {', '.join(missing_modules)}")
print()

# A rim-inflow run of another model or version, or one that failed a gate, stops the compile
# (utils.paths.require_pinned_run).
if "rim_inflow" in available_modules:
    _run = require_pinned_run(get_rim_inflow_outputs(PRODUCT)["dir"])
    print(f"Rim inflows: {_run['inflow_model']} at {_run['model_pin']}\n")


# ------------------------------------------------------------------------------
# STEP 1 - Catalog baseline DSS
# ------------------------------------------------------------------------------
print("Step 1: Cataloging baseline DSS ...")
with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as dss_base:
    baseline_paths = dss_base.getPathnameList(DSS_PATTERN)

baseline_keys = set()
baseline_bucket = {}   # (B,C) -> [pathnames]
for p in baseline_paths:
    k = path_key(p)
    baseline_keys.add(k)
    baseline_bucket.setdefault(k, []).append(p)

print(f"  Baseline monthly paths:   {len(baseline_paths):,}")
print(f"  Unique (Part B, Part C):  {len(baseline_keys):,}")
print()


# ------------------------------------------------------------------------------
# STEP 2 - Build per-module intermediate DSS files
# ------------------------------------------------------------------------------
print("Step 2: Building intermediate DSS per module ...")
print("-" * 72)

module_dss_paths   = OrderedDict()   # label -> Path to intermediate DSS
module_modified    = {}              # label -> set of (B,C) keys modified
module_not_in_base = []              # records of (B,C) not found in baseline
module_partial     = []              # records of (B,C) that cover part of the window

for label, csvs in available_modules.items():
    t0 = time.time()
    if label in column_gaps:
        print(f"  [SKIP] {label}: CSVs lack columns (--allow-missing)")
        continue

    # -- Read and combine the module's CSVs -----------------------------------
    frames = []
    for f in csvs:
        df = pd.read_csv(f)
        df.columns = [c.strip() for c in df.columns]
        frames.append(df.assign(_file=f.name))
    csv_df = pd.concat(frames, ignore_index=True)

    csv_df["PARTB"] = csv_df["Part B"].map(excel_to_part)
    csv_df["PARTC"] = csv_df["Part C"].map(excel_to_part)
    csv_df["DATE"]  = [ym_to_eom(y, m) for y, m in zip(csv_df["Year"], csv_df["Month"])]
    csv_df["Value"] = pd.to_numeric(csv_df["Value"], errors="coerce")

    # Two rows for one month would leave the DSS with whichever was written last.
    dup = csv_df[csv_df.duplicated(["PARTB", "PARTC", "DATE"], keep=False)]
    if not dup.empty:
        files = dup.groupby(["PARTB", "PARTC"])["_file"].unique().head(5)
        raise SystemExit(f"{label}: {dup.groupby(['PARTB', 'PARTC']).ngroups} SV(s) have more "
                         f"than one row for a month, e.g. "
                         + "; ".join(f"{b}/{c} in {sorted(fs)}" for (b, c), fs in files.items()))

    override_dict = {}
    for (partb, partc), g in csv_df.groupby(["PARTB", "PARTC"]):
        s = pd.Series(g["Value"].values, index=pd.DatetimeIndex(g["DATE"]))
        s = s.sort_index().dropna()
        if len(s) > 0:
            override_dict[(partb, partc)] = s

    # -- Intermediate DSS ---------------------------------------------------
    int_dss = OUTPUT_DIR / f"{label}__{SET_TAG}.dss"
    if int_dss.exists():
        int_dss.unlink()
    for ext in [".dsd", ".dsk", ".dsc"]:
        companion = int_dss.with_suffix(ext)
        if companion.exists():
            companion.unlink()

    n_written   = 0
    n_not_found = 0
    mod_keys_modified = set()
    missing_parts = []

    with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as dss_in, \
         dss_io.open_dss(_dss_str(int_dss), version=6, catalog_flag=False, use_junction=False,
                         create=True) as dss_out:

        for part_key in sorted(override_dict):
            if part_key not in baseline_bucket:
                missing_parts.append(part_key)
                n_not_found += 1
                continue

            partb, partc = part_key
            overrides = override_dict[part_key]
            # Clip to overwrite window
            overrides = overrides.loc[
                (overrides.index >= OVERWRITE_START) & (overrides.index <= OVERWRITE_END)
            ]
            if overrides.empty:
                continue
            if len(overrides) < WINDOW_MONTHS:
                module_partial.append({
                    "Part B": partb, "Part C": partc, "Module": label,
                    "First": overrides.index[0].strftime("%Y-%m"),
                    "Last": overrides.index[-1].strftime("%Y-%m"),
                    "Months": len(overrides), "Window_Months": WINDOW_MONTHS,
                })

            override_index  = overrides.index
            override_values = overrides.values.astype(float)

            for pathname in baseline_bucket[part_key]:
                ts = dss_in.read_ts(pathname, trim_missing=False)
                eom_idx = dss_eom(ts.pytimes)
                eom_pd  = pd.DatetimeIndex(eom_idx)

                locs  = eom_pd.get_indexer(override_index)
                valid = locs >= 0

                ts_vals = np.array(ts.values, dtype=float).copy()

                if np.any(valid):
                    ts_vals[locs[valid]] = override_values[valid]

                tsc = TimeSeriesContainer()
                tsc.pathname      = pathname
                tsc.startDateTime = ts.pytimes[0].strftime("%d%b%Y %H:%M")
                tsc.numberValues  = len(ts_vals)
                tsc.units         = ts.units
                tsc.type          = ts.type
                tsc.interval      = ts.interval
                tsc.values        = ts_vals

                safe_write_ts(dss_out, pathname, tsc)
                n_written += 1

            mod_keys_modified.add(part_key)

    module_dss_paths[label] = int_dss
    module_modified[label]  = mod_keys_modified

    for pk in missing_parts:
        module_not_in_base.append({
            "Part B": pk[0], "Part C": pk[1], "Module": label,
        })

    nf_tag = f"  ({n_not_found} not in baseline)" if n_not_found else ""
    print(f"  {label:40s}  {n_written:>5} paths  |  "
          f"{len(mod_keys_modified):>4} (B,C) modified  ({time.time()-t0:.1f}s){nf_tag}")

print("-" * 72)
print()

# One SV from two modules would leave the DSS with whichever module is layered last.
_source_of = {}
_clashes = []
for label, keys in module_modified.items():
    for k in sorted(keys):
        if k in _source_of:
            _clashes.append(f"{k[0]}/{k[1]} ({_source_of[k]}, {label})")
        _source_of.setdefault(k, label)
if _clashes:
    raise SystemExit(f"{len(_clashes)} SV(s) come from more than one module, e.g. "
                     + "; ".join(_clashes[:5]))


# ------------------------------------------------------------------------------
# STEP 2b - Auto-fill Constant/Rept SVs from the baseline's last complete water year
# ------------------------------------------------------------------------------
print("Step 2b: Auto-filling Constant/Rept SVs ...")

# Read inventory early to identify Constant/Rept keys
inventory_df = read_master_inventory()
print(f"  Inventory rows loaded: {len(inventory_df):,}")

# Category -> module label mapping
inv_category_map = {}
for label, (_rel, inv_cat) in MODULE_CONFIG.items():
    inv_category_map[inv_cat] = label

# Identify Constant/Rept SVs that belong to a configured module category
const_rept_svs = inventory_df[
    (inventory_df["Constant_Rept"] == True)
    & (~inventory_df["Missing"])
    & (inventory_df["Used_in_DCR"])
    & (inventory_df["Input_Category"].isin(inv_category_map.keys()))
].copy()
const_rept_keys = set(zip(const_rept_svs["Part_B"], const_rept_svs["Part_C"]))

# Also include Constant/Rept SVs from categories WITHOUT dedicated modules
const_rept_other = inventory_df[
    (inventory_df["Constant_Rept"] == True)
    & (~inventory_df["Missing"])
    & (inventory_df["Used_in_DCR"])
    & (~inventory_df["Input_Category"].isin(inv_category_map.keys()))
].copy()
const_rept_keys |= set(zip(const_rept_other["Part_B"], const_rept_other["Part_C"]))

# Remove any that were already handled by module CSVs
already_from_csv = set()
for keys in module_modified.values():
    already_from_csv |= keys
const_rept_to_fill = const_rept_keys - already_from_csv

const_rept_dss = OUTPUT_DIR / f"_constant_rept__{SET_TAG}.dss"
if const_rept_dss.exists():
    const_rept_dss.unlink()
for ext in [".dsd", ".dsk", ".dsc"]:
    companion = const_rept_dss.with_suffix(ext)
    if companion.exists():
        companion.unlink()

n_const_written = 0
const_rept_filled = set()

if const_rept_to_fill:
    with dss_io.open_dss(BASELINE_DSS, version=6, catalog_flag=True, use_junction=False) as dss_in, \
         dss_io.open_dss(_dss_str(const_rept_dss), version=6, catalog_flag=False, use_junction=False,
                         create=True) as dss_out:

        for pk in sorted(const_rept_to_fill):
            overrides = build_constant_rept_overrides(
                dss_in, baseline_bucket, pk, OVERWRITE_START, OVERWRITE_END
            )
            for pathname, vals in overrides.items():
                ts = dss_in.read_ts(pathname, trim_missing=False)
                tsc = TimeSeriesContainer()
                tsc.pathname      = pathname
                tsc.startDateTime = ts.pytimes[0].strftime("%d%b%Y %H:%M")
                tsc.numberValues  = len(vals)
                tsc.units         = ts.units
                tsc.type          = ts.type
                tsc.interval      = ts.interval
                tsc.values        = vals
                safe_write_ts(dss_out, pathname, tsc)
                n_const_written += 1
            if overrides:
                const_rept_filled.add(pk)

    module_dss_paths["_constant_rept"] = const_rept_dss
    module_modified["_constant_rept"]  = const_rept_filled

print(f"  Constant/Rept SVs to auto-fill:  {len(const_rept_to_fill):,}")
print(f"  Successfully written:            {n_const_written:,} paths ({len(const_rept_filled)} B,C)")
print(f"  Already provided by module CSVs: {len(const_rept_keys & already_from_csv):,}")
print()


# ------------------------------------------------------------------------------
# STEP 3 - Copy CSVs into compiled_input_files/<module>/
# ------------------------------------------------------------------------------
# Every check has passed, so the copies of an earlier compile can be replaced
print("Step 3: Copying source CSVs into compiled_input_files/ ...")
remove_tree(COMPILED_CSV)
COMPILED_CSV.mkdir(parents=True)
for label, csvs in available_modules.items():
    dest_dir = COMPILED_CSV / label
    dest_dir.mkdir(parents=True, exist_ok=True)
    for csv_path in csvs:
        shutil.copy2(csv_path, dest_dir / csv_path.name)
    print(f"  {label:40s}  -> {len(csvs)} file(s) copied")
print()


# ------------------------------------------------------------------------------
# STEP 4 - Compile final DSS from intermediate DSS files
# ------------------------------------------------------------------------------
print(f"Step 4: Compiling final {OUTPUT_DSS.name} ...")
t_start = time.time()

# Start from a copy of the baseline
if OUTPUT_DSS.exists():
    OUTPUT_DSS.unlink()
for ext in [".dsd", ".dsk", ".dsc"]:
    companion = OUTPUT_DSS.with_suffix(ext)
    if companion.exists():
        companion.unlink()

shutil.copy2(BASELINE_DSS, OUTPUT_DSS)
for ext in [".dsd", ".dsk", ".dsc"]:
    src = BASELINE_DSS.with_suffix(ext)
    if src.exists():
        shutil.copy2(src, OUTPUT_DSS.with_suffix(ext))

# Layer each intermediate DSS onto the output
modified_records  = []
all_modified_keys = set()

for label, int_dss in module_dss_paths.items():
    with dss_io.open_dss(_dss_str(int_dss), version=6, catalog_flag=True, use_junction=False) as dss_mod, \
         dss_io.open_dss(_dss_str(OUTPUT_DSS), version=6, catalog_flag=False, use_junction=False) as dss_out:

        mod_paths = dss_mod.getPathnameList(DSS_PATTERN)
        for mp in mod_paths:
            mk = path_key(mp)
            try:
                ts = dss_mod.read_ts(mp, trim_missing=False)
            except Exception as e:
                print(f"    WARNING: Could not read {mp} from {label}: {e}")
                continue

            tsc = TimeSeriesContainer()
            tsc.pathname      = mp
            tsc.startDateTime = ts.pytimes[0].strftime("%d%b%Y %H:%M")
            tsc.numberValues  = len(ts.values)
            tsc.units         = ts.units
            tsc.type          = ts.type
            tsc.interval      = ts.interval
            tsc.values        = np.array(ts.values, dtype=float)

            safe_write_ts(dss_out, mp, tsc)

            modified_records.append({
                "Part B": mk[0], "Part C": mk[1],
                "Module": label, "Pathname": mp,
            })
            all_modified_keys.add(mk)

print(f"  Final DSS built in {time.time()-t_start:.1f}s")
print(f"  Total paths written from modules: {len(modified_records):,}")
print()


# ------------------------------------------------------------------------------
# STEP 5 - Inventory cross-reference (flag-aware)
# ------------------------------------------------------------------------------
print("Step 5: Cross-referencing against master inventory ...")

# -- Classify inventory SVs by flags ------------------------------------------
# Skipped: Missing=T
inv_skipped_missing = inventory_df[inventory_df["Missing"] == True].copy()
skipped_missing_keys = set(zip(inv_skipped_missing["Part_B"], inv_skipped_missing["Part_C"]))

# Skipped: Used_in_DCR=F (and not already Missing)
inv_skipped_not_dcr = inventory_df[
    (~inventory_df["Missing"]) & (~inventory_df["Used_in_DCR"])
].copy()
skipped_not_dcr_keys = set(zip(inv_skipped_not_dcr["Part_B"], inv_skipped_not_dcr["Part_C"]))

# Constant/Rept (filled in Step 2b)
inv_const_rept_all = inventory_df[
    (inventory_df["Constant_Rept"] == True)
    & (~inventory_df["Missing"])
    & (inventory_df["Used_in_DCR"])
].copy()
const_rept_all_keys = set(zip(inv_const_rept_all["Part_B"], inv_const_rept_all["Part_C"]))

# Active SVs: not missing, used in DCR, not Constant/Rept, in a module's category or in one
# without a module
active_svs = inventory_df[
    (~inventory_df["Missing"])
    & (inventory_df["Used_in_DCR"])
    & (~inventory_df["Constant_Rept"])
    & (inventory_df["Input_Category"].isin(
        set(inv_category_map.keys()) | CATEGORIES_WITHOUT_VALIDATION
    ))
].copy()
active_svs["Module"] = active_svs["Input_Category"].map(inv_category_map).fillna("(no module)")

# Expected from CSV modules only (not constant/rept, not skipped categories)
expected_svs = active_svs[
    active_svs["Input_Category"].isin(inv_category_map.keys())
].copy()
expected_keys = set(zip(expected_svs["Part_B"], expected_svs["Part_C"]))

# Actually modified (B,C) across all modules (includes constant_rept auto-fill)
actual_keys = all_modified_keys

# -- Inventory diagnostic sets ------------------------------------------------
inv_expected_modified = expected_keys & actual_keys
inv_expected_missing  = expected_keys - actual_keys
inv_unexpected        = actual_keys - expected_keys - const_rept_all_keys  # don't flag const/rept as unexpected

print(f"  Total inventory SVs:                  {len(inventory_df):,}")
print(f"  Skipped (Missing=T):                  {len(skipped_missing_keys):,}")
print(f"  Skipped (Used_in_DCR=F):              {len(skipped_not_dcr_keys):,}")
print(f"  Constant/Rept (auto-filled):          {len(const_rept_filled):,}")
print(f"  Expected from CSV modules:            {len(expected_keys):,}")
print(f"  Actually modified (Part B,C):          {len(actual_keys):,}")
print(f"  Expected & modified:                   {len(inv_expected_modified):,}")
print(f"  Expected but MISSING:                  {len(inv_expected_missing):,}")
print(f"  Modified but NOT in inventory:         {len(inv_unexpected):,}")
print()


# ------------------------------------------------------------------------------
# STEP 6 - Write all diagnostic CSVs
# ------------------------------------------------------------------------------
print("Step 6: Writing diagnostics ...")

# -- paths_modified.csv -------------------------------------------------------
modified_df = pd.DataFrame(modified_records)
if not modified_df.empty:
    modified_df = modified_df.sort_values(["Module", "Part B", "Part C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "paths_modified.csv"
modified_df.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(modified_df):>6,} records")

# -- paths_unchanged.csv -----------------------------------------------------
unchanged_keys = baseline_keys - all_modified_keys
unchanged_records = []
for k in sorted(unchanged_keys):
    for p in baseline_bucket[k]:
        unchanged_records.append({"Part B": k[0], "Part C": k[1], "Pathname": p})
unchanged_df = pd.DataFrame(unchanged_records)
if not unchanged_df.empty:
    unchanged_df = unchanged_df.sort_values(["Part B", "Part C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "paths_unchanged.csv"
unchanged_df.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(unchanged_df):>6,} records")

# -- paths_not_in_baseline.csv -----------------------------------------------
nib_df = pd.DataFrame(module_not_in_base)
if not nib_df.empty:
    nib_df = nib_df.sort_values(["Module", "Part B", "Part C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "paths_not_in_baseline.csv"
nib_df.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(nib_df):>6,} records")

# -- paths_partial_window.csv ------------------------------------------------
part_df = pd.DataFrame(module_partial, columns=["Part B", "Part C", "Module", "First", "Last",
                                                "Months", "Window_Months"])
part_df = part_df.sort_values(["Module", "Part B", "Part C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "paths_partial_window.csv"
part_df.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(part_df):>6,} records")
if not part_df.empty:
    print(f"    keep the baseline outside their months: "
          f"{part_df.groupby('Module').size().to_dict()}")

# -- inventory_expected_modified.csv ------------------------------------------
inv_mod_rows = expected_svs[
    expected_svs.apply(lambda r: (r["Part_B"], r["Part_C"]) in inv_expected_modified, axis=1)
].copy()
inv_mod_rows = inv_mod_rows.sort_values(["Module", "Part_B", "Part_C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "inventory_expected_modified.csv"
inv_mod_rows.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_mod_rows):>6,} records")

# -- inventory_expected_missing.csv -------------------------------------------
inv_miss_rows = expected_svs[
    expected_svs.apply(lambda r: (r["Part_B"], r["Part_C"]) in inv_expected_missing, axis=1)
].copy()
inv_miss_rows = inv_miss_rows.sort_values(["Module", "Part_B", "Part_C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "inventory_expected_missing.csv"
inv_miss_rows.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_miss_rows):>6,} records")

# -- inventory_constant_rept.csv ----------------------------------------------
inv_cr_rows = inv_const_rept_all.copy()
inv_cr_rows["Auto_Filled"] = inv_cr_rows.apply(
    lambda r: (r["Part_B"], r["Part_C"]) in const_rept_filled, axis=1
)
inv_cr_rows["From_CSV"] = inv_cr_rows.apply(
    lambda r: (r["Part_B"], r["Part_C"]) in already_from_csv, axis=1
)
inv_cr_rows = inv_cr_rows.sort_values(["Input_Category", "Part_B", "Part_C"]).reset_index(drop=True)
fp = OUTPUT_DIR / "inventory_constant_rept.csv"
inv_cr_rows.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_cr_rows):>6,} records")

# -- inventory_skipped_missing.csv --------------------------------------------
fp = OUTPUT_DIR / "inventory_skipped_missing.csv"
inv_skipped_missing.sort_values(["Input_Category", "Part_B", "Part_C"]).reset_index(drop=True).to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_skipped_missing):>6,} records")

# -- inventory_skipped_not_in_dcr.csv -----------------------------------------
fp = OUTPUT_DIR / "inventory_skipped_not_in_dcr.csv"
inv_skipped_not_dcr.sort_values(["Input_Category", "Part_B", "Part_C"]).reset_index(drop=True).to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_skipped_not_dcr):>6,} records")

# -- inventory_unexpected.csv -------------------------------------------------
inv_unexp_rows = []
for mk in sorted(inv_unexpected):
    mods = [r["Module"] for r in modified_records
            if (r["Part B"], r["Part C"]) == mk]
    inv_unexp_rows.append({
        "Part_B": mk[0], "Part_C": mk[1],
        "Module": mods[0] if mods else "unknown",
    })
inv_unexp_df = pd.DataFrame(inv_unexp_rows)
fp = OUTPUT_DIR / "inventory_unexpected.csv"
inv_unexp_df.to_csv(fp, index=False)
print(f"  {fp.name:45s}  {len(inv_unexp_df):>6,} records")


# ------------------------------------------------------------------------------
# STEP 7 - Compilation summary
# ------------------------------------------------------------------------------
n_mod_unique  = len(all_modified_keys)
n_unch_unique = len(unchanged_keys)
n_nib_unique  = len(set((r["Part B"], r["Part C"]) for r in module_not_in_base)) if module_not_in_base else 0

lines = [
    "=" * 65,
    f"  {SET_LABEL} Historical Validation - Compilation Summary",
    "=" * 65,
    "",
    f"  Baseline DSS:  {BASELINE_DSS.name}",
    f"  Output DSS:    {OUTPUT_DSS.name}",
    f"  Inventory:     {INVENTORY_XLSX.name}",
    "",
    f"  Baseline monthly paths (total):        {len(baseline_paths):>6,}",
    f"  Baseline unique (Part B, Part C):      {len(baseline_keys):>6,}",
    "",
    "--- Module Contributions ---",
    "",
]

for label in MODULE_CONFIG:
    if label in module_modified:
        n = len(module_modified[label])
        lines.append(f"    {label:40s}  {n:>5} (B,C)")
    else:
        lines.append(f"    {label:40s}  (not found)")

lines += [
    "",
    "--- Path Categories ---",
    "",
    f"    Modified (Part B,C) combinations:    {n_mod_unique:>6,}",
    f"    Modified DSS paths (total):           {len(modified_records):>6,}",
    "",
    f"    Unchanged (Part B,C) combinations:   {n_unch_unique:>6,}",
    f"    Unchanged DSS paths (total):          {len(unchanged_records):>6,}",
    "",
    f"    Not in baseline (Part B,C):          {n_nib_unique:>6,}",
    "",
    "--- Inventory Flags ---",
    "",
    f"    Total inventory SVs:                 {len(inventory_df):>6,}",
    f"    Skipped - Missing=T:                 {len(skipped_missing_keys):>6,}",
    f"    Skipped - Used_in_DCR=F:             {len(skipped_not_dcr_keys):>6,}",
    f"    Constant/Rept (total):               {len(const_rept_all_keys):>6,}",
    f"      Auto-filled by script:             {len(const_rept_filled):>6,}",
    f"      Already in module CSVs:            {len(const_rept_keys & already_from_csv):>6,}",
    "",
    "--- Inventory Cross-Reference (active SVs) ---",
    "",
    f"    Expected from CSV modules:           {len(expected_keys):>6,}",
    f"    Expected & successfully modified:     {len(inv_expected_modified):>6,}",
    f"    Expected but MISSING:                {len(inv_expected_missing):>6,}",
    f"    Modified but NOT in inventory:        {len(inv_unexpected):>6,}",
    "",
    "--- Categories Without Validation Modules ---",
    "",
]

for cat in sorted(CATEGORIES_WITHOUT_VALIDATION):
    cnt_active = len(inventory_df[
        (inventory_df["Input_Category"] == cat)
        & (~inventory_df["Missing"])
        & (inventory_df["Used_in_DCR"])
        & (~inventory_df["Constant_Rept"])
    ])
    cnt_cr = len(inventory_df[
        (inventory_df["Input_Category"] == cat)
        & (inventory_df["Constant_Rept"] == True)
        & (~inventory_df["Missing"])
        & (inventory_df["Used_in_DCR"])
    ])
    cnt_total = len(inventory_df[inventory_df["Input_Category"] == cat])
    lines.append(f"    {cat:40s}  {cnt_total:>5} total  ({cnt_cr} const/rept, {cnt_active} other)")

lines += [
    "",
    "--- Source CSV Modification Dates ---",
    "",
]
for label, mtimes in module_csv_mtimes.items():
    lines.append(f"    {label}")
    for csv_name, mtime_str in sorted(mtimes.items()):
        lines.append(f"      {csv_name:50s}  {mtime_str}")
    lines.append("")

lines += [
    "--- Modules Skipped (no data CSVs, or CSVs lacking columns; --allow-missing) ---",
    "",
]
if missing_modules or column_gaps:
    for m in missing_modules:
        lines.append(f"    {m}")
    for m, gaps in column_gaps.items():
        lines.append(f"    {m}: " + "; ".join(f"{n} lacks {cols}" for n, cols in gaps.items()))
else:
    lines.append("    (none)")

lines += ["", "=" * 65]

summary_path = OUTPUT_DIR / "compilation_summary.txt"
summary_path.write_text("\n".join(lines), encoding="utf-8")

print(f"\n  {summary_path.name}")
print()
for line in lines:
    print(line)

print(f"\nDone.  Output: {OUTPUT_DSS}")

# ------------------------------------------------------------------------------
# STEP 8 - Compute modification statistics & generate report
# ------------------------------------------------------------------------------
print()
print("Step 8: Computing modification statistics ...")
t_stats = time.time()
n_stats, _cached = compute_modification_statistics(all_modified_keys, baseline_bucket)
stats_csv = OUTPUT_DIR / "modification_statistics.csv"
print(f"  {stats_csv.name:45s}  {n_stats:>6,} paths  ({time.time()-t_stats:.1f}s)")

print("  Generating summary report & figures ...")
generate_stats_report(stats_csv, cached_series=_cached)

print(f"\nAll steps complete.  Outputs in: {OUTPUT_DIR}")
