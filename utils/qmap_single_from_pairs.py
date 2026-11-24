"""
Single-series quantile mapping driven by qmap_pairs.csv
=======================================================
Maps the rim-inflow model's predictor of a single series (Historical_Unsplit or Product A) onto
each target of a ``qmap_pairs.csv`` file (``utils.qmap_fit.read_qmap_pairs``) and compares the
result with the CalSim3 target. Product B's chunks go through ``utils.qmap_product_b_from_pairs``.

Per pair, ``run_single_qmap_from_pairs`` fits the map on WY1950-2018 by the pair's ``fit``
(``utils.qmap_fit``; a ``+`` predictor is summed) and applies it
(``utils.quantile_mapping.qmap_single``) to every month of the set's predictor in the simulation
window (default ``utils.paths.DELIVERY_WY``, WY1922-2018). The set's predictor is read only from
a run of the configured model at its pin (``utils.paths.require_pinned_run``). Mapped values are
clipped to the pair's ``lower_bound`` and ``upper_bound``; a blank or absent allow_negative cell
takes the ``allow_negative`` argument. R2, NSE and PBIAS compare the result with the CalSim3
target on the months both hold; the fit window lies within the simulation window, so this is
not a held-out validation.

A pair without training data, target or simulation months stops the run, so a previous run's
delivery CSV is never left in place of a pair that was not mapped.

Inputs
------
- ``pair_csv``: a module's ``reference/qmap_pairs.csv``
- ``dss_file``: the CalSim3 baseline DSS (targets; predictors of pass fits), read
  Jan 1915 to Dec 2018 by default
- ``rim_csv``: the set's rim-inflow SVs (``utils.paths.get_rim_inflow_outputs(product)["sv"]``)
- absorb fits: the historical rim-inflow run (``utils.qmap_fit.read_historical_predictors``)

Outputs
-------
- ``<output_dir>/<target_part_b>_qmap_validation.csv``, the compared months:
  target_historical_train, basis_historical_train, fit, year, month, basis_qm_sim,
  target_historical_sim, target_qm_sim, error, error_pct
- ``<output_dir>/figures/<target_part_b>_timeseries.png``, ``_monthly_error.png``,
  ``_monthly_pct_error.png``
- ``<validation_dir>/<target_part_b>_<tag>_<first WY>_<last WY>.csv``, every mapped month
  (``utils.csv_io.write_delivery_csv``)

Usage
-----
    from utils.qmap_single_from_pairs import run_single_qmap_from_pairs
    run_single_qmap_from_pairs(product="A", pair_csv=pair_csv, dss_file=dss_file,
                               rim_csv=get_rim_inflow_outputs("A")["sv"],
                               output_dir=gen / "output" / "_2_qmap" / "product_a",
                               validation_dir=delivery_dir(gen / "output", "A"))
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

from utils import csv_io, dss_io
from utils.paths import BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, get_rim_inflow_outputs, require_pinned_run
from utils.qmap_fit import (
    FIT_END, FIT_START, FIT_WY, predictor_label, predictor_parts, read_historical_predictors,
    read_qmap_pairs, sum_parts, training_basis,
)
from utils.validation_plots import (
    Series, format_metric_line, nse, pbias, plot_monthly_box, plot_ts_cdf, r2,
)
from utils.quantile_mapping import qmap_single, ser_to_df

# -- Defaults -----------------------------------------------------------------
SIM_START = f"{DELIVERY_WY[0] - 1}-10-01"
SIM_END = f"{DELIVERY_WY[1]}-09-30"
DSS_READ_START = "1915-01-31"
DSS_READ_END = "2018-12-31"
ALLOW_NEGATIVE = False


# -- Plotting -----------------------------------------------------------------

def _plot_timeseries_cdf(common_sim, actual_vals, qmap_vals, target_b,
                         r2_val, nse_val, pbias_val, plots_dir, label):
    """Monthly time series and non-exceedance CDF of the set (``label``) against Historical,
    annotated with the precomputed metrics (``utils.validation_plots.plot_ts_cdf``)."""
    plot_ts_cdf(
        series=[
            Series(BASELINE_LABEL, common_sim, actual_vals, linewidth=0.8),
            Series(label, common_sim, qmap_vals),
        ],
        title=f"{target_b} (TAF)",
        metric_lines=[format_metric_line(r2_val, nse_val, pbias_val)],
        out_path=os.path.join(plots_dir, f"{target_b}_timeseries.png"),
    )


def _plot_monthly_box(detail, target_b, column, ylabel,
                      title_suffix, filename_suffix, plots_dir):
    """Box plot of ``column`` by month (``utils.validation_plots.plot_monthly_box``)."""
    plot_monthly_box(
        detail, value_col=column, ylabel=ylabel,
        title=f"{target_b} - {title_suffix}",
        out_path=os.path.join(plots_dir, f"{target_b}_{filename_suffix}.png"),
    )


# -- Main entry point ---------------------------------------------------------

def run_single_qmap_from_pairs(
    *,
    product,
    pair_csv,
    dss_file,
    rim_csv,
    output_dir,
    validation_dir,
    sim_start=SIM_START,
    sim_end=SIM_END,
    dss_read_start=DSS_READ_START,
    dss_read_end=DSS_READ_END,
    allow_negative=ALLOW_NEGATIVE,
):
    """Run the QM of a single series for all pairs of ``pair_csv`` (module docstring).

    Parameters
    ----------
    product : str
        Climate set with a delivery (utils.paths.DELIVERY): historical or A.
    pair_csv, dss_file, rim_csv : str or Path
        The pairs file, the CalSim3 baseline DSS and the set's rim-inflow SV CSV.
    output_dir : str or Path
        Directory of the detail CSVs and ``figures/``, e.g. ``.../_2_qmap/product_a``.
    validation_dir : str or Path
        Directory of the delivery CSVs.
    sim_start, sim_end : str
        Simulation window (default ``DELIVERY_WY``).
    dss_read_start, dss_read_end : str
        DSS read window.
    allow_negative : bool
        For a pair whose ``allow_negative`` cell is blank or absent.

    Returns
    -------
    dict
        ``{pairs_requested, pairs_processed}``; a pair that cannot be mapped
        raises ``ValueError``.
    """
    if product not in DELIVERY:
        raise ValueError(f"product must be one of {list(DELIVERY)}")
    name = CLIMATE_SETS[product]["name"]
    require_pinned_run(get_rim_inflow_outputs(product)["dir"])
    pair_csv = Path(pair_csv)
    rim_csv = Path(rim_csv)
    output_dir = str(output_dir)
    validation_dir = str(validation_dir)
    plots_dir = os.path.join(output_dir, "figures")

    for d in (output_dir, plots_dir, validation_dir):
        dss_io.safe_makedirs(d)

    # -- Load pair definitions ------------------------------------------------
    df_pairs = read_qmap_pairs(pair_csv)
    print(f"Loaded {len(df_pairs)} pair(s) from {pair_csv.name}")

    # -- Batch-read all needed DSS series -------------------------------------
    # Targets always; predictors only for pass fits (absorb fits train on the
    # model's historical-unsplit run).
    dss_specs = []
    absorb_parts = set()
    for _, row in df_pairs.iterrows():
        dss_specs.append((row["target_part_b"], row["target_part_c"]))
        for part in predictor_parts(row["predictor_part_b"]):
            if row["fit"] == "pass":
                dss_specs.append((part, row["predictor_part_c"]))
            else:
                absorb_parts.add(part)

    print(f"Scanning DSS: {dss_file}")
    dss_data = dss_io.read_monthly_pairs(dss_file, dss_specs, dss_read_start, dss_read_end)
    print(f"  Read {len(dss_data)} monthly DSS series")
    historical = read_historical_predictors(absorb_parts) if absorb_parts else {}

    # -- Process each pair ----------------------------------------------------
    pairs_processed = 0

    for _, row in df_pairs.iterrows():
        target_b = row["target_part_b"]
        target_c = row["target_part_c"]
        pred_b = row["predictor_part_b"]
        pred_c = row["predictor_part_c"]
        fit = row["fit"]
        parts = predictor_parts(pred_b)
        lb = row["lower_bound"]
        ub = row["upper_bound"]
        flag = row["allow_negative"]
        pair_allow_neg = allow_negative if flag is None or pd.isna(flag) else bool(flag)
        pair = f"{pair_csv.name} {target_b}/{target_c} <- {pred_b}/{pred_c}"

        print(f"\n{'='*60}")
        print(f"Target: {target_b} / {target_c}")
        print(f"Predictor: {predictor_label(pred_b)} / {pred_c}")
        print(f"Fit: {fit}, WY{FIT_WY[0]}-{FIT_WY[1]} "
              f"({'CalSim3' if fit == 'pass' else 'model historical'} predictor)")
        print(f"Bounds: [{lb}, {ub}]")

        # 1) Training predictor by fit, CalSim3 target
        tgt_key = (target_b.strip().upper(), target_c.strip().upper())

        predictor_full = training_basis(fit, parts, pred_c, dss_data, historical)
        target_full = dss_data.get(tgt_key)

        if predictor_full is None or predictor_full.dropna().empty:
            raise ValueError(f"{pair}: no {fit} training data for the predictor")
        if target_full is None or target_full.dropna().empty:
            raise ValueError(f"{pair}: no DSS data for the target in {dss_file}")

        # 2) Slice the fit window
        pred_train = predictor_full.loc[FIT_START:FIT_END].dropna()
        tgt_train = target_full.loc[FIT_START:FIT_END].dropna()

        common_train = pred_train.index.intersection(tgt_train.index)
        if common_train.empty:
            raise ValueError(f"{pair}: no common training months")
        pred_train = pred_train.loc[common_train]
        tgt_train = tgt_train.loc[common_train]

        print(f"  Training: {len(pred_train)} months "
              f"({common_train.min().date()} to {common_train.max().date()})")

        # 3) Load the set's simulation predictor (summed over its parts)
        pred_sim = sum_parts(
            parts, lambda p: csv_io.load_sv_series(rim_csv, p, pred_c),
        )
        if pred_sim is None:
            raise ValueError(f"{pair}: no {name} data for a part of the predictor in {rim_csv}")
        pred_sim = pred_sim.loc[sim_start:sim_end].dropna()

        if pred_sim.empty:
            raise ValueError(f"{pair}: no {name} predictor data in {sim_start} to {sim_end}")

        print(f"  Simulation: {len(pred_sim)} months "
              f"({pred_sim.index.min().date()} to {pred_sim.index.max().date()})")

        # 4) Quantile map every simulation month of the predictor
        qmap_result = qmap_single(
            ser_to_df(pred_sim),
            ser_to_df(pred_train),
            ser_to_df(tgt_train),
            allow_negative=pair_allow_neg,
        )
        mapped = qmap_result["quantile_mapped_value"].values.astype(float)

        # 5) Clamp to bounds
        if np.isfinite(lb):
            mapped = np.maximum(mapped, lb)
        if np.isfinite(ub):
            mapped = np.minimum(mapped, ub)

        # 6) Metrics on the months the CalSim3 target also holds
        tgt_actual = target_full.loc[sim_start:sim_end].dropna()
        common_sim = pred_sim.index.intersection(tgt_actual.index)
        if common_sim.empty:
            raise ValueError(f"{pair}: no common simulation months")
        actual_vals = tgt_actual.loc[common_sim].values.astype(float)
        qmap_vals = pd.Series(mapped, index=pred_sim.index).loc[common_sim].values
        r2_val = r2(actual_vals, qmap_vals)
        nse_val = nse(actual_vals, qmap_vals)
        pbias_val = pbias(actual_vals, qmap_vals)

        print(f"  R2 = {r2_val:.3f}, NSE = {nse_val:.3f}, PBIAS = {pbias_val:.1f}% "
              f"({len(common_sim)} months with a CalSim3 target)")

        # 7) Detail dataframe
        detail = pd.DataFrame({
            "target_historical_train": target_b,
            "basis_historical_train": pred_b,
            "fit": fit,
            "year": common_sim.year.astype(int),
            "month": common_sim.month.astype(int),
            "basis_qm_sim": pred_sim.loc[common_sim].values,
            "target_historical_sim": actual_vals,
            "target_qm_sim": qmap_vals,
        })
        detail["error"] = detail["target_qm_sim"] - detail["target_historical_sim"]
        with np.errstate(divide="ignore", invalid="ignore"):
            pct = ((detail["target_qm_sim"] - detail["target_historical_sim"])
                   / detail["target_historical_sim"] * 100)
        pct[~np.isfinite(pct)] = np.nan
        detail["error_pct"] = pct

        # 8) Write detail CSV
        detail.to_csv(
            os.path.join(output_dir, f"{target_b}_qmap_validation.csv"),
            index=False,
        )

        # 9) Write the delivery CSV, every mapped month
        val_df = pd.DataFrame({
            "Part B": target_b,
            "Part C": target_c,
            "Year": pred_sim.index.year.astype(int),
            "Month": pred_sim.index.month.astype(int),
            "Value": mapped,
        })
        val_csv = csv_io.write_delivery_csv(val_df, validation_dir, target_b, product)
        print(f"  Wrote: {val_csv}")

        # 10-12) Plots
        _plot_timeseries_cdf(
            common_sim, actual_vals, qmap_vals, target_b,
            r2_val, nse_val, pbias_val, plots_dir, CLIMATE_SETS[product]["label"],
        )
        _plot_monthly_box(
            detail, target_b, "error", "Error (TAF)",
            "Monthly Error", "monthly_error", plots_dir,
        )
        _plot_monthly_box(
            detail, target_b, "error_pct", "Percent Error (%)",
            "Monthly Percent Error", "monthly_pct_error", plots_dir,
        )

        pairs_processed += 1

    print(f"\nDone: {pairs_processed} of {len(df_pairs)} pair(s) mapped.")

    return {
        "pairs_requested": len(df_pairs),
        "pairs_processed": pairs_processed,
    }
