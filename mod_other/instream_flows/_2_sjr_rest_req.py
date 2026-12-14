"""
SJR Restoration Flow Requirements
=================================
Monthly San Joaquin River Restoration flow requirements REST_REQ_NP (non-pulse) and REST_REQ_P
(pulse), Part C RELEASE-HYDROGRAPH (TAF), from unimpaired San Joaquin flow UNIMP_SJ.

Method
------
- Restoration year RY runs Mar(RY) - Feb(RY+1). Its annual release follows the UNIMP_SJ total of
  water year RY: two flat steps below 670 TAF, linear from 670 to 2500 TAF, flat from 2500 TAF.
- The annual release interpolates between the alpha profiles (cfs in 12 periods) of
  ALPHA_PROFILES, which give the monthly volumes.
- REST_REQ_P is the April pulse, the Apr 16-30 rate over 16 days; REST_REQ_NP is the rest of
  April and every other month.
- Months whose restoration year has no complete water year of UNIMP_SJ take the CalSim3 baseline
  values: Oct 1921 - Feb 1922 of every series that starts in Oct 1921 (each Product B chunk, and
  a single series whose model run starts with WY1922).

Inputs
------
- <base>/CalSim3/__calsim_sv_default__.dss: UNIMP_SJ/FLOW-UNIMPAIRED (validation input) and
  REST_REQ_NP, REST_REQ_P/RELEASE-HYDROGRAPH (validation actuals, month fill, figures)
- Historical_Unsplit, Product A: UNIMP_SJ rows of the set's calsim_qmap_validation_TS.csv
  (utils.paths.get_rim_inflow_outputs), the whole model run
- Product B: UNIMP_SJ_qmo_n01.csv ... _n10.csv (qmap_postAdj; utils.paths.get_rim_inflow_outputs)

Outputs
-------
Under <generated>/mod_other/instream_flows/output/:
- _2_sjr_rest_req/actual_vs_reconstructed.csv (--product validation): baseline and reconstructed
  REST_REQ_P and REST_REQ_NP from Oct 1921
- _historical_unsplit_validation/, _product_a_validation/: _SJRRPreqPulse_<tag>_1922_2018.csv
  and _SJRRPreqNonPulse_<tag>_1922_2018.csv, <tag> being historicalUnsplit or productA
- figures/<historical_unsplit|product_a>/REST_REQ_NP.png, REST_REQ_P.png (April values): TS+CDF
  vs the baseline, WY1922-2018
- _product_b_final/_SJRRPreqPulse_productB_qmo_n01.csv ... _n10.csv and
  _SJRRPreqNonPulse_productB_qmo_n01.csv ... _n10.csv

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.csv_io, utils.dss_io, utils.validation_plots, utils.wgen_calendar;
pydsstools, matplotlib

Usage
-----
    python mod_other/instream_flows/_2_sjr_rest_req.py --product validation
    python mod_other/instream_flows/_2_sjr_rest_req.py --product historical
    python mod_other/instream_flows/_2_sjr_rest_req.py --product A
    python mod_other/instream_flows/_2_sjr_rest_req.py --product B
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.csv_io import write_delivery_csv
from utils.paths import (BASELINE_LABEL, DELIVERY, DELIVERY_WY, CLIMATE_SETS, delivery_dir, get_base_dir,
                         get_module_generated_dir, get_rim_inflow_outputs)
from utils.wgen_calendar import N_CHUNKS, water_year, write_chunk_csvs
from utils import dss_io

# -----------------------------------------------------------------------------
# User-facing defaults
# -----------------------------------------------------------------------------
DSS_FILE = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
DEFAULT_DSS_READ_START = "1915-01-31"
DEFAULT_DSS_READ_END = "2021-12-31"
DEFAULT_PRODUCT_B_DIR = get_rim_inflow_outputs("B")["dir"]
_gen = get_module_generated_dir("mod_other/instream_flows")
DEFAULT_OUT_HIST = _gen / "output" / "_2_sjr_rest_req"
DEFAULT_OUT_B = _gen / "output" / "_product_b_final"

# Conversion constants
# -----------------------------------------------------------------------------
CFS_DAY_TO_TAF = 86400.0 / (1000.0 * 43560.0)

# The pulse length of the CalSim 3 baseline; the April volume counts Apr 16-30 as 15 days
APRIL_PULSE_DAYS = 16

# -----------------------------------------------------------------------------
# Annual Release Thresholds (from Method sheet)
# -----------------------------------------------------------------------------
CRITICAL_LOW_RELEASE = 116.8660524
CRITICAL_HIGH_RELEASE = 187.78502225
DRY_LOWER_RELEASE = 272.278
NORMAL_DRY_RELEASE = 330.256
NORMAL_WET_RELEASE = 400.256
NWET_PLUS_RELEASE = 547.444
WET_RELEASE = 673.4872385

# -----------------------------------------------------------------------------
# Release schedules of the alpha sheet, in cfs per period:
#   1 Mar 1-15
#   2 Mar 16-31
#   3 Apr 1-15
#   4 Apr 16-30 
#   5 May-Jun 
#   6 Jul-Aug 
#   7 Sep
#   8 Oct
#   9 Nov 1-6
#  10 Nov 7-10
#  11 Nov 11-Dec 31 
#  12 Jan-Feb 
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class AlphaProfile:
    name: str
    annual_release_taf: float
    cfs_blocks: tuple[float, ...]


ALPHA_PROFILES: tuple[AlphaProfile, ...] = (
    AlphaProfile(
        "Critical-Low",
        116.8660524,
        (130.0, 130.0, 150.0, 150.0, 190.0, 230.0, 210.0, 160.0, 130.0, 120.0, 120.0, 100.0),
    ),
    AlphaProfile(
        "Critical-High",
        187.78502225,
        (500.0, 1500.0, 200.0, 200.0, 215.0, 255.0, 260.0, 160.0, 400.0, 120.0, 120.0, 110.0),
    ),
    AlphaProfile(
        "CH-->Dry 1",
        196.71063725,
        (500.0, 1500.0, 350.0, 350.0, 215.0, 255.0, 260.0, 160.0, 400.0, 120.0, 120.0, 110.0),
    ),
    AlphaProfile(
        "CH-->Dry 2",
        218.13211325,
        (500.0, 1500.0, 350.0, 350.0, 215.0, 255.0, 260.0, 260.0, 400.0, 260.0, 260.0, 110.0),
    ),
    AlphaProfile(
        "CH-->Dry 3",
        238.83954005,
        (500.0, 1500.0, 350.0, 350.0, 215.0, 255.0, 350.0, 350.0, 400.0, 350.0, 350.0, 110.0),
    ),
    AlphaProfile(
        "CH-->Dry 4",
        266.92547525,
        (500.0, 1500.0, 350.0, 350.0, 215.0, 255.0, 350.0, 350.0, 400.0, 350.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "CH-->Dry 5",
        294.941989,
        (500.0, 1500.0, 350.0, 350.0, 350.0, 350.0, 350.0, 350.0, 400.0, 350.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "Dry",
        301.289093,
        (500.0, 1500.0, 350.0, 350.0, 350.0, 350.0, 350.0, 350.0, 700.0, 700.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "Normal-Dry",
        365.2560005,
        (500.0, 1500.0, 2500.0, 350.0, 350.0, 350.0, 350.0, 350.0, 700.0, 700.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "Normal-Wet",
        473.850983,
        (500.0, 1500.0, 2500.0, 4000.0, 350.0, 350.0, 350.0, 350.0, 700.0, 700.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "N-Wet (+)",
        563.00000,
        (500.0, 1500.0, 2500.0, 4000.0, 1086.8169, 350.0, 350.0, 350.0, 700.0, 700.0, 350.0, 350.0),
    ),
    AlphaProfile(
        "Wet",
        673.4872385,
        (500.0, 1500.0, 2500.0, 4000.0, 2000.0, 350.0, 350.0, 350.0, 700.0, 700.0, 350.0, 350.0),
    ),
)


# -----------------------------------------------------------------------------
# Inflow input helpers
# -----------------------------------------------------------------------------
def restoration_year_for_month(dt: pd.Timestamp) -> int:
    """The restoration year of a month: its calendar year for Mar-Dec, the year before for
    Jan-Feb."""
    return int(dt.year) if dt.month >= 3 else int(dt.year - 1)


def read_unimp_csv(path: str | Path) -> pd.Series:
    """Read UNIMP_SJ monthly flow from a rim-inflow output CSV.

    Supports two formats:
    - CalSim format: columns ``Part B``, ``Year``, ``Month``, ``Value``
    - qmap format:   columns ``CalSim``, ``Year``, ``Month``, ``qmap_postAdj``
      (the single-series tables and the Product B chunks)
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)

    df = pd.read_csv(path)

    # Detect format and normalise to common column names
    if "Part B" in df.columns:
        name_col, val_col = "Part B", "Value"
    elif "CalSim" in df.columns:
        name_col, val_col = "CalSim", "qmap_postAdj"
    else:
        raise ValueError(
            f"{path} has neither 'Part B' nor 'CalSim' column. "
            f"Found: {sorted(df.columns)}"
        )

    for req in (name_col, val_col, "Year", "Month"):
        if req not in df.columns:
            raise ValueError(f"{path} is missing required column: {req}")

    df = df.copy()
    if df[name_col].astype(str).str.upper().nunique() > 1:
        df = df[df[name_col].astype(str).str.upper() == "UNIMP_SJ"]
    dates = pd.to_datetime(
        {"year": df["Year"].astype(int), "month": df["Month"].astype(int), "day": 1}
    ) + pd.offsets.MonthEnd(0)
    series = pd.Series(df[val_col].astype(float).to_numpy(), index=dates).sort_index()
    series.name = "UNIMP_SJ"
    return series


def build_water_year_totals(monthly_unimp_sj: pd.Series) -> pd.Series:
    df = monthly_unimp_sj.rename("value").to_frame()
    df["wy"] = water_year(df.index.year, df.index.month)
    grouped = df.groupby("wy")["value"]
    counts = grouped.count()
    wy_totals = grouped.sum().sort_index()
    # Only complete Oct-Sep years; the edge years of the input may be partial
    wy_totals = wy_totals[counts == 12]
    wy_totals.name = "WY_UNIMP_SJ_TAF"
    if wy_totals.empty:
        raise ValueError("No complete Oct-Sep water years were found in UNIMP_SJ input")
    return wy_totals


# -----------------------------------------------------------------------------
# Schedule logic
# -----------------------------------------------------------------------------
def linear_interp(x: float, x0: float, y0: float, x1: float, y1: float) -> float:
    if math.isclose(x1, x0, abs_tol=1e-12):
        return y0
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0)


def annual_release_from_runoff(runoff_taf: float) -> float:
    """
    Annual release (TAF) from the water-year UNIMP_SJ total (TAF):
    < 400 TAF -> 116.9 (Critical-Low)
    400-670 -> 187.8 (Critical-High), flat, with a step at 670
    670-930 -> interpolate between Dry (272.3) and Normal-Dry (330.3)
    930-1450 -> interpolate between Normal-Dry and Normal-Wet (400.3)
    1450-2500 -> interpolate between Normal-Wet and N-Wet+ (547.4)
    >= 2500 -> 673.5 (Wet), flat, with a step at 2500
    """
    r = float(runoff_taf)
    if r < 400.0:
        return CRITICAL_LOW_RELEASE
    if r < 670.0:
        return CRITICAL_HIGH_RELEASE
    if r < 930.0:
        return linear_interp(r, 670.0, DRY_LOWER_RELEASE, 930.0, NORMAL_DRY_RELEASE)
    if r < 1450.0:
        return linear_interp(r, 930.0, NORMAL_DRY_RELEASE, 1450.0, NORMAL_WET_RELEASE)
    if r < 2500.0:
        return linear_interp(r, 1450.0, NORMAL_WET_RELEASE, 2500.0, NWET_PLUS_RELEASE)
    return WET_RELEASE


def alpha_blocks_from_annual_release(annual_release_taf: float) -> np.ndarray:
    """Interpolate between alpha profiles based on annual release."""
    r = float(annual_release_taf)
    profiles = ALPHA_PROFILES
    if r <= profiles[0].annual_release_taf:
        return np.array(profiles[0].cfs_blocks, dtype=float)
    if r >= profiles[-1].annual_release_taf:
        return np.array(profiles[-1].cfs_blocks, dtype=float)

    for lo, hi in zip(profiles[:-1], profiles[1:]):
        if lo.annual_release_taf <= r <= hi.annual_release_taf:
            lo_arr = np.array(lo.cfs_blocks, dtype=float)
            hi_arr = np.array(hi.cfs_blocks, dtype=float)
            ratio = (r - lo.annual_release_taf) / (hi.annual_release_taf - lo.annual_release_taf)
            return lo_arr + ratio * (hi_arr - lo_arr)

    raise RuntimeError(f"Could not bracket annual release {r}")


def schedule_out_monthly_taf(blocks: np.ndarray, year: int) -> dict[pd.Timestamp, float]:
    """
    The 12 monthly TAF totals of the 12 cfs blocks of restoration year ``year``, keyed by month
    end (Mar-Dec of ``year``, Jan-Feb of ``year`` + 1).
    """
    feb_year = year + 1
    feb_days = 29 if pd.Timestamp(feb_year, 2, 1).is_leap_year else 28

    totals = {
        pd.Timestamp(year, 3, 31): (blocks[0] * 15 + blocks[1] * 16) * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 4, 30): (blocks[2] * 15 + blocks[3] * 15) * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 5, 31): blocks[4] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 6, 30): blocks[4] * 30 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 7, 31): blocks[5] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 8, 31): blocks[5] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 9, 30): blocks[6] * 30 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 10, 31): blocks[7] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 11, 30): (blocks[8] * 6 + blocks[9] * 4 + blocks[10] * 20) * CFS_DAY_TO_TAF,
        pd.Timestamp(year, 12, 31): blocks[10] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year + 1, 1, 31): blocks[11] * 31 * CFS_DAY_TO_TAF,
        pd.Timestamp(year + 1, 2, feb_days): blocks[11] * feb_days * CFS_DAY_TO_TAF,
    }
    return totals


def final_fna_monthly_np_p(blocks: np.ndarray, dt: pd.Timestamp) -> tuple[float, float]:
    """(NP_taf, P_taf) of the month ending ``dt`` from the alpha blocks, the cfs rounded to
    integers."""
    month = int(dt.month)
    days = int(dt.day)  # month-end timestamp

    if month == 4:
        # The pulse is block 3 (Apr 16-30) over 16 days, the non-pulse the rest of April
        total_taf = (blocks[2] * 15 + blocks[3] * 15) * CFS_DAY_TO_TAF
        p_taf = round(blocks[3]) * APRIL_PULSE_DAYS * CFS_DAY_TO_TAF
        np_taf = total_taf - p_taf
        return float(np_taf), float(p_taf)

    if month == 3:
        np_cfs = round((blocks[0] * 15 + blocks[1] * 16) / 31)
    elif month == 11:
        np_cfs = round((blocks[8] * 6 + blocks[9] * 4 + blocks[10] * 20) / 30)
    elif month in (5, 6):
        np_cfs = round(blocks[4])
    elif month in (7, 8):
        np_cfs = round(blocks[5])
    elif month == 9:
        np_cfs = round(blocks[6])
    elif month == 10:
        np_cfs = round(blocks[7])
    elif month == 12:
        np_cfs = round(blocks[10])
    else:  # Jan, Feb
        np_cfs = round(blocks[11])

    np_taf = np_cfs * days * CFS_DAY_TO_TAF
    return float(np_taf), 0.0


def reconstruct_rest_req(
    monthly_unimp_sj: pd.Series,
) -> pd.DataFrame:
    """
    Monthly REST_REQ_NP and REST_REQ_P from a month-end UNIMP_SJ series. Restoration years whose
    water year is incomplete in the input are skipped; callers fill those months from the
    baseline (``get_default_calsim_rest_req``).
    """
    monthly_unimp_sj = monthly_unimp_sj.sort_index().astype(float)
    if not isinstance(monthly_unimp_sj.index, pd.DatetimeIndex):
        raise TypeError("monthly_unimp_sj must have a DatetimeIndex")
    if not all(ts.is_month_end for ts in monthly_unimp_sj.index):
        raise ValueError("monthly_unimp_sj index must be month-end timestamps")

    wy_totals = build_water_year_totals(monthly_unimp_sj)
    restoration_years = sorted({restoration_year_for_month(ts) for ts in monthly_unimp_sj.index})

    schedule_cache: dict[int, tuple[float, np.ndarray, dict[pd.Timestamp, float]]] = {}
    for ry in restoration_years:
        if ry not in wy_totals.index:
            continue
        annual_release = annual_release_from_runoff(float(wy_totals.loc[ry]))
        alpha_blocks = alpha_blocks_from_annual_release(annual_release)
        monthly_totals = schedule_out_monthly_taf(alpha_blocks, ry)
        schedule_cache[ry] = (annual_release, alpha_blocks, monthly_totals)

    out_rows: list[dict[str, object]] = []
    for dt, inflow in monthly_unimp_sj.items():
        ry = restoration_year_for_month(dt)
        if ry not in schedule_cache:
            # No complete Oct-Sep water year
            continue
        annual_release, alpha_blocks, monthly_totals = schedule_cache[ry]
        total_taf = monthly_totals[dt]
        np_taf, p_taf = final_fna_monthly_np_p(alpha_blocks, dt)
        out_rows.append(
            {
                "Date": dt,
                "UNIMP_SJ": float(inflow),
                "restoration_year": ry,
                "wy_total_unimp_sj": float(wy_totals.loc[ry]),
                "annual_release_taf": float(annual_release),
                "schedule_total_taf": float(total_taf),
                "reconstructed_REST_REQ_NP": float(np_taf),
                "reconstructed_REST_REQ_P": float(p_taf),
            }
        )

    df = pd.DataFrame(out_rows).set_index("Date").sort_index()
    return df


# -----------------------------------------------------------------------------
# Output helpers
# -----------------------------------------------------------------------------
def to_output_format(series: pd.Series, part_b: str, part_c: str) -> pd.DataFrame:
    df = series.rename("Value").to_frame()
    df["Year"] = df.index.year
    df["Month"] = df.index.month
    df.insert(0, "Part C", part_c)
    df.insert(0, "Part B", part_b)
    return df[["Part B", "Part C", "Year", "Month", "Value"]].reset_index(drop=True)



# -----------------------------------------------------------------------------
# Main orchestration
# -----------------------------------------------------------------------------
def get_default_calsim_rest_req(
    dssfile: Path = DSS_FILE,
    pulse_bpart: str = "REST_REQ_P",
    nonpulse_bpart: str = "REST_REQ_NP",
    part_c: str = "RELEASE-HYDROGRAPH",
) -> dict[str, pd.Series]:
    """The baseline REST_REQ_NP and REST_REQ_P of the DSS, which fill the months without a
    complete water year of UNIMP_SJ: Oct 1921 - Feb 1922 of a series that starts in Oct 1921."""
    series_map = dss_io.read_monthly_pairs(dssfile, [(nonpulse_bpart, part_c), (pulse_bpart, part_c)],
                                           DEFAULT_DSS_READ_START, DEFAULT_DSS_READ_END)
    return {b: series_map.get((b.upper(), part_c.upper()), pd.Series(dtype=float))
            for b in (nonpulse_bpart, pulse_bpart)}


def build_historical_comparison(
    dssfile: Path,
    outdir: Path,
    pulse_bpart: str,
    nonpulse_bpart: str,
    part_c: str,
    unimp_bpart: str = "UNIMP_SJ",
) -> Path:
    unimp_key = (unimp_bpart.upper(), "FLOW-UNIMPAIRED")
    p_key = (pulse_bpart.upper(), part_c.upper())
    np_key = (nonpulse_bpart.upper(), part_c.upper())
    series_map = dss_io.read_monthly_pairs(dssfile, [unimp_key, p_key, np_key],
                                           DEFAULT_DSS_READ_START, DEFAULT_DSS_READ_END)

    if unimp_key not in series_map:
        found = sorted(set(f"{b}/{c}" for b, c in series_map))
        raise KeyError(
            f"Could not find {unimp_bpart}/FLOW-UNIMPAIRED in DSS.\n"
            f"Available B/C pairs: {found[:20]}{'...' if len(found) > 20 else ''}"
        )
    unimp_sj = series_map[unimp_key]
    actual_p = series_map.get(p_key, pd.Series(dtype=float))
    actual_np = series_map.get(np_key, pd.Series(dtype=float))

    recon = reconstruct_rest_req(unimp_sj.dropna())
    comp = recon[["UNIMP_SJ", "reconstructed_REST_REQ_P", "reconstructed_REST_REQ_NP"]].copy()
    comp = comp.rename(columns={"UNIMP_SJ": "actual_UNIMP_SJ"})
    comp["actual_REST_REQ_P"] = actual_p.reindex(comp.index)
    comp["actual_REST_REQ_NP"] = actual_np.reindex(comp.index)
    comp = comp[
        [
            "actual_UNIMP_SJ",
            "actual_REST_REQ_P",
            "reconstructed_REST_REQ_P",
            "actual_REST_REQ_NP",
            "reconstructed_REST_REQ_NP",
        ]
    ]
    comp = comp[comp.index >= "1921-10-31"]
    comp = comp.reset_index().rename(columns={"index": "Date"})
    comp["Date"] = pd.to_datetime(comp["Date"]).dt.strftime("%Y-%m-%d")

    outdir.mkdir(parents=True, exist_ok=True)
    outpath = outdir / "actual_vs_reconstructed.csv"
    comp.to_csv(outpath, index=False)
    return outpath


def _fill_leading_edge(
    inflow_index: pd.DatetimeIndex,
    recon: pd.DataFrame,
    default_rest_req: dict[str, pd.Series] | None,
    pulse_bpart: str,
    nonpulse_bpart: str,
) -> tuple[pd.Series, pd.Series]:
    """Return (np_series, p_series) with leading-edge months filled from DSS defaults."""
    np_series = recon["reconstructed_REST_REQ_NP"]
    p_series = recon["reconstructed_REST_REQ_P"]
    if default_rest_req is not None:
        missing = inflow_index.difference(recon.index)
        if not missing.empty:
            dss_np = default_rest_req.get(nonpulse_bpart, pd.Series(dtype=float))
            dss_p = default_rest_req.get(pulse_bpart, pd.Series(dtype=float))
            np_series = pd.concat([dss_np.reindex(missing).dropna(), np_series]).sort_index()
            p_series = pd.concat([dss_p.reindex(missing).dropna(), p_series]).sort_index()
    return np_series, p_series


def plot_single_validation(
    np_series: pd.Series,
    p_series: pd.Series,
    actual_rest_req: dict[str, pd.Series],
    figures_dir: Path,
    label: str,
    pulse_bpart: str = "REST_REQ_P",
    nonpulse_bpart: str = "REST_REQ_NP",
    plot_start: str | pd.Timestamp = f"{DELIVERY_WY[0] - 1}-10-01",
    plot_end: str | pd.Timestamp = f"{DELIVERY_WY[1]}-09-30",
) -> list[Path]:
    """One TS+CDF figure ``<part_b>.png`` per component, the single series (``label``) against
    the baseline (``utils.validation_plots.plot_ts_cdf``): every month for the non-pulse, April
    only for the pulse."""
    import matplotlib.pyplot as plt
    from utils.validation_plots import Series, plot_ts_cdf

    figures_dir = Path(figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)

    start, end = pd.Timestamp(plot_start), pd.Timestamp(plot_end)
    np_recon = np_series.loc[start:end]
    p_recon = p_series.loc[start:end]
    p_recon = p_recon[p_recon.index.month == 4]

    written: list[Path] = []
    for bpart, recon, title in (
        (nonpulse_bpart, np_recon, nonpulse_bpart),
        (pulse_bpart, p_recon, f"{pulse_bpart} (April values)"),
    ):
        actual = actual_rest_req.get(bpart, pd.Series(dtype=float)).reindex(recon.index)
        if actual.dropna().empty:
            print(f"  (skipping {bpart} figure: no actual DSS values in window)")
            continue
        out_path = figures_dir / f"{bpart}.png"
        fig = plot_ts_cdf(
            series=[
                Series(BASELINE_LABEL, recon.index, actual.to_numpy(dtype=float)),
                Series(label, recon.index, recon.to_numpy(dtype=float)),
            ],
            title=title,
            unit="TAF",
            compute_metrics_from=0,
        )
        if bpart == pulse_bpart:
            # One value per restoration year.
            fig.axes[0].set_title("April Values by Restoration Year")
        fig.savefig(out_path, bbox_inches="tight", facecolor="white", dpi=300)
        plt.close(fig)
        written.append(out_path)
    return written


def run_single(
    product: str,
    pulse_bpart: str,
    nonpulse_bpart: str,
    part_c: str,
    default_rest_req: dict[str, pd.Series] | None = None,
    figures: bool = True,
) -> list[Path]:
    """Historical_Unsplit or Product A: reconstruct from the set's UNIMP_SJ and write the
    delivery CSVs and figures."""
    inflow = read_unimp_csv(get_rim_inflow_outputs(product)["ts"])
    recon = reconstruct_rest_req(inflow)
    np_series, p_series = _fill_leading_edge(
        inflow.index, recon, default_rest_req, pulse_bpart, nonpulse_bpart,
    )
    outdir = delivery_dir(_gen / "output", product)
    written = [
        write_delivery_csv(to_output_format(p_series, pulse_bpart, part_c), outdir,
                           "_SJRRPreqPulse", product),
        write_delivery_csv(to_output_format(np_series, nonpulse_bpart, part_c), outdir,
                           "_SJRRPreqNonPulse", product),
    ]
    if figures and default_rest_req is not None:
        written.extend(
            plot_single_validation(
                np_series, p_series, default_rest_req,
                _gen / "output" / "figures" / CLIMATE_SETS[product]["slug"],
                CLIMATE_SETS[product]["label"],
                pulse_bpart=pulse_bpart, nonpulse_bpart=nonpulse_bpart,
            )
        )
    return written


def run_product_b(
    product_b_dir: Path,
    outdir: Path,
    pulse_bpart: str,
    nonpulse_bpart: str,
    part_c: str,
    default_rest_req: dict[str, pd.Series] | None = None,
) -> list[Path]:
    """Reconstruct each chunk ``UNIMP_SJ_qmo_n01.csv`` ... ``_n10.csv`` of ``product_b_dir`` and
    write ``_SJRRPreq<Pulse|NonPulse>_productB_qmo_n01.csv`` ... ``_n10.csv`` to ``outdir``."""
    pulse, nonpulse = [], []
    for k in range(1, N_CHUNKS + 1):
        f = product_b_dir / f"UNIMP_SJ_qmo_n{k:02d}.csv"
        if not f.exists():
            raise FileNotFoundError(f"{f} is missing; run "
                                    "mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product B")
        inflow = read_unimp_csv(f)
        recon = reconstruct_rest_req(inflow)
        np_series, p_series = _fill_leading_edge(
            inflow.index, recon, default_rest_req, pulse_bpart, nonpulse_bpart,
        )
        pulse.append(to_output_format(p_series, pulse_bpart, part_c).assign(chunk=k))
        nonpulse.append(to_output_format(np_series, nonpulse_bpart, part_c).assign(chunk=k))
    return (write_chunk_csvs(pd.concat(pulse, ignore_index=True), outdir, "_SJRRPreqPulse_productB_qmo")
            + write_chunk_csvs(pd.concat(nonpulse, ignore_index=True), outdir,
                               "_SJRRPreqNonPulse_productB_qmo"))


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(
        description="Reconstruct REST_REQ_NP and REST_REQ_P from UNIMP_SJ unimpaired flow.")
    ap.add_argument("--product", choices=["validation", *CLIMATE_SETS], required=True,
                    help="Output to run: validation (historical-comparison CSV), "
                         "historical (Historical_Unsplit) or A (WY1922-2018), or B (10 chunks).")
    args = ap.parse_args()

    written: list[Path] = []

    if args.product == "validation":
        written.append(
            build_historical_comparison(
                dssfile=DSS_FILE,
                outdir=DEFAULT_OUT_HIST,
                pulse_bpart="REST_REQ_P",
                nonpulse_bpart="REST_REQ_NP",
                part_c="RELEASE-HYDROGRAPH",
            )
        )
    else:
        # Baseline values: the month fill and the single-series figures
        default_rest_req = get_default_calsim_rest_req(dssfile=DSS_FILE)

        if args.product in DELIVERY:
            written.extend(
                run_single(
                    args.product,
                    pulse_bpart="REST_REQ_P",
                    nonpulse_bpart="REST_REQ_NP",
                    part_c="RELEASE-HYDROGRAPH",
                    default_rest_req=default_rest_req,
                )
            )
        else:
            written.extend(
                run_product_b(
                    product_b_dir=DEFAULT_PRODUCT_B_DIR,
                    outdir=DEFAULT_OUT_B,
                    pulse_bpart="REST_REQ_P",
                    nonpulse_bpart="REST_REQ_NP",
                    part_c="RELEASE-HYDROGRAPH",
                    default_rest_req=default_rest_req,
                )
            )

    print("Created files:")
    for path in written:
        print(path)


if __name__ == "__main__":
    main()
