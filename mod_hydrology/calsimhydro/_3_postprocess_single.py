"""
Postprocess CalSimHydro DSS Outputs of a Single Climate Series
==============================================================
Monthly SVs of the external CalSimHydro and Rebalance runs of Historical_Unsplit or Product A
(sources cshydro, rice, rebalance) as delivery CSVs, and per source a merged CSV of the set's run
and of its baseline run on CalSim 3 historical climate. Only rebalance has a baseline run
(Rebalance_Historical_1921-2018), and only a source with one gets summary statistics and boxplots.
A missing run DSS, an empty extract or a delivery CSV without rows stops the script, so an
earlier output is never left in place of one it was asked to write.

The baseline comparison sets the SVs of all three sources against the CalSim 3 baseline SVs
(DCR 2023) over utils.paths.DELIVERY_WY: the mean annual volume of each SV in TAF, and the
differences summed by Part C, applied water split by its Part B prefix (AWO other crops, AWR
rice, AWW wetlands). It runs only when --sources names all three, so a partial run leaves the
full comparison in place.

Inputs
------
Under <generated>/mod_hydrology/calsimhydro/, per run <Historical_Unsplit|Product_A>_1921-2018
(and Historical_1921-2018 for rebalance):
- CalSimHydro_Runs/CalSimHydro_<run>/CS3L2015V0Hydro_SV.dss (cshydro) and RiceOutput.dss (rice)
- CalSimHydro_Rebalance_Runs/Rebalance_<run>/DSS/HydroRebalanceSJRdemands.dss (rebalance)
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx, sheet MASTER: the
  CalSimHydro SVs of each DSS
- <base>/CalSim3/__calsim_sv_default__.dss: the CalSim 3 baseline SVs

Outputs
-------
Under <generated>/mod_hydrology/calsimhydro/output/_3_postprocess_single/:
- <Historical_Unsplit|Product_A>/<source>/: merged CSV (columns Historical and the set name; the
  set's column is read by _4_postprocess_product_b.py --compare-a); with a baseline also
  summary statistics by Part C and Boxplot_<PartC>_with_mean.png (all skipped with
  --skip-compare)
- _historical_unsplit_validation/ or _product_a_validation/:
  _cshydro_<sv|rice|rebalance>_<historicalUnsplit|productA>_<first WY>_<last WY>.csv, the
  run's water years within utils.paths.DELIVERY_WY (skipped with --skip-validate)
- <Historical_Unsplit|Product_A>/baseline/: annual_difference_by_sv.csv,
  annual_difference_by_partc.csv and annual_difference_by_partc.png, the set against the
  CalSim 3 baseline (skipped with --skip-baseline)

Dependencies
------------
utils.paths, utils.dss_io, utils.csv_io, utils.wgen_calendar; pydsstools, seaborn, matplotlib

Usage
-----
    python mod_hydrology/calsimhydro/_3_postprocess_single.py --product historical
    python mod_hydrology/calsimhydro/_3_postprocess_single.py --product A
    python mod_hydrology/calsimhydro/_3_postprocess_single.py --product A --skip-compare --skip-baseline   # delivery only
    python mod_hydrology/calsimhydro/_3_postprocess_single.py --product historical --skip-validate   # comparisons only
"""

import os
import sys
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from functools import reduce

import seaborn as sns
import matplotlib.pyplot as plt

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import csv_io, dss_io
from utils.paths import (BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir,
                         get_module_generated_dir, get_inventory_dir)
from utils.wgen_calendar import water_year


# -- CONSTANTS -----------------------------------------------------------------
_GEN_DIR = get_module_generated_dir("mod_hydrology/calsimhydro")
OUTPUT_ROOT = _GEN_DIR / "output" / "_3_postprocess_single"

EXCEL_PATH = str(get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx")
SHEET_NAME = "MASTER"

# A source's "baseline" is its run on CalSim 3 historical climate, None where there is none
RUN_SPAN = "1921-2018"

# DSS source definitions
_cshydro_runs = _GEN_DIR / "CalSimHydro_Runs"
_rebalance_runs = _GEN_DIR / "CalSimHydro_Rebalance_Runs"

# Each source's run folder is <runs>/<prefix>_<run>/<dss>
SOURCES = {
    "cshydro": {
        "label": "CS3L2015V0Hydro_SV",
        "inv_filter": "CS3L2015V0Hydro_SV.dss",
        "runs": _cshydro_runs, "prefix": "CalSimHydro", "dss": Path("CS3L2015V0Hydro_SV.dss"),
        "baseline": None,
        "compare_csv": "calsimHydro_SV_DSS.csv",
        "summary_csv": "calsimHydro_summary_statistics_by_PartC.csv",
        "validate_stem": "_cshydro_sv",
    },
    "rebalance": {
        "label": "HydroRebalanceSJRdemands",
        "inv_filter": "RebalancedSJR_AW_TW_DP.dss",
        "runs": _rebalance_runs, "prefix": "Rebalance", "dss": Path("DSS") / "HydroRebalanceSJRdemands.dss",
        "baseline": "Historical_1921-2018",
        "compare_csv": "HydroRebalanceSJRdemands_DSS.csv",
        "summary_csv": "HydroRebalanceSJRdemands_summary_statistics_by_PartC.csv",
        "validate_stem": "_cshydro_rebalance",
    },
    "rice": {
        "label": "RiceOutput",
        "inv_filter": "RiceOutput.dss",
        "runs": _cshydro_runs, "prefix": "CalSimHydro", "dss": Path("RiceOutput.dss"),
        "baseline": None,
        "compare_csv": "RiceOutput_DSS.csv",
        "summary_csv": "RiceOutput_summary_statistics_by_PartC.csv",
        "validate_stem": "_cshydro_rice",
    },
}


BASELINE_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
# Bar order of the baseline comparison, and the applied water groups by Part B prefix
PARTC_ORDER = ["APPLIED-WATER", "DEEP-PERCOLATION", "SURFACE-RUNOFF", "TAILWATER", "RETURN-FLOW",
               "URBAN-DEMAND", "WASTEWATER"]
AW_GROUPS = {"AWO": "Applied water, other crops", "AWR": "Applied water, rice",
             "AWW": "Applied water, wetlands"}


def run_dss(src, run):
    """DSS file of a source in a run."""
    return src["runs"] / f"{src['prefix']}_{run}" / src["dss"]


def set_run(product):
    """Run folder suffix of a set: <set name>_RUN_SPAN."""
    return f"{CLIMATE_SETS[product]['name']}_{RUN_SPAN}"


def scenarios(src, product):
    """(label, DSS) of the source's baseline run, when it has one, then of the set's run."""
    base = [(BASELINE_LABEL, run_dss(src, src["baseline"]))] if src["baseline"] else []
    return base + [(CLIMATE_SETS[product]["name"], run_dss(src, set_run(product)))]


# -- HELPER FUNCTIONS ----------------------------------------------------------

_df_master_cache = None

def _get_master():
    """Read and cache the master inventory DataFrame."""
    global _df_master_cache
    if _df_master_cache is None:
        _df_master_cache = pd.read_excel(EXCEL_PATH, sheet_name=SHEET_NAME)
    return _df_master_cache


def load_inventory(inv_filter):
    """The inventory SVs of the DSS file ``inv_filter``: {PARTB/PARTC key: inventory name}, and
    the keys in inventory order."""
    df_master = _get_master()
    rows = df_master[
        (df_master.iloc[:, 8] == 'CalSimHydro') &
        (df_master.iloc[:, 9] == inv_filter)
    ]
    sv_names = [str(n).strip().upper() for n in rows.iloc[:, 7].tolist()]

    fmt = lambda n: n.upper().replace(" ", "_")
    excel_partcs = {fmt(n): n for n in sv_names}
    desired_order = [fmt(n) for n in sv_names]
    return excel_partcs, desired_order


# -- DSS extraction (utils.dss_io) ---------------------------------------------

def extract_dss_data(dss_path, excel_partcs):
    """The inventory SVs of a run's DSS as a wide monthly frame (utils.dss_io.open_dss and
    read_monthly_frame)."""
    dss_path = Path(dss_path).resolve()
    print(f"    Reading DSS: {dss_path.name}")
    with dss_io.open_dss(dss_path, version=6, catalog_flag=False) as dss:
        return dss_io.read_monthly_frame(dss, excel_partcs)


# -- COMPARISON MODE -----------------------------------------------------------

def run_comparison(source_key, src, product):
    """Merge the baseline and set runs; with a baseline, also summary statistics and boxplots."""
    print(f"\n{'-' * 60}")
    print(f"  Comparison: {src['label']}")
    print(f"{'-' * 60}")

    excel_partcs, desired_order = load_inventory(src["inv_filter"])
    print(f"  Inventory: {len(excel_partcs)} SVs from master spreadsheet")

    runs = scenarios(src, product)
    labels = [label for label, _ in runs]
    dss_data_by_file = []
    for label, dss_path in runs:
        if not dss_path.exists():
            raise FileNotFoundError(f"{source_key} {label}: DSS not found: {dss_path}")
        print(f"  Reading scenario: {label}")
        df = extract_dss_data(str(dss_path), excel_partcs)
        if df.empty:
            raise ValueError(f"{source_key} {label}: no data extracted from {dss_path}")
        dss_data_by_file.append(df)

    # Long format, one column per run, merged on Date, PartB and PartC
    long_dfs = []
    included_labels = []
    for df, label in zip(dss_data_by_file, labels):
        long_df = df.stack().reset_index()
        long_df.columns = ['Date', 'SV_Name_PartBC', label]
        long_df[['PartB', 'PartC']] = long_df['SV_Name_PartBC'].str.split('/', expand=True, n=1)
        long_df = long_df.drop(columns='SV_Name_PartBC')
        long_df = long_df[['Date', 'PartB', 'PartC', label]]
        long_dfs.append(long_df)
        included_labels.append(label)

    merged_df = reduce(
        lambda left, right: pd.merge(left, right, on=['Date', 'PartB', 'PartC'], how='outer'),
        long_dfs,
    )
    print(f"  Merged: {len(merged_df):,} rows across {merged_df['PartC'].nunique()} PartC groups")

    # Sort in inventory order
    merged_df['PartBC'] = merged_df['PartB'].str.upper() + '/' + merged_df['PartC']
    sort_map = {val: idx for idx, val in enumerate(desired_order)}
    merged_df['SortOrder'] = merged_df['PartBC'].map(sort_map)
    merged_df = merged_df.sort_values(by=['SortOrder', 'Date'])
    merged_df = merged_df.drop(columns=['PartBC', 'SortOrder'])

    out_dir = os.path.join(OUTPUT_ROOT, CLIMATE_SETS[product]["name"], source_key)
    os.makedirs(out_dir, exist_ok=True)

    merged_csv = os.path.join(out_dir, src["compare_csv"])
    merged_df.to_csv(merged_csv, index=False)
    print(f"  Merged CSV saved: {merged_csv}")
    if len(included_labels) < 2:
        print("  No baseline run: merged CSV only")
        return

    # Summary statistics by Part C
    merged_df['Date'] = pd.to_datetime(merged_df['Date'])
    merged_df['Year'] = merged_df['Date'].dt.year
    merged_df['Month'] = merged_df['Date'].dt.month
    merged_df['Quarter'] = merged_df['Date'].dt.to_period("Q")

    value_cols = included_labels

    def compute_summary(df, time_unit, agg_func, label):
        grouped = df.groupby(['PartC', time_unit])[value_cols].agg(agg_func).reset_index()
        grouped['Summary_Type'] = f'{label}_{agg_func.__name__}'
        return grouped

    summary_df = pd.concat([
        compute_summary(merged_df, 'Month', np.mean, 'Monthly'),
        compute_summary(merged_df, 'Month', np.median, 'Monthly'),
        compute_summary(merged_df, 'Quarter', np.mean, 'Quarterly'),
        compute_summary(merged_df, 'Quarter', np.median, 'Quarterly'),
        compute_summary(merged_df, 'Year', np.mean, 'Annual'),
        compute_summary(merged_df, 'Year', np.median, 'Annual'),
    ], ignore_index=True)

    summary_csv = os.path.join(out_dir, src["summary_csv"])
    summary_df.to_csv(summary_csv, index=False)
    print(f"  Summary CSV saved: {summary_csv}")

    # Boxplots by Part C
    print("  Generating boxplots...")
    plot_df = merged_df[['PartC'] + value_cols].copy()
    plot_df_melted = plot_df.melt(
        id_vars='PartC', value_vars=value_cols,
        var_name='Scenario', value_name='Value',
    ).dropna()
    plot_df_melted['Scenario'] = plot_df_melted['Scenario'].replace(
        {CLIMATE_SETS[product]['name']: CLIMATE_SETS[product]['label']})

    for partc in plot_df_melted['PartC'].unique():
        partc_df = plot_df_melted[plot_df_melted['PartC'] == partc]

        plt.figure(figsize=(6, 6))
        sns.boxplot(
            x='Scenario', y='Value', data=partc_df, width=0.6,
            showfliers=False,
            boxprops=dict(facecolor='skyblue', edgecolor='black'),
            medianprops=dict(color='red'),
            whiskerprops=dict(color='black'),
            capprops=dict(color='black'),
        )

        for i, scenario in enumerate(partc_df['Scenario'].unique()):
            mean_val = partc_df[partc_df['Scenario'] == scenario]['Value'].mean()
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

    n_plots = plot_df_melted['PartC'].nunique()
    print(f"  {n_plots} boxplots saved to: {out_dir}")


# -- VALIDATION MODE -----------------------------------------------------------

def to_validation_csv(df, start_wy, end_wy):
    """Delivery rows (Part B, Part C, Year, Month, Value) of a wide frame, through
    utils.csv_io.to_validation_df."""
    return csv_io.to_validation_df(df, start_wy, end_wy)


def run_validation(source_key, src, product):
    """Write the delivery CSV of a source's set run, within utils.paths.DELIVERY_WY."""
    print(f"\n{'-' * 60}")
    print(f"  Validation: {src['label']}")
    print(f"{'-' * 60}")

    dss_path = run_dss(src, set_run(product))
    if not dss_path.exists():
        raise FileNotFoundError(f"{source_key}: DSS not found: {dss_path}")

    excel_partcs, _ = load_inventory(src["inv_filter"])
    print(f"  Inventory SVs: {len(excel_partcs)}")

    df = extract_dss_data(str(dss_path), excel_partcs)
    if df.empty:
        raise ValueError(f"{source_key}: no data extracted from {dss_path}")
    print(f"  Extracted: {df.shape[1]} variables, "
          f"{df.index.min().strftime('%Y-%m')} - {df.index.max().strftime('%Y-%m')}")

    val_df = to_validation_csv(df, *DELIVERY_WY)
    if val_df.empty:
        raise ValueError(f"{source_key}: no data of {dss_path} in WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}")

    out_file = csv_io.write_delivery_csv(val_df, delivery_dir(OUTPUT_ROOT, product),
                                         src["validate_stem"], product)

    n_vars = val_df.groupby(['Part B', 'Part C']).ngroups
    print(f"  Written: {out_file}")
    print(f"  Variables: {n_vars}  |  Rows: {len(val_df):,}")


# -- BASELINE COMPARISON -------------------------------------------------------

def mean_annual(df):
    """Mean over DELIVERY_WY of each column's water-year total (TAF per year from monthly TAF); a
    year missing a month gives NaN."""
    wy = water_year(df.index.year, df.index.month)
    df = df[(wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])]
    return df.groupby(water_year(df.index.year, df.index.month)).sum(min_count=12).mean()


def sv_group(part_b, part_c):
    """Bar segment of an SV: its applied water group, or all SVs of its Part C."""
    if part_c == "APPLIED-WATER":
        return AW_GROUPS.get(part_b.split("_")[0], "Applied water, other")
    return "All SVs of the Part C"


def plot_partc_differences(rows, label, path):
    """Stacked bars of the annual difference by Part C, labelled with the total and percent."""
    totals = rows.groupby("Part C")[["baseline_TAF_per_yr", "set_TAF_per_yr", "diff_TAF_per_yr"]].sum()
    order = [c for c in PARTC_ORDER if c in totals.index] + sorted(set(totals.index) - set(PARTC_ORDER))
    totals = totals.reindex(order)
    by_group = rows.groupby(["Part C", "group"])["diff_TAF_per_yr"].sum()
    groups = [g for g in [*AW_GROUPS.values(), "Applied water, other", "All SVs of the Part C"]
              if g in rows["group"].unique()]
    palette = sns.color_palette("colorblind")
    colors = {g: palette[i] for i, g in enumerate(groups[:-1])}
    colors[groups[-1]] = "0.55"

    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    x = np.arange(len(order))
    pos, neg = np.zeros(len(order)), np.zeros(len(order))
    for g in groups:
        v = np.array([by_group.get((c, g), 0.0) for c in order])
        bottom = np.where(v >= 0, pos, neg)
        ax.bar(x, v, bottom=bottom, width=0.6, color=colors[g], label=g)
        pos, neg = pos + np.clip(v, 0, None), neg + np.clip(v, None, 0)
    span = max(pos.max(), -neg.min(), 1.0)
    for i, c in enumerate(order):
        d, base = totals.at[c, "diff_TAF_per_yr"], totals.at[c, "baseline_TAF_per_yr"]
        pct = 100 * d / base if base else np.nan
        y = pos[i] + 0.03 * span if d >= 0 else neg[i] - 0.03 * span
        ax.text(i, y, f"{d:+,.0f}\n({pct:+.1f}%)", ha="center", va="bottom" if d >= 0 else "top", fontsize=7)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylim(neg.min() - 0.25 * span, pos.max() + 0.25 * span)
    ax.set_xticks(x, [c.replace("-", "-\n") for c in order], fontsize=7)
    ax.set_ylabel("Difference in mean annual volume (TAF/yr)")
    ax.set_title(f"CalSimHydro SVs, {label} minus the CalSim 3 baseline, "
                 f"WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}", fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def run_baseline_comparison(product):
    """The SVs of all sources of the set against the CalSim 3 baseline: mean annual volumes per SV
    and by Part C."""
    print(f"\n{'-' * 60}")
    print(f"  Baseline comparison: {', '.join(SOURCES)} against {BASELINE_DSS.name}")
    print(f"{'-' * 60}")
    sets = {}
    for key in SOURCES:
        src = SOURCES[key]
        dss_path = run_dss(src, set_run(product))
        if not dss_path.exists():
            raise FileNotFoundError(f"{key}: DSS not found: {dss_path}")
        excel_partcs, _ = load_inventory(src["inv_filter"])
        for name, value in mean_annual(extract_dss_data(str(dss_path), excel_partcs)).items():
            part_b, part_c = name.split("/", 1)
            sets[(part_b.upper(), part_c.upper())] = (key, value)
    if not sets:
        print("  WARNING: no SVs to compare")
        return

    with dss_io.open_dss(str(BASELINE_DSS), version=6, catalog_flag=True) as dss:
        got = dss_io.read_monthly_series(dss, set(sets), f"{DELIVERY_WY[0] - 1}-10-31",
                                         f"{DELIVERY_WY[1]}-09-30")
    absent = sorted(k for k in sets if k not in got)
    if absent:
        print(f"  {len(absent)} SVs not in the baseline, left out: {['/'.join(k) for k in absent][:10]}")
    base = mean_annual(pd.DataFrame({k: got[k] for k in sets if k in got}))

    rows = pd.DataFrame([
        {"Part B": b, "Part C": c, "source": sets[(b, c)][0], "group": sv_group(b, c),
         "baseline_TAF_per_yr": base[(b, c)], "set_TAF_per_yr": sets[(b, c)][1]}
        for (b, c) in sets if (b, c) in got])
    rows["diff_TAF_per_yr"] = rows["set_TAF_per_yr"] - rows["baseline_TAF_per_yr"]
    rows["diff_pct"] = 100 * rows["diff_TAF_per_yr"] / rows["baseline_TAF_per_yr"].where(
        rows["baseline_TAF_per_yr"] != 0)

    out_dir = OUTPUT_ROOT / CLIMATE_SETS[product]["name"] / "baseline"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows.sort_values(["Part C", "Part B"]).to_csv(out_dir / "annual_difference_by_sv.csv", index=False,
                                                   float_format="%.4f")
    partc = rows.groupby(["Part C", "group"])[["baseline_TAF_per_yr", "set_TAF_per_yr",
                                               "diff_TAF_per_yr"]].sum()
    partc["n_svs"] = rows.groupby(["Part C", "group"]).size()
    partc["diff_pct"] = 100 * partc["diff_TAF_per_yr"] / partc["baseline_TAF_per_yr"]
    partc.to_csv(out_dir / "annual_difference_by_partc.csv", float_format="%.3f")
    plot_partc_differences(rows, CLIMATE_SETS[product]["label"], out_dir / "annual_difference_by_partc.png")

    totals = rows.groupby("Part C")[["baseline_TAF_per_yr", "set_TAF_per_yr", "diff_TAF_per_yr"]].sum()
    totals["diff_pct"] = 100 * totals["diff_TAF_per_yr"] / totals["baseline_TAF_per_yr"]
    print(f"  {len(rows)} SVs, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}, TAF/yr:")
    print(totals.round(1).to_string())
    print(f"  Written: {out_dir}")


# -- MAIN ---------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Postprocess the CalSimHydro DSS outputs of a climate set.",
    )
    parser.add_argument(
        "--product", choices=list(DELIVERY), required=True,
        help="Climate set: historical (Historical_Unsplit) or A",
    )
    parser.add_argument(
        "--sources", nargs="+",
        choices=list(SOURCES.keys()), default=list(SOURCES.keys()),
        help="DSS sources to process (default: all)",
    )
    parser.add_argument(
        "--skip-compare", action="store_true", default=False,
        help="Skip the merged CSV, summary statistics and boxplots",
    )
    parser.add_argument(
        "--skip-validate", action="store_true", default=False,
        help="Skip validation CSV extraction",
    )
    parser.add_argument(
        "--skip-baseline", action="store_true", default=False,
        help="Skip the comparison with the CalSim 3 baseline SVs",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    print("=" * 80)
    print(f"CalSimHydro -- {CLIMATE_SETS[args.product]['name']} Postprocessing")
    print(f"Sources: {', '.join(args.sources)}")
    print(f"Compare: {'yes' if not args.skip_compare else 'skip'}")
    print(f"Validate: {'yes' if not args.skip_validate else 'skip'}")
    print(f"Baseline: {'yes' if not args.skip_baseline else 'skip'}")
    print(f"Period: WY {DELIVERY_WY[0]}-{DELIVERY_WY[1]}")
    print("=" * 80)

    for key in args.sources:
        src = SOURCES[key]
        if not args.skip_compare:
            run_comparison(key, src, args.product)
        if not args.skip_validate:
            run_validation(key, src, args.product)
    if not args.skip_baseline:
        if set(args.sources) == set(SOURCES):
            run_baseline_comparison(args.product)
        else:
            print(f"\nBaseline comparison skipped: it needs all sources ({' '.join(SOURCES)}), "
                  f"so {OUTPUT_ROOT.name}/{CLIMATE_SETS[args.product]['name']}/baseline/ stays as it is")

    print(f"\n{'=' * 80}")
    print("Postprocessing complete.")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
