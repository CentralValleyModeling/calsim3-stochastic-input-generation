"""
Calculate Water Year Types (WYTs)
=================================
Sacramento Valley 40-30-30 and San Joaquin Valley 60-20-20 indices and year types from the
four-river unimpaired rim inflows, over every water year of the rim-inflow SVs:
Historical_Unsplit and Product A (the water years of the model run; SAC-SMA: WY1922-2018) and
each Product B chunk (WY1922-2021).

The recursion starts from the CDEC index of the year before the first (reference/cdec_wyt.txt
values: WY1921 for a series that starts in WY1922, as every Product B chunk does, since each
chunk, like its CalSim run, starts from the baseline's WY1921 state; WY1915 for a model run
that starts in WY1916).

Inputs
------
- rim-inflow SVs (utils.paths.get_rim_inflow_outputs, or --input): Historical_Unsplit and
  Product A calsim_qmap_validation_TS.csv; Product B
  UNIMP_<SRBB|OROV|YUBA|FOLS|ST|TU|ME|SJ>_qmo_n01.csv ... _n10.csv

Outputs
-------
Under <generated>/mod_hydrology/water_year_types/output/_1_calc_WYTs/ (or --output), each
file water_year, index, wyt, wyt_label:
- <Historical_Unsplit|Product_A>/_SacWYT.csv, _SJWYT.csv
- Product_B/_SacWYT_n01.csv ... _n10.csv, _SJWYT_n01.csv ... _n10.csv

Dependencies
------------
utils.paths, utils.wgen_calendar

Usage
-----
    python mod_hydrology/water_year_types/_1_calc_WYTs.py --product historical
    python mod_hydrology/water_year_types/_1_calc_WYTs.py --product A
    python mod_hydrology/water_year_types/_1_calc_WYTs.py --product B
    python mod_hydrology/water_year_types/_1_calc_WYTs.py --product A --input <TS csv> --output <folder>
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.paths import CLIMATE_SETS, get_module_generated_dir, get_rim_inflow_outputs
from utils.wgen_calendar import LABEL_WY, N_CHUNKS, require_label_months, water_year

_wyt_gen = get_module_generated_dir("mod_hydrology/water_year_types")


# CDEC (Sacramento, San Joaquin) index by water year (reference/cdec_wyt.txt): the seeds of
# the recursion (see the module docstring).
CDEC_INDEX = {1915: (10.99, 4.10), 1921: (9.20, 3.23)}


# The four-river rim inflows of each index
SAC_COMPONENTS = ['UNIMP_SRBB', 'UNIMP_OROV', 'UNIMP_YUBA', 'UNIMP_FOLS']
SJ_COMPONENTS = ['UNIMP_ST', 'UNIMP_TU', 'UNIMP_ME', 'UNIMP_SJ']

# WYT Thresholds (MAF)
THRESHOLDS = {
    'sacramento': {
        'aji': 0.4,
        'omi': 0.3,
        'c': 5.4,    # Critical threshold
        'd': 6.5,    # Dry threshold (starting value)
        'bn': 7.8,   # Below Normal threshold
        'an': 9.2,   # Above Normal threshold
        'w': 9.2     # Wet threshold
    },
    'san_joaquin': {
        'aji': 0.6,
        'omi': 0.2,
        'c': 2.1,    # Critical threshold
        'd': 2.5,    # Dry threshold (starting value)
        'bn': 3.1,   # Below Normal threshold
        'an': 3.8,   # Above Normal threshold
        'w': 3.8     # Wet threshold
    }
}


def aggregate_flows(df, components, months):
    """Water-year totals (MAF) of the sum of the ``components`` columns (TAF) over ``months``
    (1 = Jan)."""
    df_filtered = df[df.index.month.isin(months)].copy()
    
    df_filtered['total'] = df_filtered[components].sum(axis=1)
    
    df_filtered['water_year'] = water_year(df_filtered.index.year, df_filtered.index.month)
    
    annual_totals = df_filtered.groupby('water_year')['total'].sum() / 1000.0
    
    return annual_totals


def calculate_sacramento_index(apr_jul, oct_mar, thresholds, initial_index=None):
    """Sacramento Valley 40-30-30 index by water year (MAF): 0.4 Apr-Jul + 0.3 Oct-Mar
    + 0.3 min(previous year's index, 10). ``initial_index`` is the index of the year before the
    first, by default the D threshold of ``thresholds['sacramento']``."""
    if initial_index is None:
        initial_index = thresholds['sacramento']['d']
    
    sac_index = pd.Series(index=apr_jul.index, dtype=float)
    
    sac_index.iloc[0] = 0.4 * apr_jul.iloc[0] + 0.3 * oct_mar.iloc[0] + 0.3 * min(initial_index, 10.0)
    
    for i in range(1, len(sac_index)):
        prev_index = min(sac_index.iloc[i-1], 10.0)
        sac_index.iloc[i] = 0.4 * apr_jul.iloc[i] + 0.3 * oct_mar.iloc[i] + 0.3 * prev_index
    
    return sac_index


def calculate_san_joaquin_index(apr_jul, oct_mar, thresholds, initial_index=None):
    """San Joaquin Valley 60-20-20 index by water year (MAF): 0.6 Apr-Jul + 0.2 Oct-Mar
    + 0.2 min(previous year's index, 4.5). ``initial_index`` is the index of the year before the
    first, by default the D threshold of ``thresholds['san_joaquin']``."""
    if initial_index is None:
        initial_index = thresholds['san_joaquin']['d']
    
    sj_index = pd.Series(index=apr_jul.index, dtype=float)
    
    sj_index.iloc[0] = 0.6 * apr_jul.iloc[0] + 0.2 * oct_mar.iloc[0] + 0.2 * min(initial_index, 4.5)
    
    for i in range(1, len(sj_index)):
        prev_index = min(sj_index.iloc[i-1], 4.5)
        sj_index.iloc[i] = 0.6 * apr_jul.iloc[i] + 0.2 * oct_mar.iloc[i] + 0.2 * prev_index
    
    return sj_index


def classify_wyt(index_series, thresholds, valley):
    """Year types of an index series by the bounds of ``thresholds[valley]`` (valley
    'sacramento' or 'san_joaquin'): C (5) below c, D (4) below d, BN (3) below bn, AN (2) below
    an, W (1) from an up. Returns (numbers, letters)."""
    t = thresholds[valley]
    
    wyt_num = pd.Series(index=index_series.index, dtype=int)
    wyt_letter = pd.Series(index=index_series.index, dtype=str)
    
    mask_c = index_series < t['c']
    wyt_num[mask_c] = 5
    wyt_letter[mask_c] = 'C'
    
    mask_d = (index_series >= t['c']) & (index_series < t['d'])
    wyt_num[mask_d] = 4
    wyt_letter[mask_d] = 'D'
    
    mask_bn = (index_series >= t['d']) & (index_series < t['bn'])
    wyt_num[mask_bn] = 3
    wyt_letter[mask_bn] = 'BN'
    
    mask_an = (index_series >= t['bn']) & (index_series < t['an'])
    wyt_num[mask_an] = 2
    wyt_letter[mask_an] = 'AN'
    
    mask_w = index_series >= t['an']
    wyt_num[mask_w] = 1
    wyt_letter[mask_w] = 'W'
    
    return wyt_num, wyt_letter


def calculate_wyts(df, thresholds, sac_initial_index=None, sj_initial_index=None):
    """Indices and year types of both valleys from the monthly rim inflows (TAF): columns
    water_year, sac_index, sac_wyt, sac_wyt_label, sj_index, sj_wyt, sj_wyt_label. The initial
    indices are those of the year before the first."""
    sac_apr_jul = aggregate_flows(df, SAC_COMPONENTS, [4, 5, 6, 7])
    sac_oct_mar = aggregate_flows(df, SAC_COMPONENTS, [10, 11, 12, 1, 2, 3])
    
    sj_apr_jul = aggregate_flows(df, SJ_COMPONENTS, [4, 5, 6, 7])
    sj_oct_mar = aggregate_flows(df, SJ_COMPONENTS, [10, 11, 12, 1, 2, 3])
    
    sac_index = calculate_sacramento_index(sac_apr_jul, sac_oct_mar, thresholds, sac_initial_index)
    sj_index = calculate_san_joaquin_index(sj_apr_jul, sj_oct_mar, thresholds, sj_initial_index)
    
    sac_wyt_num, sac_wyt_letter = classify_wyt(sac_index, thresholds, 'sacramento')
    sj_wyt_num, sj_wyt_letter = classify_wyt(sj_index, thresholds, 'san_joaquin')
    
    result = pd.DataFrame({
        'water_year': sac_index.index,
        'sac_index': sac_index.values,
        'sac_wyt': sac_wyt_num.values,
        'sac_wyt_label': sac_wyt_letter.values,
        'sj_index': sj_index.values,
        'sj_wyt': sj_wyt_num.values,
        'sj_wyt_label': sj_wyt_letter.values
    })
    
    return result


def write_wyts(wyt_df, output_dir, tag=""):
    """Write the Sacramento and San Joaquin columns of ``wyt_df`` as _SacWYT{tag}.csv and
    _SJWYT{tag}.csv (water_year, index, wyt, wyt_label)."""
    for basin, name in (("sac", "_SacWYT"), ("sj", "_SJWYT")):
        out = wyt_df[["water_year", f"{basin}_index", f"{basin}_wyt", f"{basin}_wyt_label"]]
        out.columns = ["water_year", "index", "wyt", "wyt_label"]
        out.to_csv(Path(output_dir) / f"{name}{tag}.csv", index=False)


def process_ts(input_path, output_dir, thresholds):
    """Year types of Historical_Unsplit or Product A from its calsim_qmap_validation_TS.csv,
    seeded with the CDEC index of the water year before its first."""
    print(f"Processing {input_path}")

    df_long = pd.read_csv(input_path)
    
    all_components = SAC_COMPONENTS + SJ_COMPONENTS
    df_long = df_long[df_long['CalSim'].isin(all_components)].copy()
    
    df_long['date'] = pd.to_datetime(df_long[['Year', 'Month']].assign(Day=1))
    
    df_wide = df_long.pivot_table(
        index='date',
        columns='CalSim',
        values='qmap_postAdj'
    )
    
    missing = set(all_components) - set(df_wide.columns)
    if missing:
        raise ValueError(f"no series for {sorted(missing)}")

    first = df_wide.index.min()
    if first.month != 10:
        raise ValueError(f"the rim inflows start in {first:%b %Y}, not at a water year's start")
    if first.year not in CDEC_INDEX:
        raise ValueError(f"no CDEC index for WY{first.year} to seed WY{first.year + 1}")
    wyt_df = calculate_wyts(df_wide, thresholds, *CDEC_INDEX[first.year])

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    write_wyts(wyt_df, output_dir)
    print(f"  Saved _SacWYT.csv and _SJWYT.csv in {output_dir}")
    print(f"  Water years: {wyt_df['water_year'].min()} - {wyt_df['water_year'].max()}")
    print(f"  Total years: {len(wyt_df)}")


def process_product_b(input_dir, output_dir, thresholds):
    """Year types of each Product B chunk from the <SV>_qmo_n01.csv ... _n10.csv files in
    ``input_dir``."""
    print(f"Processing Product B: {input_dir}")
    
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    for chunk_num in range(1, N_CHUNKS + 1):
        print(f"  Processing chunk n{chunk_num:02d}...")
        
        chunk_data = {}
        
        for component in SAC_COMPONENTS + SJ_COMPONENTS:
            file_name = f"{component}_qmo_n{chunk_num:02d}.csv"
            file_path = input_path / file_name
            
            if not file_path.exists():
                raise FileNotFoundError(f"{file_path}: a rim inflow of the Sacramento or San "
                                        "Joaquin index is missing for this chunk")
            
            comp_df = pd.read_csv(file_path)
            require_label_months(comp_df['Year'], comp_df['Month'], file_name)
            comp_df['date'] = pd.to_datetime(comp_df[['Year', 'Month']].assign(Day=1))
            comp_df = comp_df.set_index('date')
            chunk_data[component] = comp_df['qmap_postAdj']
        
        df_chunk = pd.DataFrame(chunk_data)

        wyt_df = calculate_wyts(df_chunk, thresholds, *CDEC_INDEX[LABEL_WY[0] - 1])
        if wyt_df['water_year'].tolist() != list(range(LABEL_WY[0], LABEL_WY[1] + 1)):
            raise ValueError(f"chunk n{chunk_num:02d}: water years {wyt_df['water_year'].min()}-"
                             f"{wyt_df['water_year'].max()}, not WY{LABEL_WY[0]}-{LABEL_WY[1]}")

        write_wyts(wyt_df, output_path, f"_n{chunk_num:02d}")
        print(f"    Saved _SacWYT_n{chunk_num:02d}.csv and _SJWYT_n{chunk_num:02d}.csv, "
              f"water years {wyt_df['water_year'].min()} - {wyt_df['water_year'].max()}")


def main():
    parser = argparse.ArgumentParser(description='Calculate Water Year Types for CalSim')
    parser.add_argument('--product', choices=['historical', 'A', 'B'], required=True,
                        help="historical (unsplit climate) or A, the model run's water years, "
                             "or B (ten 100-year chunks)")
    parser.add_argument('--input',
                        help="The rim-inflow TS file (historical, A) or folder (B); default: "
                             "the builder's output for the product")
    parser.add_argument('--output',
                        help='Folder for the WYT CSVs; default: '
                             '_1_calc_WYTs/<Historical_Unsplit|Product_A|Product_B>')
    args = parser.parse_args()

    rim = get_rim_inflow_outputs(args.product)
    input_path = args.input or rim['dir' if args.product == 'B' else 'ts']
    output_dir = args.output or _wyt_gen / 'output' / '_1_calc_WYTs' / CLIMATE_SETS[args.product]["name"]

    print("Using WYT thresholds (MAF):")
    print(f"  Sacramento: {THRESHOLDS['sacramento']}")
    print(f"  San Joaquin: {THRESHOLDS['san_joaquin']}")
    print()

    if args.product == 'B':
        process_product_b(input_path, output_dir, THRESHOLDS)
    else:
        process_ts(input_path, output_dir, THRESHOLDS)
    print()
    print("Done!")


if __name__ == '__main__':
    main()
