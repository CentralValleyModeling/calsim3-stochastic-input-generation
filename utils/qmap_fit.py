"""
Quantile-Map Fit Window, Predictor Sources and Pairs File
=========================================================
Shared by ``utils.qmap_single_from_pairs``, ``utils.qmap_product_b_from_pairs`` (the
``qmap_pairs.csv`` and hybrid-term pairs) and ``mod_hydrology/rim_inflow/_1_build_rim_inflow.py``.

Every fit uses WY1950-2018 (``FIT_WY``). Each pair names its fit in a ``fit`` column:

- ``pass``   : fit the CalSim3 predictor to the CalSim3 target and apply the map to the model's
               predictor. The term carries the model's error, like its predictor.
- ``absorb`` : fit the model's historical-unsplit predictor (``get_rim_inflow_outputs(
               "historical")``) to the CalSim3 target and apply the map to the model's
               predictor. The map absorbs the model's bias and the term keeps CalSim3's level.
               For a term tied to its predictor only statistically. Never fitted on Product A:
               its climate is detrended, so the fit would read the warming as model error.

A predictor may be a sum of rim-inflow SVs, written ``I_DER001+I_DER004+I_SCOTF+I_SFD003``. It
is summed on both sides: the CalSim3 series for a pass fit, the model's series for an absorb
fit and for the series the map is applied to.

- ``FITS``, ``FIT_WY``, ``FIT_START``, ``FIT_END``: the fit kinds and window.
- ``read_qmap_pairs``, ``read_fit_column``: a checked ``qmap_pairs.csv``, as both drivers read
  it, and its ``fit`` column.
- ``predictor_parts``, ``predictor_label``, ``sum_parts``: the SVs of a ``+`` predictor, its
  console label, and the sum of their series.
- ``read_historical_predictors``, ``training_basis``: the model's historical-unsplit series of
  absorb fits, and the predictor series a pair is fitted on.

Inputs
------
- ``read_historical_predictors``: ``calsim_qmap_validation_TS.csv`` and ``run_manifest.json`` of
  the historical rim-inflow SVs (``utils.paths.get_rim_inflow_outputs("historical")``)

Usage
-----
    from utils.qmap_fit import predictor_parts, read_historical_predictors, training_basis
    parts = predictor_parts(row["predictor_part_b"])
    historical = read_historical_predictors(parts) if row["fit"] == "absorb" else {}
    basis = training_basis(row["fit"], parts, row["predictor_part_c"], calsim3, historical)
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from utils.csv_io import read_sv_csv
from utils.dss_io import clean_text
from utils.paths import get_rim_inflow_outputs, require_pinned_run

FITS = ("pass", "absorb")
FIT_WY = (1950, 2018)
FIT_START = f"{FIT_WY[0] - 1}-10-01"
FIT_END = f"{FIT_WY[1]}-09-30"

PAIR_COLUMNS = ["target_part_b", "target_part_c", "predictor_part_b", "predictor_part_c"]
_TRUE = {"true", "yes", "t", "y", "1", "1.0"}
_FALSE = {"false", "no", "f", "n", "0", "0.0"}


def predictor_parts(part_b: str) -> list[str]:
    """The rim-inflow SVs a predictor sums, upper-cased as every lookup of them matches:
    ``"I_DER001+i_der004"`` -> ``["I_DER001", "I_DER004"]``."""
    return [p.strip().upper() for p in str(part_b).split("+") if p.strip()]


def predictor_label(part_b: str) -> str:
    """Short console label for a predictor: the name, or the first part and the count of a sum."""
    parts = predictor_parts(part_b)
    return parts[0] if len(parts) == 1 else f"{parts[0]}+...({len(parts)} SVs)"


def read_fit_column(df: pd.DataFrame, csv_name: str) -> pd.Series:
    """The ``fit`` column of a pairs or hybrid-term CSV, lower-cased; every row must be pass or absorb."""
    if "fit" not in df.columns:
        raise KeyError(f"{csv_name}: no 'fit' column; give each pair {' or '.join(FITS)}")
    fit = df["fit"].fillna("").astype(str).str.strip().str.lower()
    bad = df.loc[~fit.isin(FITS)]
    if not bad.empty:
        raise ValueError(f"{csv_name}: fit must be {' or '.join(FITS)}; rows {bad.index.tolist()} "
                         f"have {sorted(set(df.loc[bad.index, 'fit'].astype(str)))}")
    return fit


def _parse_flag(value, label: str):
    """True, False, or None for a blank cell."""
    text = clean_text(value).lower()
    if text == "":
        return None
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    raise ValueError(f"{label}: {value!r} is not True/False, 1/0 or yes/no")


def read_qmap_pairs(pair_csv) -> pd.DataFrame:
    """A ``qmap_pairs.csv``, checked: the ``PAIR_COLUMNS`` (stripped text) and ``fit``
    (:func:`read_fit_column`); lower_bound and upper_bound (numbers, NaN when blank or absent;
    reversed bounds are swapped); and allow_negative (True/False, 1/0 or yes/no; None when blank
    or absent), which only the single-series driver reads. Rows with every cell blank and rows
    missing a Part B or Part C are dropped. target_part_b must be unique, since it names a
    pair's output files."""
    pair_csv = Path(pair_csv)
    df = read_sv_csv(pair_csv).dropna(how="all")

    missing = [c for c in PAIR_COLUMNS if c not in df.columns]
    if missing:
        raise KeyError(f"qmap_pairs.csv missing required columns: {missing}")
    df["fit"] = read_fit_column(df, pair_csv.name)

    for col in ("lower_bound", "upper_bound", "allow_negative"):
        if col not in df.columns:
            df[col] = np.nan

    for col in PAIR_COLUMNS:
        df[col] = df[col].apply(clean_text)

    df["lower_bound"] = pd.to_numeric(df["lower_bound"], errors="coerce")
    df["upper_bound"] = pd.to_numeric(df["upper_bound"], errors="coerce")

    df["allow_negative"] = df["allow_negative"].apply(
        lambda v: _parse_flag(v, f"{pair_csv.name} allow_negative")).astype(object)

    df = df[(df[PAIR_COLUMNS] != "").all(axis=1)].copy()
    if df.empty:
        raise ValueError(f"{pair_csv} has no valid rows.")

    dup_targets = df["target_part_b"].duplicated(keep=False)
    if dup_targets.any():
        dups = sorted(df.loc[dup_targets, "target_part_b"].astype(str).unique().tolist())
        raise ValueError("target_part_b values must be unique because each names its output "
                         f"files. Duplicates: {dups}")

    swap_mask = (
        df["lower_bound"].notna()
        & df["upper_bound"].notna()
        & (df["lower_bound"] > df["upper_bound"])
    )
    if swap_mask.any():
        lower_values = df.loc[swap_mask, "upper_bound"].to_numpy()
        upper_values = df.loc[swap_mask, "lower_bound"].to_numpy()
        df.loc[swap_mask, "lower_bound"] = lower_values
        df.loc[swap_mask, "upper_bound"] = upper_values
        print(f"  WARNING: swapped lower/upper bounds for "
              f"{int(swap_mask.sum())} row(s) in {pair_csv.name}")

    return df.reset_index(drop=True)


def sum_parts(parts: list[str], get: Callable[[str], pd.Series | None]) -> pd.Series | None:
    """Sum of ``get(part)`` over ``parts`` on their common months; None if any part has no data."""
    series = []
    for p in parts:
        s = get(p)
        if s is None or s.dropna().empty:
            return None
        series.append(s)
    total = series[0]
    for s in series[1:]:
        total = total.add(s)          # NaN where any part is missing
    return total.dropna().rename("+".join(parts))


def read_historical_predictors(parts) -> dict[str, pd.Series]:
    """The model's historical-unsplit series of ``parts``, month-end indexed (absorb fits),
    read only from a run of the configured model at its pin (utils.paths.require_pinned_run)."""
    out_files = get_rim_inflow_outputs("historical")
    path = out_files["ts"]
    if not path.exists():
        raise FileNotFoundError(
            f"absorb fits read the historical rim-inflow run, which is missing: {path}\n"
            "Run: python mod_hydrology/rim_inflow/_1_build_rim_inflow.py --product historical")
    require_pinned_run(out_files["dir"])
    ts = pd.read_csv(path)
    ts = ts.assign(CalSim=ts["CalSim"].str.upper())
    ts = ts[ts["CalSim"].isin({p.upper() for p in parts})]
    out = {}
    for name, g in ts.groupby("CalSim"):
        dates = (pd.to_datetime(pd.DataFrame({"year": g["Year"], "month": g["Month"], "day": 1}))
                 + pd.offsets.MonthEnd(0))
        out[name] = pd.Series(g["qmap_postAdj"].to_numpy(float), index=dates.to_numpy()).sort_index()
    return out


def training_basis(fit: str, parts: list[str], part_c: str,
                   calsim3: dict, historical: dict) -> pd.Series | None:
    """The predictor series a pair is fitted on, summed over ``parts``: CalSim3 for a pass fit
    (``calsim3`` keyed by upper-case (Part B, Part C)), the model's historical-unsplit run for an
    absorb fit (``historical`` from :func:`read_historical_predictors`). None if a part is missing."""
    if fit == "pass":
        return sum_parts(parts, lambda p: calsim3.get((p.upper(), part_c.upper())))
    return sum_parts(parts, historical.get)
