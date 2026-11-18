"""
Postprocess DCD (Delta Channel Depletion) DSS Outputs
=====================================================
Monthly SVs of the external DCD run of Historical_Unsplit or Product A as a delivery CSV (CFS
converted to TAF per month), and a comparison with the CalSim PlanningStudy run (merged CSV,
summary statistics by Part C, boxplots, and the difference in mean annual volume of each SV in
TAF over utils.paths.DELIVERY_WY). The PlanningStudy run reproduces the mean annual volumes of
the CalSim 3 baseline SVs within 0.05%.

Inputs
------
- <generated>/mod_hydrology/delta_channel_depletion/DeltaChannelDepletion_Runs/<run>/DCD/Output/
  CALSIM3/CS3sv_DCD_PRISM_Dtrnd.dss of the runs DCD_Calsim3_PlanningStudy_1921-2018 and
  DCD_<Historical_Unsplit|Product_A>_1921-2018 (_1c_build_cs3sv_dss.py)
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx, sheet MASTER: the Delta
  Channel Depletion SVs of DCD_island_month.dss

Outputs
-------
Under <generated>/mod_hydrology/delta_channel_depletion/output/_2_postprocess_single/:
- <Historical_Unsplit|Product_A>/DeltaChannelDepletion_DSS.csv (CFS),
  DeltaChannelDepletion_summary_statistics_by_PartC.csv, Boxplot_<PartC>_with_mean.png
- <Historical_Unsplit|Product_A>/annual_difference_by_sv.csv and annual_difference_by_sv.png:
  per SV, the mean annual volume (TAF/yr) of each run and their difference
- _historical_unsplit_validation/ or _product_a_validation/:
  _dcd_<historicalUnsplit|productA>_<first WY>_<last WY>.csv, within utils.paths.DELIVERY_WY
  (skipped with --skip-validate)

Dependencies
------------
utils.paths, utils.dss_io, utils.csv_io, utils.wgen_calendar; pydsstools, seaborn, matplotlib

Usage
-----
    python mod_hydrology/delta_channel_depletion/_2_postprocess_single.py --product historical
    python mod_hydrology/delta_channel_depletion/_2_postprocess_single.py --product A
    python mod_hydrology/delta_channel_depletion/_2_postprocess_single.py --product historical --skip-validate
"""

import argparse
import calendar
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
from utils.paths import (DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_module_generated_dir,
                         get_inventory_dir)
from utils.wgen_calendar import water_year

_GEN_DIR = get_module_generated_dir("mod_hydrology/delta_channel_depletion")

# TAF per day of 1 CFS (86400 s, 43560 ft3 per acre-foot)
CFS_TAF_PER_DAY = 86400.0 / 43560.0 / 1000.0
PARTC_ORDER = ["DP-FLOW", "DRN", "GW-FLOW", "IRR", "SEEP"]


# RESULTS ROOT
OUTPUT_ROOT = _GEN_DIR / "output" / "_2_postprocess_single"

# Load Excel Master File
excel_path = str(get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx")
sheet_name = "MASTER"
df_master = pd.read_excel(excel_path, sheet_name=sheet_name)

# Filter the Delta Channel Depletion rows
DCD_rows = df_master[(df_master.iloc[:, 8] == 'Delta Channel Depletion') & (df_master.iloc[:, 9] == 'DCD_island_month.dss')]
DCD_SVnames = [str(name).strip().upper() for name in DCD_rows.iloc[:, 7].tolist()]

# Create mapping: formatted PartB/PartC -> original SV name
excel_to_part_BC = lambda n: n.upper().replace(" ", "_")
excel_partcs = {excel_to_part_BC(n): n for n in DCD_SVnames}

# Get desired sort order based on master file (column 7)
desired_order = [excel_to_part_BC(name) for name in DCD_rows.iloc[:, 7].tolist()]

# DSS File Paths
_dcd_runs = _GEN_DIR / "DeltaChannelDepletion_Runs"
_DSS_IN_RUN = Path("DCD") / "Output" / "CALSIM3" / "CS3sv_DCD_PRISM_Dtrnd.dss"


def dss_paths(product):
    """The CalSim PlanningStudy run, then the set's run."""
    return [str(_dcd_runs / "DCD_Calsim3_PlanningStudy_1921-2018" / _DSS_IN_RUN),
            str(_dcd_runs / f"DCD_{CLIMATE_SETS[product]['name']}_1921-2018" / _DSS_IN_RUN)]


def set_label(product):
    """Scenario column of the set in the merged CSV: ProductA, HistoricalUnsplit."""
    return CLIMATE_SETS[product]["name"].replace("_", "")


def extract_dss_data(dss_path):
    """The inventory SVs of a run's DSS as a wide monthly frame (utils.dss_io.read_monthly_frame,
    opened through utils.dss_io.open_dss)."""
    dss_path = Path(dss_path).resolve()
    print(f"    Reading DSS: {dss_path.name}")
    with dss_io.open_dss(dss_path) as dss:
        return dss_io.read_monthly_frame(dss, excel_partcs)


def to_validation_csv(df, start_wy=DELIVERY_WY[0], end_wy=DELIVERY_WY[1]):
    """Convert wide DataFrame to validation format (Part B, Part C, Year, Month, Value).

    The format comes from csv_io.to_validation_df; the values go from CFS to TAF per month,
    since the DCD outputs are CFS (PER-AVER) and CalSim 3 takes TAF.
    """
    long = csv_io.to_validation_df(df, start_wy, end_wy)
    if long.empty:
        return long

    # TAF = CFS * days_in_month * CFS_TAF_PER_DAY
    days = long.apply(
        lambda r: calendar.monthrange(int(r['Year']), int(r['Month']))[1], axis=1
    )
    long['Value'] = long['Value'] * days * CFS_TAF_PER_DAY

    return long


def mean_annual_taf(wide):
    """Mean over DELIVERY_WY of each column's water-year volume (TAF), from monthly CFS; a year
    missing a month gives NaN."""
    wy = water_year(wide.index.year, wide.index.month)
    wide = wide[(wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])]
    taf = wide.mul(wide.index.days_in_month.to_numpy() * CFS_TAF_PER_DAY, axis=0)
    return taf.groupby(water_year(taf.index.year, taf.index.month)).sum(min_count=12).mean()


def annual_difference(base_wide, set_wide, product, out_dir):
    """Per SV, the mean annual volume of the PlanningStudy run and of the set's run and their
    difference, as a CSV and a two-panel bar chart (TAF/yr above, percent below)."""
    base, sv_set = mean_annual_taf(base_wide), mean_annual_taf(set_wide)
    rows = pd.DataFrame({"PlanningStudy_TAF_per_yr": base, "set_TAF_per_yr": sv_set}).dropna()
    rows["diff_TAF_per_yr"] = rows["set_TAF_per_yr"] - rows["PlanningStudy_TAF_per_yr"]
    rows["diff_pct"] = 100 * rows["diff_TAF_per_yr"] / rows["PlanningStudy_TAF_per_yr"]
    parts = rows.index.to_series().str.split("/", n=1, expand=True)
    rows.insert(0, "PartB", parts[0])
    rows.insert(1, "PartC", parts[1])
    rows["order"] = rows["PartC"].map({c: i for i, c in enumerate(PARTC_ORDER)}).fillna(len(PARTC_ORDER))
    rows = rows.sort_values(["order", "PartB"]).drop(columns="order")
    rows.to_csv(os.path.join(out_dir, "annual_difference_by_sv.csv"), index=False, float_format="%.4f")

    cb = sns.color_palette("colorblind")
    palette = [cb[i] for i in (0, 1, 2, 4, 9, 5, 6, 7, 8, 3)]
    groups = list(dict.fromkeys(rows["PartC"]))
    colors = rows["PartC"].map({g: palette[i % len(palette)] for i, g in enumerate(groups)})
    x = np.arange(len(rows))
    fig, (ax_t, ax_p) = plt.subplots(2, 1, figsize=(7.5, 6.0), sharex=True,
                                     gridspec_kw=dict(height_ratios=(1.6, 1)))
    for ax, col, fmt in ((ax_t, "diff_TAF_per_yr", "{:+.1f}"), (ax_p, "diff_pct", "{:+.1f}")):
        v = rows[col].to_numpy()
        ax.bar(x, v, color=colors, width=0.7)
        span = max(np.abs(v).max(), 1e-9)
        for i, val in enumerate(v):
            ax.text(i, val + (0.02 if val >= 0 else -0.02) * span, fmt.format(val), ha="center",
                    va="bottom" if val >= 0 else "top", fontsize=5.5, rotation=90)
        ax.axhline(0, color="black", lw=0.8)
        ax.set_ylim(min(v.min(), 0) - 0.25 * span, max(v.max(), 0) + 0.25 * span)
        ax.grid(axis="y", alpha=0.3)
    ax_t.set_ylabel("Difference (TAF/yr)")
    ax_p.set_ylabel("Difference (%)")
    ax_p.set_xticks(x, rows["PartB"], rotation=90, fontsize=6.5)
    handles = [plt.Rectangle((0, 0), 1, 1, color=palette[i % len(palette)], label=g)
               for i, g in enumerate(groups)]
    ax_t.legend(handles=handles, ncol=len(groups), fontsize=7, loc="lower right")
    ax_t.set_title(f"DCD SVs, {CLIMATE_SETS[product]['label']} minus the planning study run, "
                   f"mean annual volume, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "annual_difference_by_sv.png"), dpi=300, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    print(f"Annual differences, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}, TAF/yr:")
    print(rows.round(2).to_string(index=False))


def main():
    ap = argparse.ArgumentParser(description="Postprocess the DCD runs of a climate set.")
    ap.add_argument("--product", choices=list(DELIVERY), required=True,
                    help="Climate set: historical (Historical_Unsplit) or A")
    ap.add_argument("--skip-validate", action="store_true",
                    help="Skip the delivery CSV; write the comparison outputs only")
    args = ap.parse_args()
    product = args.product
    OUTPUT_DIR = str(OUTPUT_ROOT / CLIMATE_SETS[product]["name"])
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Read All DSS Files
    dss_data_by_file = [extract_dss_data(path) for path in dss_paths(product)]

    # Convert to Long Format

    # Define meaningful scenario names matching DSS file order
    scenario_labels = ['PlanningStudy', set_label(product)]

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
    merged_csv_path = os.path.join(OUTPUT_DIR, "DeltaChannelDepletion_DSS.csv")
    merged_df.to_csv(merged_csv_path, index=False)
    print(f"Final CSV saved to: {merged_csv_path}")

    # Delivery CSV of the set, from its already-extracted data (second DSS file)
    val_df = pd.DataFrame() if args.skip_validate else to_validation_csv(dss_data_by_file[1])

    if not val_df.empty:
        val_csv_path = csv_io.write_delivery_csv(val_df, delivery_dir(OUTPUT_ROOT, product), "_dcd", product)
        n_vars = val_df.groupby(['Part B', 'Part C']).ngroups
        print(f"Validation CSV saved: {val_csv_path}")
        print(f"  Variables: {n_vars}  |  Rows: {len(val_df):,}")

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
    summary_output_path = os.path.join(OUTPUT_DIR, "DeltaChannelDepletion_summary_statistics_by_PartC.csv")
    summary_df.to_csv(summary_output_path, index=False)
    print(f"Summary statistics saved to: {summary_output_path}")

    # BOX PLOT

    # --- Prepare Data ---
    plot_df = merged_df[['PartC'] + scenario_labels].copy()
    plot_df_melted = plot_df.melt(id_vars='PartC',
                                  value_vars=scenario_labels,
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

        plt.savefig(os.path.join(OUTPUT_DIR, f"Boxplot_{partc}_with_mean.png"), dpi=300)
        plt.close()

    annual_difference(dss_data_by_file[0], dss_data_by_file[1], product, OUTPUT_DIR)


if __name__ == "__main__":
    main()

