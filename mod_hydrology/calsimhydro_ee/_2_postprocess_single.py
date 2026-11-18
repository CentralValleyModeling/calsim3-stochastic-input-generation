"""
Postprocess CalSimHydroEE Run Outputs
=====================================
Monthly SVs of the external CalSimHydroEE run of Historical_Unsplit or Product A as a delivery
CSV, and a comparison with the run on CalSim 3 historical weather: merged long CSV,
monthly/quarterly/annual mean and median by Part C, and boxplots per Part C. The set's SVs are
also compared with the CalSim 3 baseline SVs (DCR 2023): the mean annual volume of each SV in
TAF over utils.paths.DELIVERY_WY, with the historical-weather run's beside them.

The script stops before it writes when an SV is zero over utils.paths.DELIVERY_WY in the set's
run but not in the historical-weather run.

Runs compared
-------------
- Historical : CalSimHydroEE_Historical_1921-2018, the run on CalSim 3 historical weather
- the set    : CalSimHydroEE_Historical_Unsplit_1921-2018 or CalSimHydroEE_Product_A_1921-2018

Inputs
------
- <generated>/mod_hydrology/calsimhydro_ee/CalSimHydroEE_Runs/<run>/CalSimHydroEE_DP_EA.dss
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx, sheet MASTER: the
  CalSimHydroEE SVs of IDCOutputEE.dss
- <base>/CalSim3/__calsim_sv_default__.dss: the CalSim 3 baseline SVs

Outputs
-------
Under <generated>/mod_hydrology/calsimhydro_ee/output/_2_postprocess_single/:
- <Historical_Unsplit|Product_A>/calsimHydroEE_DSS.csv,
  calsimHydroEE_summary_statistics_by_PartC.csv, Boxplot_<PartC>_with_mean.png
- <Historical_Unsplit|Product_A>/baseline/annual_difference_by_sv.csv and
  annual_difference_by_sv.png: per SV, the mean annual volume (TAF/yr) of the baseline, the
  historical-weather run and the set, and the set's difference from the baseline
- _historical_unsplit_validation/ or _product_a_validation/:
  _cshydroEE_<historicalUnsplit|productA>_<first WY>_<last WY>.csv, the run's water years
  within utils.paths.DELIVERY_WY (skipped with --skip-validate)

Dependencies
------------
utils.paths, utils.dss_io, utils.csv_io, utils.wgen_calendar; pydsstools, seaborn, matplotlib

Usage
-----
    python mod_hydrology/calsimhydro_ee/_2_postprocess_single.py --product historical
    python mod_hydrology/calsimhydro_ee/_2_postprocess_single.py --product A
    python mod_hydrology/calsimhydro_ee/_2_postprocess_single.py --product historical --skip-validate
"""

import argparse
import os
import sys
from functools import reduce
from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import csv_io, dss_io
from utils.paths import (DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir,
                         get_module_generated_dir, get_inventory_dir)
from utils.wgen_calendar import water_year

BASELINE_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"


# RESULTS ROOT
_GEN_DIR = get_module_generated_dir("mod_hydrology/calsimhydro_ee")
OUTPUT_ROOT = _GEN_DIR / "output" / "_2_postprocess_single"

# Load Excel Master File
excel_path = str(get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx")
sheet_name = "MASTER"
df_master = pd.read_excel(excel_path, sheet_name=sheet_name)

# Filter CalSimHydroEE rows
CalSimHydroEE_rows = df_master[(df_master.iloc[:, 8] == 'CalSimHydroEE') & (df_master.iloc[:, 9] == 'IDCOutputEE.dss')]
CalSimHydroEE_SVnames = [str(name).strip().upper() for name in CalSimHydroEE_rows.iloc[:, 7].tolist()]

# Create mapping: formatted PartB/PartC -> original SV name
excel_to_part_BC = lambda n: n.upper().replace(" ", "_")
excel_partcs = {excel_to_part_BC(n): n for n in CalSimHydroEE_SVnames}

# Get desired sort order based on master file (column 7)
desired_order = [excel_to_part_BC(name) for name in CalSimHydroEE_rows.iloc[:, 7].tolist()]

# DSS File Paths
_ee_runs = _GEN_DIR / "CalSimHydroEE_Runs"


BASELINE_RUN = "CalSimHydroEE_Historical_1921-2018"     # CalSim 3 historical weather
RUN_SPAN = "1921-2018"


def dss_paths(product):
    """The baseline run, then the set's run (CalSimHydroEE_<set name>_RUN_SPAN)."""
    return [str(_ee_runs / run / "CalSimHydroEE_DP_EA.dss")
            for run in (BASELINE_RUN, f"CalSimHydroEE_{CLIMATE_SETS[product]['name']}_{RUN_SPAN}")]


def extract_dss_data(dss_path):
    """The inventory SVs of a run's DSS as a wide monthly frame (utils.dss_io.read_monthly_frame,
    opened through utils.dss_io.open_dss)."""
    with dss_io.open_dss(Path(dss_path).resolve()) as dss:
        return dss_io.read_monthly_frame(dss, excel_partcs)


def mean_annual(df):
    """Mean over DELIVERY_WY of each column's water-year total (TAF per year); a year missing a
    month gives NaN."""
    wy = water_year(df.index.year, df.index.month)
    df = df[(wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])]
    return df.groupby(water_year(df.index.year, df.index.month)).sum(min_count=12).mean()


def check_no_lost_svs(hist_df, set_df, name):
    """Stop when an SV is zero over DELIVERY_WY in the set's run but not in the run on CalSim 3
    historical weather (BASELINE_RUN), as a gap in the set run's merge configuration leaves it;
    an SV zero in both runs (DP_EA_50) passes."""
    hist = mean_annual(hist_df)
    cur = mean_annual(set_df).reindex(hist.index)
    lost = sorted(hist.index[(hist.abs() > 0) & (cur == 0)])
    if lost:
        raise ValueError(f"{name}: {lost} are zero over WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]} in the "
                         f"set's run but not in {BASELINE_RUN}; check the set's CalSimHydroEE run")


def baseline_comparison(hist_df, set_df, product, out_dir):
    """Per SV, the mean annual volume of the CalSim 3 baseline, of the historical-weather run and
    of the set, as a CSV and a two-panel bar chart of the set minus the baseline (TAF/yr above,
    percent below; dots mark the historical-weather run minus the baseline)."""
    keys = {tuple(c.upper().split("/", 1)): c for c in set_df.columns}
    with dss_io.open_dss(str(BASELINE_DSS), version=6, catalog_flag=True) as dss:
        got = dss_io.read_monthly_series(dss, set(keys), f"{DELIVERY_WY[0] - 1}-10-31",
                                         f"{DELIVERY_WY[1]}-09-30")
    base = mean_annual(pd.DataFrame({keys[k]: s for k, s in got.items()}))
    rows = pd.DataFrame({"baseline_TAF_per_yr": base, "historical_run_TAF_per_yr": mean_annual(hist_df),
                         "set_TAF_per_yr": mean_annual(set_df)}).reindex(list(keys.values())).dropna()
    rows["diff_TAF_per_yr"] = rows["set_TAF_per_yr"] - rows["baseline_TAF_per_yr"]
    rows["diff_pct"] = 100 * rows["diff_TAF_per_yr"] / rows["baseline_TAF_per_yr"].where(
        rows["baseline_TAF_per_yr"] != 0).abs()
    hist_pct = 100 * (rows["historical_run_TAF_per_yr"] - rows["baseline_TAF_per_yr"]) / rows[
        "baseline_TAF_per_yr"].where(rows["baseline_TAF_per_yr"] != 0).abs()
    rows.insert(0, "Part B", [n.split("/", 1)[0] for n in rows.index])
    out_dir.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out_dir / "annual_difference_by_sv.csv", index=False, float_format="%.4f")

    x = np.arange(len(rows))
    fig, (ax_t, ax_p) = plt.subplots(2, 1, figsize=(7.5, 5.5), sharex=True,
                                     gridspec_kw=dict(height_ratios=(1.4, 1)))
    hist_diff = rows["historical_run_TAF_per_yr"] - rows["baseline_TAF_per_yr"]
    for ax, v, h in ((ax_t, rows["diff_TAF_per_yr"].to_numpy(), hist_diff.to_numpy()),
                     (ax_p, rows["diff_pct"].to_numpy(), hist_pct.to_numpy())):
        ax.bar(x, v, color=sns.color_palette("colorblind")[0], width=0.7,
               label=f"{CLIMATE_SETS[product]['label']} minus the baseline")
        ax.scatter(x, h, color="black", s=12, zorder=3,
                   label="Run on CalSim 3 historical weather minus the baseline")
        span = max(np.nanmax(np.abs(np.r_[v, h])), 1e-9)
        for i, val in enumerate(v):
            if np.isfinite(val):
                ax.text(i, val + (0.03 if val >= 0 else -0.03) * span, f"{val:+.2f}" if ax is ax_t
                        else f"{val:+.0f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=6)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_ylim(min(np.nanmin(np.r_[v, h]), 0) - 0.15 * span, max(np.nanmax(np.r_[v, h]), 0) + 0.2 * span)
        ax.grid(axis="y", alpha=0.3)
    ax_t.set_ylabel("Difference (TAF/yr)")
    ax_p.set_ylabel("Difference (%)")
    ax_p.set_xticks(x, rows["Part B"], rotation=90, fontsize=7)
    ax_t.legend(fontsize=7, loc="upper right")
    ax_t.set_title(f"CalSimHydroEE deep percolation, mean annual volume against the CalSim 3 baseline, "
                   f"WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / "annual_difference_by_sv.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    totals = rows[["baseline_TAF_per_yr", "historical_run_TAF_per_yr", "set_TAF_per_yr"]].sum()
    print(f"Mean annual volume, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}, TAF/yr:")
    print(rows.drop(columns="Part B").round(3).to_string())
    print(f"Sum of {len(rows)} SVs: " + ", ".join(f"{k} {v:.2f}" for k, v in totals.items()))


def main():
    ap = argparse.ArgumentParser(description="Postprocess the CalSimHydroEE runs of a climate set.")
    ap.add_argument("--product", choices=list(DELIVERY), required=True,
                    help="Climate set: historical (Historical_Unsplit) or A")
    ap.add_argument("--skip-validate", action="store_true",
                    help="Skip the delivery CSV; write the comparison outputs only")
    args = ap.parse_args()
    product = args.product
    name = CLIMATE_SETS[product]["name"]
    OUTPUT_DIR = str(OUTPUT_ROOT / name)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Read All DSS Files
    dss_data_by_file = [extract_dss_data(path) for path in dss_paths(product)]
    check_no_lost_svs(dss_data_by_file[0], dss_data_by_file[1], name)

    # Convert to Long Format

    # Define meaningful scenario names matching DSS file order
    scenario_labels = ['Historical', name]

    long_dfs = []
    for df, label in zip(dss_data_by_file, scenario_labels):
        long_df = df.stack().reset_index()
        long_df.columns = ['Date', 'SV_Name_PartBC', label]
        long_df[['PartB', 'PartC']] = long_df['SV_Name_PartBC'].str.split('/', expand=True)
        long_df = long_df.drop(columns='SV_Name_PartBC')
        long_df = long_df[['Date', 'PartB', 'PartC', label]]
        long_dfs.append(long_df)

    # Merge All DataFrames on Date + PartB + PartC
    merged_df = reduce(
        lambda left, right: pd.merge(left, right, on=['Date', 'PartB', 'PartC'], how='outer'),
        long_dfs
    )

    # Sort by SV Order from Master Excel
    # Create a sort key: PartB/PartC as one string
    merged_df['PartBC'] = merged_df['PartB'].str.upper() + '/' + merged_df['PartC']
    sort_order_map = {val: idx for idx, val in enumerate(desired_order)}
    merged_df['SortOrder'] = merged_df['PartBC'].map(sort_order_map)
    merged_df = merged_df.sort_values(by=['SortOrder', 'Date'])
    merged_df = merged_df.drop(columns=['PartBC', 'SortOrder'])

    # Save Final Merged Time Series
    merged_csv_path = os.path.join(OUTPUT_DIR, "calsimHydroEE_DSS.csv")
    merged_df.to_csv(merged_csv_path, index=False)
    print(f"Final CSV saved to: {merged_csv_path}")

    # Summary Statistics by PartC

    # Ensure Date column is datetime
    merged_df['Date'] = pd.to_datetime(merged_df['Date'])

    # Add time units for grouping
    merged_df['Year'] = merged_df['Date'].dt.year
    merged_df['Month'] = merged_df['Date'].dt.month
    merged_df['Quarter'] = merged_df['Date'].dt.to_period("Q")

    value_cols = scenario_labels

    def compute_summary(df, time_unit, agg_func, label):
        grouped = df.groupby(['PartC', time_unit])[value_cols].agg(agg_func).reset_index()
        grouped['Summary_Type'] = f'{label}_{agg_func.__name__}'
        return grouped

    # Compute all summaries
    monthly_avg    = compute_summary(merged_df, 'Month', np.mean, 'Monthly')
    monthly_median = compute_summary(merged_df, 'Month', np.median, 'Monthly')
    quarterly_avg  = compute_summary(merged_df, 'Quarter', np.mean, 'Quarterly')
    quarterly_med  = compute_summary(merged_df, 'Quarter', np.median, 'Quarterly')
    annual_avg     = compute_summary(merged_df, 'Year', np.mean, 'Annual')
    annual_med     = compute_summary(merged_df, 'Year', np.median, 'Annual')

    # Combine all summaries
    summary_df = pd.concat([
        monthly_avg,
        monthly_median,
        quarterly_avg,
        quarterly_med,
        annual_avg,
        annual_med
    ], ignore_index=True)

    # Save summary statistics to CSV
    summary_output_path = os.path.join(OUTPUT_DIR, "calsimHydroEE_summary_statistics_by_PartC.csv")
    summary_df.to_csv(summary_output_path, index=False)
    print(f"Summary statistics saved to: {summary_output_path}")

    # BOX PLOT

    # --- Prepare Data ---
    plot_df = merged_df[['PartC'] + value_cols].copy()
    plot_df_melted = plot_df.melt(id_vars='PartC',
                                  value_vars=value_cols,
                                  var_name='Scenario', value_name='Value')
    plot_df_melted = plot_df_melted.dropna()

    # Get unique PartC values
    unique_partcs = plot_df_melted['PartC'].unique()

    # --- Plot Loop ---
    for partc in unique_partcs:
        partc_df = plot_df_melted[plot_df_melted['PartC'] == partc]

        plt.figure(figsize=(6, 6))
        sns.boxplot(
            x='Scenario',
            y='Value',
            data=partc_df,
            width=0.6,
            showfliers=False,  # Hide outliers
            boxprops=dict(facecolor='skyblue', edgecolor='black'),
            medianprops=dict(color='red'),
            whiskerprops=dict(color='black'),
            capprops=dict(color='black')
        )

        # --- Add Mean as Black Dot ---
        for i, scenario in enumerate(partc_df['Scenario'].unique()):
            scenario_values = partc_df[partc_df['Scenario'] == scenario]['Value']
            mean_val = scenario_values.mean()
            plt.scatter(i, mean_val, color='black', s=50, zorder=5, label='Mean' if i == 0 else "")

        # --- Final Touches ---
        plt.title(f"Boxplot for PartC: {partc}", fontsize=14)
        plt.xlabel("Scenario")
        plt.ylabel("Value")
        if len(partc_df['Scenario'].unique()) > 1:
            plt.legend(loc='upper right')
        plt.tight_layout()

        # Optional save
        plt.savefig(os.path.join(OUTPUT_DIR, f"Boxplot_{partc}_with_mean.png"), dpi=300)
        plt.close()

    baseline_comparison(dss_data_by_file[0], dss_data_by_file[1], product,
                        OUTPUT_ROOT / name / "baseline")
    if args.skip_validate:
        return

    # CalSim Historical Validation Extraction
    print("\n" + "=" * 80)
    print("CalSimHydroEE -- CalSim Historical Validation Extraction")
    print(f"Period: WY {DELIVERY_WY[0]}-{DELIVERY_WY[1]}")
    print("=" * 80)

    # Reuse the already-extracted data of the set (the second DSS file)
    val_df = csv_io.to_validation_df(dss_data_by_file[1], *DELIVERY_WY)

    if val_df.empty:
        print("  No data in validation period.")
    else:
        val_out_file = csv_io.write_delivery_csv(val_df, delivery_dir(OUTPUT_ROOT, product),
                                                 "_cshydroEE", product)
        n_vars = val_df.groupby(['Part B', 'Part C']).ngroups
        print(f"  Written : {val_out_file}")
        print(f"  Variables: {n_vars}  |  Rows: {len(val_df):,}")

    print("=" * 80)
    print("Validation extraction complete.")
    print("=" * 80)


if __name__ == "__main__":
    main()

