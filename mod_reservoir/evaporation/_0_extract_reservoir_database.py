"""
Reservoir Parameter Database Extractor
======================================
Extracts the Hargreaves-Samani parameters of each CalSim 3.0 reservoir (location, elevation,
monthly Ra, monthly and annual calibration, adjustment factor) from the reservoir evaporation
workbooks into reference/reservoir_parameters.json, the parameter file of evaporation.py.

Without --extract, prints a summary of reference/reservoir_parameters.json and the
Historical_Climate_LTO cell nearest FOLSM, SHSTA and OROVL, and exports the table to
reference/reservoir_database.csv.

Inputs
------
- <base>/CalSim3/ReservoirEvaporationSpreadsheets/<Sacramento Valley|San Joaquin Valley|Other>/
  CS3_ER_<CODE>_*.xls* (--extract; ReadAll workbooks skipped)
- reference/reservoir_parameters.json (default mode)
- <base>/Historical_Climate_LTO/1_Historical/ cell files (utils.wgen.nearest_cell; default mode)

Outputs
-------
- reference/reservoir_parameters.json (--extract)
- reference/reservoir_database.csv (default mode)

Dependencies
------------
utils.paths, utils.wgen; openpyxl

Usage
-----
    python mod_reservoir/evaporation/_0_extract_reservoir_database.py --extract
    python mod_reservoir/evaporation/_0_extract_reservoir_database.py
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.paths import get_module_generated_dir, get_base_dir
from utils.wgen import nearest_cell

_gen             = get_module_generated_dir("mod_reservoir/evaporation")
_spreadsheets_dir = get_base_dir() / "CalSim3" / "ReservoirEvaporationSpreadsheets"


class ReservoirDatabase:
    """The parameters of reservoir_parameters.json, keyed by reservoir code."""

    def __init__(self, params_file: Optional[str] = None):
        """``params_file`` defaults to reference/reservoir_parameters.json."""
        if params_file is None:
            params_file = Path(__file__).resolve().parent / 'reference' / 'reservoir_parameters.json'

        with open(params_file, 'r') as f:
            self._params = json.load(f)

    def get_reservoir_codes(self, region: Optional[str] = None) -> List[str]:
        """Sorted reservoir codes, of one region if given ('Sacramento Valley', 'San Joaquin
        Valley', 'Other')."""
        if region is None:
            return sorted(list(self._params.keys()))
        else:
            return sorted([code for code, params in self._params.items()
                          if params['region'] == region])

    def get_reservoir_info(self, reservoir_code: str) -> Dict:
        """Every parameter of a reservoir; an unknown code raises ValueError."""
        if reservoir_code not in self._params:
            raise ValueError(f"Reservoir '{reservoir_code}' not found in database. "
                           f"Available: {', '.join(sorted(self._params.keys())[:10])}...")
        return self._params[reservoir_code]

    def get_location(self, reservoir_code: str) -> Dict[str, float]:
        """latitude, longitude and elevation_ft of a reservoir."""
        params = self.get_reservoir_info(reservoir_code)
        return {
            'latitude': params['latitude'],
            'longitude': params['longitude'],
            'elevation_ft': params['elevation_ft']
        }

    def get_ra_monthly(self, reservoir_code: str) -> Dict[int, float]:
        """Extraterrestrial radiation Ra (mm/day) by month number 1-12."""
        params = self.get_reservoir_info(reservoir_code)
        # JSON keys are strings
        ra = params['ra_monthly']
        return {int(k): v for k, v in ra.items()}

    def get_monthly_calibration(self, reservoir_code: str) -> Dict[int, Dict]:
        """Calibration by month number 1-12: factor (multiplicative), and slope and intercept
        of the regression."""
        params = self.get_reservoir_info(reservoir_code)
        cal = params['monthly_calibration']
        return {int(k): v for k, v in cal.items()}

    def get_annual_calibration(self, reservoir_code: str) -> Dict[str, float]:
        """Annual calibration: factor, slope and intercept."""
        params = self.get_reservoir_info(reservoir_code)
        return params['annual_calibration']

    def find_nearest_reservoir(self, latitude: float, longitude: float,
                                region: Optional[str] = None) -> str:
        """Code of the reservoir nearest a point (decimal degrees), of one region if given."""
        min_dist = float('inf')
        nearest_code = None

        codes = self.get_reservoir_codes(region)

        for code in codes:
            loc = self.get_location(code)
            # Euclidean distance in degrees, good enough over a small area
            dist = np.sqrt((loc['latitude'] - latitude)**2 +
                          (loc['longitude'] - longitude)**2)

            if dist < min_dist:
                min_dist = dist
                nearest_code = code

        return nearest_code

    def get_region_summary(self) -> Dict[str, int]:
        """Number of reservoirs per region."""
        summary = {}
        for params in self._params.values():
            region = params['region']
            summary[region] = summary.get(region, 0) + 1
        return summary

    def export_to_csv(self, output_file: str):
        """Write a row per reservoir: code, region, location and the annual calibration."""
        import csv

        with open(output_file, 'w', newline='') as f:
            writer = csv.writer(f)

            writer.writerow([
                'ReservoirCode', 'Region', 'Latitude', 'Longitude',
                'Elevation_ft', 'AnnualFactor', 'AnnualSlope', 'AnnualIntercept'
            ])

            for code in sorted(self._params.keys()):
                params = self._params[code]
                annual = params['annual_calibration']

                writer.writerow([
                    code,
                    params['region'],
                    params['latitude'],
                    params['longitude'],
                    params['elevation_ft'],
                    annual['factor'],
                    annual['slope'],
                    annual['intercept']
                ])


def find_nearest_climate_file(reservoir_code: str) -> str:
    """Path of the Historical_Climate_LTO file (utils.wgen set LTO, the climate of the Excel
    workbooks) of the cell nearest a reservoir."""
    loc = ReservoirDatabase().get_location(reservoir_code)
    return str(nearest_cell("LTO", loc['latitude'], loc['longitude'])[2])


def extract_reservoir_parameters(
    spreadsheets_dir=None,
    output_file=None
) -> Dict:
    """
    Read the parameters of every reservoir workbook under ``spreadsheets_dir`` (default
    <base>/CalSim3/ReservoirEvaporationSpreadsheets, a folder per region), write them to
    ``output_file`` (default reference/reservoir_parameters.json) and return them by reservoir
    code. A workbook that fails to read is reported and left out.
    """
    print("Extracting reservoir parameters from Excel spreadsheets...")
    print("="*80)

    base_path = Path(spreadsheets_dir) if spreadsheets_dir is not None else _spreadsheets_dir

    regions = {
        'Sacramento Valley': base_path / 'Sacramento Valley',
        'San Joaquin Valley': base_path / 'San Joaquin Valley',
        'Other': base_path / 'Other'
    }

    all_params = {}

    for region_name, region_path in regions.items():
        print(f"\nProcessing {region_name}...")

        if not region_path.exists():
            print(f"  Warning: Directory not found - {region_path}")
            continue

        excel_files = list(region_path.glob('*.xls*'))
        print(f"  Found {len(excel_files)} Excel files")

        for excel_file in sorted(excel_files):
            try:
                if 'ReadAll' in excel_file.name:
                    continue

                # CS3_ER_<CODE>_Rev2022F.xlsm
                reservoir_code = excel_file.stem.split('_')[2]

                print(f"  Extracting {reservoir_code}...", end=' ')

                wb = openpyxl.load_workbook(str(excel_file), data_only=True, keep_vba=False)

                # The RVPHB workbook holds two reservoirs, in _RV and _PB sheets; read _RV
                if reservoir_code == 'RVPHB':
                    temp_sheet_name = 'Temperature_RV'
                    ra_sheet_name = 'Extraterrestrial Radiation_RV'
                    hs_sheet_name = 'H-S Evaporation Rate_RV'
                else:
                    temp_sheet_name = 'Temperature Data'
                    ra_sheet_name = 'Extraterrestrial Radiation'
                    hs_sheet_name = 'H-S Evaporation Rate'

                temp_ws = wb[temp_sheet_name]
                elevation_ft = float(temp_ws.cell(8, 3).value)   # C8
                latitude = float(temp_ws.cell(9, 3).value)       # C9
                longitude = float(temp_ws.cell(10, 3).value)     # C10

                # Ra (mm/day): rows 6-17 (Oct-Sep), column E
                ra_ws = wb[ra_sheet_name]
                ra_monthly = {}
                month_order = [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9]
                for i, month in enumerate(month_order):
                    ra_monthly[month] = float(ra_ws.cell(6 + i, 5).value)

                # Calibration: rows 13-24 (Oct-Sep) by month, row 25 annual; columns T (month
                # number), U (factor), V (slope), W (intercept)
                hs_ws = wb[hs_sheet_name]
                monthly_calibration = {}

                for row in range(13, 25):
                    month = hs_ws.cell(row, 20).value
                    if month is not None:
                        monthly_calibration[int(month)] = {
                            'factor': float(hs_ws.cell(row, 21).value),
                            'slope': float(hs_ws.cell(row, 22).value),
                            'intercept': float(hs_ws.cell(row, 23).value)
                        }

                if len(monthly_calibration) != 12:
                    raise ValueError(f"Expected 12 months, got {len(monthly_calibration)}")

                annual_calibration = {
                    'factor': float(hs_ws.cell(25, 21).value),
                    'slope': float(hs_ws.cell(25, 22).value),
                    'intercept': float(hs_ws.cell(25, 23).value)
                }

                m2_value = hs_ws.cell(2, 13).value  # M2
                if m2_value and "No data" in str(m2_value):
                    adjustment_factor = float(hs_ws.cell(2, 16).value)  # P2
                else:
                    adjustment_factor = 1.0

                wb.close()

                all_params[reservoir_code] = {
                    'region': region_name,
                    'latitude': latitude,
                    'longitude': longitude,
                    'elevation_ft': elevation_ft,
                    'ra_monthly': ra_monthly,
                    'monthly_calibration': monthly_calibration,
                    'annual_calibration': annual_calibration,
                    'adjustment_factor': adjustment_factor
                }

                print("OK")

            except Exception as e:
                print(f"FAILED - {str(e)}")
                continue

    _reference_dir = Path(__file__).resolve().parent / 'reference'
    output_path = Path(output_file) if output_file is not None else _reference_dir / 'reservoir_parameters.json'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w') as f:
        json.dump(all_params, f, indent=2)

    print("\n" + "="*80)
    print(f"Extracted {len(all_params)} reservoirs")
    print(f"Saved to: {output_path}")

    summary = {}
    for params in all_params.values():
        region = params['region']
        summary[region] = summary.get(region, 0) + 1

    print("\nReservoirs by region:")
    for region, count in sorted(summary.items()):
        print(f"  {region:25s}: {count:3d}")

    return all_params


def main():
    """Print a summary of the database and write reference/reservoir_database.csv."""
    db = ReservoirDatabase()

    print("Reservoir Database Summary")
    print("="*80)

    summary = db.get_region_summary()
    print("\nReservoirs by Region:")
    for region, count in summary.items():
        print(f"  {region:25s}: {count:3d} reservoirs")

    print(f"\nTotal: {sum(summary.values())} reservoirs")

    print("\n" + "="*80)
    print("Example: Folsom Reservoir (FOLSM)")
    print("="*80)

    loc = db.get_location('FOLSM')
    print("\nLocation:")
    print(f"  Latitude:  {loc['latitude']:.4f}deg")
    print(f"  Longitude: {loc['longitude']:.4f}deg")
    print(f"  Elevation: {loc['elevation_ft']:.0f} ft")

    ra = db.get_ra_monthly('FOLSM')
    print("\nRa values (mm/day) by month:")
    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                   'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    for i, name in enumerate(month_names, 1):
        print(f"  {name}: {ra[i]:6.2f}", end='  ')
        if i % 4 == 0:
            print()

    annual = db.get_annual_calibration('FOLSM')
    print("\nAnnual calibration:")
    print(f"  Factor:    {annual['factor']:.6f}")
    print(f"  Slope:     {annual['slope']:.6f}")
    print(f"  Intercept: {annual['intercept']:.6f}")

    print("\n" + "="*80)
    print("Nearest Climate Files")
    print("="*80)

    for code in ['FOLSM', 'SHSTA', 'OROVL']:
        print(f"\n{code:6s}: {Path(find_nearest_climate_file(code)).name}")

    print("\n" + "="*80)
    output_dir = Path(__file__).resolve().parent / 'reference'
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_file = output_dir / 'reservoir_database.csv'
    db.export_to_csv(str(csv_file))
    print(f"Database exported to: {csv_file}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Reservoir Parameter Database - Extract or query CalSim 3.0 evaporation parameters'
    )
    parser.add_argument(
        '--extract',
        action='store_true',
        help='Extract parameters from Excel spreadsheets and create JSON database'
    )

    args = parser.parse_args()

    if args.extract:
        extract_reservoir_parameters()
    else:
        main()
