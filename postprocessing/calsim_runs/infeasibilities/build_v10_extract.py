"""
v1.0 Extract for the Infeasibility Diagnostics
==============================================
Writes to reference/ the part of the v1.0 Product B archive that n09.py, n1_n4_n5_n6.py and
n3_n7.py read, so the diagnostics behind Appendix E of the report
(report/E-sjr-infeasibility.tex) run without the archive; it only reads the archive. The SV lists and windows below are the
diagnostics' own. Rows keep the order of their source and values are written at full
precision, so the diagnostics' ``float_precision="round_trip"`` reads give the floats the
archive files parse to.

Kept:

- Rim inflows (qmap_postAdj) of the twelve SJR rim SVs (n1_n4_n5_n6.py): every June of every
  chunk; the failure water year of n01, n04, n05 and n06, and for five SVs the year before;
  WY1944-1945 of I_MLRTN in every chunk, for the n06 figure;
  April 1962 of every chunk and WY1962 of n09 (n09.py); every July of the Table 1 SVs, May to
  July of the six inflow SVs, and WY1922-1923 of I_MOK079 and I_PARDE (n3_n7.py).
- Compiled SV rows: April 1962 of the inflow and constraint SVs in every chunk, and of every
  SJR SV in n09 and n02; WY1962 of the n09 key SVs; every April of the rank SVs; I_MLRTN and
  REST_REQ_NP from 12 months before to 6 months after each run's minimum-April Millerton
  storage (n09.py). The SV_VARS of each high-flow failure month in the failing chunk and n02
  (n1_n4_n5_n6.py). July 1922 of the key SVs in every chunk, of the Section 2 SVs in n03, n07,
  n02 and n08, and of every SJR SV in n03 and n02; WY1922 of the Mokelumne SVs in n03, n07 and
  n02 and of the key SVs in n03 and n07 (n3_n7.py).
- Statistics of the compiled SVs n3_n7.py Section 1 compares over all months (SJR and
  error-constraint SVs and the six inflow SVs): per SV and chunk the count of values, their
  sum, minimum and maximum. Water-year sums of the six inflow SVs in every chunk and of the key
  SVs in n03 and n07. The row count and the number of distinct SVs of the ten chunk CSVs.
- DV rows of runs n01-n09 (n09.py): every April of S_MLRTN and the months from 12 before to
  6 after its minimum April; in n09, n07 and n02 the other Millerton balance DVs at March and
  April of that year. ``read_dv`` reads each DV as n09.py does.

Inputs
------
- <archive>/postprocessing/sv_compile/product_b_compilation/_product_b_compiled_sv/
  ProductB_SV_n01.csv ... _n10.csv
- <archive>/postprocessing/sv_compile/product_b_compilation/compiled_input_files/rim_inflow/
  <SV>_qmo_n01.csv ... _n10.csv
- <archive>/postprocessing/calsim_runs/product_b/dv_out/
  DCR2023_DV_9.3.1_Danube_Hist_v1.7_ProductB_n01.dss ... _n09.dss

Outputs
-------
postprocessing/calsim_runs/infeasibilities/reference/:
- v1.0_rim_inflow.csv: SV, chunk, Year, Month, qmap_postAdj
- v1.0_compiled_sv.csv: chunk, Part B, Part C, Year, Month, Value
- v1.0_compiled_sv_stats.csv: Part B, chunk, count, sum, min, max
- v1.0_compiled_sv_wy_sums.csv: Part B, chunk, WY, Value
- v1.0_compiled_sv_totals.csv: rows, part_b
- v1.0_dv.csv: chunk, Part B, Year, Month, Value

Dependencies
------------
utils.dss_io, utils.paths, utils.wgen_calendar; numpy, pandas, pydsstools

Usage
-----
    python postprocessing/calsim_runs/infeasibilities/build_v10_extract.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from utils import dss_io
from utils.paths import get_archive_dir
from utils.wgen_calendar import water_year

PB_DIR = get_archive_dir() / "postprocessing" / "sv_compile" / "product_b_compilation"
COMPILED = PB_DIR / "_product_b_compiled_sv"
RIM_DIR = PB_DIR / "compiled_input_files" / "rim_inflow"
DV_DIR = get_archive_dir() / "postprocessing" / "calsim_runs" / "product_b" / "dv_out"
DV_NAME = "DCR2023_DV_9.3.1_Danube_Hist_v1.7_ProductB_n{:02d}.dss"
REF_DIR = Path(__file__).resolve().parent / "reference"
CHUNKS = range(1, 11)

# n09.py
N09_INFLOW = ['I_MLRTN', 'I_MCLRE', 'I_NHGAN', 'I_PEDRO', 'I_MOK079', 'I_PARDE',
              'I_BCK040', 'I_DED044', 'I_SJR258', 'I_SJR265', 'I_BUR005']
N09_CONSTRAINT = ['REST_REQ_NP', 'REST_REQ_P', 'REST_RCH_NP', 'CT_GRAVELLYFORD_SV',
                  'ER_MLRTN', 'UNIMP_SJ', 'SEEP_SJR_EAST', 'SEEP_SJR_WEST', 'DRN_SJR_EAST',
                  'DRN_SJR_WEST', 'IRR_SJR_EAST', 'IRR_SJR_WEST', 'SR_64']
N09_PATTERN = '|'.join(['SJR', 'MLRTN', 'MERC', 'MCLRE', 'PEDRO', 'NHGAN', 'STAN', 'TUOL',
                        'MOK', 'FRIANT', 'REST', 'GRAVELLY', 'BCK', 'DED', 'SEEP', 'DRN',
                        'IRR', 'SR_6', 'UNIMP', 'MDOTA'])
N09_KEY = ['I_MLRTN', 'REST_REQ_NP', 'REST_REQ_P', 'REST_RCH_NP', 'UNIMP_SJ',
           'CT_GRAVELLYFORD_SV', 'ER_MLRTN', 'SEEP_SJR_EAST', 'I_MCLRE', 'I_PEDRO', 'I_NHGAN']
N09_RANK = ['I_MLRTN', 'REST_REQ_NP', 'REST_RCH_NP', 'UNIMP_SJ', 'CT_GRAVELLYFORD_SV',
            'ER_MLRTN', 'SEEP_SJR_EAST', 'I_MCLRE', 'I_PEDRO', 'I_NHGAN', 'I_MOK079']
N09_WINDOW = ['I_MLRTN', 'REST_REQ_NP']
N09_BALANCE = ['E_MLRTN', 'C_MLRTN', 'C_MLRTNM', 'C_MLRTNA', 'C_MLRTNF', 'C_MLRTN_FLOOD',
               'D_MLRTN_FRK000', 'D_MLRTN_MDC006']
N09_DETAIL_RUNS = (9, 7, 2)

# n1_n4_n5_n6.py: (chunk, water year) of the June failures; n02 is the reference chunk
HIGH_FAILURES = [(1, 1980), (4, 2006), (5, 1968), (6, 1944)]
HIGH_INFLOW = ['I_MLRTN', 'I_MLRTN_IMP', 'I_MCLRE', 'I_PEDRO', 'I_MOK079', 'I_PARDE',
               'I_NHGAN', 'I_BCK040', 'I_DED044', 'I_SJR258', 'I_SJR265', 'I_BUR005']
HIGH_CONTEXT = ['I_MLRTN', 'I_MLRTN_IMP', 'I_MCLRE', 'I_PEDRO', 'I_MOK079']
HIGH_FIGURE_SV, HIGH_FIGURE_WY = 'I_MLRTN', (1944, 1945)  # Section 9 figure, every chunk
HIGH_SV = ['UNIMP_SJ', 'UNIMP_SJ_UHH', 'S_PEDRO_SV', 'S_PEDROLEVEL4', 'E_PEDRO_SV',
           'CT_PEDRO_SV', 'CT_MERCED_SV', 'SEEP_SJR_EAST', 'SEEP_SJR_WEST', 'SEEP_MOK',
           'DRN_SJR_EAST', 'DRN_SJR_WEST', 'DRN_MOK', 'IRR_SJR_EAST', 'IRR_SJR_WEST', 'IRR_MOK',
           'REST_REQ_NP', 'REST_REQ_P', 'R_60N_NA4_SJR022_SV']

# n3_n7.py
LOW_INFLOW = ['I_MLRTN', 'I_MCLRE', 'I_NHGAN', 'I_PEDRO', 'I_MOK079', 'I_PARDE']
LOW_KEY = LOW_INFLOW + ['UNIMP_SJ', 'I_BCK040', 'I_DED044', 'I_SJR258', 'I_SJR265',
                        'CT_PEDRO_SV', 'CT_MERCED_SV', 'REST_REQ_P', 'REST_REQ_NP',
                        'S_PEDROLEVEL4', 'S_PEDRO_SV', 'E_PEDRO_SV']
LOW_TABLE1 = ['I_MOK079', 'I_PARDE', 'I_PEDRO', 'I_NHGAN', 'I_MCLRE', 'I_MLRTN',
              'I_BCK040', 'I_DED044']
LOW_PATTERN = '|'.join(['SJR', 'STAN', 'TUOL', 'MERC', 'MOK', 'UNIMP_SJ', 'BCK', 'ESC',
                        'PEDRO', 'MCLRE', 'NHGAN', 'EXCHEQ', 'MLRTN', 'REST_REQ', 'MINFLOW'])
LOW_ERR_PATTERN = '|'.join(['SG\\d', 'BCK', 'DED', 'MOK', 'ANNALLOC', 'D_MOK'])
LOW_SEC2_PATTERN = '|'.join(['BCK', 'BUR', 'DED', 'MOK', 'PARDE'])
LOW_SEC2 = ['I_MLRTN', 'I_MCLRE', 'I_PEDRO', 'I_NHGAN', 'UNIMP_SJ', 'REST_REQ_NP']
LOW_MOK = ['I_MOK079', 'I_PARDE', 'DRN_MOK', 'IRR_MOK', 'SEEP_MOK']


def write_reference(df, name):
    """Write ``df`` to reference/``name`` and check that it reads back unchanged."""
    path = REF_DIR / name
    df.to_csv(path, index=False, lineterminator="\r\n")
    back = pd.read_csv(path, float_precision="round_trip")
    pd.testing.assert_frame_equal(back, df.reset_index(drop=True), check_exact=True,
                                  check_dtype=False)
    print(f"  {name}: {len(df):,} rows, {path.stat().st_size / 1e6:.3f} MB")


def read_dv(fid, part_b):
    """Year, Month and Value of every record of ``part_b`` in D-part order; values <= -900 as
    NaN, months of 1921-2022."""
    cat = fid.getPathnameList(f"/*/{part_b}/*/*/*/*/", sort=1)
    times, vals = [], []
    for p in sorted(cat, key=lambda x: x.strip("/").split("/")[3]):
        ts = fid.read_ts(p, trim_missing=True)
        times.extend(ts.pytimes)
        vals.extend(dss_io.apply_sentinel(ts.values))
    if not times:
        raise ValueError(f"{part_b} not in the DV file")
    dates = dss_io.eom_index(times)
    df = pd.DataFrame({"Year": dates.year, "Month": dates.month, "Value": vals})
    return df[(df["Year"] >= 1921) & (df["Year"] <= 2022)]


def rim_mask(d, var, chunk):
    """Rows of rim-inflow file ``var`` of ``chunk`` that a diagnostic reads."""
    year, month = d["Year"], d["Month"]
    wy = water_year(year, month)
    keep = pd.Series(False, index=d.index)
    if var in HIGH_INFLOW:
        keep |= month == 6
        for c, fail_wy in HIGH_FAILURES:
            if chunk == c:
                keep |= wy == fail_wy
                if var in HIGH_CONTEXT:
                    keep |= wy == fail_wy - 1
    if var == HIGH_FIGURE_SV:
        keep |= np.isin(wy, HIGH_FIGURE_WY)
    if var in N09_INFLOW:
        keep |= (year == 1962) & (month == 4)
        if chunk == 9:
            keep |= wy == 1962
    if var in LOW_TABLE1:
        keep |= month == 7
    if var in LOW_INFLOW:
        keep |= month.isin([5, 6, 7])
    if var in ('I_MOK079', 'I_PARDE'):
        keep |= np.isin(wy, (1922, 1923))
    return keep


def compiled_mask(d, chunk, min_year):
    """Rows of compiled chunk CSV ``d`` that a diagnostic reads."""
    pb = d["Part B"]
    pbu = pb.str.upper()
    year, month = d["Year"], d["Month"]
    wy = water_year(year, month)
    apr62 = (year == 1962) & (month == 4)
    jul22 = (year == 1922) & (month == 7)

    keep = apr62 & pb.isin(N09_INFLOW + N09_CONSTRAINT)
    if chunk in (9, 2):
        keep |= apr62 & pbu.str.contains(N09_PATTERN, na=False)
    if chunk == 9:
        keep |= pb.isin(N09_KEY) & (wy == 1962)
    keep |= pb.isin(N09_RANK) & (month == 4)
    if chunk in min_year:
        rel = (year - min_year[chunk]) * 12 + (month - 4)
        keep |= pb.isin(N09_WINDOW) & (rel >= -12) & (rel <= 6)

    for c, fail_wy in HIGH_FAILURES:
        if chunk in (c, 2):
            keep |= (year == fail_wy) & (month == 6) & pb.isin(HIGH_SV)

    keep |= jul22 & pb.isin(LOW_KEY)
    if chunk in (3, 7, 2, 8):
        keep |= jul22 & (pbu.str.contains(LOW_SEC2_PATTERN, na=False) | pb.isin(LOW_SEC2))
    if chunk in (3, 2):
        keep |= jul22 & pbu.str.contains(LOW_PATTERN, na=False)
    if chunk in (3, 7, 2):
        keep |= pb.isin(LOW_MOK) & (wy == 1922)
    if chunk in (3, 7):
        keep |= pb.isin(LOW_KEY) & (wy == 1922)
    return keep


REF_DIR.mkdir(exist_ok=True)

# DV: S_MLRTN of n01-n09 and the minimum-April year of each run
print("DV files...")
dv_frames = []
min_year = {}
for chunk in range(1, 10):
    with dss_io.open_dss(DV_DIR / DV_NAME.format(chunk), catalog_flag=False) as fid:
        s = read_dv(fid, "S_MLRTN")
        apr = s[(s["Month"] == 4) & s["Value"].notna()]
        y = int(apr.loc[apr["Value"].idxmin(), "Year"])
        min_year[chunk] = y
        rel = (s["Year"] - y) * 12 + (s["Month"] - 4)
        frames = [s[(s["Month"] == 4) | ((rel >= -12) & (rel <= 6))].assign(**{"Part B": "S_MLRTN"})]
        if chunk in N09_DETAIL_RUNS:
            for part_b in N09_BALANCE:
                b = read_dv(fid, part_b)
                frames.append(b[(b["Year"] == y) & b["Month"].isin([3, 4])]
                              .assign(**{"Part B": part_b}))
    for f in frames:
        dv_frames.append(f.assign(chunk=chunk)[["chunk", "Part B", "Year", "Month", "Value"]])
    print(f"  n{chunk:02d}: minimum April S_MLRTN in {y}")

# Rim inflows
print("Rim-inflow files...")
rim_frames = []
for var in HIGH_INFLOW:
    for chunk in CHUNKS:
        path = RIM_DIR / f"{var}_qmo_n{chunk:02d}.csv"
        if not path.exists():
            continue
        d = pd.read_csv(path)
        d = d[rim_mask(d, var, chunk)]
        rim_frames.append(pd.DataFrame({"SV": var, "chunk": chunk, "Year": d["Year"],
                                        "Month": d["Month"],
                                        "qmap_postAdj": d["qmap_postAdj"]}))

# Compiled SV chunk CSVs
print("Compiled SV chunk CSVs...")
row_frames, stat_frames, wy_frames = [], [], []
n_rows = 0
part_bs = set()
for chunk in CHUNKS:
    d = pd.read_csv(COMPILED / f"ProductB_SV_n{chunk:02d}.csv")
    n_rows += len(d)
    part_bs.update(d["Part B"].dropna().unique())
    row_frames.append(d[compiled_mask(d, chunk, min_year)].assign(chunk=chunk))

    pbu = d["Part B"].str.upper()
    section1 = (pbu.str.contains(LOW_PATTERN, na=False)
                | pbu.str.contains(LOW_ERR_PATTERN, na=False, regex=True)
                | d["Part B"].isin(LOW_INFLOW))
    stats = d[section1].groupby("Part B")["Value"].agg(["count", "sum", "min", "max"])
    stat_frames.append(stats.reset_index().assign(chunk=chunk))

    wy_vars = LOW_KEY if chunk in (3, 7) else LOW_INFLOW
    sub = d[d["Part B"].isin(wy_vars)].copy()
    sub["WY"] = water_year(sub["Year"], sub["Month"])
    wy = sub.groupby(["Part B", "WY"])["Value"].sum().reset_index()
    wy_frames.append(wy.assign(chunk=chunk))
    print(f"  n{chunk:02d}: {len(d):,} rows")

print(f"Writing {REF_DIR}")
write_reference(pd.concat(rim_frames, ignore_index=True), "v1.0_rim_inflow.csv")
write_reference(pd.concat(row_frames, ignore_index=True)
                [["chunk", "Part B", "Part C", "Year", "Month", "Value"]],
                "v1.0_compiled_sv.csv")
write_reference(pd.concat(stat_frames, ignore_index=True)
                [["Part B", "chunk", "count", "sum", "min", "max"]],
                "v1.0_compiled_sv_stats.csv")
write_reference(pd.concat(wy_frames, ignore_index=True)[["Part B", "chunk", "WY", "Value"]],
                "v1.0_compiled_sv_wy_sums.csv")
write_reference(pd.DataFrame({"rows": [n_rows], "part_b": [len(part_bs)]}),
                "v1.0_compiled_sv_totals.csv")
write_reference(pd.concat(dv_frames, ignore_index=True), "v1.0_dv.csv")
print("Done.")
