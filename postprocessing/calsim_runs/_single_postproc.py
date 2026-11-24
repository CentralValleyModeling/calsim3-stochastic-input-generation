"""
Single-Series CalSim 3 Run Postprocessing
=========================================
Compares the CalSim 3 run on each single-series set (Historical_Unsplit and Product A,
``--product``, default both) with the CalSim 3 baseline, from the set's pickle cache of
``_single_pickle_builder.py``. Per set it writes the mean water-year value of each metric for
each period, and per metric and figure period the monthly time series with the run's R2 / NSE /
PBIAS against the baseline, the non-exceedance CDF and, for a period of 10 years or more, the
run's PBIAS of water-year values over the trailing 10 water years. A Storage metric's water-year
value is its end-of-September value, any other metric's the sum of its months. When both sets
are postprocessed it also draws the two runs on the same axes, after checking that the two
caches hold the same baseline. ``_historical_modified_postproc.py`` runs
``run_post_processing_package`` with its own periods.

Periods, in sheet order: Primary_WY1972_2018 (the primary comparison, table only),
Full_Validation_WY1922_2018 (utils.paths.DELIVERY_WY), WY1922_1971 (table only) and
Drought_WY1987_1992.

Inputs
------
- <generated>/postprocessing/calsim_runs/<historical_unsplit|product_a>/pickle_files/
  (``--runs-dir`` replaces <generated>/postprocessing/calsim_runs): values.pkl, diffs.pkl,
  units.pkl, fields.pkl; baseline scenario ``--baseline-name`` (also ``--benchmark-name``,
  default Historical)

Outputs
-------
- <generated>/postprocessing/calsim_runs/<historical_unsplit|product_a>/output/
  - annual_WY_summary.xlsx: one sheet per period; per metric the baseline mean and the run's
    mean, difference and percent difference
  - figures/<period>/<metric>.png for Full_Validation_WY1922_2018 and Drought_WY1987_1992
- <generated>/postprocessing/calsim_runs/product_a/output/figures/vs_historical_unsplit/
  <period>/<metric>.png: both runs, for the same two periods, when ``--product`` names both
  sets (the default)

Dependencies
------------
utils.paths, utils.validation_plots; pandas, numpy, openpyxl

Usage
-----
    python postprocessing/calsim_runs/_single_postproc.py
    python postprocessing/calsim_runs/_single_postproc.py --product A
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pickle
import sys as _sys
from typing import Dict, Optional, Sequence, Tuple

import numpy as np
import pandas as pd


# =============================
# Repository-aware default paths
# =============================
RUN_DIR = Path(__file__).resolve().parent
REPO_ROOT = RUN_DIR.parents[1]

_sys.path.insert(0, str(REPO_ROOT))
from utils.paths import BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, get_generated_dir
from utils.validation_plots import Series, plot_ts_cdf

RUNS_DIR = get_generated_dir() / "postprocessing" / "calsim_runs"

BASELINE_NAME = BASELINE_LABEL

FIXED_COLS = {"Date", "Scenario", "OctSeptYear", "MarFebYear", "Year", "Month", "JanDecYear"}

#: Folder under the Product A run's output/figures/ for the figures that draw both runs.
OVERLAY_DIR = "vs_historical_unsplit"


# -----------------------------
# Period definitions
# -----------------------------

@dataclass(frozen=True)
class Period:
    name: str
    start: pd.Timestamp  # inclusive
    end: pd.Timestamp    # inclusive
    wy_start: int        # water-year start (inclusive)
    wy_end: int          # water-year end (inclusive)
    figures: bool = True  # False: the period gets a table sheet only


def wy_period(wy_start: int, wy_end: int, name: str = "", figures: bool = True) -> Period:
    """Return the Period of water years ``wy_start`` to ``wy_end``, named ``WY<start>_<end>``
    unless ``name`` is given."""
    return Period(
        name=name or f"WY{wy_start}_{wy_end}",
        start=pd.Timestamp(f"{wy_start - 1}-10-01"),
        end=pd.Timestamp(f"{wy_end}-09-30"),
        wy_start=wy_start,
        wy_end=wy_end,
        figures=figures,
    )


#: Last water year of the early subset period; the primary comparison starts the year after.
SPLIT_WY = 1971

#: Water years in each window of the rolling PBIAS panel under the time series.
ROLLING_WY = 10

PRIMARY = wy_period(SPLIT_WY + 1, DELIVERY_WY[1], name=f"Primary_WY{SPLIT_WY + 1}_{DELIVERY_WY[1]}",
                    figures=False)
FULL_VALIDATION = wy_period(*DELIVERY_WY, name=f"Full_Validation_WY{DELIVERY_WY[0]}_{DELIVERY_WY[1]}")
EARLY_SUBSET = wy_period(DELIVERY_WY[0], SPLIT_WY, figures=False)
DROUGHT_878892 = wy_period(1987, 1992, name="Drought_WY1987_1992")
#: Sheet order of annual_WY_summary.xlsx: the primary comparison first.
DEFAULT_PERIODS = (PRIMARY, FULL_VALIDATION, EARLY_SUBSET, DROUGHT_878892)


# -----------------------------
# Loading
# -----------------------------

def load_pickles(pickle_dir: str) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, str], Dict[str, str]]:
    p = Path(pickle_dir)
    with open(p / "values.pkl", "rb") as f:
        df_values = pickle.load(f)
    with open(p / "diffs.pkl", "rb") as f:
        df_diffs = pickle.load(f)
    with open(p / "units.pkl", "rb") as f:
        units = pickle.load(f)
    with open(p / "fields.pkl", "rb") as f:
        fields = pickle.load(f)
    return df_values, df_diffs, units, fields


def metric_groups_from_fields(fields: Dict[str, str]) -> Dict[str, str]:
    """Map each metric key to its group, the text before ":" in its fields.pkl label (Storage
    for "Storage: Shasta (S_SHSTA)"), or "" for a label without ":"."""
    out = {}
    for k, label in fields.items():
        if isinstance(label, str) and ":" in label:
            out[k] = label.split(":", 1)[0].strip()
        else:
            out[k] = ""
    return out


# -----------------------------
# Annual (WY) aggregation
# -----------------------------

def water_year_aggregate(
    df: pd.DataFrame,
    metric_key: str,
    group: str,
) -> pd.DataFrame:
    """Return the water-year values of ``metric_key`` (columns Scenario, OctSeptYear,
    WY_value): the end-of-September value for the Storage group, the sum of the months
    otherwise. Raises ValueError when ``df`` lacks a needed column."""
    needed = {"Scenario", "OctSeptYear", metric_key, "Date"}
    missing = needed - set(df.columns)
    if missing:
        raise ValueError(f"values.pkl missing columns: {sorted(missing)}")

    if group.strip().lower() == "storage":
        tmp = df[["Scenario", "Date", "OctSeptYear", metric_key]].copy()
        tmp = tmp.dropna(subset=[metric_key])
        tmp = tmp[tmp["Date"].dt.month == 9]
        wy = tmp.groupby(["Scenario", "OctSeptYear"], as_index=False)[metric_key].last()
    else:
        tmp = df[["Scenario", "OctSeptYear", metric_key]].copy()
        tmp = tmp.dropna(subset=[metric_key])
        wy = tmp.groupby(["Scenario", "OctSeptYear"], as_index=False)[metric_key].sum()

    wy = wy.rename(columns={metric_key: "WY_value"})
    return wy


def annual_summary_table(
    df_values: pd.DataFrame,
    metric_groups: Dict[str, str],
    baseline_name: str,
    periods: Sequence[Period],
    metric_keys: Sequence[str],
) -> Dict[str, pd.DataFrame]:
    """Return one table per period name with columns Group, Metric, Baseline_AvgWY_TAF and, per
    run, <Scenario>_AvgWY_TAF, <Scenario>_Diff_TAF and <Scenario>_Diff_pct: means over the
    period's water years of the water-year values. Raises ValueError when the baseline is
    missing."""
    if baseline_name not in df_values["Scenario"].unique():
        raise ValueError(f"Baseline '{baseline_name}' not found in values.pkl scenarios.")

    scenario_names = list(df_values["Scenario"].unique())
    tables: Dict[str, pd.DataFrame] = {}

    for per in periods:
        dfp = df_values[(df_values["Date"] >= per.start) & (df_values["Date"] <= per.end)].copy()
        rows = []

        for mk in metric_keys:
            group = metric_groups.get(mk, "")
            wy = water_year_aggregate(dfp, mk, group=group)
            wy = wy[(wy["OctSeptYear"] >= per.wy_start) & (wy["OctSeptYear"] <= per.wy_end)]

            wy_mean = wy.groupby("Scenario", as_index=False)["WY_value"].mean()
            wy_mean = wy_mean.set_index("Scenario")["WY_value"]

            base_val = float(wy_mean.get(baseline_name, np.nan))
            row = {
                "Group": group,
                "Metric": mk,
                "Baseline_AvgWY_TAF": base_val,
            }

            for scen in scenario_names:
                if scen == baseline_name:
                    continue
                scen_val = float(wy_mean.get(scen, np.nan))
                diff = scen_val - base_val
                pct = np.nan
                if np.isfinite(base_val) and base_val != 0.0:
                    pct = diff / base_val * 100.0

                row[f"{scen}_AvgWY_TAF"] = scen_val
                row[f"{scen}_Diff_TAF"] = diff
                row[f"{scen}_Diff_pct"] = pct

            rows.append(row)

        table = pd.DataFrame(rows)
        tables[per.name] = table.sort_values(["Group", "Metric"]).reset_index(drop=True)

    return tables


# -----------------------------
# Plotting (timeseries + CDF)
# -----------------------------

def rolling_pbias(
    wy: pd.DataFrame,
    baseline_name: str,
    scenario: str,
    window: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return the PBIAS (%) of ``scenario`` against the baseline, ``100 * sum(run - baseline) /
    sum(baseline)``, over each run of ``window`` consecutive water years of the WY values ``wy``
    (Scenario, OctSeptYear, WY_value), dated September 30 of the window's last water year. A
    window with a missing year is left out."""
    piv = wy.pivot(index="OctSeptYear", columns="Scenario", values="WY_value")
    piv = piv.reindex(range(int(piv.index.min()), int(piv.index.max()) + 1))
    base, run = piv[baseline_name], piv[scenario]
    with np.errstate(divide="ignore", invalid="ignore"):
        pct = 100.0 * (run - base).rolling(window).sum() / base.rolling(window).sum()
    pct = pct.replace([np.inf, -np.inf], np.nan).dropna()
    dates = pd.to_datetime([f"{y}-09-30" for y in pct.index])
    return dates.to_numpy(), pct.to_numpy(dtype=float)


def plot_timeseries_and_cdf(
    df_values: pd.DataFrame,
    metric_key: str,
    metric_label: str,
    group: str,
    baseline_name: str,
    compare_scenarios: Sequence[str],
    period: Period,
    out_png: str,
    unit: str = "TAF",
):
    """Draw the monthly time series and non-exceedance CDF of the baseline and
    ``compare_scenarios`` with :func:`utils.validation_plots.plot_ts_cdf`, which computes R2 /
    NSE / PBIAS against the baseline, and under the time series the trailing ROLLING_WY-year
    PBIAS of each run when the period holds ROLLING_WY years."""
    dfp = df_values[
        (df_values["Date"] >= period.start) & (df_values["Date"] <= period.end)
    ].copy()

    all_scenarios = [baseline_name] + list(compare_scenarios)
    series_list = []
    for i, scen in enumerate(all_scenarios):
        sub = dfp[dfp["Scenario"] == scen].sort_values("Date")
        series_list.append(Series(
            label=scen,
            dates=sub["Date"].to_numpy(),
            values=sub[metric_key].to_numpy(dtype=float),
            linewidth=0.8 if i == 0 else 0.9,
        ))

    lower = None
    if period.wy_end - period.wy_start + 1 >= ROLLING_WY:
        wy = water_year_aggregate(dfp, metric_key, group=group)
        wy = wy[(wy["OctSeptYear"] >= period.wy_start) & (wy["OctSeptYear"] <= period.wy_end)]
        lower = []
        for scen in compare_scenarios:
            dates, pct = rolling_pbias(wy, baseline_name, scen, ROLLING_WY)
            lower.append(Series(label=scen, dates=dates, values=pct, linewidth=1.0, alpha=0.9))

    subtitle = None
    if not period.name.startswith("Full"):
        subtitle = f"(WY {period.wy_start}-{period.wy_end})"

    wy_value = "End-of-September" if group.strip().lower() == "storage" else "Water-Year"
    plot_ts_cdf(
        series=series_list,
        title=f"{metric_label} ({unit})",
        unit=unit,
        compute_metrics_from=0,
        subtitle=subtitle,
        out_path=out_png,
        lower=lower,
        lower_title=f"Trailing {ROLLING_WY}-Year PBIAS of {wy_value} Values",
        lower_ylabel="PBIAS (%)",
    )


# -----------------------------
# Driver
# -----------------------------

def run_post_processing_package(
    pickle_dir: str,
    baseline_name: str,
    out_dir: str,
    periods: Optional[Sequence[Period]] = None,
):
    periods = list(periods) if periods is not None else list(DEFAULT_PERIODS)

    df_values, df_diffs, units, fields = load_pickles(pickle_dir)
    df_values["Date"] = pd.to_datetime(df_values["Date"])

    metric_groups = metric_groups_from_fields(fields)

    metric_keys = [c for c in df_values.columns if c not in FIXED_COLS]

    scenarios = list(df_values["Scenario"].unique())
    if baseline_name not in scenarios:
        raise ValueError(f"Baseline '{baseline_name}' not in scenarios: {scenarios}")

    compare_scenarios = [s for s in scenarios if s != baseline_name]

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    # 1) Annual tables
    tables = annual_summary_table(
        df_values=df_values,
        metric_groups=metric_groups,
        baseline_name=baseline_name,
        periods=periods,
        metric_keys=metric_keys,
    )

    # Labels from fields.pkl
    for _k, _t in tables.items():
        if "Metric" in _t.columns and "Metric_Label" not in _t.columns:
            _t.insert(2, "Metric_Label", _t["Metric"].map(lambda x: fields.get(x, x)))

    excel_path = out_path / "annual_WY_summary.xlsx"
    with pd.ExcelWriter(excel_path, engine="openpyxl") as xw:
        for sheet, table in tables.items():
            table.to_excel(xw, sheet_name=sheet[:31], index=False)

    # 2) Figures
    fig_dir = out_path / "figures"
    for per in periods:
        if not per.figures:
            continue
        for mk in metric_keys:
            raw_label = fields.get(mk, mk)
            label = raw_label.split(":", 1)[1].strip() if ":" in raw_label else raw_label
            unit = units.get(mk, "TAF")
            out_png = fig_dir / per.name / f"{mk}.png"
            plot_timeseries_and_cdf(
                df_values=df_values,
                metric_key=mk,
                metric_label=label,
                group=metric_groups.get(mk, ""),
                baseline_name=baseline_name,
                compare_scenarios=compare_scenarios,
                period=per,
                out_png=str(out_png),
                unit=unit,
            )

    return {
        "annual_table_excel": str(excel_path),
        "figures_dir": str(fig_dir),
        "scenarios": scenarios,
        "n_metrics": len(metric_keys),
    }


def plot_runs_overlay(
    runs_dir: str,
    baseline_name: str,
    periods: Optional[Sequence[Period]] = None,
):
    """Draw the baseline and the runs of both single-series sets on the same axes, per metric
    and figure period, in product_a/output/figures/OVERLAY_DIR/<period>/<metric>.png. Stops
    when the two caches hold different baselines."""
    periods = [p for p in (periods if periods is not None else DEFAULT_PERIODS) if p.figures]

    frames, runs, baseline = [], [], None
    for p in DELIVERY:
        df, _diffs, units, fields = load_pickles(str(Path(runs_dir) / CLIMATE_SETS[p]["slug"] / "pickle_files"))
        df["Date"] = pd.to_datetime(df["Date"])
        metric_keys = [c for c in df.columns if c not in FIXED_COLS]
        base = df[df["Scenario"] == baseline_name].sort_values("Date").reset_index(drop=True)
        if baseline is None:
            baseline = base
            frames.append(base)
        elif not (base["Date"].equals(baseline["Date"])
                  and np.allclose(base[metric_keys], baseline[metric_keys], equal_nan=True)):
            raise ValueError(f"The {baseline_name} scenarios of the two caches differ.")
        run = df[df["Scenario"] != baseline_name]
        runs.extend(run["Scenario"].unique())
        frames.append(run)
    df_values = pd.concat(frames, ignore_index=True)
    metric_groups = metric_groups_from_fields(fields)

    fig_dir = Path(runs_dir) / CLIMATE_SETS["A"]["slug"] / "output" / "figures" / OVERLAY_DIR
    for per in periods:
        for mk in metric_keys:
            raw_label = fields.get(mk, mk)
            label = raw_label.split(":", 1)[1].strip() if ":" in raw_label else raw_label
            plot_timeseries_and_cdf(
                df_values=df_values,
                metric_key=mk,
                metric_label=label,
                group=metric_groups.get(mk, ""),
                baseline_name=baseline_name,
                compare_scenarios=runs,
                period=per,
                out_png=str(fig_dir / per.name / f"{mk}.png"),
                unit=units.get(mk, "TAF"),
            )
    return {"overlay_figures_dir": str(fig_dir), "scenarios": [baseline_name] + runs}


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Compare the CalSim 3 run of each single-series set with the baseline."
    )
    parser.add_argument("--product", nargs="+", choices=list(DELIVERY), default=list(DELIVERY),
                        help="Sets whose runs to postprocess (default: historical A)")
    parser.add_argument(
        "--baseline-name",
        "--benchmark-name",
        dest="baseline_name",
        default=BASELINE_NAME,
        help="Baseline scenario name in values.pkl.",
    )
    parser.add_argument(
        "--runs-dir",
        default=str(RUNS_DIR),
        help="Folder holding <set>/pickle_files/; each set's tables and figures go to <set>/output/",
    )
    args = parser.parse_args()

    for p in DELIVERY:
        if p not in args.product:
            continue
        set_dir = Path(args.runs_dir) / CLIMATE_SETS[p]["slug"]
        outputs = run_post_processing_package(
            pickle_dir=str(set_dir / "pickle_files"),
            baseline_name=args.baseline_name,
            out_dir=str(set_dir / "output"),
        )
        print(f"{CLIMATE_SETS[p]['label']}:")
        for key, value in outputs.items():
            print(f"  {key}: {value}")

    if set(args.product) == set(DELIVERY):
        outputs = plot_runs_overlay(runs_dir=args.runs_dir, baseline_name=args.baseline_name)
        print("Both runs:")
        for key, value in outputs.items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()