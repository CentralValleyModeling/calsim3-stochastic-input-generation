"""
Feather River Minimum Instream Flow (MINFLOWFEATHER)
====================================================
MINFLOWFEATHER/FLOW-MIN-REQUIRED (cfs) from unimpaired Oroville inflow UNIMP_OROV (TAF), by the
schedule logic of MIF_FEATHER_Logic_Reconstruction.xlsx.

Method
------
A schedule year CY runs Apr(CY) - Mar(CY+1); month (Y, M) belongs to CY = Y if M >= 4, else Y - 1.
Three tests per CY:
- Apr-Jul UNIMP_OROV of CY below APR_JUL_THRESH = 0.55 x 1942 = 1068.10 TAF: dry
- UNIMP_OROV of water year CY below ANN_THRESH = 0.28492 x 4373.11 = 1245.99 TAF: deficiency
- mean of water years CY-1 and CY below TWOY_THRESH = 0.72503 x 4373.11 = 3170.64 TAF: deficiency
4373.11 TAF is the mean annual UNIMP_OROV of WY1921-2021. Schedule: driest with a deficiency,
else dry when Apr-Jul is dry, else wet. The validation run takes ANN_THRESH and TWOY_THRESH from
the spreadsheet.

    Month:    Apr  May  Jun  Jul  Aug  Sep  Oct  Nov  Dec  Jan  Feb  Mar
    wet:     1000 1000 1000 1000 1000 1000 1700 1700 1700 1700 1700 1700
    dry:     1000 1000 1000 1000 1000 1000 1200 1200 1200 1200 1200 1000
    driest:   750  750  750  750  750  750  900  900  900  900  900  750

Inputs
------
- <base>/CalSim3/__calsim_sv_default__.dss: UNIMP_OROV/FLOW-UNIMPAIRED (validation input, and
  WY1921 ahead of each series that starts in Oct 1921, for the CY1921 schedule and the WY1922
  two-year mean: every Product B chunk, and a single series whose model run starts with WY1922)
  and MINFLOWFEATHER/FLOW-MIN-REQUIRED (validation Value_CS3)
- <generated>/mod_other/instream_flows/term_development/MINFLOWFEATHER/
  MIF_FEATHER_Logic_Reconstruction.xlsx, sheet Main_WA: thresholds and Value_Spreadsheet
  (validation)
- Historical_Unsplit, Product A: UNIMP_OROV rows of the set's calsim_qmap_validation_TS.csv
  (utils.paths.get_rim_inflow_outputs), every water year of the model run
- Product B: UNIMP_OROV_qmo_n01.csv ... _n10.csv (qmap_postAdj; utils.paths.get_rim_inflow_outputs)

Outputs
-------
Under <generated>/mod_other/instream_flows/output/:
- _1_min_flow_feather/_minflowfeather_validation_1922_2021.csv (--product validation): Part B,
  Part C, Year, Month, Value_CS3, Value_Spreadsheet, Value_Python, Oct 1921 - Sep 2021
- _historical_unsplit_validation/_minflowfeather_historicalUnsplit_1922_2018.csv,
  _product_a_validation/_minflowfeather_productA_1922_2018.csv
- figures/<historical_unsplit|product_a>/MINFLOWFEATHER.png: TS+CDF vs the baseline, WY1922-2018
- _product_b_final/_minflowfeather_productB_qmo_n01.csv ... _n10.csv

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.csv_io, utils.dss_io, utils.validation_plots, utils.wgen_calendar;
pydsstools, openpyxl, matplotlib

Reference
---------
Feather River Levee Repair Project, Draft EIR, DWR / TRLIA:
https://cms9files1.revize.com/trlia/Environmental%20Docs/5.4%20Fisheries.pdf

Usage
-----
    python mod_other/instream_flows/_1_min_flow_feather.py --product validation
    python mod_other/instream_flows/_1_min_flow_feather.py --product historical
    python mod_other/instream_flows/_1_min_flow_feather.py --product A
    python mod_other/instream_flows/_1_min_flow_feather.py --product B
"""

import os
import sys
from pathlib import Path
import pandas as pd
import numpy as np

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.csv_io import write_delivery_csv
from utils.paths import (BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir,
                         get_module_generated_dir, get_rim_inflow_outputs)
from utils import dss_io
from utils.wgen_calendar import LABEL_WY, N_CHUNKS, require_label_months, water_year, write_chunk_csvs

# -----------------------------------------------------------------------------
# Paths
# -----------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).resolve().parent
_gen        = get_module_generated_dir("mod_other/instream_flows")

DSS_FILE         = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
DSS_READ_START   = "1915-01-31"
DSS_READ_END     = "2021-12-31"
UNIMP_OROV_KEY = ("UNIMP_OROV", "FLOW-UNIMPAIRED")        # baseline inflow input
MINFLOW_KEY    = ("MINFLOWFEATHER", "FLOW-MIN-REQUIRED")  # CS3 actual (Value_CS3)

# Product B directory (10 chunk CSVs)
PATH_UNIMP_OROV_PB_DIR = get_rim_inflow_outputs("B")["dir"]

# Spreadsheet with the original schedule (validation)
PATH_XLSX = _gen / "term_development" / "MINFLOWFEATHER" / "MIF_FEATHER_Logic_Reconstruction.xlsx"

# Output 1: validation, WY1922-2021
OUT_DIR = _gen / "output" / "_1_min_flow_feather"
OUT_VALIDATION = OUT_DIR / "_minflowfeather_validation_1922_2021.csv"

# Output 3: Product B, one file per chunk
OUT_PRODUCT_B_DIR = _gen / "output" / "_product_b_final"

# -----------------------------------------------------------------------------
# Thresholds  (fixed calibrated constants from spreadsheet)
# -----------------------------------------------------------------------------
# Apr-Jul Wet/Dry threshold: formula in xlsx cell = IF(D > 0.55*1942, "Wet", "Dry")
APR_JUL_THRESH = 0.55 * 1942          # 1068.10 TAF

# Annual and 2-year deficiency thresholds (fraction x mean annual)
_ANN_FACTOR   = 0.28492126771039866
_TWOY_FACTOR  = 0.725030663907629
_MEAN_ANNUAL  = 4373.108910891089      # TAF  (AVERAGE of Annual Unimp_Orov WY 1921-2021)

ANN_THRESH  = _ANN_FACTOR  * _MEAN_ANNUAL  # 1245.99 TAF
TWOY_THRESH = _TWOY_FACTOR * _MEAN_ANNUAL  # 3170.64 TAF

# -----------------------------------------------------------------------------
# Flow schedules  (cfs),  keyed by calendar month 1-12
# -----------------------------------------------------------------------------
SCHEDULES = {
    'wet': {
        4: 1000, 5: 1000, 6: 1000, 7: 1000, 8: 1000, 9: 1000,
        10: 1700, 11: 1700, 12: 1700, 1: 1700, 2: 1700, 3: 1700,
    },
    'dry': {
        4: 1000, 5: 1000, 6: 1000, 7: 1000, 8: 1000, 9: 1000,
        10: 1200, 11: 1200, 12: 1200, 1: 1200, 2: 1200, 3: 1000,
    },
    'driest': {
        4: 750, 5: 750, 6: 750, 7: 750, 8: 750, 9: 750,
        10: 900, 11: 900, 12: 900, 1: 900, 2: 900, 3: 750,
    },
}

# Canonical WY-ordered month sequence for output sorting
_WY_MONTH_ORDER = {m: i for i, m in enumerate([10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9])}


# -----------------------------------------------------------------------------
# Core functions
# -----------------------------------------------------------------------------

def _water_year(dates: pd.DatetimeIndex) -> pd.Index:
    """Return integer water year (Oct-Dec of Y -> WY Y+1; Jan-Sep of Y -> WY Y)."""
    return pd.Index(water_year(dates.year, dates.month))


def _select_schedule(ann_def: bool, twoy_def: bool, apjul_dry: bool) -> str:
    """Return schedule name from three boolean condition inputs."""
    if ann_def or twoy_def:
        return 'driest'
    return 'wet' if not apjul_dry else 'dry'


def compute_min_flow_feather(
    unimp_orov: pd.Series,
    ann_thresh: float = None,
    twoy_thresh: float = None,
    apjul_thresh: float = None,
) -> pd.Series:
    """
    Compute MINFLOWFEATHER (cfs) for each month in the input series.

    Parameters
    ----------
    unimp_orov : pd.Series
        Monthly unimpaired Oroville inflow (TAF), end-of-month DatetimeIndex.
        NaN rows are dropped before processing.
    ann_thresh, twoy_thresh, apjul_thresh : float, optional
        Override the module thresholds; the validation passes the spreadsheet's.

    Returns
    -------
    pd.Series
        Monthly MINFLOWFEATHER (cfs), DatetimeIndex (end-of-month).
        Only months for which a valid CY schedule can be determined are included.
    """
    _ann   = ANN_THRESH   if ann_thresh   is None else ann_thresh
    _twoy  = TWOY_THRESH  if twoy_thresh  is None else twoy_thresh
    _apjul = APR_JUL_THRESH if apjul_thresh is None else apjul_thresh

    data = unimp_orov.dropna().copy()

    # -- Annual WY totals (Oct-Sep) ----------------------------------------
    wy_index = _water_year(data.index)
    annual_wy: pd.Series = data.groupby(wy_index).sum()  # indexed by integer WY

    # -- 2-year rolling average (WY-based) --------------------------------
    # twoy_avg[WY] = (Annual[WY] + Annual[WY-1]) / 2; NaN for first WY
    twoy_avg: pd.Series = (annual_wy + annual_wy.shift(1)) / 2

    # -- Apr-Jul sums by calendar year ------------------------------------
    apjul_mask = data.index.month.isin([4, 5, 6, 7])
    apjul_cy: pd.Series = (
        data[apjul_mask].groupby(data[apjul_mask].index.year).sum()
    )  # indexed by integer calendar year

    # -- Determine schedule for each CY -----------------------------------
    first_cy = int(annual_wy.index[0])
    last_cy  = int(annual_wy.index[-1])

    schedule_by_cy = {}  # dict[int, str]
    for cy in range(first_cy, last_cy + 1):
        ann   = annual_wy.get(cy,   np.nan)
        twoy  = twoy_avg.get(cy,    np.nan)
        apjul = apjul_cy.get(cy,    np.nan)

        # Cannot determine schedule without Annual or Apr-Jul data
        if np.isnan(ann) or np.isnan(apjul):
            continue

        ann_def   = ann   < _ann
        twoy_def  = (not np.isnan(twoy)) and (twoy < _twoy)
        apjul_dry = apjul < _apjul

        schedule_by_cy[cy] = _select_schedule(ann_def, twoy_def, apjul_dry)

    # -- Assign monthly flow values ----------------------------------------
    flows = {}  # dict[pd.Timestamp, int]
    for dt in data.index:
        y, m = dt.year, dt.month
        cy = y if m >= 4 else y - 1
        sched = schedule_by_cy.get(cy)
        if sched is not None:
            flows[dt] = SCHEDULES[sched][m]

    return pd.Series(flows, name='Value', dtype=int).rename_axis('date')


# -----------------------------------------------------------------------------
# Output helpers
# -----------------------------------------------------------------------------

def to_calsim_csv(series: pd.Series, part_b: str, part_c: str) -> pd.DataFrame:
    """
    Convert a monthly Series to CalSim CSV format
    (Part B, Part C, Year, Month, Value), sorted in water-year order.
    """
    df = series.reset_index()
    df.columns = ['date', 'Value']
    df['Part B']  = part_b
    df['Part C']  = part_c
    df['Year']    = df['date'].dt.year
    df['Month']   = df['date'].dt.month
    df['_wy']     = water_year(df['Year'], df['Month'])
    df['_mo_ord'] = df['Month'].map(_WY_MONTH_ORDER)
    df = (df
          .sort_values(['_wy', '_mo_ord'])
          .drop(columns=['date', '_wy', '_mo_ord'])
          [['Part B', 'Part C', 'Year', 'Month', 'Value']]
          .reset_index(drop=True))
    return df


def _print_schedule_summary(schedule_by_cy) -> None:
    """Print a summary of schedule classification by CY."""
    totals = pd.Series(schedule_by_cy).value_counts()
    print("  Schedule distribution (by CY):")
    for sched in ['wet', 'dry', 'driest']:
        n = totals.get(sched, 0)
        print(f"    {sched:7s}: {n:3d} years")


def _load_xlsx_thresholds() -> dict:
    """
    The spreadsheet's ANN_THRESH and TWOY_THRESH, which it recomputes from its source data,
    from sheet Main_WA:
      Row 0 (Excel row 1): ('Annual Thresh', factor, VALUE, ...)
      Row 1 (Excel row 2): ('2Y Thresh',     factor, VALUE, ...)
    """
    import openpyxl
    wb = openpyxl.load_workbook(PATH_XLSX, read_only=True, data_only=True)
    rows = list(wb['Main_WA'].iter_rows(values_only=True))
    wb.close()
    return {
        'ann_thresh':   float(rows[0][2]),
        'twoy_thresh':  float(rows[1][2]),
        'apjul_thresh': APR_JUL_THRESH,   # hard-coded in the spreadsheet
    }


def _read_dss(*keys) -> dict:
    """Open the CalSim SV DSS once and return {(B, C): month-end Series}
    (NaN dropped) for the requested upper-case (B-part, C-part) pairs."""
    want = set(keys)
    with dss_io.open_dss(str(DSS_FILE), version=6, catalog_flag=True) as dss:
        smap = dss_io.read_monthly_series(dss, want, DSS_READ_START, DSS_READ_END)
    missing = want - set(smap)
    if missing:
        raise KeyError(f"Not found in {DSS_FILE}: {sorted(missing)}")
    return {k: v.dropna() for k, v in smap.items()}


def _load_spreadsheet_values() -> pd.Series:
    """
    The monthly MINFLOWFEATHER (integer cfs, month-end index) of sheet Main_WA of
    MIF_FEATHER_Logic_Reconstruction.xlsx, laid out as (0-indexed columns, data from row
    index 3):
      Col 0  : CY (calendar year N)
      Cols 7-12 : Apr(N), May(N), Jun(N), Jul(N), Aug(N), Sep(N)
      Cols 13-18: Oct(N), Nov(N), Dec(N), Jan(N+1), Feb(N+1), Mar(N+1)
    """
    import openpyxl
    wb = openpyxl.load_workbook(PATH_XLSX, read_only=True, data_only=True)
    ws = wb['Main_WA']
    rows = list(ws.iter_rows(values_only=True))
    month_order = [4, 5, 6, 7, 8, 9, 10, 11, 12, 1, 2, 3]  # cols 7-18
    flows = {}
    for row in rows[3:]:
        cy = row[0]
        if not isinstance(cy, int):
            continue
        for i, m in enumerate(month_order):
            val = row[7 + i]
            if val is None or not isinstance(val, (int, float)):
                continue
            yr = cy if m >= 4 else cy + 1
            dt = pd.Timestamp(yr, m, 1) + pd.offsets.MonthEnd(0)
            flows[dt] = int(val)
    wb.close()
    s = pd.Series(flows, name='Value_Spreadsheet', dtype=int)
    s.index.name = 'date'
    return s.sort_index()


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

def _schedule_summary_from_series(unimp_orov: pd.Series) -> dict:
    """Return {cy: schedule_name} dict for a given UNIMP_OROV series."""
    data = unimp_orov.dropna().copy()
    wy_idx    = _water_year(data.index)
    annual_wy = data.groupby(wy_idx).sum()
    twoy_avg  = (annual_wy + annual_wy.shift(1)) / 2
    mask_aj   = data.index.month.isin([4, 5, 6, 7])
    apjul_cy  = data[mask_aj].groupby(data[mask_aj].index.year).sum()
    sched = {}
    for cy in range(int(annual_wy.index[0]), int(annual_wy.index[-1]) + 1):
        ann   = annual_wy.get(cy, np.nan)
        twoy  = twoy_avg.get(cy,  np.nan)
        apjul = apjul_cy.get(cy,  np.nan)
        if np.isnan(ann) or np.isnan(apjul):
            continue
        sched[cy] = _select_schedule(
            ann   < ANN_THRESH,
            (not np.isnan(twoy)) and (twoy < TWOY_THRESH),
            apjul < APR_JUL_THRESH,
        )
    return sched


def _load_product_b_chunk(chunk_num: int) -> pd.Series:
    """
    Load a single Product B UNIMP_OROV chunk (qmap_postAdj column, TAF), indexed by the
    month ends of its label months (utils.wgen_calendar.LABEL_MONTHS, Oct 1921 - Sep 2021).
    """
    path = os.path.join(
        PATH_UNIMP_OROV_PB_DIR,
        f'UNIMP_OROV_qmo_n{chunk_num:02d}.csv'
    )
    df = pd.read_csv(path, usecols=['Year', 'Month', 'qmap_postAdj'])
    require_label_months(df['Year'], df['Month'], os.path.basename(path))
    dates = pd.to_datetime(
        {'year': df['Year'], 'month': df['Month'], 'day': 1}
    ) + pd.offsets.MonthEnd(0)
    return pd.Series(df['qmap_postAdj'].values, index=dates, name='UNIMP_OROV')


def run_validation():
    """Output 1: validation wide-format vs spreadsheet (WY 1922-2021)."""
    os.makedirs(OUT_DIR, exist_ok=True)
    print("\n" + "-" * 65)
    print("OUTPUT 1 - Validation  (WY 1922-2021, historical data from xlsx)")
    print("  Spreadsheet reference: Main_WA cols G-S, rows 4-104 (CY 1921-2021)")
    print("-" * 65)

    dss_series = _read_dss(UNIMP_OROV_KEY, MINFLOW_KEY)
    unimp_hist = dss_series[UNIMP_OROV_KEY]

    xlsx_thresh = _load_xlsx_thresholds()
    print("\n  Spreadsheet thresholds (from Main_WA):")
    print(f"    ANN_THRESH  = {xlsx_thresh['ann_thresh']:.4f} TAF")
    print(f"    TWOY_THRESH = {xlsx_thresh['twoy_thresh']:.4f} TAF")
    print(f"    (module defaults: ANN={ANN_THRESH:.4f}, TWOY={TWOY_THRESH:.4f})")

    mf_hist = compute_min_flow_feather(unimp_hist, **xlsx_thresh)
    mf_val  = mf_hist.loc['1921-10-31':'2021-09-30']
    df_val_wide = to_calsim_csv(mf_val, 'MINFLOWFEATHER', 'FLOW-MIN-REQUIRED') \
                      .rename(columns={'Value': 'Value_Python'})

    cs3_vals = dss_series[MINFLOW_KEY].round().astype(int)
    cs3_df = pd.DataFrame({
        'Year':  cs3_vals.index.year,
        'Month': cs3_vals.index.month,
        'Value_CS3': cs3_vals.values,
    })
    df_val_wide = df_val_wide.merge(cs3_df, on=['Year', 'Month'], how='left')

    ss_vals = _load_spreadsheet_values()
    ss_df = pd.DataFrame({
        'Year':  ss_vals.index.year,
        'Month': ss_vals.index.month,
        'Value_Spreadsheet': ss_vals.values,
    })
    df_val_wide = df_val_wide.merge(ss_df, on=['Year', 'Month'], how='left')

    df_val_wide = df_val_wide[
        ['Part B', 'Part C', 'Year', 'Month',
         'Value_CS3', 'Value_Spreadsheet', 'Value_Python']
    ]
    df_val_wide.to_csv(OUT_VALIDATION, index=False)
    print(f"  Written : {OUT_VALIDATION}")
    print(f"  Rows    : {len(df_val_wide):,}")

    def _match_summary(col_a, col_b, label):
        mask  = df_val_wide[col_a].notna() & df_val_wide[col_b].notna()
        n     = mask.sum()
        if n == 0:
            return
        diffs = (df_val_wide.loc[mask, col_a] != df_val_wide.loc[mask, col_b]).sum()
        pct   = 100.0 * (n - diffs) / n
        note  = f"  ({diffs} diffs)" if diffs else "  OK exact match"
        print(f"  {label}: {n - diffs:,}/{n:,} ({pct:.1f}%){note}")

    _match_summary('Value_Python',      'Value_CS3',         'Python  vs CS3        ')
    _match_summary('Value_Spreadsheet', 'Value_CS3',         'Sheet   vs CS3        ')
    _match_summary('Value_Python',      'Value_Spreadsheet', 'Python  vs Sheet      ')


def _read_single_unimp_orov(product: str) -> pd.Series:
    """Load the UNIMP_OROV (TAF) of a single series over the whole model run from the set's
    rim-inflow table (rows where CalSim == UNIMP_OROV)."""
    df = pd.read_csv(get_rim_inflow_outputs(product)["ts"])
    df = df[df['CalSim'].astype(str).str.upper() == UNIMP_OROV_KEY[0]]
    idx = (pd.to_datetime({'year': df['Year'], 'month': df['Month'], 'day': 1})
           + pd.offsets.MonthEnd(0))
    return pd.Series(df['qmap_postAdj'].astype(float).to_numpy(), index=idx).sort_index()


def _with_year_before(unimp: pd.Series, baseline: pd.Series) -> pd.Series:
    """``unimp`` with the baseline's water year before its first in front: that year gives the
    schedule of the first six months (the CY of the year before) and the first two-year mean."""
    wy = int(_water_year(unimp.index[:1])[0])
    seed = baseline.loc[f'{wy - 2}-10-31':f'{wy - 1}-09-30']
    if len(seed) != 12:
        raise ValueError(f"the baseline UNIMP_OROV holds {len(seed)} months of WY{wy - 1}")
    return pd.concat([seed, unimp]).sort_index()


def run_single(product: str):
    """Output 2: Historical_Unsplit or Product A (utils.paths.DELIVERY_WY)."""
    name = CLIMATE_SETS[product]["name"]
    print("\n" + "-" * 65)
    print(f"OUTPUT 2 - {name}  (UNIMP_OROV of the rim-inflow model)")
    print("-" * 65)

    unimp = _read_single_unimp_orov(product)
    first = unimp.index[0]
    if int(_water_year(unimp.index[:1])[0]) == DELIVERY_WY[0]:
        # the model run holds no water year before the first delivered one: the baseline's
        # stands in front, as for a Product B chunk
        unimp = _with_year_before(unimp, _read_dss(UNIMP_OROV_KEY)[UNIMP_OROV_KEY])
    mf = compute_min_flow_feather(unimp).loc[first:]
    df = to_calsim_csv(mf, 'MINFLOWFEATHER', 'FLOW-MIN-REQUIRED')
    out = write_delivery_csv(df, delivery_dir(_gen / "output", product), '_minflowfeather', product)
    print(f"  Written : {out}")
    print(f"  Written : {plot_single_validation(mf, product)}")
    print(f"  {name} schedule distribution:")
    _print_schedule_summary(_schedule_summary_from_series(unimp))


def plot_single_validation(mf: pd.Series, product: str) -> Path:
    """Draw the set's MINFLOWFEATHER against the baseline's over utils.paths.DELIVERY_WY
    (utils.validation_plots.plot_ts_cdf) in figures/<slug>/MINFLOWFEATHER.png."""
    from utils.validation_plots import Series, plot_ts_cdf

    recon = mf.loc[f"{DELIVERY_WY[0] - 1}-10-31":f"{DELIVERY_WY[1]}-09-30"].astype(float)
    actual = _read_dss(MINFLOW_KEY)[MINFLOW_KEY].reindex(recon.index)
    out = _gen / "output" / "figures" / CLIMATE_SETS[product]["slug"] / "MINFLOWFEATHER.png"
    plot_ts_cdf(
        series=[
            Series(BASELINE_LABEL, recon.index, actual.to_numpy(dtype=float)),
            Series(CLIMATE_SETS[product]["label"], recon.index, recon.to_numpy(dtype=float)),
        ],
        title="MINFLOWFEATHER",
        unit="CFS",
        compute_metrics_from=0,
        out_path=out,
    )
    return out


def run_product_b():
    """Output 3: Product B - 10 chunks, WY 1922-2021 each (utils.wgen_calendar.LABEL_WY)."""
    print("\n" + "-" * 65)
    print(f"OUTPUT 3 - Product B  ({N_CHUNKS} chunks, WY {LABEL_WY[0]}-{LABEL_WY[1]})")
    print("-" * 65)

    # The baseline's WY1921 (Oct 1920 - Sep 1921) gives the CY1921 schedule and the WY1922
    # two-year mean
    unimp_hist = _read_dss(UNIMP_OROV_KEY)[UNIMP_OROV_KEY]

    chunks = []
    for n in range(1, N_CHUNKS + 1):
        pb_path = os.path.join(
            PATH_UNIMP_OROV_PB_DIR,
            f'UNIMP_OROV_qmo_n{n:02d}.csv'
        )
        if not os.path.exists(pb_path):
            raise FileNotFoundError(f"[n{n:02d}] {pb_path} is missing; run "
                                    "mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product B")

        unimp_pb       = _load_product_b_chunk(n)
        unimp_combined = _with_year_before(unimp_pb, unimp_hist)
        mf_combined    = compute_min_flow_feather(unimp_combined)
        mf_pb          = mf_combined.loc[unimp_pb.index[0]:unimp_pb.index[-1]].copy()
        df_pb          = to_calsim_csv(mf_pb, 'MINFLOWFEATHER', 'FLOW-MIN-REQUIRED')
        chunks.append(df_pb.assign(chunk=n))
        print(f"  [n{n:02d}] {len(df_pb):,} rows")

    for out_path in write_chunk_csvs(pd.concat(chunks, ignore_index=True), OUT_PRODUCT_B_DIR,
                                     "_minflowfeather_productB_qmo"):
        print(f"  -> {out_path.name}")


def main(product: str):
    """Run one output.  product in {'validation', 'historical', 'A', 'B'}."""
    print("=" * 65)
    print("MINFLOWFEATHER - Feather River Minimum Instream Flow")
    print("=" * 65)
    if product == 'validation':
        run_validation()
    elif product in DELIVERY:
        run_single(product)
    elif product == 'B':
        run_product_b()
    print("\nOK  Done.\n")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(
        description='Compute MINFLOWFEATHER (Feather River minimum instream flow).'
    )
    parser.add_argument(
        '--product', choices=['validation', *CLIMATE_SETS], required=True,
        help='Which output to run: validation (3-way comparison wide CSV), '
             'historical (Historical_Unsplit) or A (1922-2018), or B (10 stochastic chunks).'
    )
    args = parser.parse_args()
    main(product=args.product)
