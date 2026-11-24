"""
Postprocess Small Watersheds DSS Runs
=====================================
Monthly SVs of the external Small Watersheds run of Historical_Unsplit or Product A as a
delivery CSV (AF converted to TAF), compared with the run on CalSim historical inputs and with the
CalSim 3 baseline SVs (DCR 2023).

Inputs
------
Under <generated>/mod_hydrology/small_watersheds/SmallWatersheds_Runs/:
- SmallWatershed_Historical_1921-2018/CVSWShed_FlowContribution3pcntWBA24_2013Init_2021.dss
  (CalSim historical inputs)
- SmallWatershed_<Historical_Unsplit|Product_A>_1921-2018/ the same file (the set's run, on the
  precipitation of _1_compile_precip_sws.py)
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx, sheet MASTER: the Small
  Watersheds SVs
- <base>/CalSim3/__calsim_sv_default__.dss: the CalSim 3 baseline SVs

Outputs
-------
Under <generated>/mod_hydrology/small_watersheds/output/_2_postprocess_single/:
- <Historical_Unsplit|Product_A>/SmallWatersheds_2DSS.csv (AF; columns Historical_1921 and
  HistoricalUnsplit or ProductA), SmallWatersheds_summary_statistics_by_PartC.csv (monthly,
  quarterly and annual mean and median), Boxplot_<PartC>_with_mean.png
- <Historical_Unsplit|Product_A>/baseline/annual_difference_by_sv.csv and
  annual_difference_by_sv.png: per SV, the mean annual volume (TAF/yr) over
  utils.paths.DELIVERY_WY of the baseline, the historical-input run and the set, and the set's
  difference from the baseline
- _historical_unsplit_validation/ or _product_a_validation/:
  _smallwatersheds_<historicalUnsplit|productA>_<first WY>_<last WY>.csv, within
  utils.paths.DELIVERY_WY (the runs cover WY1921-2018; skipped with --skip-validate)

Dependencies
------------
utils.paths, utils.dss_io, utils.csv_io, utils.wgen_calendar; pydsstools, seaborn, matplotlib

Usage
-----
    python mod_hydrology/small_watersheds/_2_postprocess_single.py --product historical
    python mod_hydrology/small_watersheds/_2_postprocess_single.py --product A
    python mod_hydrology/small_watersheds/_2_postprocess_single.py --product historical --skip-validate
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
from utils import dss_io
from utils.csv_io import write_delivery_csv
from utils.paths import (DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir,
                         get_module_generated_dir, get_inventory_dir)
from utils.wgen_calendar import water_year

_GEN_DIR = get_module_generated_dir("mod_hydrology/small_watersheds")
BASELINE_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"


# -- CONSTANTS --------------------------------------------------------
OUTPUT_ROOT = _GEN_DIR / "output" / "_2_postprocess_single"

EXCEL_PATH = str(get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx")
SHEET_NAME = "MASTER"

_sws_runs = _GEN_DIR / "SmallWatersheds_Runs"
DSS_NAME = "CVSWShed_FlowContribution3pcntWBA24_2013Init_2021.dss"
CALSIM_RUN, CALSIM_LABEL = "SmallWatershed_Historical_1921-2018", "Historical_1921"


def output_dir(product):
    """Folder of the merged and summary CSVs and the boxplots of a set."""
    return str(OUTPUT_ROOT / CLIMATE_SETS[product]["name"])


def set_label(product):
    """Scenario column of the set in the merged CSV."""
    return CLIMATE_SETS[product]["name"].replace("_", "")


def dss_paths(product):
    """The CalSim historical run, then the set's run."""
    return [str(_sws_runs / CALSIM_RUN / DSS_NAME),
            str(_sws_runs / f"SmallWatershed_{CLIMATE_SETS[product]['name']}_1921-2018" / DSS_NAME)]


# -- HELPER FUNCTIONS ------------------------------------------------

def load_master_inventory():
    """The Small Watersheds SVs of the CVSWShed DSS in the inventory: {PARTB/PARTC key: inventory
    name}, and the keys in inventory order."""
    df_master = pd.read_excel(EXCEL_PATH, sheet_name=SHEET_NAME)

    SmallWatersheds_rows = df_master[
        (df_master.iloc[:, 8] == 'Small Watersheds') &
        (df_master.iloc[:, 9] == 'CVSWShed_FlowContribution3pcntWBA24_2013Init_2021.dss')
    ]
    SmallWatersheds_SVnames = [str(name).strip().upper() for name in SmallWatersheds_rows.iloc[:, 7].tolist()]

    excel_to_part_BC = lambda n: n.upper().replace(" ", "_")
    excel_partcs = {excel_to_part_BC(n): n for n in SmallWatersheds_SVnames}
    desired_order = [excel_to_part_BC(name) for name in SmallWatersheds_rows.iloc[:, 7].tolist()]

    return excel_partcs, desired_order


def extract_dss_data(dss_path, excel_partcs):
    """The inventory SVs of a run's DSS as a wide monthly frame (utils.dss_io.open_dss and
    read_monthly_frame)."""
    dss_path = Path(dss_path).resolve()
    print(f"    Reading DSS: {dss_path.name}")
    with dss_io.open_dss(dss_path) as dss:
        return dss_io.read_monthly_frame(dss, excel_partcs)


def compute_summary(df, time_unit, agg_func, label, value_cols):
    """``agg_func`` of ``value_cols`` by Part C and ``time_unit``, tagged
    <label>_<function name>."""
    grouped = df.groupby(['PartC', time_unit])[value_cols].agg(agg_func).reset_index()
    grouped['Summary_Type'] = f'{label}_{agg_func.__name__}'
    return grouped


# -- POSTPROCESS ------------------------------------------------------

def run_postprocess(product):
    """The merged CSV, summary statistics, boxplots and baseline comparison of a set; returns the
    merged frame."""
    out_dir = output_dir(product)
    os.makedirs(out_dir, exist_ok=True)
    labels = [CALSIM_LABEL, set_label(product)]

    excel_partcs, desired_order = load_master_inventory()

    print("Reading DSS files...")
    dss_data_by_file = [extract_dss_data(path, excel_partcs) for path in dss_paths(product)]

    # Long format, one column per run (in dss_paths order), merged on Date, PartB and PartC
    long_dfs = []
    for df, label in zip(dss_data_by_file, labels):
        long_df = df.stack().reset_index()
        long_df.columns = ['Date', 'SV_Name_PartBC', label]
        long_df[['PartB', 'PartC']] = long_df['SV_Name_PartBC'].str.split('/', expand=True)
        long_df = long_df.drop(columns='SV_Name_PartBC')
        long_df = long_df[['Date', 'PartB', 'PartC', label]]
        long_dfs.append(long_df)

    merged_df = reduce(
        lambda left, right: pd.merge(left, right, on=['Date', 'PartB', 'PartC'], how='outer'),
        long_dfs
    )

    # Sort in inventory order
    merged_df['PartBC'] = merged_df['PartB'].str.upper() + '/' + merged_df['PartC']
    sort_order_map = {val: idx for idx, val in enumerate(desired_order)}
    merged_df['SortOrder'] = merged_df['PartBC'].map(sort_order_map)
    merged_df = merged_df.sort_values(by=['SortOrder', 'Date'])
    merged_df = merged_df.drop(columns=['PartBC', 'SortOrder'])

    merged_csv_path = os.path.join(out_dir, "SmallWatersheds_2DSS.csv")
    merged_df.to_csv(merged_csv_path, index=False)
    print(f"Final CSV saved to: {merged_csv_path}")

    # Summary statistics by Part C
    merged_df['Date'] = pd.to_datetime(merged_df['Date'])
    merged_df['Year'] = merged_df['Date'].dt.year
    merged_df['Month'] = merged_df['Date'].dt.month
    merged_df['Quarter'] = merged_df['Date'].dt.to_period("Q")

    value_cols = labels

    summary_df = pd.concat([
        compute_summary(merged_df, 'Month',   np.mean,   'Monthly',    value_cols),
        compute_summary(merged_df, 'Month',   np.median, 'Monthly',    value_cols),
        compute_summary(merged_df, 'Quarter', np.mean,   'Quarterly',  value_cols),
        compute_summary(merged_df, 'Quarter', np.median, 'Quarterly',  value_cols),
        compute_summary(merged_df, 'Year',    np.mean,   'Annual',     value_cols),
        compute_summary(merged_df, 'Year',    np.median, 'Annual',     value_cols),
    ], ignore_index=True)

    summary_output_path = os.path.join(out_dir, "SmallWatersheds_summary_statistics_by_PartC.csv")
    summary_df.to_csv(summary_output_path, index=False)
    print(f"Summary statistics saved to: {summary_output_path}")

    # Boxplots by Part C
    plot_df = merged_df[['PartC'] + value_cols].copy()
    plot_df_melted = plot_df.melt(
        id_vars='PartC', value_vars=value_cols,
        var_name='Scenario', value_name='Value'
    )
    plot_df_melted = plot_df_melted.dropna()
    plot_df_melted['Scenario'] = plot_df_melted['Scenario'].replace(
        {set_label(product): CLIMATE_SETS[product]['label']})

    for partc in plot_df_melted['PartC'].unique():
        partc_df = plot_df_melted[plot_df_melted['PartC'] == partc]

        plt.figure(figsize=(6, 6))
        sns.boxplot(
            x='Scenario', y='Value', data=partc_df,
            width=0.6, showfliers=False,
            boxprops=dict(facecolor='skyblue', edgecolor='black'),
            medianprops=dict(color='red'),
            whiskerprops=dict(color='black'),
            capprops=dict(color='black')
        )

        for i, scenario in enumerate(partc_df['Scenario'].unique()):
            scenario_values = partc_df[partc_df['Scenario'] == scenario]['Value']
            mean_val = scenario_values.mean()
            plt.scatter(i, mean_val, color='black', s=50, zorder=5,
                        label='Mean' if i == 0 else "")

        plt.title(f"Boxplot for PartC: {partc}", fontsize=14)
        plt.xlabel("Scenario")
        plt.ylabel("Value")
        if len(partc_df['Scenario'].unique()) > 1:
            plt.legend(loc='upper right')
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f"Boxplot_{partc}_with_mean.png"), dpi=300)
        plt.close()

    baseline_comparison(dss_data_by_file[0] / 1000.0, dss_data_by_file[1] / 1000.0, product,
                        Path(out_dir) / "baseline")
    print("Postprocessing complete.")

    return merged_df


# -- BASELINE COMPARISON ----------------------------------------------

def mean_annual(df):
    """Mean over DELIVERY_WY of each column's water-year total (TAF per year from monthly TAF); a
    year missing a month gives NaN."""
    wy = water_year(df.index.year, df.index.month)
    df = df[(wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])]
    return df.groupby(water_year(df.index.year, df.index.month)).sum(min_count=12).mean()


def baseline_comparison(hist_taf, set_taf, product, out_dir):
    """The baseline comparison CSV (from monthly TAF), and its two-panel chart of the set's
    difference from the baseline against the baseline volume, for the SVs with a positive
    baseline volume: TAF/yr on the left, percent on the right."""
    keys = {tuple(c.upper().split("/", 1)): c for c in set_taf.columns}
    with dss_io.open_dss(str(BASELINE_DSS), version=6, catalog_flag=True) as dss:
        got = dss_io.read_monthly_series(dss, set(keys), f"{DELIVERY_WY[0] - 1}-10-31",
                                         f"{DELIVERY_WY[1]}-09-30")
    base = mean_annual(pd.DataFrame({keys[k]: s for k, s in got.items()}))
    rows = pd.DataFrame({"baseline_TAF_per_yr": base, "historical_run_TAF_per_yr": mean_annual(hist_taf),
                         "set_TAF_per_yr": mean_annual(set_taf)}).reindex(list(keys.values())).dropna()
    rows["diff_TAF_per_yr"] = rows["set_TAF_per_yr"] - rows["baseline_TAF_per_yr"]
    rows["diff_pct"] = 100 * rows["diff_TAF_per_yr"] / rows["baseline_TAF_per_yr"].where(
        rows["baseline_TAF_per_yr"] != 0).abs()
    rows.insert(0, "Part B", [n.split("/", 1)[0] for n in rows.index])
    out_dir.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out_dir / "annual_difference_by_sv.csv", index=False, float_format="%.5f")

    pos = rows[rows["baseline_TAF_per_yr"] > 0]
    zero = rows[rows["baseline_TAF_per_yr"] == 0]
    med = pos["diff_pct"].median()
    fig, (ax_t, ax_p) = plt.subplots(1, 2, figsize=(8.0, 3.6))
    ax_t.scatter(pos["baseline_TAF_per_yr"], pos["diff_TAF_per_yr"], s=10, alpha=0.7)
    ax_p.scatter(pos["baseline_TAF_per_yr"], pos["diff_pct"], s=10, alpha=0.7)
    ax_p.axhline(med, color="red", ls="--", lw=1, label=f"Median {med:+.1f}%")
    for ax in (ax_t, ax_p):
        ax.set_xscale("log")
        ax.axhline(0, color="black", lw=0.8)
        ax.grid(alpha=0.3)
        ax.set_xlabel("CalSim 3 baseline (TAF/yr)")
    ax_t.set_ylabel("Difference (TAF/yr)")
    ax_p.set_ylabel("Difference (%)")
    ax_p.legend(fontsize=7, loc="upper right")
    fig.suptitle(f"Small Watersheds SVs, {CLIMATE_SETS[product]['label']} minus the CalSim 3 baseline, "
                 f"mean annual volume, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]} ({len(pos)} SVs with a "
                 f"baseline volume; {len(zero)} with none)", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "annual_difference_by_sv.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    totals = rows[["baseline_TAF_per_yr", "historical_run_TAF_per_yr", "set_TAF_per_yr"]].sum()
    print(f"Mean annual volume, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}, TAF/yr, sum of {len(rows)} SVs: "
          + ", ".join(f"{k} {v:.2f}" for k, v in totals.items()))
    print(f"{len(pos)} SVs with a baseline volume, median difference {med:+.2f}%; {len(zero)} with none, "
          f"whose set volume sums to {zero['set_TAF_per_yr'].sum():.3f} TAF/yr")


# -- VALIDATION CSV ---------------------------------------------------

def create_validation_csv(product, merged_df=None):
    """Write the delivery CSV (Part B, Part C, Year, Month, Value) of a set: its column of
    ``merged_df`` (run_postprocess; read from SmallWatersheds_2DSS.csv when None) within
    utils.paths.DELIVERY_WY."""
    start_wy, end_wy = DELIVERY_WY

    print("=" * 80)
    print("Creating Validation CSV -- Small Watersheds")
    print("=" * 80)

    if merged_df is None:
        source_csv = os.path.join(output_dir(product), "SmallWatersheds_2DSS.csv")
        if not os.path.exists(source_csv):
            print(f"Error: {source_csv} not found. Run postprocessing first.")
            return
        merged_df = pd.read_csv(source_csv)

    df = merged_df.copy()
    df['Date'] = pd.to_datetime(df['Date'])

    # WY N starts Oct of year N-1 and ends Sep of year N
    start_date = pd.Timestamp(start_wy - 1, 10, 1)
    end_date   = pd.Timestamp(end_wy, 9, 30)

    print(f"Period : WY {start_wy}-{end_wy}  "
          f"({start_date.strftime('%b %Y')} - {end_date.strftime('%b %Y')})")

    mask = (df['Date'] >= start_date) & (df['Date'] <= end_date)
    df_filtered = df.loc[mask].copy()

    if df_filtered.empty:
        print("No data found in the validation period.")
        return

    # The runs write AF; CalSim 3 takes TAF
    val_df = pd.DataFrame({
        'Part B': df_filtered['PartB'].values,
        'Part C': df_filtered['PartC'].values,
        'Year':   df_filtered['Date'].dt.year.values,
        'Month':  df_filtered['Date'].dt.month.values,
        'Value':  df_filtered[set_label(product)].values / 1000.0
    })

    val_df = val_df.dropna(subset=['Value'])
    val_df = val_df.sort_values(
        by=['Part B', 'Part C', 'Year', 'Month']
    ).reset_index(drop=True)

    output_file = write_delivery_csv(val_df, delivery_dir(OUTPUT_ROOT, product), "_smallwatersheds",
                                     product)

    n_variables = val_df.groupby(['Part B', 'Part C']).ngroups
    print(f"\n  Written   : {output_file}")
    print(f"  Variables : {n_variables}")
    print(f"  Rows      : {len(val_df)}")
    print("  Date range: "
          f"{df_filtered['Date'].min().strftime('%Y-%m')} - "
          f"{df_filtered['Date'].max().strftime('%Y-%m')}")
    print("=" * 80)


# -- CLI ENTRY POINT -------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Postprocess the Small Watersheds runs of a climate set.")
    ap.add_argument("--product", choices=list(DELIVERY), required=True,
                    help="Climate set: historical (Historical_Unsplit) or A")
    ap.add_argument("--skip-validate", action="store_true",
                    help="Skip the delivery CSV; write the comparison outputs only")
    args = ap.parse_args()
    merged_df = run_postprocess(args.product)
    if not args.skip_validate:
        create_validation_csv(args.product, merged_df=merged_df)


if __name__ == "__main__":
    main()


