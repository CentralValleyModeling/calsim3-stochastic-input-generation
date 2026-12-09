"""
PGE Water-Year Allocation Ratio (PGE_WY_ALLOCATION_SV)
======================================================
PGE_WY_ALLOCATION_SV/RATIO from the water-year total of the rim-inflow SV FOLSM_INFLOW (TAF), by
the threshold table of PGE_WY_ALLOCATION_SV-Reconstruction.xlsx. The ratio of water year WY
applies from May of calendar year WY through April of WY+1.

Thresholds (reference/PGE_WY_ALLOCATION_config.json):

    annual flow (TAF)   ratio
    <= 488.24           0.4
    <= 800.72           0.6
    <= 957.08           0.8
    <= 1146.02          0.9
    > 1146.02           1.0

Oct 1921 - Apr 1922 take the WY1921 ratio. A series that holds no month of WY1921 (every
Product B chunk, and a single series whose model run starts with WY1922) takes its WY1922 ratio
in its place.

Inputs
------
- reference/PGE_WY_ALLOCATION_config.json: thresholds, default ratio, allocation start month
- Historical_Unsplit, Product A: FOLSM_INFLOW rows of the set's calsim_qmap_validation_TS.csv
  (utils.paths.get_rim_inflow_outputs)
- Product B: FOLSM_INFLOW_qmo_n01.csv ... _n10.csv (qmap_postAdj;
  utils.paths.get_rim_inflow_outputs)
- <base>/CalSim3/__calsim_sv_default__.dss: PGE_WY_ALLOCATION_SV/RATIO, the baseline of the
  Historical_Unsplit and Product A figures

Outputs
-------
Under <generated>/mod_other/upper_watershed/output/:
- _historical_unsplit_validation/_pge_wy_allocation_historicalUnsplit_1922_2018.csv
- _product_a_validation/_pge_wy_allocation_productA_1922_2018.csv
- _4_pge_wy_allocation/<historical_unsplit|product_a>/PGE_WY_ALLOCATION_SV.png: TS+CDF vs the
  baseline, WY1922-2018
- _product_b_final/_pge_wy_allocation_productB_n01.csv ... _n10.csv

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.csv_io, utils.dss_io, utils.validation_plots, utils.wgen_calendar; pydsstools,
matplotlib

Usage
-----
    python mod_other/upper_watershed/_4_pge_wy_allocation.py --product historical
    python mod_other/upper_watershed/_4_pge_wy_allocation.py --product A
    python mod_other/upper_watershed/_4_pge_wy_allocation.py --product B
"""

from __future__ import annotations

import sys
import json
from pathlib import Path

import pandas as pd

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import dss_io
from utils.csv_io import write_delivery_csv
from utils.validation_plots import Series, plot_ts_cdf
from utils.wgen_calendar import LABEL_MONTHS, N_CHUNKS, water_year, write_chunk_csvs, wy_months
from utils.paths import (BASELINE_LABEL, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir, get_module_generated_dir,
                         get_rim_inflow_outputs)

# ------------------------------------------------------------------------------
# Configuration
# ------------------------------------------------------------------------------
RUN_DIR = Path(__file__).resolve().parent

# Delivered water years of the single series
START_WY, END_WY = DELIVERY_WY

# Input paths (relative to this script)
REFERENCE_DIR = RUN_DIR / "reference"
CONFIG_JSON = REFERENCE_DIR / "PGE_WY_ALLOCATION_config.json"

# RimInflow files
RIM_INFLOW_PRODUCT_B_DIR = get_rim_inflow_outputs("B")["dir"]

# Output directories
_GEN_DIR = get_module_generated_dir("mod_other/upper_watershed")
OUTPUT_B_DIR = _GEN_DIR / "output" / "_product_b_final"
FIGURE_DIR = _GEN_DIR / "output" / "_4_pge_wy_allocation"
DSS_FILE = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"


# ------------------------------------------------------------------------------
# Helper functions
# ------------------------------------------------------------------------------
def load_config(config_path: Path) -> dict:
    """Load the thresholds, default ratio and allocation start month from the JSON config."""
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_thresholds(annual_flow: float, thresholds: list[dict], default: float) -> float:
    """The ratio of the first threshold that ``annual_flow`` (TAF) does not exceed, else
    ``default``; ``thresholds`` hold annual_flow_taf_le and ratio, in ascending order."""
    for t in thresholds:
        if annual_flow <= t["annual_flow_taf_le"]:
            return t["ratio"]
    return default


def annual_flow_to_wy_ratio(
    df_monthly: pd.DataFrame,
    flow_col: str,
    thresholds: list[dict],
    default_ratio: float,
) -> pd.DataFrame:
    """The water-year sums of ``flow_col`` (monthly TAF, beside Year and Month) and their ratios
    (:func:`apply_thresholds`), as columns WY, Annual_Flow_TAF, Ratio."""
    df = df_monthly.copy()
    df["WY"] = water_year(df["Year"], df["Month"])
    annual = df.groupby("WY")[flow_col].sum().reset_index()
    annual.columns = ["WY", "Annual_Flow_TAF"]
    annual["Ratio"] = annual["Annual_Flow_TAF"].apply(
        lambda x: apply_thresholds(x, thresholds, default_ratio)
    )
    return annual


def spread_ratio_to_monthly(
    wy_ratios: pd.DataFrame,
    months: pd.DataFrame,
    alloc_start_month: int = 5,
    default_ratio: float = 1.0,
) -> pd.DataFrame:
    """The monthly PGE_WY_ALLOCATION_SV (Part B, Part C, Year, Month, Value) of ``months`` (Year
    and Month in order, utils.wgen_calendar.wy_months or LABEL_MONTHS): a month takes the ratio
    of WY = its calendar year from ``alloc_start_month`` on, of the year before until then, and
    ``default_ratio`` for a WY missing from ``wy_ratios`` (WY, Ratio)."""
    ratio_lookup = dict(zip(wy_ratios["WY"].astype(int), wy_ratios["Ratio"]))
    year = months["Year"].astype(int).to_numpy()
    month = months["Month"].astype(int).to_numpy()
    alloc_wy = [y if m >= alloc_start_month else y - 1 for y, m in zip(year, month)]
    return pd.DataFrame({
        "Part B": "PGE_WY_ALLOCATION_SV",
        "Part C": "RATIO",
        "Year": year,
        "Month": month,
        "Value": [ratio_lookup.get(w, default_ratio) for w in alloc_wy],
    })


# ------------------------------------------------------------------------------
# Historical_Unsplit and Product A
# ------------------------------------------------------------------------------
def run_single(config: dict, product: str) -> Path:
    """Generate PGE_WY_ALLOCATION_SV for Historical_Unsplit or Product A using the set's
    FOLSM_INFLOW from QMap."""
    name = CLIMATE_SETS[product]["name"]
    print("\n" + "=" * 60)
    print(f"{name}: PGE_WY_ALLOCATION_SV")
    print("=" * 60)

    df_all = pd.read_csv(get_rim_inflow_outputs(product)["ts"])
    df_fols = (
        df_all[df_all["CalSim"] == "FOLSM_INFLOW"][["Year", "Month", "qmap_postAdj"]]
        .rename(columns={"qmap_postAdj": "FOLSM_INFLOW_TAF"})
        .copy()
    )
    print(f"  Loaded FOLSM_INFLOW ({name}): {len(df_fols)} monthly records")

    thresholds = config["thresholds"]
    default_ratio = config["default_ratio"]
    wy_ratios = annual_flow_to_wy_ratio(df_fols, "FOLSM_INFLOW_TAF", thresholds, default_ratio)

    wy_ratios_study = wy_ratios[
        (wy_ratios["WY"] >= START_WY) & (wy_ratios["WY"] <= END_WY)
    ].copy()

    # The WY before the first gives Oct-Apr of the first; a model run without it takes the
    # first WY's ratio in its place, as a Product B chunk does
    wy_before = wy_ratios[wy_ratios["WY"] == START_WY - 1]
    if wy_before.empty:
        wy_before = wy_ratios[wy_ratios["WY"] == START_WY].assign(WY=START_WY - 1)
    wy_ratios_full = pd.concat([wy_before, wy_ratios_study], ignore_index=True)

    n_dry = len(wy_ratios_study[wy_ratios_study["Ratio"] < 1.0])
    print(f"  WYs with allocation < 1.0: {n_dry}/{len(wy_ratios_study)}")

    df_out = spread_ratio_to_monthly(
        wy_ratios_full,
        wy_months(START_WY, END_WY),
        alloc_start_month=config["allocation_start_month"],
        default_ratio=default_ratio,
    )

    out_path = write_delivery_csv(df_out, delivery_dir(_GEN_DIR / "output", product),
                                  "_pge_wy_allocation", product)
    print(f"  Wrote: {out_path.name} ({len(df_out)} rows)")
    print(f"  Wrote: {plot_single_validation(df_out, product)}")

    return out_path


def plot_single_validation(df_out: pd.DataFrame, product: str) -> Path:
    """Draw the set's monthly ratio against the baseline's over utils.paths.DELIVERY_WY
    (utils.validation_plots.plot_ts_cdf) in <FIGURE_DIR>/<slug>/PGE_WY_ALLOCATION_SV.png."""
    key = ("PGE_WY_ALLOCATION_SV", "RATIO")
    dates = (pd.to_datetime(dict(year=df_out["Year"], month=df_out["Month"], day=1))
             + pd.offsets.MonthEnd(0))
    with dss_io.open_dss(DSS_FILE) as dss:
        base = dss_io.read_monthly_series(dss, {key}, dates.min(), dates.max())
    if key not in base:
        raise KeyError(f"{'/'.join(key)} not found in {DSS_FILE}")
    out = FIGURE_DIR / CLIMATE_SETS[product]["slug"] / f"{key[0]}.png"
    plot_ts_cdf(
        series=[
            Series(BASELINE_LABEL, dates, base[key].reindex(dates).to_numpy(dtype=float)),
            Series(CLIMATE_SETS[product]["label"], dates, df_out["Value"].to_numpy(dtype=float)),
        ],
        title=key[0],
        unit="Ratio",
        compute_metrics_from=0,
        out_path=out,
    )
    return out


# ------------------------------------------------------------------------------
# Product B
# ------------------------------------------------------------------------------
def read_folsm_product_b(chunk: int) -> pd.DataFrame:
    """Year, Month and FOLSM_INFLOW_TAF of Product B chunk ``chunk`` (1-10), from the rim-inflow
    file FOLSM_INFLOW_qmo_nXX.csv."""
    fname = f"FOLSM_INFLOW_qmo_n{chunk:02d}.csv"
    fpath = RIM_INFLOW_PRODUCT_B_DIR / fname
    if not fpath.exists():
        raise FileNotFoundError(f"Product B FOLSM_INFLOW not found: {fpath}")

    df = pd.read_csv(fpath)
    return df[["Year", "Month", "qmap_postAdj"]].rename(
        columns={"qmap_postAdj": "FOLSM_INFLOW_TAF"}
    )


def run_product_b(config: dict) -> list[Path]:
    """Generate PGE_WY_ALLOCATION_SV for each Product B chunk from its FOLSM_INFLOW, with the
    thresholds of the single series."""
    print("\n" + "=" * 60)
    print("Product B: PGE_WY_ALLOCATION_SV")
    print("=" * 60)

    thresholds = config["thresholds"]
    default_ratio = config["default_ratio"]
    alloc_month = config["allocation_start_month"]

    chunks = []
    for chunk in range(1, N_CHUNKS + 1):
        tag = f"n{chunk:02d}"
        print(f"\n  --- Chunk {tag} ---")

        df_folsm = read_folsm_product_b(chunk)
        print(f"  Loaded FOLSM_INFLOW: {len(df_folsm)} rows, "
              f"Year {df_folsm['Year'].min()}-{df_folsm['Year'].max()}")

        wy_ratios = annual_flow_to_wy_ratio(
            df_folsm, "FOLSM_INFLOW_TAF", thresholds, default_ratio
        )

        # Oct 1921 - Apr 1922 take the WY1921 ratio; the chunk holds no month of WY1921, so
        # the WY1922 ratio stands in
        first_wy = int(wy_ratios["WY"].min())
        wy_before = wy_ratios[wy_ratios["WY"] == first_wy].copy()
        wy_before["WY"] = first_wy - 1
        wy_ratios = pd.concat([wy_before, wy_ratios], ignore_index=True)

        n_dry = len(wy_ratios[wy_ratios["Ratio"] < 1.0])
        n_total = len(wy_ratios)
        print(f"  WYs: {n_total}, dry (ratio < 1.0): {n_dry}")

        # Output period: the chunk's label months, Oct 1921 - Sep 2021
        df_out = spread_ratio_to_monthly(
            wy_ratios,
            LABEL_MONTHS,
            alloc_start_month=alloc_month,
            default_ratio=default_ratio,
        )
        chunks.append(df_out.assign(chunk=chunk))

    output_paths = write_chunk_csvs(pd.concat(chunks, ignore_index=True), OUTPUT_B_DIR,
                                    "_pge_wy_allocation_productB")
    print(f"  Wrote: {len(output_paths)} chunk files to {OUTPUT_B_DIR}")
    return output_paths


# ------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------
def main():
    import argparse
    ap = argparse.ArgumentParser(
        description="PGE_WY_ALLOCATION_SV reconstruction from FOLSM_INFLOW thresholds.")
    ap.add_argument("--product", choices=list(CLIMATE_SETS), required=True,
                    help='Climate set: historical (Historical_Unsplit) or A (WY1922-2018), '
                         'or B (stochastic 1000-yr chunks).')
    args = ap.parse_args()

    print("PGE_WY_ALLOCATION_SV Reconstruction")
    print("=" * 60)

    # Load config
    config = load_config(CONFIG_JSON)
    print(f"Config loaded: {CONFIG_JSON.name}")
    thresholds = config["thresholds"]
    print(f"  Thresholds: {[(t['annual_flow_taf_le'], t['ratio']) for t in thresholds]}")
    print(f"  Default ratio: {config['default_ratio']}")
    print(f"  Allocation start month: {config['allocation_start_month']}")

    if args.product == "B":
        run_product_b(config)
    else:
        run_single(config, args.product)

    print("\n" + "=" * 60)
    print("Done.")


if __name__ == "__main__":
    main()
