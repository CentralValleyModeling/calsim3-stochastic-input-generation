"""
SV CSV Helpers
==============
Readers and writers of the standard SV format ``Part B, Part C, Year, Month, Value``
(``SV_COLUMNS``).

- ``read_sv_csv``: ``pd.read_csv(skipinitialspace=True)`` with stripped column names (e.g. a
  ``qmap_pairs.csv``).
- ``load_sv_series``: one Part B / Part C series of an SV CSV, matched case-insensitively, as a
  month-end Series (empty when absent). Reads with plain ``pd.read_csv``, column names as written.
- ``to_validation_df``: a wide frame (date index, ``"B/C"`` columns) as SV rows within a
  water-year window, NaN dropped, sorted by Part B, Part C, Year, Month; an empty five-column
  frame when no row falls in the window.
- ``delivery_name``, ``write_delivery_csv``: the delivery CSV of a Historical_Unsplit or Product A
  series, ``<folder>/<stem>_<tag>_<first WY>_<last WY>.csv`` (tag from ``utils.paths.DELIVERY``),
  clipped to ``utils.paths.DELIVERY_WY``. The writer removes the folder's other spans of the same
  stem and tag, since the compiler reads every CSV of a folder.

Usage
-----
    from utils import csv_io
    from utils.paths import delivery_dir
    csv_io.write_delivery_csv(df, delivery_dir(out_root, "A"), "_dcd", "A")   # _dcd_productA_1922_2018.csv
    s = csv_io.load_sv_series(path, "I_SHSTA", "FLOW-INFLOW")
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from utils.paths import DELIVERY, DELIVERY_WY
from utils.wgen_calendar import water_year

SV_COLUMNS = ["Part B", "Part C", "Year", "Month", "Value"]


# -- Normalized reader --------------------------------------------------------

def read_sv_csv(path) -> pd.DataFrame:
    """``pd.read_csv(path, skipinitialspace=True)`` with stripped column names."""
    df = pd.read_csv(path, skipinitialspace=True)
    df.columns = [str(c).strip() for c in df.columns]
    return df


# -- Delivery writer -----------------------------------------------------------

def delivery_name(stem: str, product: str, span=DELIVERY_WY) -> str:
    """``<stem>_<tag>_<first WY>_<last WY>.csv``, the tag of ``product`` from
    ``utils.paths.DELIVERY`` (``productA``, ``historicalUnsplit``)."""
    return f"{stem}_{DELIVERY[product]['tag']}_{span[0]}_{span[1]}.csv"


def write_delivery_csv(df: pd.DataFrame, folder, stem: str, product: str) -> Path:
    """Write the rows of ``df`` (with ``Year`` and ``Month``) in ``DELIVERY_WY`` under
    :func:`delivery_name`, remove the folder's other spans of the stem and tag, and return the
    path written."""
    wy = water_year(df["Year"].astype(int), df["Month"].astype(int))
    keep = (wy >= DELIVERY_WY[0]) & (wy <= DELIVERY_WY[1])
    if not keep.any():
        raise ValueError(f"{stem}: no rows in WY{DELIVERY_WY[0]}-{DELIVERY_WY[1]}")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / delivery_name(stem, product, (wy[keep].min(), wy[keep].max()))
    prefix = f"{stem}_{DELIVERY[product]['tag']}"
    span = re.compile(re.escape(prefix) + r"_\d{4}_\d{4}\.csv")
    for old in folder.glob(f"{prefix}_*.csv"):
        if old.name != out.name and span.fullmatch(old.name):
            old.unlink()
    df[keep].to_csv(out, index=False)
    return out


# -- Series loader -------------------------------------------------------------

def load_sv_series(csv_path, part_b, part_c) -> pd.Series:
    """One Part B / Part C series of an SV CSV as a month-end Series (empty when absent)."""
    csv_path = Path(csv_path)
    df = pd.read_csv(csv_path)
    mask_b = df["Part B"].str.upper().str.strip() == part_b.upper().strip()
    mask_c = df["Part C"].str.upper().str.strip() == part_c.upper().strip()
    sub = df.loc[mask_b & mask_c].copy()
    if sub.empty:
        return pd.Series(dtype=float)
    dates = pd.to_datetime(
        sub["Year"].astype(str) + "-" + sub["Month"].astype(str) + "-01"
    )
    dates = dates + pd.offsets.MonthEnd(0)
    return pd.Series(sub["Value"].values.astype(float), index=dates).sort_index()


# -- Wide -> validation format ------------------------------------------------

def to_validation_df(df, start_wy, end_wy) -> pd.DataFrame:
    """A wide frame as SV rows from 1 October of ``start_wy - 1`` to 30 September of
    ``end_wy``."""
    start_date = pd.Timestamp(start_wy - 1, 10, 1)
    end_date = pd.Timestamp(end_wy, 9, 30)

    long = df.stack().reset_index()
    long.columns = ["Date", "PartBC", "Value"]
    long["Date"] = pd.to_datetime(long["Date"])

    mask = (long["Date"] >= start_date) & (long["Date"] <= end_date)
    long = long.loc[mask].copy()

    if long.empty:
        return pd.DataFrame(columns=SV_COLUMNS)

    long[["Part B", "Part C"]] = long["PartBC"].str.split("/", expand=True, n=1)
    long["Year"] = long["Date"].dt.year
    long["Month"] = long["Date"].dt.month

    long = long.dropna(subset=["Value"])
    long = long[SV_COLUMNS]
    return long.sort_values(
        ["Part B", "Part C", "Year", "Month"]
    ).reset_index(drop=True)
