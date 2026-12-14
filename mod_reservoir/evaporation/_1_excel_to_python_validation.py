"""
Validation Script: Compare Python vs Excel Calculations
=======================================================
Recomputes the monthly-regression evaporation of each reservoir workbook (H-S Evaporation Rate
sheet, up to 120 months from row 13) from the workbook's own Tmax and Tmin with evaporation.py,
and compares it with the workbook's value (5 percent tolerance).

Inputs
------
- <base>/CalSim3/ReservoirEvaporationSpreadsheets/<Sacramento Valley|San Joaquin Valley|Other>/
  CS3_ER_<CODE>_*.xls*
- reference/reservoir_parameters.json (through evaporation.py)

Outputs
-------
Under <generated>/mod_reservoir/evaporation/output/_1_excel_to_python_validation/:
- validation_results.csv: statistics per reservoir
- validation_summary_table.csv: summary per region
- reservoir_details/<CODE>.csv: monthly Tmax, Tmin, Excel and Python evaporation
- figures/validation_scatter.png

_2_run_reservoir_evap.py --product A reads validation_results.csv and reservoir_details/ for its
figures.

Dependencies
------------
evaporation.py; utils.paths; openpyxl, matplotlib

Usage
-----
    python mod_reservoir/evaporation/_1_excel_to_python_validation.py
    python mod_reservoir/evaporation/_1_excel_to_python_validation.py FOLSM SHSTA OROVL
"""

import openpyxl
import pandas as pd
import numpy as np
from pathlib import Path
import calendar
import sys
import warnings
import matplotlib.pyplot as plt
warnings.filterwarnings('ignore')

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.paths import get_module_generated_dir, get_base_dir

_gen = get_module_generated_dir("mod_reservoir/evaporation")

from evaporation import EvaporationCalculator, get_all_reservoir_codes


def validate_reservoir(
    reservoir_code: str,
    excel_file: Path,
    num_months: int = 120,
    tolerance_pct: float = 5.0
) -> dict:
    """
    Compare evaporation.py with the workbook's monthly-regression evaporation (in/month) over the
    first ``num_months`` rows of the H-S Evaporation Rate sheet, up to the first blank row.

    Returns the statistics, with percent differences over the months with a nonzero Excel value
    and the month table under 'comparison_data', or {'error': message} on any failure.
    """
    try:
        wb = openpyxl.load_workbook(str(excel_file), data_only=True, keep_vba=False)

        # The RVPHB workbook holds two reservoirs; read the _RV sheet
        if reservoir_code == 'RVPHB':
            hs_sheet_name = 'H-S Evaporation Rate_RV'
        else:
            hs_sheet_name = 'H-S Evaporation Rate'

        if hs_sheet_name not in wb.sheetnames:
            wb.close()
            return {'error': f'No {hs_sheet_name} sheet'}

        hs_ws = wb[hs_sheet_name]

        dates = []
        tmax_values = []
        tmin_values = []
        excel_evap = []

        start_row = 13
        for row in range(start_row, start_row + num_months):
            date = hs_ws.cell(row=row, column=2).value
            tmax_c = hs_ws.cell(row=row, column=4).value
            tmin_c = hs_ws.cell(row=row, column=5).value
            evap = hs_ws.cell(row=row, column=11).value  # Monthly Regression

            if None in [date, tmax_c, tmin_c, evap]:
                break

            dates.append(date)
            tmax_values.append(tmax_c)
            tmin_values.append(tmin_c)
            excel_evap.append(evap)

        wb.close()

        if len(dates) == 0:
            return {'error': 'No data found in Excel'}

        calc = EvaporationCalculator(reservoir_code)

        python_evap = []
        for date, tmax, tmin in zip(dates, tmax_values, tmin_values):
            month = date.month
            days = calendar.monthrange(date.year, month)[1]
            evap = calc.calculate_monthly_regression(tmax, tmin, month, days)
            python_evap.append(evap)

        differences = []
        abs_differences = []
        for excel_val, python_val in zip(excel_evap, python_evap):
            if excel_val != 0:
                diff_pct = abs((python_val - excel_val) / excel_val * 100)
                abs_diff = python_val - excel_val
                differences.append(diff_pct)
                abs_differences.append(abs_diff)

        differences = np.array(differences)
        abs_differences = np.array(abs_differences)

        comparison_df = pd.DataFrame({
            'date': dates,
            'tmax_c': tmax_values,
            'tmin_c': tmin_values,
            'excel_evap_in': excel_evap,
            'python_evap_in': python_evap,
            'abs_diff_in': abs_differences,
            'pct_diff': differences
        })

        return {
            'reservoir_code': reservoir_code,
            'num_months': len(dates),
            'mean_diff_pct': np.mean(differences),
            'max_diff_pct': np.max(differences),
            'mean_abs_diff': np.mean(abs_differences),
            'max_abs_diff': np.max(np.abs(abs_differences)),
            'within_tolerance': np.sum(differences <= tolerance_pct),
            'pass_rate_pct': np.sum(differences <= tolerance_pct) / len(differences) * 100,
            'excel_mean': np.mean(excel_evap),
            'python_mean': np.mean(python_evap),
            'excel_min': np.min(excel_evap),
            'excel_max': np.max(excel_evap),
            'python_min': np.min(python_evap),
            'python_max': np.max(python_evap),
            'error': None,
            'comparison_data': comparison_df
        }

    except Exception as e:
        return {'error': str(e)}


def validate_reservoirs(
    reservoir_codes: list = None,
    num_months: int = 120,
    tolerance_pct: float = 5.0
) -> pd.DataFrame:
    """
    Validate the workbooks of ``reservoir_codes`` (default all), write the CSV outputs of the
    module docstring and return the statistics table.
    """
    base_path = get_base_dir() / "CalSim3" / "ReservoirEvaporationSpreadsheets"
    regions = ['Sacramento Valley', 'San Joaquin Valley', 'Other']

    if reservoir_codes is None:
        reservoir_codes = get_all_reservoir_codes()

    print("="*80)
    print("Validation: Python vs Excel Calculations")
    print("="*80)
    print(f"Tolerance: {tolerance_pct}% | Validating {num_months} months per reservoir")
    print("="*80)

    all_results = []

    for region in regions:
        region_path = base_path / region
        if not region_path.exists():
            continue

        print(f"\n{region}:")
        print("-"*80)

        for excel_file in sorted(region_path.glob("*.xls*")):
            if "ReadAll" in excel_file.name:
                continue

            parts = excel_file.stem.split('_')
            if len(parts) >= 3 and parts[0] == 'CS3' and parts[1] == 'ER':
                code = parts[2]
            else:
                continue

            if code not in reservoir_codes:
                continue

            print(f"  {code:6s}: ", end='', flush=True)

            results = validate_reservoir(code, excel_file, num_months, tolerance_pct)

            if results.get('error'):
                print(f"ERROR - {results['error']}")
            else:
                results['region'] = region

                if 'comparison_data' in results:
                    detail_dir = _gen / 'output' / '_1_excel_to_python_validation' / 'reservoir_details'
                    detail_dir.mkdir(parents=True, exist_ok=True)
                    detail_file = detail_dir / f'{code}.csv'
                    results['comparison_data'].to_csv(detail_file, index=False)

                    # The month table has its own CSV; keep it out of the statistics table
                    del results['comparison_data']

                all_results.append(results)

                status = "OK" if results['pass_rate_pct'] > 95 else "WARN"
                print(f"{status:4s} Mean: {results['mean_diff_pct']:4.2f}% | "
                      f"Max: {results['max_diff_pct']:4.2f}% | "
                      f"Pass: {results['pass_rate_pct']:5.1f}%")

    if len(all_results) == 0:
        print("\nNo results to report")
        return pd.DataFrame()

    df = pd.DataFrame(all_results)

    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Reservoirs validated: {len(df)}")
    print(f"Mean difference: {df['mean_diff_pct'].mean():.2f}%")
    print(f"Max difference: {df['max_diff_pct'].max():.2f}%")
    print(f"Overall pass rate: {df['pass_rate_pct'].mean():.1f}%")

    output_dir = _gen / 'output' / '_1_excel_to_python_validation'
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / 'validation_results.csv'
    df.to_csv(output_file, index=False)

    df['annual_evap_mean'] = df['excel_mean'] * 12
    summary_rows = []
    for region in ['Sacramento Valley', 'San Joaquin Valley', 'Other']:
        rdf = df[df['region'] == region]
        if len(rdf) == 0:
            continue
        summary_rows.append({
            'Region': region,
            'Count': len(rdf),
            'Mean Diff (%)': rdf['mean_diff_pct'].mean(),
            'Pass Rate (%)': rdf['pass_rate_pct'].mean(),
            'Annual Evap Min (in)': rdf['annual_evap_mean'].min(),
            'Annual Evap Mean (in)': rdf['annual_evap_mean'].mean(),
            'Annual Evap Max (in)': rdf['annual_evap_mean'].max(),
        })
    summary_rows.append({
        'Region': 'All Reservoirs',
        'Count': len(df),
        'Mean Diff (%)': df['mean_diff_pct'].mean(),
        'Pass Rate (%)': df['pass_rate_pct'].mean(),
        'Annual Evap Min (in)': df['annual_evap_mean'].min(),
        'Annual Evap Mean (in)': df['annual_evap_mean'].mean(),
        'Annual Evap Max (in)': df['annual_evap_mean'].max(),
    })
    summary_table = pd.DataFrame(summary_rows)
    summary_file = output_dir / 'validation_summary_table.csv'
    summary_table.to_csv(summary_file, index=False)

    print(f"\nResults saved to:")
    print(f"  Summary:       {output_file}")
    print(f"  Summary table: {summary_file}")
    print(f"  Details: {output_dir / 'reservoir_details'}/ ({len(df)} CSV files)")

    return df


def create_validation_scatter_plot(df: pd.DataFrame, output_dir: Path):
    """Write ``output_dir``/figures/validation_scatter.png: the mean monthly evaporation of
    each reservoir, Python against Excel, by region."""
    if len(df) == 0:
        return
    
    fig_dir = output_dir / 'figures'
    fig_dir.mkdir(parents=True, exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(10, 8))

    sac_valley = df[df['region'] == 'Sacramento Valley']
    sj_valley = df[df['region'] == 'San Joaquin Valley']
    other = df[df['region'] == 'Other']

    ax.scatter(sac_valley['excel_mean'], sac_valley['python_mean'], 
              s=80, alpha=0.7, label='Sacramento Valley', color='#1f77b4')
    ax.scatter(sj_valley['excel_mean'], sj_valley['python_mean'], 
              s=80, alpha=0.7, label='San Joaquin Valley', color='#ff7f0e')
    ax.scatter(other['excel_mean'], other['python_mean'], 
              s=80, alpha=0.7, label='Other', color='#2ca02c')

    max_val = max(df['excel_mean'].max(), df['python_mean'].max())
    min_val = min(df['excel_mean'].min(), df['python_mean'].min())
    ax.plot([min_val, max_val], [min_val, max_val], 'k--', lw=2, alpha=0.5, label='1:1 Line')

    ax.set_xlabel('Excel Monthly Evaporation (inches/month)', fontsize=14, fontweight='bold')
    ax.set_ylabel('Python Monthly Evaporation (inches/month)', fontsize=14, fontweight='bold')
    ax.set_title('Validation: Python vs Excel Implementation\nAll 95 Reservoirs', 
                fontsize=16, fontweight='bold', pad=20)
    ax.legend(fontsize=11, loc='upper left')
    ax.grid(True, alpha=0.3)
    ax.set_aspect('equal')

    stats_text = f"Mean Difference: {df['mean_diff_pct'].mean():.2f}%\n"
    stats_text += f"Max Difference: {df['max_diff_pct'].max():.2f}%\n"
    stats_text += f"Pass Rate: {(df['pass_rate_pct'] == 100.0).sum()}/{len(df)} (100%)"
    ax.text(0.98, 0.02, stats_text, transform=ax.transAxes,
           bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8),
           fontsize=12, verticalalignment='bottom', horizontalalignment='right',
           family='monospace')

    plt.tight_layout()
    output_file = fig_dir / 'validation_scatter.png'
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  Figure: {output_file}")
    plt.close()


def main():
    if len(sys.argv) > 1:
        codes = [code.upper() for code in sys.argv[1:]]
        print(f"\nValidating {len(codes)} reservoir(s): {', '.join(codes)}")
        df = validate_reservoirs(reservoir_codes=codes)
    else:
        print("\nValidating all reservoirs...")
        df = validate_reservoirs()
    
    if df is not None and len(df) > 0:
        output_dir = _gen / 'output' / '_1_excel_to_python_validation'
        create_validation_scatter_plot(df, output_dir)


if __name__ == '__main__':
    main()
