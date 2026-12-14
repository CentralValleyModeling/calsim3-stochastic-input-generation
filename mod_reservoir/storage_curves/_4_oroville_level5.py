#!/usr/bin/env python
"""
Compute Oroville Rule-Curve Level 5 Storage
===========================================
Oroville rule-curve Level 5 storage S_OROVLLEVEL5/STORAGE-LEVEL (TAF, end of month) from a daily
wetness index of basin precipitation, for Historical_Unsplit, Product A or Product B.

Method
------
- Wetness index x_t = 0.97 x_(t-1) + p_t (p in inches), x = 3.5 on the day before the record
  (Oct 1915 for a single series, the first day of each Product B chunk).
- Flood reservation: linear in x between (3.5, 368.2 TAF) and (11.0, 737.3 TAF), constant outside.
- Smax = 3425.2 TAF, Smin(x_t) = Smax - reservation(x_t). Daily target: Sep 15 - Oct 14 ramps
  from Smax to Smin(x_t); Oct 15 - Mar 30 holds Smin(x_t); Mar 31 - Sep 14 is
  min(Smax, Smin(x_t) + 10 TAF/day x days since Mar 31).
- Monthly value: the target of the month's last day.

Inputs
------
- <generated>/mod_reservoir/storage_curves/output/_3_oroville_daily_precip/:
  Oroville_Daily_Precip_<Historical_Unsplit|Product_A>.csv, or
  oroville_daily_precip_productB_n01.csv ... _n10.csv (_3_oroville_daily_precip.py)
- <base>/CalSim3/__calsim_sv_default__.dss: S_OROVLLEVEL5/STORAGE-LEVEL for the comparison
  (Historical_Unsplit, Product A)

Outputs
-------
Under <generated>/mod_reservoir/storage_curves/output/, <set> being Historical_Unsplit or
Product_A:
- _historical_unsplit_validation/S_OROVLLEVEL5_historicalUnsplit_1922_2018.csv,
  _product_a_validation/S_OROVLLEVEL5_productA_1922_2018.csv
- _4_oroville_level5/<set>/oroville_level5.xlsx: sheets daily, monthly, compare_level5
- _4_oroville_level5/<set>/figures/S_OROVLLEVEL5_timeseries.png (TS+CDF, R2, NSE and PBIAS vs
  CalSim 3 from WY1922), S_OROVLLEVEL5_monthly_error.png, S_OROVLLEVEL5_monthly_pct_error.png
- _product_b_final/S_OROVLLEVEL5_productB_n01.csv ... _n10.csv (--product B)

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.csv_io, utils.dss_io, utils.validation_plots, utils.wgen, utils.wgen_calendar;
pydsstools, openpyxl

Usage
-----
    python mod_reservoir/storage_curves/_4_oroville_level5.py --product historical
    python mod_reservoir/storage_curves/_4_oroville_level5.py --product A
    python mod_reservoir/storage_curves/_4_oroville_level5.py --product B
"""

from __future__ import annotations

import argparse
import datetime as dt
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import dss_io
from utils.csv_io import write_delivery_csv
from utils.paths import BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir, get_module_generated_dir
from utils.validation_plots import Series, plot_monthly_box, plot_ts_cdf
from utils.wgen import set_name
from utils.wgen_calendar import N_CHUNKS, water_year, write_chunk_csvs

_gen = get_module_generated_dir("mod_reservoir/storage_curves")
INPUT_DIR = _gen / "output" / "_3_oroville_daily_precip"
OUTPUT_DIR = _gen / "output" / "_4_oroville_level5"
PRODUCT_B_DIR = _gen / "output" / "_product_b_final"
DEFAULT_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
#: Month ends read from the DSS file, beyond the record at both ends
DSS_READ_WINDOW = ("1900-01-31", "2100-12-31")


def load_daily_precip_csv(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    # every day a real date: _3 labels Product B's stamp days in order with WY1922-2021's
    df["date"] = pd.to_datetime(dict(year=df["year"], month=df["month"], day=df["day"]))
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "precip_inches"]]


def load_level5(dss_path: Path, part_b: str = "S_OROVLLEVEL5",
                part_c: str = "STORAGE-LEVEL") -> pd.DataFrame:
    """The months with a value of the S_OROVLLEVEL5 series of a CalSim DSS file
    (``utils.dss_io.read_monthly_pairs``)."""
    series = dss_io.read_monthly_pairs(dss_path, [(part_b, part_c)], *DSS_READ_WINDOW).get(
        (part_b.upper(), part_c.upper()))
    if series is None:
        raise ValueError(f"No DSS path found for B={part_b}, C={part_c} in {dss_path}")
    series = series.dropna()
    return pd.DataFrame({"month_end": series.index, "S_OROVLLEVEL5": series.values})


def compute_wetness_index(precip: np.ndarray, x_init_prevday: float, a: float = 0.97) -> np.ndarray:
    """Daily wetness index of the Method section; ``x_init_prevday`` is the index on the day
    before ``precip[0]``."""
    precip = np.asarray(precip, dtype=float)
    x = np.zeros_like(precip, dtype=float)
    if precip.size == 0:
        return x

    x[0] = a * float(x_init_prevday) + precip[0]
    for i in range(1, len(precip)):
        x[i] = a * x[i - 1] + precip[i]
    return x


def compute_target_storage(
    dates: np.ndarray,
    smin: np.ndarray,
    smax: float,
    b_taf_per_day: float,
) -> np.ndarray:
    """Daily target storage (TAF) by the seasonal rule of the Method section, from the daily
    ``smin``."""
    S = np.zeros(len(dates), dtype=float)

    for i, d in enumerate(dates):
        # A date's cycle starts on the last Sep 15 on or before it
        season_year = d.year if d >= dt.datetime(d.year, 9, 15) else d.year - 1

        sep15 = dt.datetime(season_year, 9, 15)
        oct15 = dt.datetime(season_year, 10, 15)
        mar31 = dt.datetime(season_year + 1, 3, 31)

        if sep15 <= d < oct15:
            frac = (d - sep15).days / (oct15 - sep15).days
            S[i] = smax + frac * (smin[i] - smax)
        elif oct15 <= d < mar31:
            S[i] = smin[i]
        else:
            days_since = (d - mar31).days
            S[i] = min(smax, smin[i] + b_taf_per_day * days_since)

    return S


def compute_storage_from_precip(daily_csv_path: Path, smax: float, b_taf_per_day: float,
                      x_init_prevday: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The daily (date, wetness_index, S_target_TAF) and month-end (month_end,
    S_target_eom_TAF) frames of one daily precipitation CSV."""
    daily_in = load_daily_precip_csv(daily_csv_path)
    dates = daily_in["date"].dt.to_pydatetime()
    precip = daily_in["precip_inches"].fillna(0.0).to_numpy(dtype=float)

    wet = compute_wetness_index(precip=precip, x_init_prevday=x_init_prevday, a=0.97)

    res = np.interp(wet, [3.5, 11.0], [368.2, 737.3]).astype(float)
    smin = smax - res
    S_target = compute_target_storage(
        dates=np.array(dates, dtype=object),
        smin=smin,
        smax=smax,
        b_taf_per_day=b_taf_per_day,
    )

    daily_out = pd.DataFrame({
        "date": pd.to_datetime(dates),
        "wetness_index": wet,
        "S_target_TAF": S_target,
    })

    tmp = daily_out.set_index("date")
    monthly = tmp.resample("ME").agg(
        S_target_eom_TAF=("S_target_TAF", "last"),
    ).reset_index().rename(columns={"date": "month_end"})

    return daily_out, monthly


def _process_one_chunk(chunk: int, csv_path: Path, smax: float, b_taf_per_day: float,
                       x_init_prevday: float) -> pd.DataFrame:
    """The S_OROVLLEVEL5 rows (chunk, Part B, Part C, Year, Month, Value) of one Product B chunk.
    Top-level for ProcessPoolExecutor."""
    _, monthly_b = compute_storage_from_precip(csv_path, smax, b_taf_per_day, x_init_prevday)
    val_df = pd.DataFrame({
        "Part B": "S_OROVLLEVEL5",
        "Part C": "STORAGE-LEVEL",
        "Year": monthly_b["month_end"].dt.year.values,
        "Month": monthly_b["month_end"].dt.month.values,
        "Value": monthly_b["S_target_eom_TAF"].values,
    })
    val_df = val_df.dropna(subset=["Value"])
    val_df = val_df.sort_values(["Part B", "Part C", "Year", "Month"]).reset_index(drop=True)
    return val_df.assign(chunk=chunk)


def run_product_b(input_dir: Path, out_dir: Path, smax: float, b_taf_per_day: float,
                  x_init_prevday: float) -> list[Path]:
    """S_OROVLLEVEL5 of the ten Product B chunks from oroville_daily_precip_productB_nKK.csv
    in ``input_dir``, written to ``out_dir`` through ``utils.wgen_calendar.write_chunk_csvs``."""
    jobs = []
    for chunk in range(1, N_CHUNKS + 1):
        csv_path = input_dir / f"oroville_daily_precip_productB_n{chunk:02d}.csv"
        if not csv_path.exists():
            raise FileNotFoundError(f"{csv_path}: no daily precipitation for chunk n{chunk:02d}; "
                                    "run _3_oroville_daily_precip.py --product B")
        jobs.append((chunk, csv_path))
    print(f"  Processing {len(jobs)} chunks ({N_CHUNKS} workers) ...")
    with ProcessPoolExecutor(max_workers=N_CHUNKS) as pool:
        futures = [pool.submit(_process_one_chunk, chunk, csv_path, smax, b_taf_per_day,
                               x_init_prevday) for chunk, csv_path in jobs]
        frames = [f.result() for f in futures]  # raises if a worker failed
    return write_chunk_csvs(pd.concat(frames, ignore_index=True), out_dir, "S_OROVLLEVEL5_productB")


def _plot_set_vs_calsim(dates, actual_vals, set_vals, target_b, set_label,
                        out_path: Path) -> None:
    """:func:`utils.validation_plots.plot_ts_cdf` of a climate set's series and CalSim 3
    ("Historical"), with the metrics against CalSim 3."""
    plot_ts_cdf(
        series=[
            Series(BASELINE_LABEL, dates, actual_vals, linewidth=0.8),
            Series(set_label, dates, set_vals),
        ],
        title=f"{target_b} (TAF)",
        unit="TAF",
        compute_metrics_from=0,
        out_path=out_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compute Oroville rule-curve level5 storage from wetness index.",
    )
    parser.add_argument(
        "--product", choices=["historical", "A", "B"], required=True,
        help='Climate set: historical (Historical_Unsplit), A or B',
    )

    args = parser.parse_args()

    input_dir = INPUT_DIR
    output_dir = OUTPUT_DIR / set_name(args.product)

    smax = 3425.2
    b_taf = 10.0
    x_init = 3.5

    # -- Historical_Unsplit, Product A --
    if args.product in DELIVERY:
        output_dir.mkdir(parents=True, exist_ok=True)
        daily_path = input_dir / f"Oroville_Daily_Precip_{set_name(args.product)}.csv"
        dss_path = DEFAULT_DSS

        for p in [daily_path, dss_path]:
            if not p.exists():
                raise FileNotFoundError(f"Required input not found: {p}")

        daily_out, monthly = compute_storage_from_precip(daily_path, smax, b_taf, x_init)
        level5 = load_level5(dss_path)

        monthly = monthly.merge(level5, on="month_end", how="left")

        monthly["WY"] = water_year(monthly["month_end"].dt.year, monthly["month_end"].dt.month)

        start_wy = DELIVERY_WY[0]
        val_df = pd.DataFrame({
            "Part B": "S_OROVLLEVEL5",
            "Part C": "STORAGE-LEVEL",
            "Year": monthly["month_end"].dt.year.values,
            "Month": monthly["month_end"].dt.month.values,
            "Value": monthly["S_target_eom_TAF"].values,
        })
        val_df = val_df.dropna(subset=["Value"])
        val_df = val_df.sort_values(["Part B", "Part C", "Year", "Month"]).reset_index(drop=True)

        out_csv = write_delivery_csv(val_df, delivery_dir(_gen / "output", args.product),
                                     "S_OROVLLEVEL5", args.product)

        compare = monthly.dropna(subset=["S_OROVLLEVEL5"]).copy()
        compare["diff_eom_TAF"] = compare["S_target_eom_TAF"] - compare["S_OROVLLEVEL5"]
        compare["abs_diff_eom_TAF"] = compare["diff_eom_TAF"].abs()

        out_xlsx = output_dir / "oroville_level5.xlsx"
        with pd.ExcelWriter(out_xlsx, engine="openpyxl") as writer:
            daily_out.to_excel(writer, sheet_name="daily", index=False)
            monthly.drop(columns=["WY"]).to_excel(writer, sheet_name="monthly", index=False)
            compare.drop(columns=["WY"]).to_excel(writer, sheet_name="compare_level5", index=False)

        figures_dir = output_dir / "figures"
        figures_dir.mkdir(parents=True, exist_ok=True)
        cmp = compare.dropna(subset=["S_OROVLLEVEL5", "S_target_eom_TAF"])
        cmp = cmp.loc[cmp["WY"] >= start_wy]
        if not cmp.empty:
            dates = pd.DatetimeIndex(cmp["month_end"].values)
            actual_vals = cmp["S_OROVLLEVEL5"].to_numpy(dtype=float)
            qmap_vals = cmp["S_target_eom_TAF"].to_numpy(dtype=float)
            fig_path = figures_dir / "S_OROVLLEVEL5_timeseries.png"
            _plot_set_vs_calsim(
                dates, actual_vals, qmap_vals, "S_OROVLLEVEL5", CLIMATE_SETS[args.product]["label"], fig_path,
            )
            print(f"Wrote: {fig_path}")

            detail = pd.DataFrame({
                "month": cmp["month_end"].dt.month.astype(int).values,
                "error": qmap_vals - actual_vals,
                "error_pct": np.where(
                    actual_vals != 0,
                    (qmap_vals - actual_vals) / actual_vals * 100.0,
                    np.nan,
                ),
            })
            box_err_path = figures_dir / "S_OROVLLEVEL5_monthly_error.png"
            plot_monthly_box(
                detail, "error", "Error (TAF)",
                "S_OROVLLEVEL5: Monthly Error", box_err_path,
            )
            print(f"Wrote: {box_err_path}")
            box_pct_path = figures_dir / "S_OROVLLEVEL5_monthly_pct_error.png"
            plot_monthly_box(
                detail, "error_pct", "Percent Error (%)",
                "S_OROVLLEVEL5: Monthly Percent Error", box_pct_path,
            )
            print(f"Wrote: {box_pct_path}")

        print(f"x_init_prevday used (only at start of record): {x_init}")
        print(f"Wrote: {out_csv}")
        print(f"Wrote: {out_xlsx}")

    # -- Product B --
    if args.product == "B":
        for path in run_product_b(input_dir, PRODUCT_B_DIR, smax, b_taf, x_init):
            print(f"  Wrote: {path}")


if __name__ == "__main__":
    main()
