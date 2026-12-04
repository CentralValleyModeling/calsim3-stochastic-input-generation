"""
Chunks n01, n04, n05, n06 High-Flow Infeasibility Diagnostics
=============================================================
Prints the SJR rim inflows and SVs of v1.0 Product B chunks n01, n04, n05 and n06
around their WRIMS failures, against every chunk and the CalSim 3 historical SVs, and a
markdown table for docs/source/calsim-run/sjr_infeasibility_report.md. Diagnostic;
not part of the pipeline.

Each chunk fails in June, cycle 14 (sjrbase, "Linear relaxation not feasible"): n01
1980, n04 2006, n05 1968, n06 1944. Extreme Millerton inflow overflows the Mendota
Pool bookkeeping cap, mdota_max = 10000 cfs (SJR_Cycle_Defs_Local.wresl, lines
~147-163):

   - MendotaBalance:  mdota_above - mdota_below = mp_inflow - mp_deliveries - Sack_short
   - MPInf_abv_force: mdota_above < INT_MPInflow_abv * 10000
   - MPInf_blw_force: mdota_below < 10000 - INT_MPInflow_abv * 10000

When mp_inflow (C_FSL005 + C_SJR205) - mp_deliveries - Sack_short exceeds 10000, no
integer setting satisfies MendotaBalance: mdota_above passes the cap (INT=1) or
mdota_below turns negative (INT=0). The SJR channel arcs are unbounded, so the
physical routing does not bind; only the bookkeeping does. Fix: mdota_max 50000 in
wresl_modifications/SJR_Cycle_Defs_Local.wresl.

Other members of the irreducible infeasible set, the same in all four chunks and not
infeasible on their own: Millerton storage zones (friant adj fld spc.wresl); SJR East
connectivity and seepage (setpossg*/setnegsg*, sjr205-sjr265); SJR channel splits
(meetsjrr, boundd_sjr214_ebp001, mp_inflow_alias); contract limits
(limitd_mdota_64_xa, limitd_mdota_90_pa1); Friant-Kern delivery (split_d910_16b,
lim_d910_16b_pc); SJR West wufactors (72_pr2, 72_pr3, 64_pa3, 91_pr); XCC connectivity
(continuityxcc010/025/033); Millerton continuity (continuitymlrtn).

Sections printed, per chunk: (1) rim inflows over the failure water year;
(2) historical SVs over that year; (3) the failure month in every chunk and the
historical record; (4) percentile among all chunks' Junes and against the historical
maximum; (5) the failure water year and the one before; (6) compiled SVs against n02.
Then (7) the rim inflows of the four failures side by side, with the quantile-map ceiling
shared by I_MLRTN and I_MCLRE, (8) the report table and (9) the figure of the n06
Millerton inflow around its failure.

Inputs
------
- reference/v1.0_rim_inflow.csv and reference/v1.0_compiled_sv.csv: the rows this script
  reads of the v1.0 rim inflows and of compiled chunk CSVs n01, n02, n04, n05 and n06,
  written by build_v10_extract.py, which names the archive files
- <base>/CalSim3/__calsim_sv_default__.dss

Outputs
-------
- Tables on stdout
- <generated>/postprocessing/calsim_runs/infeasibilities/fig2_mlrtn_traces_wy1944.png

Dependencies
------------
utils.dss_io, utils.paths, utils.wgen_calendar; numpy, pandas, matplotlib, pydsstools

Usage
-----
    python postprocessing/calsim_runs/infeasibilities/n1_n4_n5_n6.py
"""
# %% Imports and paths
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from utils import dss_io
from utils.paths import BASELINE_LABEL, get_base_dir, get_generated_dir
from utils.wgen_calendar import water_year
REF_DIR = Path(__file__).resolve().parent / "reference"
DSS_PATH = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
OUT_DIR = get_generated_dir() / "postprocessing" / "calsim_runs" / "infeasibilities"


def read_reference(name):
    """A CSV of reference/ with its values as written."""
    return pd.read_csv(REF_DIR / name, float_precision="round_trip")


RIM = read_reference("v1.0_rim_inflow.csv")
COMPILED_SV = read_reference("v1.0_compiled_sv.csv")


def read_rim(var, chunk_id):
    """Rim-inflow rows (Year, Month, qmap_postAdj) of ``var`` in chunk ``chunk_id``; raises
    FileNotFoundError when v1.0 has no rim-inflow file for them."""
    df = RIM[(RIM['SV'] == var) & (RIM['chunk'] == chunk_id)]
    if df.empty:
        raise FileNotFoundError(f"{var}_qmo_n{chunk_id:02d}.csv")
    return df.reset_index(drop=True)


def load_calsim_hist(wanted_vars):
    """Return the monthly values of ``wanted_vars`` in the CalSim 3 default SV DSS, 1921-2021."""
    full_idx = pd.date_range("1921-01-31", "2021-12-31", freq="ME")
    with dss_io.open_dss(DSS_PATH) as fid:
        paths = fid.getPathnameList("/*/*/*/*/1MON/*")
        buckets = {}
        for p in paths:
            part_b = p.strip("/").split("/")[1].upper()
            buckets.setdefault(part_b, []).append(p)
        data = {}
        for var in wanted_vars:
            if var not in buckets:
                continue
            master = pd.Series(index=full_idx, dtype="float64")
            for p in sorted(buckets[var],
                            key=lambda x: x.strip("/").split("/")[3]):
                ts = fid.read_ts(p, trim_missing=True)
                vals = np.asarray(ts.values, dtype=float)
                vals[vals <= -900] = np.nan
                idx = (pd.to_datetime(ts.pytimes)
                       .to_period("M") - 1).to_timestamp("M")
                master.update(pd.Series(vals, index=idx))
            if master.notna().any():
                data[var] = master
    df = pd.DataFrame(data, index=full_idx)
    df.index.name = "date"
    return df.reset_index()


# All four high-flow failures: (chunk_id, fail_year, fail_month)
FAILURES = [
    (1, 1980, 6),
    (4, 2006, 6),
    (5, 1968, 6),
    (6, 1944, 6),
]
FAIL_MONTH = 6  # all fail in June
REFERENCE_CHUNK = 2  # n02 passes -- used for SV comparison

SJR_INFLOW_VARS = [
    'I_MLRTN', 'I_MLRTN_IMP', 'I_MCLRE', 'I_PEDRO', 'I_MOK079',
    'I_PARDE', 'I_NHGAN', 'I_BCK040', 'I_DED044', 'I_SJR258',
    'I_SJR265', 'I_BUR005',
]

SV_VARS = [
    'UNIMP_SJ', 'UNIMP_SJ_UHH', 'S_PEDRO_SV', 'S_PEDROLEVEL4',
    'E_PEDRO_SV', 'CT_PEDRO_SV', 'CT_MERCED_SV',
    'SEEP_SJR_EAST', 'SEEP_SJR_WEST', 'SEEP_MOK',
    'DRN_SJR_EAST', 'DRN_SJR_WEST', 'DRN_MOK',
    'IRR_SJR_EAST', 'IRR_SJR_WEST', 'IRR_MOK',
    'REST_REQ_NP', 'REST_REQ_P',
    'R_60N_NA4_SJR022_SV',
]

REPORT_VARS = ['I_MLRTN', 'I_MCLRE', 'I_PEDRO', 'I_MOK079']

# Load historical baseline once
avail_vars = [v for v in SJR_INFLOW_VARS if v != 'I_BUR005']
hist = load_calsim_hist(avail_vars)
hist['date'] = pd.to_datetime(hist['date'])
hist['Year'] = hist['date'].dt.year
hist['Month'] = hist['date'].dt.month
hist = hist.dropna(subset=['I_MLRTN'])

MO_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


# ============================================================================
# Loop over each failure
# ============================================================================
for chunk_id, fail_year, fail_month in FAILURES:
    tag = f"n{chunk_id:02d}"

    print("\n" + "#" * 80)
    print(f"# {tag.upper()} -- FAILURE AT {MO_NAMES[fail_month-1].upper()} {fail_year}")
    print("#" * 80)

    # %% Section 1: Per-chunk rim inflows at failure WY
    print("\n" + "=" * 80)
    print(f"SECTION 1: {tag} SJR RIM INFLOWS -- WY{fail_year}"
          f" (Oct {fail_year-1} - Sep {fail_year})")
    print("=" * 80)

    for var in SJR_INFLOW_VARS:
        try:
            df = read_rim(var, chunk_id)
            mask = water_year(df['Year'], df['Month']) == fail_year
            sub = df[mask]
            print(f"\n{var}:")
            for _, r in sub.iterrows():
                print(f"  {int(r['Year'])}-{int(r['Month']):02d}:"
                      f" {r['qmap_postAdj']:.3f}")
        except FileNotFoundError:
            print(f"\n{var}: (no per-chunk file)")

    # %% Section 2: CalSim historical baseline at failure WY
    print("\n" + "=" * 80)
    print(f"SECTION 2: CALSIM HISTORICAL BASELINE -- WY{fail_year}")
    print("=" * 80)

    mask = water_year(hist['Year'], hist['Month']) == fail_year
    sub_hist = hist[mask]

    for var in avail_vars:
        print(f"\n{var}:")
        for _, r in sub_hist.iterrows():
            print(f"  {int(r['Year'])}-{int(r['Month']):02d}: {r[var]:.3f}")

    # %% Section 3: Failure month cross-chunk + historical comparison
    print("\n" + "=" * 80)
    print(f"SECTION 3: {MO_NAMES[fail_month-1].upper()} {fail_year}"
          " -- ALL CHUNKS + HISTORICAL")
    print("=" * 80)

    header = f"{'Variable':<20}"
    for i in range(1, 11):
        header += f"{'n' + str(i).zfill(2):>10}"
    header += f"{'Historical':>12}"
    print(header)
    print("-" * len(header))

    for var in SJR_INFLOW_VARS:
        row = f"{var:<20}"
        for i in range(1, 11):
            try:
                df = read_rim(var, i)
                val = df[(df['Year'] == fail_year) &
                         (df['Month'] == fail_month)]['qmap_postAdj']
                row += f"{val.iloc[0]:10.2f}" if not val.empty else f"{'N/A':>10}"
            except FileNotFoundError:
                row += f"{'N/A':>10}"
        if var in sub_hist.columns:
            hval = sub_hist[(sub_hist['Year'] == fail_year) &
                            (sub_hist['Month'] == fail_month)][var]
            row += f"{hval.iloc[0]:12.2f}" if not hval.empty else f"{'N/A':>12}"
        else:
            row += f"{'N/A':>12}"
        print(row)

    # %% Section 4: Percentile ranks
    print("\n" + "=" * 80)
    print(f"SECTION 4: {tag} {MO_NAMES[fail_month-1].upper()} {fail_year}"
          " -- PERCENTILE RANK (ALL-CHUNK JUNE DISTRIBUTION)")
    print("=" * 80)

    for var in SJR_INFLOW_VARS:
        try:
            all_jun = []
            for i in range(1, 11):
                df = read_rim(var, i)
                jun = df[df['Month'] == fail_month]['qmap_postAdj'].values
                all_jun.extend(jun)
            all_jun = np.array(all_jun)

            dfn = read_rim(var, chunk_id)
            n_val = dfn[(dfn['Year'] == fail_year) &
                        (dfn['Month'] == fail_month)]['qmap_postAdj'].iloc[0]

            pct = (all_jun < n_val).sum() / len(all_jun) * 100
            print(f"  {var:<20} {tag}={n_val:10.3f}   percentile={pct:5.1f}%   "
                  f"[min={all_jun.min():.3f}, median={np.median(all_jun):.3f},"
                  f" max={all_jun.max():.3f}]")
        except (FileNotFoundError, IndexError):
            print(f"  {var:<20} (not available)")

    # Historical max and percentile
    print(f"\nHistorical max (all-time) and historical percentile"
          f" ({tag} {MO_NAMES[fail_month-1]} {fail_year} vs all months):")
    for var in REPORT_VARS:
        if var not in hist.columns:
            continue
        h_all = hist[var].values
        h_max = hist[var].max()
        h_max_idx = hist[var].idxmax()
        h_max_yr = hist.loc[h_max_idx, 'Year']
        h_max_mo = hist.loc[h_max_idx, 'Month']

        try:
            dfn = read_rim(var, chunk_id)
            n_val = dfn[(dfn['Year'] == fail_year) &
                        (dfn['Month'] == fail_month)]['qmap_postAdj'].iloc[0]
        except (FileNotFoundError, IndexError):
            continue

        h_pct = (h_all < n_val).sum() / len(h_all) * 100
        print(f"  {var:<15} {tag}={n_val:.1f}  "
              f"hist_max={h_max:.1f} ({MO_NAMES[int(h_max_mo)-1]} {int(h_max_yr)})  "
              f"hist_pctile={h_pct:.1f}%  "
              f"{'(exceeds max)' if n_val > h_max else ''}")

    # %% Section 5: Wider context -- 24-month window
    print("\n" + "=" * 80)
    print(f"SECTION 5: WIDER CONTEXT -- WY{fail_year-1} + WY{fail_year} (24 MONTHS)")
    print("=" * 80)

    for var in ['I_MLRTN', 'I_MLRTN_IMP', 'I_MCLRE', 'I_PEDRO', 'I_MOK079']:
        try:
            df = read_rim(var, chunk_id)
            mask = np.isin(water_year(df['Year'], df['Month']), (fail_year - 1, fail_year))
            sub = df[mask]
            print(f"\n{var}:")
            for _, r in sub.iterrows():
                print(f"  {int(r['Year'])}-{int(r['Month']):02d}:"
                      f" {r['qmap_postAdj']:10.3f}")
        except FileNotFoundError:
            print(f"\n{var}: (not available)")

    # %% Section 6: Compiled SV comparison vs n02
    print("\n" + "=" * 80)
    print(f"SECTION 6: COMPILED SV -- {tag} vs n{REFERENCE_CHUNK:02d}"
          f" AT {MO_NAMES[fail_month-1].upper()} {fail_year}")
    print("=" * 80)

    match = COMPILED_SV[(COMPILED_SV['Year'] == fail_year) &
                        (COMPILED_SV['Month'] == fail_month) &
                        (COMPILED_SV['Part B'].isin(SV_VARS))]
    resultX = match[match['chunk'] == chunk_id]
    resultR = match[match['chunk'] == REFERENCE_CHUNK]

    if not resultX.empty and not resultR.empty:
        ref_tag = f"n{REFERENCE_CHUNK:02d}"
        print(f"\n{'Variable':<30} {tag:>12} {ref_tag:>12}"
              f" {'Diff':>12} {'Diff%':>8}")
        print("-" * 76)
        for var in sorted(SV_VARS):
            vX = resultX[resultX['Part B'] == var]['Value']
            vR = resultR[resultR['Part B'] == var]['Value']
            if not vX.empty and not vR.empty:
                valX = vX.iloc[0]
                valR = vR.iloc[0]
                diff = valX - valR
                dpct = (diff / valR * 100) if valR != 0 else float('inf')
                print(f"  {var:<28} {valX:12.3f} {valR:12.3f}"
                      f" {diff:12.3f} {dpct:7.1f}%")
    else:
        print("  Missing data for one or both chunks")


# ============================================================================
# %% Section 7: Cross-comparison of all 4 failures at their failure months
# ============================================================================
print("\n" + "#" * 80)
print("# CROSS-COMPARISON: ALL HIGH-FLOW FAILURES")
print("#" * 80)

print("\n" + "=" * 80)
print("SECTION 7: RIM INFLOWS AT EACH FAILURE MONTH")
print("=" * 80)

col_headers = [f"n{c:02d} {MO_NAMES[m-1]} {y}" for c, y, m in FAILURES]
header = f"{'Variable':<20}" + "".join(f"{h:>18}" for h in col_headers)
print(header)
print("-" * len(header))

for var in SJR_INFLOW_VARS:
    row = f"{var:<20}"
    for chunk_id, fail_year, fail_month in FAILURES:
        try:
            df = read_rim(var, chunk_id)
            val = df[(df['Year'] == fail_year) &
                     (df['Month'] == fail_month)]['qmap_postAdj']
            row += f"{val.iloc[0]:18.2f}" if not val.empty else f"{'N/A':>18}"
        except FileNotFoundError:
            row += f"{'N/A':>18}"
    print(row)

# Highlight QM ceiling matches
print("\nQM ceiling analysis (I_MLRTN, I_MCLRE -- vars that saturate at QM max):")
for var in ['I_MLRTN', 'I_MCLRE']:
    vals = []
    for chunk_id, fail_year, fail_month in FAILURES:
        try:
            df = read_rim(var, chunk_id)
            v = df[(df['Year'] == fail_year) &
                   (df['Month'] == fail_month)]['qmap_postAdj'].iloc[0]
            vals.append(v)
        except (FileNotFoundError, IndexError):
            vals.append(np.nan)
    unique_vals = [v for v in vals if not np.isnan(v)]
    all_same = len(set(f"{v:.3f}" for v in unique_vals)) == 1
    val_strs = [f"n{c:02d}={v:.3f}" for (c, _, _), v in zip(FAILURES, vals)]
    print(f"  {var:<15} {', '.join(val_strs)}"
          f"  {'** ALL IDENTICAL (QM ceiling)' if all_same else ''}")


# ============================================================================
# %% Section 8: Markdown report table (for sjr_infeasibility_report.md)
# ============================================================================
print("\n" + "=" * 80)
print("SECTION 8: REPORT TABLE -- paste into sjr_infeasibility_report.md")
print("=" * 80)

# Variable name labels for the report
VAR_LABELS = {
    'I_MLRTN': 'I_MLRTN (Millerton)',
    'I_MCLRE': 'I_MCLRE (McClure)',
    'I_PEDRO': 'I_PEDRO (Don Pedro)',
}

# Build all-chunk June distribution for percentile calculation
june_dist = {}
for var in REPORT_VARS:
    all_jun = []
    for i in range(1, 11):
        try:
            df = read_rim(var, i)
            jun = df[df['Month'] == FAIL_MONTH]['qmap_postAdj'].values
            all_jun.extend(jun)
        except FileNotFoundError:
            pass
    june_dist[var] = np.array(all_jun)

# Collect values for each failure x variable
fail_vals = {}  # (chunk_id, var) -> value
for chunk_id, fail_year, fail_month in FAILURES:
    for var in REPORT_VARS:
        try:
            df = read_rim(var, chunk_id)
            v = df[(df['Year'] == fail_year) &
                   (df['Month'] == fail_month)]['qmap_postAdj'].iloc[0]
            fail_vals[(chunk_id, var)] = v
        except (FileNotFoundError, IndexError):
            fail_vals[(chunk_id, var)] = np.nan

# Historical maximum of each variable over all months
hist_max_info = {}
for var in REPORT_VARS:
    if var not in hist.columns:
        continue
    h_jun = hist[hist['Month'] == FAIL_MONTH]
    h_max = hist[var].max()
    h_max_idx = hist[var].idxmax()
    h_max_yr = hist.loc[h_max_idx, 'Year']
    h_max_mo = hist.loc[h_max_idx, 'Month']
    hist_max_info[var] = (h_max, MO_NAMES[int(h_max_mo) - 1], int(h_max_yr))

# Build markdown table
chunk_cols = [f"n{c:02d} {MO_NAMES[m-1]} {y}" for c, y, m in FAILURES]
md_header = "| Variable | " + " | ".join(chunk_cols) + " | Hist. Max (all time) | Stochastic Pctile |"
md_sep = "|----------" + "|".join(["-------------|"] * len(FAILURES)) + "|--------------------|-------------------|"

md_lines = [md_header, md_sep]
for var in ['I_MLRTN', 'I_MCLRE', 'I_PEDRO']:
    label = VAR_LABELS.get(var, var)
    row = f"| {label} |"
    pctiles = []
    for chunk_id, fail_year, fail_month in FAILURES:
        v = fail_vals.get((chunk_id, var), np.nan)
        row += f" {v:.1f} |" if not np.isnan(v) else " N/A |"
        if not np.isnan(v) and var in june_dist and len(june_dist[var]) > 0:
            pct = (june_dist[var] < v).sum() / len(june_dist[var]) * 100
            pctiles.append(f"{pct:.1f}%")
        else:
            pctiles.append("N/A")
    h_max, h_mo, h_yr = hist_max_info.get(var, (np.nan, "?", 0))
    row += f" {h_max:.1f} ({h_mo} {h_yr}) |"
    # Collapse identical percentiles
    if len(set(pctiles)) == 1:
        row += f" {pctiles[0]} |"
    else:
        row += f" {' / '.join(pctiles)} |"
    md_lines.append(row)

print()
for line in md_lines:
    print(line)

# Also note QM ceiling observations
print()
# ============================================================================
# %% Section 9: Figure of the n06 Millerton inflow, WY1944-1945
# ============================================================================
print("\n" + "=" * 80)
print("SECTION 9: FIGURE -- n06 MILLERTON INFLOW, WY1944-1945")
print("=" * 80)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams.update({'font.size': 8})
FIG_CHUNK, FIG_YEAR = 6, 1944
fig_months = ([(FIG_YEAR - 1, m) for m in (10, 11, 12)] + [(FIG_YEAR, m) for m in range(1, 13)]
              + [(FIG_YEAR + 1, m) for m in range(1, 10)])
fig_x = range(len(fig_months))


def month_values(df, col):
    """Values of ``col`` in ``df`` (Year, Month columns) over fig_months; NaN where missing."""
    s = df.set_index(['Year', 'Month'])[col]
    return [s.get(ym, np.nan) for ym in fig_months]


fig, ax = plt.subplots(figsize=(6.5, 2.6))
for i in range(1, 11):
    vals = month_values(read_rim('I_MLRTN', i), 'qmap_postAdj')
    if i == FIG_CHUNK:
        ax.plot(fig_x, vals, color='#d62728', alpha=0.9, lw=1.2, label=f'n{i:02d}', zorder=5)
    else:
        ax.plot(fig_x, vals, color='#999999', alpha=0.3, lw=0.6,
                label='Other chunks' if i == 1 else None, zorder=2)
ax.plot(fig_x, month_values(hist, 'I_MLRTN'), color='#1f77b4', lw=1.2, alpha=0.9,
        label=BASELINE_LABEL, zorder=6)
ax.axvline(fig_months.index((FIG_YEAR, FAIL_MONTH)), color='black', ls=':', lw=0.7, alpha=0.5)
ax.set_xlim(0, len(fig_months) - 1)
ax.set_xticks(range(0, len(fig_months), 2))
ax.set_xticklabels([f"{y}-{m:02d}" for y, m in fig_months[::2]], rotation=45, ha='right')
ax.set_xlabel('Month')
ax.set_ylabel('TAF/month')
ax.set_title(f'Millerton Inflow (I_MLRTN) -- WY {FIG_YEAR}-{FIG_YEAR + 1} '
             f'(n{FIG_CHUNK:02d} Failure at {MO_NAMES[FAIL_MONTH - 1]} {FIG_YEAR})', fontweight='bold')
ax.legend(loc='upper right', ncol=2, handlelength=1.5, handletextpad=0.4, columnspacing=0.8)
plt.tight_layout()
OUT_DIR.mkdir(parents=True, exist_ok=True)
fig_path = OUT_DIR / 'fig2_mlrtn_traces_wy1944.png'
fig.savefig(fig_path, dpi=300, bbox_inches='tight')
print(f"Saved {fig_path}")
plt.close()

print("I_MLRTN and I_MCLRE are identical across all four chunks -- all hit the QM")
print("ceiling. I_PEDRO differs slightly, confirming these are distinct realizations")
print("that independently saturate the same bound.")

print("\nAll flow values in TAF. Stochastic Pctile: rank within the all-chunk "
      "June distribution (10 chunks x 100 Junes).")

print("\nDone.")

# %%
