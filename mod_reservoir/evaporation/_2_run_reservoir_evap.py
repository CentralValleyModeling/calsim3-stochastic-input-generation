"""
Reservoir Evaporation Processing Script
=======================================
Monthly evaporation rate (in/month) of the CalSim 3.0 reservoirs by the Hargreaves-Samani method
(evaporation.py), from the daily climate data of one set at the cell nearest each reservoir,
as ER_<CODE>/EVAPORATION-RATE.

Inputs
------
- WGEN daily climate data of the --product set (utils.wgen.read_met, through evaporation.py)
- reference/reservoir_parameters.json (_0_extract_reservoir_database.py --extract)
- --product A figures: <generated>/mod_reservoir/evaporation/output/_1_excel_to_python_validation/
  validation_results.csv and reservoir_details/<CODE>.csv
- --compare-a: the Product A combined_evaporation.csv and the Product B chunk CSVs below
- Historical_Unsplit and Product A: <base>/CalSim3/__calsim_sv_default__.dss, the CalSim 3
  baseline ER_<CODE>/EVAPORATION-RATE

Outputs
-------
Under <generated>/mod_reservoir/evaporation/output/_2_run_reservoir_evap/, <set> being
Historical_Unsplit or Product_A:
- <set>/individual_reservoirs/<Sacramento_Valley|San_Joaquin_Valley|Other>/<CODE>.csv,
  Oct 1921 - Sep 2018
- <set>/combined_evaporation.csv (month x reservoir) and <set>/summary_statistics.csv
- _historical_unsplit_validation/_reservoir_evaporation_historicalUnsplit_1922_2018.csv,
  _product_a_validation/_reservoir_evaporation_productA_1922_2018.csv
- <set>/baseline/annual_evaporation_by_reservoir.csv and annual_evaporation_vs_baseline.png: mean
  annual evaporation of each reservoir against the CalSim 3 baseline over utils.paths.DELIVERY_WY
  (after a run of every reservoir, or alone with --compare-baseline)
- Product_A/figures/annual_evaporation_distribution.png, temperature_range_comparison.png,
  climate_variable_comparison.png (--product A)
- _product_b_final/reservoir_evaporation_productB_n01.csv ... _n10.csv (--product B)
- _compare_ab/comparison_monthly_aggregated.csv and comparison_monthly_by_reservoir.csv: monthly
  means of Product A and of each Product B chunk (--compare-a)

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Reservoir codes after --product historical or A rerun only those reservoirs' individual files
and rebuild the delivery CSV from every individual file; the combined, summary, baseline and
figure outputs stay as they are. Product B takes no codes.

Dependencies
------------
evaporation.py; utils.paths, utils.csv_io, utils.dss_io, utils.wgen, utils.wgen_calendar;
pydsstools, matplotlib

Usage
-----
    python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product historical
    python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product B
    python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product A FOLSM SHSTA
    python mod_reservoir/evaporation/_2_run_reservoir_evap.py --product historical --compare-baseline
    python mod_reservoir/evaporation/_2_run_reservoir_evap.py --compare-a
"""

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils import dss_io
from utils.csv_io import write_delivery_csv
from utils.paths import DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir, get_module_generated_dir
from utils.wgen import dates
from utils.wgen_calendar import N_CHUNKS, label, water_year, write_chunk_csvs

_gen = get_module_generated_dir("mod_reservoir/evaporation")
BASELINE_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"

from evaporation import (
    EvaporationCalculator,
    reservoir_climate,
    get_all_reservoir_codes,
    get_reservoir_info
)

_MONTH_NAMES = {
    1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr', 5: 'May', 6: 'Jun',
    7: 'Jul', 8: 'Aug', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec',
}

#: First and last day of a single series' delivery window, utils.paths.DELIVERY_WY
DELIVERY_START = f'{DELIVERY_WY[0] - 1}-10-01'
DELIVERY_END = f'{DELIVERY_WY[1]}-09-30'
DELIVERY_SPAN = f'Oct {DELIVERY_WY[0] - 1} - Sep {DELIVERY_WY[1]}'


def process_reservoir(
    reservoir_code: str,
    product: str,
    output_dir: str,
    start_date: str = DELIVERY_START,
    end_date: str = DELIVERY_END,
) -> pd.DataFrame:
    """
    Monthly evaporation (in/month) of one reservoir in the climate set ``product``.

    A single series keeps the days from ``start_date`` to ``end_date``, is written to
    ``output_dir``/individual_reservoirs/<region>/<CODE>.csv and is returned as evaporation_in
    on month-end dates. Product B is returned whole as Year, Month (stamp months) and
    evaporation_in, and is not written.
    """
    daily = reservoir_climate(reservoir_code, product)
    calc = EvaporationCalculator(reservoir_code)
    if product == 'B':
        return calc.process_daily_to_monthly(daily)

    day = dates(daily)
    evap = calc.process_daily_to_monthly(daily[(day >= start_date) & (day <= end_date)])
    month_end = pd.DatetimeIndex(pd.to_datetime(dict(year=evap['Year'], month=evap['Month'], day=1))
                                 + pd.offsets.MonthEnd(0))
    evap_df = pd.DataFrame({'evaporation_in': evap['evaporation_in'].to_numpy()}, index=month_end)

    params = get_reservoir_info(reservoir_code)
    region_folder = params['region'].replace(' ', '_').replace('/', '_')
    output_path = Path(output_dir) / 'individual_reservoirs' / region_folder
    output_path.mkdir(parents=True, exist_ok=True)
    evap_df.to_csv(output_path / f'{reservoir_code}.csv')
    return evap_df


def process_reservoirs(
    product: str,
    output_dir: str,
    reservoir_codes: list = None,
    start_date: str = DELIVERY_START,
    end_date: str = DELIVERY_END,
) -> dict:
    """:func:`process_reservoir` of each of ``reservoir_codes`` (default all); returns the frames
    by reservoir code."""
    if reservoir_codes is None:
        reservoir_codes = get_all_reservoir_codes()

    print("="*80)
    print(f"{CLIMATE_SETS[product]['name']} Reservoir Evaporation Processing")
    print("="*80)
    if product != 'B':
        print(f"Period: {start_date} to {end_date}")
    print(f"Reservoirs: {len(reservoir_codes)}")
    print(f"Output:   {output_dir}")
    print("="*80)

    results = {}
    start_time = time.time()

    for i, code in enumerate(reservoir_codes, 1):
        print(f"[{i:3d}/{len(reservoir_codes)}] {code:6s}: ", end='', flush=True)
        evap_df = process_reservoir(code, product, output_dir, start_date, end_date)
        results[code] = evap_df
        annual_avg = evap_df['evaporation_in'].mean() * 12
        print(f"OK {len(evap_df):4d} months | {annual_avg:5.1f} in/yr")

    elapsed = time.time() - start_time

    print("\n" + "="*80)
    print(f"Completed: {len(results)}/{len(reservoir_codes)} reservoirs")
    print(f"Time: {elapsed:.1f} seconds ({elapsed/len(reservoir_codes):.2f} s/reservoir)")
    print("="*80)

    return results


def create_combined_output(
    results: dict,
    output_file: str
):
    """Write the evaporation of every reservoir to ``output_file``, a column per reservoir."""
    if len(results) == 0:
        return

    all_data = []
    for code, df in results.items():
        df_copy = df[['evaporation_in']].copy()
        df_copy.columns = [code]
        all_data.append(df_copy)

    combined = pd.concat(all_data, axis=1)

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_file)

    print(f"\nCombined output: {output_file}")
    print(f"  {combined.shape[0]} months x {combined.shape[1]} reservoirs")


def create_summary_statistics(
    results: dict,
    output_file: str
):
    """Write a row of location and evaporation statistics per reservoir to ``output_file``."""
    if len(results) == 0:
        return

    summary_data = []

    for code, df in results.items():
        params = get_reservoir_info(code)

        summary_data.append({
            'reservoir': code,
            'latitude': params['latitude'],
            'longitude': params['longitude'],
            'elevation_ft': params['elevation_ft'],
            'mean_monthly_in': df['evaporation_in'].mean(),
            'annual_total_in': df['evaporation_in'].mean() * 12,
            'min_monthly_in': df['evaporation_in'].min(),
            'max_monthly_in': df['evaporation_in'].max()
        })

    summary_df = pd.DataFrame(summary_data)
    summary_df = summary_df.sort_values('reservoir')

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_df.to_csv(output_file, index=False)

    print(f"\nSummary statistics: {output_file}")

    print("\nStatistics:")
    print(f"  Mean annual evaporation: {summary_df['annual_total_in'].mean():.2f} in/yr")
    print(f"  Range: {summary_df['annual_total_in'].min():.2f} - {summary_df['annual_total_in'].max():.2f} in/yr")


def create_validation_csv(product, output_dir=None):
    """
    Write the delivery CSV of ``product`` (historical or A) over utils.paths.DELIVERY_WY from
    every file under ``output_dir``/individual_reservoirs/ (default the set's output folder).
    """
    start_wy, end_wy = DELIVERY_WY
    if output_dir is None:
        output_dir = _gen / 'output' / '_2_run_reservoir_evap' / CLIMATE_SETS[product]['name']
    validation_dir = delivery_dir(_gen / 'output' / '_2_run_reservoir_evap', product)
    individual_dir = Path(output_dir) / 'individual_reservoirs'
    if not individual_dir.exists():
        print(f"Error: {individual_dir} not found. Run _2_run_reservoir_evap.py first.")
        return

    start_date = pd.Timestamp(start_wy - 1, 10, 1)
    end_date = pd.Timestamp(end_wy, 9, 30)

    print("=" * 80)
    print(f"Creating {CLIMATE_SETS[product]['name']} Delivery CSV")
    print("=" * 80)
    print(f"Period: WY {start_wy}-{end_wy} ({start_date.strftime('%b %Y')} - {end_date.strftime('%b %Y')})")
    print(f"Source: {individual_dir}")

    all_rows = []

    for region_dir in sorted(individual_dir.iterdir()):
        if not region_dir.is_dir():
            continue

        region_name = region_dir.name.replace('_', ' ')
        csv_files = sorted(region_dir.glob('*.csv'))
        print(f"\n  {region_name}: {len(csv_files)} reservoirs")

        for csv_file in csv_files:
            reservoir_code = csv_file.stem

            # Index: month-end dates; column: evaporation_in
            df = pd.read_csv(csv_file, index_col=0, parse_dates=True)

            mask = (df.index >= start_date) & (df.index <= end_date)
            df_filtered = df.loc[mask].copy()

            if len(df_filtered) == 0:
                print(f"    {reservoir_code}: no data in validation period")
                continue

            part_b = f'ER_{reservoir_code}'
            part_c = 'EVAPORATION-RATE'

            for date, row in df_filtered.iterrows():
                all_rows.append({
                    'Part B': part_b,
                    'Part C': part_c,
                    'Year': date.year,
                    'Month': date.month,
                    'Value': row['evaporation_in']
                })

            print(f"    {reservoir_code}: {len(df_filtered)} months")

    if len(all_rows) == 0:
        print("\nNo data found for validation period.")
        return

    result_df = pd.DataFrame(all_rows)
    result_df = result_df.sort_values(['Part B', 'Year', 'Month']).reset_index(drop=True)

    output_file = write_delivery_csv(result_df, validation_dir, '_reservoir_evaporation', product)

    n_reservoirs = result_df['Part B'].nunique()
    print(f"\n{'=' * 80}")
    print(f"Delivery CSV: {output_file}")
    print(f"  {n_reservoirs} reservoirs x {len(result_df)} total rows")
    print(f"  Period: WY {start_wy}-{end_wy}")
    print("=" * 80)


def create_product_b_chunk_outputs(
    results: dict,
    output_dir: str
):
    """Write Product B evaporation as the 10 chunk CSVs of utils.wgen_calendar (100 WYs each,
    labelled WY1922-2021)."""
    if not results:
        return
    table = pd.concat([
        label('B', df[['Year', 'Month', 'evaporation_in']])
        .rename(columns={'evaporation_in': 'Value'})
        .assign(**{'Part B': f"ER_{code}", 'Part C': 'EVAPORATION-RATE'})
        for code, df in results.items()], ignore_index=True)
    paths = write_chunk_csvs(table, output_dir, 'reservoir_evaporation_productB')
    print(f"\nProduct B: {len(paths)} chunk files, {len(results)} reservoirs: {output_dir}")


def create_temperature_range_boxplot(
    output_dir: str
):
    """
    Write ``output_dir``/figures/temperature_range_comparison.png: by region, box plots of each
    reservoir's mean Tmax - Tmin over the delivery window, from the workbook months of
    _1_excel_to_python_validation.py (Original) and from Product A's daily climate data.
    """
    output_path = Path(output_dir)

    # validation_results.csv gives each reservoir's region
    val_file = _gen / 'output' / '_1_excel_to_python_validation' / 'validation_results.csv'
    if not val_file.exists():
        print("\nWarning: Validation results not found. Run _1_excel_to_python_validation.py first.")
        return

    val_df = pd.read_csv(val_file)
    reservoir_details_dir = _gen / 'output' / '_1_excel_to_python_validation' / 'reservoir_details'

    print("\n" + "="*80)
    print("Creating Monthly Temperature Range Comparison Figure")
    print("="*80)

    # Store mean DTR per reservoir: {source: {region: [values]}}
    dtr_data = {
        'Original': {'Sacramento Valley': [], 'San Joaquin Valley': [], 'Other': []},
        'Product A': {'Sacramento Valley': [], 'San Joaquin Valley': [], 'Other': []}
    }

    for _, row in val_df.iterrows():
        res_code = row['reservoir_code']
        region = row['region']

        # --- Original (validation detail CSV) ---
        detail_file = reservoir_details_dir / f"{res_code}.csv"
        if detail_file.exists():
            detail_df = pd.read_csv(detail_file)
            detail_df['date'] = pd.to_datetime(detail_df['date'])
            filtered = detail_df[
                (detail_df['date'] >= DELIVERY_START) &
                (detail_df['date'] <= DELIVERY_END)
            ]
            if len(filtered) > 0 and 'tmax_c' in filtered.columns and 'tmin_c' in filtered.columns:
                orig_dtr = (filtered['tmax_c'] - filtered['tmin_c']).mean()
                dtr_data['Original'][region].append(orig_dtr)

        # --- Product A (daily WGEN data) ---
        try:
            daily = reservoir_climate(res_code, 'A')
            daily = daily.set_index(dates(daily)).loc[DELIVERY_START:DELIVERY_END]
            if len(daily) > 0:
                monthly = daily.resample('ME').mean()
                monthly_dtr = monthly['tmax'] - monthly['tmin']
                dtr_data['Product A'][region].append(monthly_dtr.mean())
        except Exception as e:
            print(f"    {res_code} Product A DTR error: {e}")

    n_orig = sum(len(v) for v in dtr_data['Original'].values())
    n_pa = sum(len(v) for v in dtr_data['Product A'].values())
    print(f"Original reservoirs loaded: {n_orig}")
    print(f"Product A reservoirs loaded: {n_pa}")

    if n_orig == 0 or n_pa == 0:
        print("Insufficient data for temperature range comparison.")
        return

    # --- Create figure ---
    fig, ax = plt.subplots(figsize=(6.5, 4))

    regions = ['Sacramento Valley', 'San Joaquin Valley', 'Other']
    region_colors = ['#1f77b4', '#ff7f0e', '#2ca02c']

    positions_list = []
    labels = []

    for i, (region, color) in enumerate(zip(regions, region_colors)):
        orig_vals = dtr_data['Original'][region]
        pa_vals = dtr_data['Product A'][region]

        if len(orig_vals) == 0 and len(pa_vals) == 0:
            continue

        pos_orig = i * 3
        pos_pa = i * 3 + 1

        if len(orig_vals) > 0:
            ax.boxplot(
                [orig_vals], positions=[pos_orig], widths=0.7,
                patch_artist=True, showfliers=False,
                boxprops=dict(facecolor=color, alpha=0.4, edgecolor=color, linewidth=1),
                medianprops=dict(color='darkred', linewidth=1.5),
                whiskerprops=dict(color=color, linewidth=1),
                capprops=dict(color=color, linewidth=1)
            )

        if len(pa_vals) > 0:
            ax.boxplot(
                [pa_vals], positions=[pos_pa], widths=0.7,
                patch_artist=True, showfliers=False,
                boxprops=dict(facecolor=color, alpha=0.9, edgecolor=color, linewidth=1),
                medianprops=dict(color='darkred', linewidth=1.5),
                whiskerprops=dict(color=color, linewidth=1),
                capprops=dict(color=color, linewidth=1)
            )

        positions_list.append((pos_orig + pos_pa) / 2)
        n_res = max(len(orig_vals), len(pa_vals))
        labels.append(f"{region}\n(n={n_res} reservoirs)")

    legend_elements = [
        Patch(facecolor='gray', alpha=0.4, edgecolor='black', linewidth=1, label='Original (Excel)'),
        Patch(facecolor='gray', alpha=0.9, edgecolor='black', linewidth=1, label='Product A (WGEN)')
    ]
    ax.legend(handles=legend_elements, fontsize=7, loc='upper left', framealpha=0.9)

    ax.set_xticks(positions_list)
    ax.set_xticklabels(labels, fontsize=7)
    ax.tick_params(axis='y', labelsize=7)
    ax.set_ylabel('Mean Monthly Temperature Range (degC)', fontsize=7, fontweight='bold')
    ax.set_title(
        'Monthly Temperature Range (Tmax - Tmin) by Region\n'
        f'Average per Reservoir for {DELIVERY_SPAN}',
        fontsize=7, fontweight='bold', pad=10
    )
    ax.grid(True, alpha=0.3, axis='y')

    all_orig = [v for vals in dtr_data['Original'].values() for v in vals]
    all_pa = [v for vals in dtr_data['Product A'].values() for v in vals]

    stats_text = (
        f"Original:   {np.min(all_orig):.1f} - {np.max(all_orig):.1f} degC  "
        f"(mean: {np.mean(all_orig):.1f})\n"
        f"Product A:  {np.min(all_pa):.1f} - {np.max(all_pa):.1f} degC  "
        f"(mean: {np.mean(all_pa):.1f})"
    )
    ax.text(
        0.98, 0.98, stats_text, transform=ax.transAxes,
        bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.85),
        fontsize=7, verticalalignment='top', horizontalalignment='right',
        family='monospace'
    )

    plt.tight_layout()

    fig_dir = output_path / 'figures'
    fig_dir.mkdir(parents=True, exist_ok=True)
    output_file = fig_dir / 'temperature_range_comparison.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\nFigure saved: {output_file}")
    plt.close()


def create_climate_boxplots(
    output_dir: str
):
    """
    Write ``output_dir``/figures/climate_variable_comparison.png: by region, box plots of each
    reservoir's mean monthly Tmin and Tmax over the delivery window, from the workbook months
    (Original) and from Product A's daily climate data.
    """
    output_path = Path(output_dir)

    val_file = _gen / 'output' / '_1_excel_to_python_validation' / 'validation_results.csv'
    if not val_file.exists():
        print("\nWarning: Validation results not found. Run _1_excel_to_python_validation.py first.")
        return

    val_df = pd.read_csv(val_file)
    reservoir_details_dir = _gen / 'output' / '_1_excel_to_python_validation' / 'reservoir_details'

    print("\n" + "="*80)
    print("Creating Climate Variable Comparison Figures")
    print("="*80)

    # Data structure: {variable: {source: {region: [mean_values]}}}
    regions = ['Sacramento Valley', 'San Joaquin Valley', 'Other']
    variables = {
        'tmin_c':    {'label': 'Avg Monthly Tmin (deg C)',  'has_original': True, 'wgen': 'tmin'},
        'tmax_c':    {'label': 'Avg Monthly Tmax (deg C)',  'has_original': True, 'wgen': 'tmax'},
    }
    climate_data = {}
    for var in variables:
        climate_data[var] = {
            'Original':  {r: [] for r in regions},
            'Product A': {r: [] for r in regions}
        }

    for _, row in val_df.iterrows():
        res_code = row['reservoir_code']
        region = row['region']

        # --- Original (validation detail CSV): tmin, tmax only ---
        detail_file = reservoir_details_dir / f"{res_code}.csv"
        if detail_file.exists():
            detail_df = pd.read_csv(detail_file)
            detail_df['date'] = pd.to_datetime(detail_df['date'])
            filtered = detail_df[
                (detail_df['date'] >= DELIVERY_START) &
                (detail_df['date'] <= DELIVERY_END)
            ]
            if len(filtered) > 0:
                if 'tmin_c' in filtered.columns:
                    climate_data['tmin_c']['Original'][region].append(
                        filtered['tmin_c'].mean()
                    )
                if 'tmax_c' in filtered.columns:
                    climate_data['tmax_c']['Original'][region].append(
                        filtered['tmax_c'].mean()
                    )

        # --- Product A (daily WGEN data): tmin, tmax ---
        try:
            daily = reservoir_climate(res_code, 'A')
            daily = daily.set_index(dates(daily)).loc[DELIVERY_START:DELIVERY_END]
            if len(daily) > 0:
                monthly = daily.resample('ME').mean()
                for var, info in variables.items():
                    climate_data[var]['Product A'][region].append(monthly[info['wgen']].mean())
        except Exception as e:
            print(f"    {res_code} climate load error: {e}")

    # --- Create 1x2 figure ---
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.5))
    region_colors = ['#1f77b4', '#ff7f0e', '#2ca02c']

    for ax, (var, var_info) in zip(axes, variables.items()):
        positions_list = []
        labels = []
        has_orig = var_info['has_original']
        spacing = 3 if has_orig else 2

        for i, (region, color) in enumerate(zip(regions, region_colors)):
            pa_vals = climate_data[var]['Product A'][region]
            orig_vals = climate_data[var]['Original'][region] if has_orig else []

            if len(pa_vals) == 0 and len(orig_vals) == 0:
                continue

            if has_orig:
                pos_orig = i * spacing
                pos_pa = i * spacing + 1

                if len(orig_vals) > 0:
                    ax.boxplot(
                        [orig_vals], positions=[pos_orig], widths=0.7,
                        patch_artist=True, showfliers=False,
                        boxprops=dict(facecolor=color, alpha=0.4, edgecolor=color, linewidth=1),
                        medianprops=dict(color='darkred', linewidth=1.5),
                        whiskerprops=dict(color=color, linewidth=1),
                        capprops=dict(color=color, linewidth=1)
                    )
                if len(pa_vals) > 0:
                    ax.boxplot(
                        [pa_vals], positions=[pos_pa], widths=0.7,
                        patch_artist=True, showfliers=False,
                        boxprops=dict(facecolor=color, alpha=0.9, edgecolor=color, linewidth=1),
                        medianprops=dict(color='darkred', linewidth=1.5),
                        whiskerprops=dict(color=color, linewidth=1),
                        capprops=dict(color=color, linewidth=1)
                    )
                positions_list.append((pos_orig + pos_pa) / 2)
            else:
                pos = i * spacing
                if len(pa_vals) > 0:
                    ax.boxplot(
                        [pa_vals], positions=[pos], widths=0.7,
                        patch_artist=True, showfliers=False,
                        boxprops=dict(facecolor=color, alpha=0.9, edgecolor=color, linewidth=1),
                        medianprops=dict(color='darkred', linewidth=1.5),
                        whiskerprops=dict(color=color, linewidth=1),
                        capprops=dict(color=color, linewidth=1)
                    )
                positions_list.append(pos)

            n_res = max(len(pa_vals), len(orig_vals))
            labels.append(f"{region}\n(n={n_res})")

        ax.set_xticks(positions_list)
        ax.set_xticklabels(labels, fontsize=7)
        ax.tick_params(axis='y', labelsize=7)
        ax.set_ylabel(var_info['label'], fontsize=7, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='y')

    fig.suptitle(
        f'Climate Variable Comparison by Region ({DELIVERY_SPAN})',
        fontsize=7, fontweight='bold', y=1.02
    )

    legend_elements = [
        Patch(facecolor='gray', alpha=0.4, edgecolor='black', linewidth=1, label='Original (Excel)'),
        Patch(facecolor='gray', alpha=0.9, edgecolor='black', linewidth=1, label='Product A (WGEN)')
    ]
    axes[0].legend(handles=legend_elements, fontsize=7, loc='upper left', framealpha=0.9)

    plt.tight_layout()

    fig_dir = output_path / 'figures'
    fig_dir.mkdir(parents=True, exist_ok=True)
    output_file = fig_dir / 'climate_variable_comparison.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\nFigure saved: {output_file}")
    plt.close()


def create_annual_boxplot(
    output_dir: str
):
    """
    Write ``output_dir``/figures/annual_evaporation_distribution.png: by region, box plots of
    each reservoir's mean water-year evaporation over the delivery window from the workbook
    (Excel), from evaporation.py on the workbook temperatures (Validation) and from Product A
    (``output_dir``/individual_reservoirs/).
    """
    output_path = Path(output_dir)
    
    val_file = _gen / 'output' / '_1_excel_to_python_validation' / 'validation_results.csv'
    if not val_file.exists():
        print("\nWarning: Validation results not found. Run _1_excel_to_python_validation.py first.")
        return
    
    val_df = pd.read_csv(val_file)
    
    print("\n" + "="*80)
    print("Creating Annual Evaporation Distribution Figure")
    print("="*80)
    
    reservoir_details_dir = _gen / 'output' / '_1_excel_to_python_validation' / 'reservoir_details'
    product_a_dir = output_path / 'individual_reservoirs'
    
    annual_avg_data = {
        'Excel': {'Sacramento Valley': [], 'San Joaquin Valley': [], 'Other': []},
        'Validation': {'Sacramento Valley': [], 'San Joaquin Valley': [], 'Other': []},
        'Product A': {'Sacramento Valley': [], 'San Joaquin Valley': [], 'Other': []}
    }
    
    for idx, row in val_df.iterrows():
        res_code = row['reservoir_code']
        region = row['region']
        detail_file = reservoir_details_dir / f"{res_code}.csv"
        
        if detail_file.exists():
            detail_df = pd.read_csv(detail_file)
            detail_df['date'] = pd.to_datetime(detail_df['date'])
            
            filtered = detail_df[(detail_df['date'] >= DELIVERY_START) & 
                                (detail_df['date'] <= DELIVERY_END)]
            
            if len(filtered) > 0:
                filtered = filtered.copy()
                filtered['water_year'] = filtered['date'].apply(
                    lambda x: x.year if x.month < 10 else x.year + 1
                )
                
                excel_annual_avg = filtered.groupby('water_year')['excel_evap_in'].sum().mean()
                python_annual_avg = filtered.groupby('water_year')['python_evap_in'].sum().mean()
                
                annual_avg_data['Excel'][region].append(excel_annual_avg)
                annual_avg_data['Validation'][region].append(python_annual_avg)
    
    for region_name in ['Sacramento_Valley', 'San_Joaquin_Valley', 'Other']:
        region_display = region_name.replace('_', ' ')
        region_dir = product_a_dir / region_name
        
        if region_dir.exists():
            for res_file in region_dir.glob('*.csv'):
                res_code = res_file.stem
                
                if res_code in val_df['reservoir_code'].values:
                    pa_df = pd.read_csv(res_file)
                    
                    # The date column is the unnamed index of process_reservoir's CSV
                    if 'Unnamed: 0' in pa_df.columns:
                        pa_df['date'] = pd.to_datetime(pa_df['Unnamed: 0'])
                    else:
                        pa_df['date'] = pd.to_datetime(pa_df['date'])
                    
                    pa_filtered = pa_df[(pa_df['date'] >= DELIVERY_START) & 
                                       (pa_df['date'] <= DELIVERY_END)]
                    
                    if len(pa_filtered) > 0:
                        pa_filtered = pa_filtered.copy()
                        pa_filtered['water_year'] = pa_filtered['date'].apply(
                            lambda x: x.year if x.month < 10 else x.year + 1
                        )
                        pa_annual_avg = pa_filtered.groupby('water_year')['evaporation_in'].sum().mean()
                        annual_avg_data['Product A'][region_display].append(pa_annual_avg)
    
    print(f"Excel data loaded: {sum(len(v) for v in annual_avg_data['Excel'].values())} reservoirs")
    print(f"Validation data loaded: {sum(len(v) for v in annual_avg_data['Validation'].values())} reservoirs")
    print(f"Product A data loaded: {sum(len(v) for v in annual_avg_data['Product A'].values())} reservoirs")
    
    fig, ax = plt.subplots(figsize=(6.5, 4))
    
    regions = ['Sacramento Valley', 'San Joaquin Valley', 'Other']
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c']
    positions_list = []
    labels = []
    
    for i, (region, color) in enumerate(zip(regions, colors)):
        excel_data = annual_avg_data['Excel'][region]
        validation_data = annual_avg_data['Validation'][region]
        product_a_data = annual_avg_data['Product A'][region]
        
        if len(excel_data) > 0:
            pos_excel = i * 4
            pos_validation = i * 4 + 0.7
            pos_product_a = i * 4 + 1.4
            
            ax.boxplot([excel_data], positions=[pos_excel], widths=0.6,
                             patch_artist=True, showfliers=False,
                             boxprops=dict(facecolor=color, alpha=0.3, edgecolor=color, linewidth=1),
                             medianprops=dict(color='darkred', linewidth=1.5),
                             whiskerprops=dict(color=color, linewidth=1),
                             capprops=dict(color=color, linewidth=1))
            
            ax.boxplot([validation_data], positions=[pos_validation], widths=0.6,
                             patch_artist=True, showfliers=False,
                             boxprops=dict(facecolor=color, alpha=0.6, edgecolor=color, linewidth=1),
                             medianprops=dict(color='darkred', linewidth=1.5),
                             whiskerprops=dict(color=color, linewidth=1),
                             capprops=dict(color=color, linewidth=1))
            
            ax.boxplot([product_a_data], positions=[pos_product_a], widths=0.6,
                             patch_artist=True, showfliers=False,
                             boxprops=dict(facecolor=color, alpha=0.95, edgecolor=color, linewidth=1),
                             medianprops=dict(color='darkred', linewidth=1.5),
                             whiskerprops=dict(color=color, linewidth=1),
                             capprops=dict(color=color, linewidth=1))
            
            positions_list.append((pos_excel + pos_product_a) / 2)
            labels.append(f"{region}\n(n={len(excel_data)} reservoirs)")
    
    legend_elements = [
        Patch(facecolor='gray', alpha=0.3, edgecolor='black', linewidth=1, label='Original Excel'),
        Patch(facecolor='gray', alpha=0.6, edgecolor='black', linewidth=1, label='Validation (Python)'),
        Patch(facecolor='gray', alpha=0.95, edgecolor='black', linewidth=1, label='Product A')
    ]
    ax.legend(handles=legend_elements, fontsize=7, loc='upper left', framealpha=0.9)
    
    ax.set_xticks(positions_list)
    ax.set_xticklabels(labels, fontsize=7)
    ax.tick_params(axis='y', labelsize=7)
    ax.set_ylabel('Annual Average Evaporation (inches/year)', fontsize=7, fontweight='bold')
    ax.set_title('Annual Reservoir Evaporation Distribution by Region\nAverage per Reservoir for '
                 f'{DELIVERY_SPAN} ({DELIVERY_WY[1] - DELIVERY_WY[0] + 1} Water Years)',
                fontsize=7, fontweight='bold', pad=10)
    ax.grid(True, alpha=0.3, axis='y')
    
    all_excel = [v for vals in annual_avg_data['Excel'].values() for v in vals]
    all_validation = [v for vals in annual_avg_data['Validation'].values() for v in vals]
    all_product_a = [v for vals in annual_avg_data['Product A'].values() for v in vals]
    
    stats_text = f"Excel:      {np.min(all_excel):.1f} - {np.max(all_excel):.1f} in/yr (mean: {np.mean(all_excel):.1f})\n"
    stats_text += f"Validation: {np.min(all_validation):.1f} - {np.max(all_validation):.1f} in/yr (mean: {np.mean(all_validation):.1f})\n"
    stats_text += f"Product A:  {np.min(all_product_a):.1f} - {np.max(all_product_a):.1f} in/yr (mean: {np.mean(all_product_a):.1f})"
    ax.text(0.98, 0.98, stats_text, transform=ax.transAxes,
           bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.85),
           fontsize=7, verticalalignment='top', horizontalalignment='right',
           family='monospace')
    
    plt.tight_layout()
    
    fig_dir = output_path / 'figures'
    fig_dir.mkdir(parents=True, exist_ok=True)
    output_file = fig_dir / 'annual_evaporation_distribution.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"\nFigure saved: {output_file}")
    plt.close()


def create_baseline_comparison(product, output_dir):
    """
    Compare the mean annual evaporation of each reservoir of a single series with the CalSim 3
    baseline SV (ER_<CODE>/EVAPORATION-RATE of __calsim_sv_default__.dss) over
    utils.paths.DELIVERY_WY: a CSV with a row per reservoir, and a figure of box plots by region (left)
    and the set against the baseline per reservoir (right), naming reservoirs more than 10
    percent off.
    """
    combined = Path(output_dir) / 'combined_evaporation.csv'
    if not combined.exists():
        print(f"Error: {combined} not found. Run --product {product} first.")
        return
    wide = pd.read_csv(combined, index_col=0, parse_dates=True)
    keys = {(f"ER_{code}", 'EVAPORATION-RATE'): code for code in wide.columns}
    with dss_io.open_dss(str(BASELINE_DSS), version=6, catalog_flag=True) as dss:
        got = dss_io.read_monthly_series(dss, set(keys), f"{DELIVERY_WY[0] - 1}-10-31",
                                         f"{DELIVERY_WY[1]}-09-30")
    base = pd.DataFrame({keys[k]: s for k, s in got.items()})

    def mean_annual(df):
        wy = water_year(df.index.year, df.index.month)
        df = df[(wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])]
        return df.groupby(water_year(df.index.year, df.index.month)).sum(min_count=12).mean()

    rows = pd.DataFrame({'baseline_in_per_yr': mean_annual(base), 'set_in_per_yr': mean_annual(wide)}).dropna()
    rows['diff_pct'] = 100 * (rows['set_in_per_yr'] - rows['baseline_in_per_yr']) / rows['baseline_in_per_yr'].abs()
    rows.insert(0, 'region', [get_reservoir_info(code)['region'] for code in rows.index])
    rows.index.name = 'reservoir'
    out_dir = Path(output_dir) / 'baseline'
    out_dir.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out_dir / 'annual_evaporation_by_reservoir.csv', float_format='%.4f')

    set_label = CLIMATE_SETS[product]['label']
    regions = ['Sacramento Valley', 'San Joaquin Valley', 'Other']
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c']
    fig, (ax_b, ax_s) = plt.subplots(1, 2, figsize=(9.0, 4.0), gridspec_kw=dict(width_ratios=(1.2, 1)))
    ticks, tick_labels = [], []
    for i, (region, color) in enumerate(zip(regions, colors)):
        sub = rows[rows['region'] == region]
        for j, (col, alpha) in enumerate((('baseline_in_per_yr', 0.35), ('set_in_per_yr', 0.95))):
            ax_b.boxplot([sub[col]], positions=[i * 3 + j], widths=0.7, patch_artist=True, showfliers=True,
                         boxprops=dict(facecolor=color, alpha=alpha, edgecolor=color),
                         medianprops=dict(color='darkred', linewidth=1.5),
                         whiskerprops=dict(color=color), capprops=dict(color=color),
                         flierprops=dict(marker='o', markersize=3, markeredgecolor=color))
        ticks.append(i * 3 + 0.5)
        tick_labels.append(f"{region}\n(n={len(sub)})")
        ax_s.scatter(sub['baseline_in_per_yr'], sub['set_in_per_yr'], s=12, color=color, label=region)
    ax_b.set_xticks(ticks, tick_labels, fontsize=7)
    ax_b.set_ylabel('Mean annual evaporation (in/yr)', fontsize=8)
    ax_b.legend(handles=[Patch(facecolor='gray', alpha=0.35, label='CalSim 3 baseline'),
                         Patch(facecolor='gray', alpha=0.95, label=set_label)], fontsize=7, loc='upper left')
    ax_b.grid(True, alpha=0.3, axis='y')
    lim = (min(rows[['baseline_in_per_yr', 'set_in_per_yr']].min()) - 3,
           max(rows[['baseline_in_per_yr', 'set_in_per_yr']].max()) + 3)
    ax_s.plot(lim, lim, color='black', lw=0.8)
    for code, r in rows[rows['diff_pct'].abs() > 10].iterrows():
        ax_s.annotate(f"{code} {r['diff_pct']:+.0f}%", (r['baseline_in_per_yr'], r['set_in_per_yr']),
                      fontsize=6, xytext=(3, -3), textcoords='offset points')
    ax_s.set_xlim(lim)
    ax_s.set_ylim(lim)
    ax_s.set_xlabel('CalSim 3 baseline (in/yr)', fontsize=8)
    ax_s.set_ylabel(f'{set_label} (in/yr)', fontsize=8)
    ax_s.legend(fontsize=7, loc='upper left')
    ax_s.grid(True, alpha=0.3)
    fig.suptitle(f"Mean annual reservoir evaporation, {set_label} and the CalSim 3 baseline, "
                 f"WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / 'annual_evaporation_vs_baseline.png', dpi=300, bbox_inches='tight', facecolor='white')
    plt.close(fig)
    print(f"\nBaseline comparison, WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}, {len(rows)} reservoirs: {out_dir}")
    print(rows.groupby('region')[['baseline_in_per_yr', 'set_in_per_yr']].mean().round(2).to_string())
    print(f"  median difference {rows['diff_pct'].median():+.2f}%, "
          f"{int((rows['diff_pct'].abs() <= 5).sum())} reservoirs within 5%")


def compare_product_b_with_a(
    product_a_dir=None,
    product_b_dir=None,
    output_dir=None,
):
    """
    Mean evaporation by calendar month of Product A (combined_evaporation.csv in
    ``product_a_dir``) and of each Product B chunk (``product_b_dir``), from the files on disk,
    written to ``output_dir``: comparison_monthly_aggregated.csv over all reservoirs and
    comparison_monthly_by_reservoir.csv per reservoir, with columns ProductA_mean_in and n01 ...
    n10. The folders default to the outputs of this script.
    """
    if product_a_dir is None:
        product_a_dir = _gen / 'output' / '_2_run_reservoir_evap' / CLIMATE_SETS['A']['name']
    if product_b_dir is None:
        product_b_dir = _gen / 'output' / '_2_run_reservoir_evap' / '_product_b_final'
    if output_dir is None:
        output_dir = _gen / 'output' / '_2_run_reservoir_evap' / '_compare_ab'

    product_a_dir = Path(product_a_dir)
    product_b_dir = Path(product_b_dir)
    output_dir = Path(output_dir)

    print("\n" + "=" * 80)
    print("Product B vs Product A Comparison -- Reservoir Evaporation")
    print("=" * 80)

    # -- Product A --
    combined_a = product_a_dir / 'combined_evaporation.csv'
    if not combined_a.exists():
        print(f"Error: Product A combined file not found: {combined_a}")
        print("Run without --compare-a first to generate Product A outputs.")
        return

    pa_wide = pd.read_csv(combined_a, index_col=0, parse_dates=True)
    pa_wide.index = pd.to_datetime(pa_wide.index)
    pa_wide['_month'] = pa_wide.index.month

    pa_long_all = pa_wide.melt(id_vars='_month', var_name='reservoir', value_name='value')

    print(f"Product A: {len(pa_wide)} months x {pa_wide.shape[1] - 1} reservoirs "
          f"({pa_wide.index[0].strftime('%b %Y')} - {pa_wide.index[-1].strftime('%b %Y')})")

    # -- Product B chunks --
    chunk_files = [f for f in (product_b_dir / f'reservoir_evaporation_productB_n{k:02d}.csv'
                               for k in range(1, N_CHUNKS + 1)) if f.exists()]
    if not chunk_files:
        print(f"Error: No Product B chunk files found in: {product_b_dir}")
        return

    chunk_dfs = {}
    for f in chunk_files:
        label = f.stem.split('_')[-1]   # e.g. 'n01'
        df = pd.read_csv(f)
        df['reservoir'] = df['Part B'].str.replace('ER_', '', regex=False)
        chunk_dfs[label] = df

    chunk_labels = sorted(chunk_dfs.keys())
    print(f"Product B: {len(chunk_labels)} chunks loaded: {', '.join(chunk_labels)}")

    # -- Monthly mean over all reservoirs --
    pa_agg = pa_long_all.groupby('_month')['value'].mean()

    agg_rows = []
    for m in range(1, 13):
        row = {'month': m, 'month_name': _MONTH_NAMES[m], 'ProductA_mean_in': pa_agg.get(m, np.nan)}
        for label, df in chunk_dfs.items():
            row[label] = df[df['Month'] == m]['Value'].mean()
        agg_rows.append(row)

    col_order = ['month', 'month_name', 'ProductA_mean_in'] + chunk_labels
    agg_table = pd.DataFrame(agg_rows)[col_order]

    # -- Monthly mean per reservoir --
    pa_res = (
        pa_long_all
        .groupby(['reservoir', '_month'])['value']
        .mean()
        .reset_index()
        .rename(columns={'_month': 'month', 'value': 'ProductA_mean_in'})
    )

    res_table = pa_res.copy()
    for label, df in chunk_dfs.items():
        pb_res = (
            df.groupby(['reservoir', 'Month'])['Value']
            .mean()
            .reset_index()
            .rename(columns={'Month': 'month', 'Value': label})
        )
        res_table = pd.merge(res_table, pb_res, on=['reservoir', 'month'], how='outer')

    res_table['month_name'] = res_table['month'].map(_MONTH_NAMES)
    col_order_res = ['reservoir', 'month', 'month_name', 'ProductA_mean_in'] + chunk_labels
    res_table = (
        res_table[col_order_res]
        .sort_values(['reservoir', 'month'])
        .reset_index(drop=True)
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    agg_file = output_dir / 'comparison_monthly_aggregated.csv'
    res_file = output_dir / 'comparison_monthly_by_reservoir.csv'

    agg_table.to_csv(agg_file, index=False)
    res_table.to_csv(res_file, index=False)

    chunk_hdr = ''.join(f'  {lbl:>10}' for lbl in chunk_labels)
    hdr = f"  {'Month':<6}  {'Product A':>12}{chunk_hdr}"
    sep = "  " + "-" * (len(hdr) - 2)
    print("\nAggregated monthly evaporation -- mean across all reservoirs (in/mo):")
    print(hdr)
    print(sep)
    for _, row in agg_table.iterrows():
        chunk_vals = ''.join(f"  {row[lbl]:>10.4f}" for lbl in chunk_labels)
        print(
            f"  {row['month_name']:<6}  "
            f"{row['ProductA_mean_in']:>12.4f}"
            f"{chunk_vals}"
        )
    print(sep)

    n_res = res_table['reservoir'].nunique()
    print(f"\nBy-reservoir table: {n_res} reservoirs x 12 months")
    print(f"\nOutputs written to: {output_dir}")
    print(f"  {agg_file.name}")
    print(f"  {res_file.name}")
    print("=" * 80)


def main():
    import argparse
    parser = argparse.ArgumentParser(
        description='Run reservoir evaporation for one climate set '
                    '(or compare Product B output to Product A baseline).')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--product', choices=list(CLIMATE_SETS),
                       help='Climate set: historical (Historical_Unsplit), A or B')
    group.add_argument('--compare-a', action='store_true',
                       help='Compare existing Product B outputs against the Product A baseline (no new run).')
    parser.add_argument('--compare-baseline', action='store_true',
                        help='With --product historical or A: compare the existing outputs of the set '
                             'with the CalSim 3 baseline (no new run).')
    parser.add_argument('reservoirs', nargs='*',
                        help='Optional reservoir codes to rerun with --product historical or A '
                             '(e.g., FOLSM SHSTA). If empty, all reservoirs.')
    args = parser.parse_args()
    if args.reservoirs and args.product == 'B':
        parser.error('Product B takes no reservoir codes: its chunk files hold every reservoir')
    if args.compare_baseline and args.product not in DELIVERY:
        parser.error('--compare-baseline takes --product historical or A')

    if args.compare_a:
        compare_product_b_with_a()
        return

    product = args.product
    out_root = _gen / 'output' / '_2_run_reservoir_evap'
    output_dir = str(out_root / ('_product_b_final' if product == 'B' else CLIMATE_SETS[product]['name']))
    if args.compare_baseline:
        create_baseline_comparison(product, output_dir)
        return
    print(f"\n_2_run_reservoir_evap.py  |  {CLIMATE_SETS[product]['name']}")
    print(f"  output  : {output_dir}\n")

    codes = [code.upper() for code in args.reservoirs] or None
    results = process_reservoirs(product, reservoir_codes=codes, output_dir=output_dir)

    if len(results) > 0:
        if product == 'B':
            create_product_b_chunk_outputs(results, output_dir=output_dir)
        elif codes:
            create_validation_csv(product, output_dir=output_dir)
            print("Reservoir subset: combined_evaporation.csv, summary_statistics.csv and the "
                  "figures were left as they are")
        else:
            create_combined_output(
                results,
                output_file=str(Path(output_dir) / 'combined_evaporation.csv')
            )
            create_summary_statistics(
                results,
                output_file=str(Path(output_dir) / 'summary_statistics.csv')
            )
            if product in DELIVERY:
                create_validation_csv(product, output_dir=output_dir)
                create_baseline_comparison(product, output_dir)
            if product == 'A':
                create_annual_boxplot(output_dir=output_dir)
                create_temperature_range_boxplot(output_dir=output_dir)
                create_climate_boxplots(output_dir=output_dir)

        print("\n" + "="*80)
        print("Processing complete!")
        print("="*80)


if __name__ == '__main__':
    main()
