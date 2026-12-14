#!/usr/bin/env python3
"""
Reservoir Storage-Level Index Curve Generator
=============================================
Monthly storage-level index curves (TAF) of a climate set from schedule tables: a repeating
12-month schedule, or a value by the water year type (W/AN/BN/D/C) of the Sacramento or San
Joaquin index, mapped by water year or calendar year per series (--yr-type-map overrides). A
month without a year type among the first three of a series takes the CalSim 3 baseline value;
any other gap stops the run.

Every run also rebuilds the curves on the CalSim 3 year types and compares them with the
baseline.

Inputs
------
- reference/reservoir_schedule_monthly.csv: partb, partc, month_wy, target_storage_taf, pattern
- reference/reservoir_schedule_wyt.csv: partb, partc, year_type, target_storage_taf,
  year_type_basis, basin_wyt
- <base>/CalSim3/__calsim_sv_default__.dss: baseline series of each schedule SV
- mod_hydrology/water_year_types/reference/_Historical_SacWYT.csv, _Historical_SJWYT.csv
- <generated>/mod_hydrology/water_year_types/output/_1_calc_WYTs/<set name>/: _SacWYT.csv and
  _SJWYT.csv, or _SacWYT_n01.csv ... _n10.csv and _SJWYT_n01.csv ... _n10.csv for Product_B

Outputs
-------
Under <generated>/mod_reservoir/storage_curves/output/:
- _1_wyt_index_curves/storage_curves_actual_vs_reconstructed.csv and
  _1_wyt_index_curves/figures/historical/<Part B>.png (TS+CDF, WY1922-2018): baseline check
- _historical_unsplit_validation/storage_curves_historicalUnsplit_1922_2018.csv,
  _product_a_validation/storage_curves_productA_1922_2018.csv
- _1_wyt_index_curves/figures/<historical_unsplit|product_a>/<Part B>.png: the set vs the
  baseline, WY1922-2018
- _product_b_final/<Part B>_productB_n01.csv ... _n10.csv (--product B)

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.csv_io, utils.dss_io, utils.validation_plots, utils.wgen_calendar; pydsstools

Usage
-----
    python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product historical
    python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product A
    python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product B
    python mod_reservoir/storage_curves/_1_wyt_index_curves.py --product A --yr-type-map wy
"""
# -- IMPORTS ---------------------------------------------------------------
import argparse
import sys
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.csv_io import write_delivery_csv
from utils.paths import BASELINE_LABEL, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir, get_module_generated_dir
from utils import dss_io
from utils.validation_plots import Series, plot_ts_cdf
from utils.wgen_calendar import LABEL_WY, N_CHUNKS, water_year, write_chunk_csvs

# -- CONSTANTS -------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = Path(__file__).resolve().parents[2]
_REF = _SCRIPT_DIR / "reference"
_gen = get_module_generated_dir("mod_reservoir/storage_curves")
BASE_RESULTS_DIR = _gen / "output"
HIST_VALIDATION_DIR = BASE_RESULTS_DIR / "_1_wyt_index_curves"
HIST_PLOT_DIR = HIST_VALIDATION_DIR / "figures" / "historical"
PRODUCT_B_DIR = BASE_RESULTS_DIR / "_product_b_final"

_WYT_HIST_DIR = _REPO_ROOT / "mod_hydrology" / "water_year_types" / "reference"
_WYT_GEN = get_module_generated_dir("mod_hydrology/water_year_types")
_WYT_SET_DIR = _WYT_GEN / "output" / "_1_calc_WYTs"

_MONTH_NUM = {
    "October": 10, "November": 11, "December": 12,
    "January": 1, "February": 2, "March": 3,
    "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9,
}

_BASIN_WYT_FILES = {
    "sac": {"calsim": "_Historical_SacWYT.csv", "single": "_SacWYT.csv", "chunk": "_SacWYT_{ens}.csv"},
    "sj":  {"calsim": "_Historical_SJWYT.csv",  "single": "_SJWYT.csv",  "chunk": "_SJWYT_{ens}.csv"},
}

OUTPUT_PREFIX = "storage_curves"

_DEFAULT_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
#: Month ends read from the DSS file, beyond the record at both ends
DSS_READ_WINDOW = ("1900-01-31", "2100-12-31")


# -- HELPERS ----------------------------------------------------------------

def _make_monthly_index(wy_min: int, wy_max: int) -> pd.DataFrame:
    """date (month ends), WY and month of water years ``wy_min`` to ``wy_max``."""
    start = pd.Timestamp(wy_min - 1, 10, 1) + pd.offsets.MonthEnd(0)
    end = pd.Timestamp(wy_max, 9, 1) + pd.offsets.MonthEnd(0)
    dates = pd.date_range(start=start, end=end, freq="ME")
    out = pd.DataFrame({"date": dates})
    out["WY"] = water_year(out["date"].dt.year, out["date"].dt.month)
    out["month"] = out["date"].dt.month.astype(int)
    return out


# -- SCHEDULE READERS -------------------------------------------------------

def read_monthly_schedule(csv_path: Path) -> pd.DataFrame:
    """reservoir_schedule_monthly.csv as read."""
    return pd.read_csv(csv_path)


def read_wyt_schedule(csv_path: Path) -> pd.DataFrame:
    """reservoir_schedule_wyt.csv as read."""
    return pd.read_csv(csv_path)


def _collect_partbc_specs(monthly_sched: pd.DataFrame, wyt_sched: pd.DataFrame) -> list:
    """(Part B, Part C) of each series of both schedules."""
    specs = []
    for _, row in monthly_sched.drop_duplicates(subset="partb").iterrows():
        specs.append((row["partb"], row["partc"]))
    for _, row in wyt_sched.drop_duplicates(subset="partb").iterrows():
        specs.append((row["partb"], row["partc"]))
    return specs


# -- WYT LOADERS ------------------------------------------------------------

def _read_wyt_csv(path: Path) -> pd.DataFrame:
    """WY and WYT (upper-cased) from the water_year and wyt_label columns of a WYT CSV."""
    df = pd.read_csv(path)
    out = df[["water_year", "wyt_label"]].copy()
    out.columns = ["WY", "WYT"]
    out["WY"] = out["WY"].astype(int)
    out["WYT"] = out["WYT"].str.strip().str.upper()
    return out


def _load_wyt(wyt_dir: Path, basins: set, product: str, ensemble: str = "") -> Dict[str, pd.DataFrame]:
    """WYT tables (WY, WYT) of ``basins`` ('sac', 'sj') from ``wyt_dir``. ``product`` is 'calsim'
    (the CalSim historical classification in water_year_types/reference) or a climate set;
    Product B takes the chunk ``ensemble`` ('n01' ...)."""
    tables = {}
    for basin in sorted(basins):
        info = _BASIN_WYT_FILES[basin]
        if product == "calsim":
            fname = info["calsim"]
        elif product == "B":
            fname = info["chunk"].format(ens=ensemble)
        elif product in CLIMATE_SETS:
            fname = info["single"]
        else:
            raise ValueError(f"Unknown product '{product}'")
        path = wyt_dir / fname
        print(f"    Loading WYT: {path.name} (basin={basin})")
        tables[basin] = _read_wyt_csv(path)
    return tables


# -- CORE: GENERATE TARGET TIME SERIES -------------------------------------

def generate_targets(
    monthly_sched: pd.DataFrame,
    wyt_sched: pd.DataFrame,
    wyt_tables: Dict[str, pd.DataFrame],
    map_wyt_by: str = None,
    wy_range: Tuple[int, int] = None,
) -> pd.DataFrame:
    """Target storage level of every schedule series: Part B, Part C, Year, Month, Value.

    ``wyt_tables`` maps a basin key to its (WY, WYT) table. ``map_wyt_by`` ('cy' or 'wy') maps
    every WYT series by calendar or water year, overriding the year_type_basis of the schedule.
    ``wy_range`` gives the water years of the output, by default the span of the WYT tables. A
    calendar-year series takes the class of the year before for October-December, so a range
    that starts after the tables gives every month a class.
    """
    if wy_range is None:
        all_wys = pd.concat([t["WY"] for t in wyt_tables.values()])
        wy_range = (int(all_wys.min()), int(all_wys.max()))
    grid = _make_monthly_index(*wy_range)
    grid["cy"] = grid["date"].dt.year

    results = []

    # --- Monthly repeating series ---
    monthly_series = monthly_sched.drop_duplicates(subset="partb")
    for _, srow in monthly_series.iterrows():
        partb = srow["partb"]
        partc = srow["partc"]
        subset = monthly_sched[monthly_sched["partb"] == partb]
        month_vals = {
            _MONTH_NUM[m]: v
            for m, v in zip(subset["month_wy"], subset["target_storage_taf"])
        }

        sv = grid.copy()
        sv["Value"] = sv["month"].map(month_vals)
        sv["Part B"] = partb
        sv["Part C"] = partc
        results.append(sv[["Part B", "Part C", "date", "Value"]])

    # --- WYT-driven series ---
    wyt_series_info = wyt_sched.drop_duplicates(subset="partb")
    for _, srow in wyt_series_info.iterrows():
        partb = srow["partb"]
        partc = srow["partc"]
        basin = str(srow["basin_wyt"]).strip().lower()

        if basin not in wyt_tables:
            print(f"[WARN] No WYT loaded for basin '{basin}' (series {partb}); skipping")
            continue

        wyt_df = wyt_tables[basin]
        subset = wyt_sched[wyt_sched["partb"] == partb]
        wyt_vals = dict(
            zip(subset["year_type"].str.strip().str.upper(), subset["target_storage_taf"])
        )

        if map_wyt_by is not None:
            key_col = "WY" if map_wyt_by.lower() == "wy" else "cy"
        else:
            basis_vals = subset["year_type_basis"].dropna().str.strip().str.lower().unique()
            if len(basis_vals) != 1:
                raise ValueError(
                    f"Series {partb}: expected exactly one year_type_basis, "
                    f"got {list(basis_vals)}"
                )
            basis = basis_vals[0]
            if basis in ("wy", "water_year"):
                key_col = "WY"
            else:
                key_col = "cy"

        sv = grid.copy()
        wyt_merge = wyt_df.rename(columns={"WY": key_col})
        sv = sv.merge(wyt_merge, on=key_col, how="left")
        sv["Value"] = sv["WYT"].map(wyt_vals)
        sv["Part B"] = partb
        sv["Part C"] = partc
        results.append(sv[["Part B", "Part C", "date", "Value"]])

    if not results:
        return pd.DataFrame(columns=["Part B", "Part C", "Year", "Month", "Value"])

    combined = pd.concat(results, ignore_index=True)
    combined["Year"] = combined["date"].dt.year
    combined["Month"] = combined["date"].dt.month
    out = combined[["Part B", "Part C", "Year", "Month", "Value"]].sort_values(
        ["Part B", "Year", "Month"]
    ).reset_index(drop=True)
    return out


# -- OUTPUT WRITERS ---------------------------------------------------------

def _write_single(df: pd.DataFrame, prefix: str, product: str) -> None:
    """Write the delivery CSV of a single series (Historical_Unsplit or Product A)."""
    print(f"  [OK] {write_delivery_csv(df, delivery_dir(BASE_RESULTS_DIR, product), prefix, product)}")


def _write_product_b(df: pd.DataFrame) -> None:
    """Write the Product B chunk CSVs (``df`` with a ``chunk`` column), one set of
    ``<Part B>_productB_n01.csv`` ... ``_n10.csv`` per Part B."""
    for partb, sub in df.groupby("Part B"):
        for out_path in write_chunk_csvs(sub, PRODUCT_B_DIR, f"{partb}_productB"):
            print(f"  [OK] {out_path.name}")


# -- PLOTTING ---------------------------------------------------------------

def _plot_actual_vs_reconstructed(
    dates: pd.Series,
    actual: pd.Series,
    reconstructed: pd.Series,
    partb: str,
    out_path: Path,
    recon_label: str = "Reconstructed",
) -> None:
    """:func:`utils.validation_plots.plot_ts_cdf` of the CalSim 3 baseline and a
    reconstructed series, with the metrics against the baseline."""
    plot_ts_cdf(
        series=[
            Series(BASELINE_LABEL, dates, actual.to_numpy(dtype=float),
                   linewidth=0.8),
            Series(recon_label, dates,
                   reconstructed.to_numpy(dtype=float)),
        ],
        title=f"{partb} (TAF)",
        unit="TAF",
        compute_metrics_from=0,
        out_path=out_path,
    )
    print(f"  [PLOT] {out_path.name}")


def run_single_plots(
    df: pd.DataFrame,
    dss_data: Dict[Tuple[str, str], pd.Series],
    product: str,
) -> None:
    """Plot the targets of Historical_Unsplit or Product A against the CalSim 3 baseline over
    DELIVERY_WY, to figures/<slug>/<Part B>.png."""
    label = CLIMATE_SETS[product]["label"]
    plot_dir = HIST_VALIDATION_DIR / "figures" / CLIMATE_SETS[product]["slug"]
    print(f"\n{'='*60}")
    print(f"{label} validation plots (actual vs {label})")
    print(f"{'='*60}")
    plot_dir.mkdir(parents=True, exist_ok=True)

    tmp = df.copy()
    tmp["date"] = pd.to_datetime(
        tmp[["Year", "Month"]].assign(Day=1).rename(
            columns={"Year": "year", "Month": "month", "Day": "day"}
        )
    ) + pd.offsets.MonthEnd(0)

    plot_start = pd.Timestamp(DELIVERY_WY[0] - 1, 10, 1)
    plot_end = pd.Timestamp(DELIVERY_WY[1], 9, 30)
    for (partb, partc), sub in tmp.groupby(["Part B", "Part C"]):
        key = (str(partb).strip().upper(), str(partc).strip().upper())
        if key not in dss_data:
            print(f"  [WARN] No DSS actuals for {partb}/{partc}; skipping plot")
            continue
        sub = sub.sort_values("date")
        sub = sub[(sub["date"] >= plot_start) & (sub["date"] <= plot_end)]
        actual_s = dss_data[key].reindex(sub["date"]).astype(float)
        _plot_actual_vs_reconstructed(
            dates=sub["date"],
            actual=actual_s,
            reconstructed=pd.to_numeric(sub["Value"], errors="coerce"),
            partb=partb,
            out_path=plot_dir / f"{partb}.png",
            recon_label=label,
        )


# -- HISTORICAL VALIDATION --------------------------------------------------

def run_historical_validation(
    monthly_sched: pd.DataFrame,
    wyt_sched: pd.DataFrame,
    dss_data: Dict[Tuple[str, str], pd.Series],
    map_wyt_by: str = None,
) -> None:
    """Rebuild the curves on the CalSim 3 year types, write them beside the baseline to
    storage_curves_actual_vs_reconstructed.csv from Oct 1921, and plot each series over
    DELIVERY_WY to figures/historical/."""
    print(f"\n{'='*60}")
    print("Historical validation (actual vs reconstructed)")
    print(f"{'='*60}")

    basins = set(wyt_sched["basin_wyt"].str.strip().str.lower().unique())

    wyt_tables = _load_wyt(_WYT_HIST_DIR, basins, product="calsim")

    recon = generate_targets(monthly_sched, wyt_sched, wyt_tables, map_wyt_by=map_wyt_by)

    recon["date"] = pd.to_datetime(
        recon[["Year", "Month"]].assign(Day=1).rename(
            columns={"Year": "year", "Month": "month", "Day": "day"}
        )
    ) + pd.offsets.MonthEnd(0)

    # Part B -> basin of its year types; None for a monthly schedule
    basin_map = {}
    for _, row in monthly_sched.drop_duplicates(subset="partb").iterrows():
        basin_map[row["partb"]] = None
    for _, row in wyt_sched.drop_duplicates(subset="partb").iterrows():
        basin_map[row["partb"]] = str(row["basin_wyt"]).strip().lower()

    # Baseline values keyed by ((partb, partc), date)
    dss_lookup = {}
    for (partb, partc), series in dss_data.items():
        for dt, val in series.items():
            dss_lookup[((partb, partc), pd.Timestamp(dt))] = val

    rows = []
    for _, r in recon.iterrows():
        partb = r["Part B"]
        date = r["date"]
        wy = int(water_year(date.year, date.month))
        basin = basin_map.get(partb)
        if basin and basin in wyt_tables:
            wyt_row = wyt_tables[basin]
            match = wyt_row.loc[wyt_row["WY"] == wy, "WYT"]
            wyt_label = match.iloc[0] if len(match) > 0 else ""
        else:
            wyt_label = ""
        partc = r["Part C"]
        rows.append({
            "date": date,
            "wyt": wyt_label,
            "partb": partb,
            "partc": partc,
            "schedule_type": "wyt" if basin else "monthly",
            "actual": dss_lookup.get(((partb, partc), date), np.nan),
            "reconstructed": r["Value"],
        })

    out = pd.DataFrame(rows).sort_values(["partb", "date"]).reset_index(drop=True)
    out = out[out["date"] >= "1921-10-31"].reset_index(drop=True)

    # A month without a year type (the first three of a calendar-year series) takes the
    # baseline value
    mask = out["reconstructed"].isna() & out["actual"].notna()
    out.loc[mask, "reconstructed"] = out.loc[mask, "actual"]

    HIST_VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    out_path = HIST_VALIDATION_DIR / f"{OUTPUT_PREFIX}_actual_vs_reconstructed.csv"
    out.to_csv(out_path, index=False)
    print(f"  [OK] {out_path}")

    HIST_PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plot_start = pd.Timestamp(DELIVERY_WY[0] - 1, 10, 1)
    plot_end = pd.Timestamp(DELIVERY_WY[1], 9, 30)
    for partb in sorted(out["partb"].unique()):
        sub = out[out["partb"] == partb].copy()
        sub = sub.sort_values("date")
        sub = sub[(sub["date"] >= plot_start) & (sub["date"] <= plot_end)]
        actual_s = pd.to_numeric(sub["actual"], errors="coerce")
        recon_s = pd.to_numeric(sub["reconstructed"], errors="coerce")
        _plot_actual_vs_reconstructed(
            dates=sub["date"],
            actual=actual_s,
            reconstructed=recon_s,
            partb=partb,
            out_path=HIST_PLOT_DIR / f"{partb}.png",
        )


# -- MAIN ------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(
        description="Generate reservoir storage-level index curves for a climate set."
    )
    ap.add_argument("--product", type=str, choices=list(CLIMATE_SETS), required=True,
                    help='Climate set: historical (Historical_Unsplit) or A (WY1922-2018), '
                         'or B (stochastic 1000-yr chunks).')
    ap.add_argument("--yr-type-map", type=str, choices=["cy", "wy"], default=None,
                    help="Force all WYT series to map by Calendar Year (cy) or "
                         "Water Year (wy), ignoring per-series year_type_basis. "
                         "Default: use year_type_basis from CSV")
    args = ap.parse_args()

    monthly_sched = read_monthly_schedule(_REF / "reservoir_schedule_monthly.csv")
    wyt_sched = read_wyt_schedule(_REF / "reservoir_schedule_wyt.csv")

    basins = set(wyt_sched["basin_wyt"].str.strip().str.lower().unique())
    print(f"WYT basins referenced: {sorted(basins)}")

    # CalSim 3 baseline of each schedule SV, for the comparison and the gap fill
    partbc_specs = _collect_partbc_specs(monthly_sched, wyt_sched)
    dss_data = dss_io.read_monthly_pairs(_DEFAULT_DSS, partbc_specs, *DSS_READ_WINDOW)
    print(f"    {_DEFAULT_DSS.name}: {len(dss_data)} of {len(set(partbc_specs))} schedule SVs")

    run_historical_validation(
        monthly_sched, wyt_sched, dss_data, map_wyt_by=args.yr_type_map
    )

    def _fill_from_dss(df: pd.DataFrame) -> None:
        """
        Fill the NaN values of the first three months of each series in place from the CalSim 3
        baseline; a NaN elsewhere, or one the baseline lacks, raises ValueError.
        """
        if not df["Value"].isna().any():
            return

        dates = (
            pd.to_datetime(
                df[["Year", "Month"]]
                .assign(Day=1)
                .rename(columns={"Year": "year", "Month": "month", "Day": "day"})
            )
            + pd.offsets.MonthEnd(0)
        )

        boundary_months = 3  # Oct-Dec of the first water year

        df["Value"].isna()

        invalid_nan_info = []
        for (part_b, part_c), grp_idx in df.groupby(["Part B", "Part C"]).groups.items():
            grp_idx = list(grp_idx)
            grp = df.loc[grp_idx].sort_values(["Year", "Month"])
            grp_nan = grp["Value"].isna()
            if not grp_nan.any():
                continue

            boundary_idx = set(grp.head(boundary_months).index)
            nan_idx = set(grp[grp_nan].index)

            invalid_idx = nan_idx.difference(boundary_idx)
            if invalid_idx:
                for bad in sorted(invalid_idx)[:5]:
                    row = df.loc[bad]
                    invalid_nan_info.append(
                        f"(Part B={row['Part B']}, Part C={row['Part C']}, "
                        f"Year={int(row['Year'])}, Month={int(row['Month'])})"
                    )

        if invalid_nan_info:
            details = "; ".join(invalid_nan_info)
            raise ValueError(
                "Encountered NaN Value entries outside the allowed initial "
                "boundary gap when generating reservoir WYT index curves. "
                "These likely indicate missing schedule rows, WYT labels, or "
                "merge issues that must be fixed upstream. Offending points: "
                f"{details}"
            )

        for (part_b, part_c), grp_idx in df.groupby(["Part B", "Part C"]).groups.items():
            grp_idx = list(grp_idx)
            grp = df.loc[grp_idx].sort_values(["Year", "Month"])
            boundary_idx = grp.head(boundary_months).index
            fill_idx = [i for i in boundary_idx if df.at[i, "Value"] is np.nan or pd.isna(df.at[i, "Value"])]
            for idx in fill_idx:
                key = (part_b, part_c)
                dt = dates[idx]
                if key in dss_data:
                    val = dss_data[key].get(dt, np.nan)
                    if not np.isnan(val):
                        df.at[idx, "Value"] = val

        remaining_nans = df["Value"].isna()
        if remaining_nans.any():
            bad_rows = df[remaining_nans].head(5)
            examples = [
                f"(Part B={row['Part B']}, Part C={row['Part C']}, "
                f"Year={int(row['Year'])}, Month={int(row['Month'])})"
                for _, row in bad_rows.iterrows()
            ]
            raise ValueError(
                "NaN Value entries remain after attempting allowed DSS "
                "boundary gap fill in reservoir WYT index curves. This "
                "likely indicates missing DSS coverage or schedule issues "
                "that must be addressed. Example points: "
                + "; ".join(examples)
            )
    prod = args.product
    print(f"\n{'='*60}")
    print(f"Generating {CLIMATE_SETS[prod]['name']}")
    print(f"{'='*60}")
    wyt_dir = _WYT_SET_DIR / CLIMATE_SETS[prod]["name"]

    if prod == "B":
        chunks = []
        for i in range(1, N_CHUNKS + 1):
            ensemble = f"n{i:02d}"
            print(f"\n  --- Ensemble {ensemble} ---")
            wyt_tables = _load_wyt(wyt_dir, basins, product="B", ensemble=ensemble)
            df = generate_targets(
                monthly_sched, wyt_sched, wyt_tables, map_wyt_by=args.yr_type_map,
                wy_range=LABEL_WY,
            )
            _fill_from_dss(df)
            chunks.append(df.assign(chunk=i))
        _write_product_b(pd.concat(chunks, ignore_index=True))
    else:
        wyt_tables = _load_wyt(wyt_dir, basins, product=prod)
        df = generate_targets(
            monthly_sched, wyt_sched, wyt_tables, map_wyt_by=args.yr_type_map,
            wy_range=DELIVERY_WY,
        )
        _fill_from_dss(df)
        _write_single(df, OUTPUT_PREFIX, prod)
        run_single_plots(df, dss_data, prod)

    print("\nDone.")


if __name__ == "__main__":
    main()
