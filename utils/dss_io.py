"""
HEC-DSS Access Helpers
======================
The pipeline's route to DSS files: ``open_dss`` and the monthly readers that turn a DSS catalog
into pandas series.

- ``open_dss``: context manager over ``HecDss.Open``. A path longer than 200 characters opens
  through a directory junction ``_dss_link_<pid>_<n>`` in
  %LOCALAPPDATA%\\csstochastic\\dss_links; ``create_junction`` and ``remove_junction`` serve
  callers that keep one junction over many opens.
- ``read_monthly_series``: month-end Series by upper-cased (Part B, Part C) from an open file;
  ``read_monthly_pairs`` the same from a DSS file and (Part B, Part C) pairs as written in a
  CSV; ``read_monthly_columns`` a DataFrame with a column per Part B.
- ``read_monthly_frame``: a wide DataFrame with a column per ``"B/C"`` key of an inventory, read
  by the postprocessors of the CalSimHydro, CalSimHydroEE, DCD and Small Watersheds runs.
- ``clean_text``, ``norm_token``: pathname parts and CSV cells in the form the readers match.
- Timestamp, sentinel and folder helpers: ``eom_index``, ``apply_sentinel``,
  ``month_end_range``, ``safe_makedirs``.

``read_monthly_series`` and ``read_monthly_frame`` differ in key form, catalog pattern and record
order, and each caller depends on its own form, so they stay separate.

``catalog_flag`` and ``getPathnameList`` exist only in pydsstools 2.x; ``environment.yml`` pins
``pydsstools<3``.

Usage
-----
    from utils import dss_io
    with dss_io.open_dss(dss_path) as dss:
        series = dss_io.read_monthly_series(dss, {("I_SHSTA", "FLOW-INFLOW")},
                                            "1921-10-31", "2021-09-30")
"""
from __future__ import annotations

import ctypes
import itertools
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd
from pydsstools.heclib.dss import HecDss

# -- Windows long-path junction ------------------------------------------------
# The Fortran HEC-DSS library inside pydsstools limits path names to 256 chars,
# and the data directory lives on OneDrive under a long path, so a long path
# opens through a temporary directory junction. The junctions live in their own
# folder outside every worktree and temp folder, since a recursive delete of a folder
# that holds one can follow it into the data. Every junction has its own name,
# so runs in parallel and nested opens in one run never re-point each other's link.

_LINK_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "csstochastic" / "dss_links"
_LINK_PREFIX = "_dss_link_"
_PATH_LIMIT = 200  # conservative limit vs Fortran's 256-char CNAME
_link_numbers = itertools.count(1)


def needs_junction(dss_path) -> bool:
    """True for a path longer than ``_PATH_LIMIT`` characters."""
    return len(str(dss_path)) > _PATH_LIMIT


def _process_running(pid: int) -> bool:
    """True if process ``pid`` exists (a running process may refuse the query)."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ctypes.get_last_error() == 5             # ERROR_ACCESS_DENIED
    try:
        code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259                        # STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def _unlink(link) -> None:
    """Remove a junction; rmdir leaves the target's contents alone."""
    subprocess.run(["cmd", "/c", "rmdir", str(link)], capture_output=True)


def _remove_orphan_junctions() -> None:
    """Remove the junctions of processes that are no longer running."""
    for link in _LINK_DIR.glob(f"{_LINK_PREFIX}*"):
        pid = link.name[len(_LINK_PREFIX):].split("_")[0]
        if pid.isdigit() and int(pid) != os.getpid() and not _process_running(int(pid)):
            _unlink(link)


def create_junction(target_dir) -> Path:
    """Create a new directory junction in ``_LINK_DIR`` to ``target_dir`` and return its
    path; remove it with :func:`remove_junction`. First removes the junctions of processes
    no longer running (a killed run leaves its own)."""
    target_str = str(target_dir)
    if target_str.startswith("\\\\?\\"):
        target_str = target_str[4:]  # mklink /J requires a plain path, not \\?\ prefix
    _LINK_DIR.mkdir(parents=True, exist_ok=True)
    _remove_orphan_junctions()
    link = _LINK_DIR / f"{_LINK_PREFIX}{os.getpid()}_{next(_link_numbers)}"
    # A dead process with this pid may have left the name behind, possibly broken:
    # os.path.lexists sees a broken junction, Path.exists does not.
    if os.path.lexists(str(link)):
        _unlink(link)
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), target_str],
        check=True, capture_output=True,
    )
    return link


def remove_junction(link) -> None:
    """Remove a junction made by :func:`create_junction` (its target is untouched)."""
    if os.path.lexists(str(link)):
        _unlink(link)


@contextmanager
def open_dss(dss_path, *, version=6, catalog_flag=True, use_junction=None, create=False,
             **open_kwargs):
    """Context manager yielding the open ``HecDss`` handle of ``dss_path``.

    ``version``, ``catalog_flag`` and ``open_kwargs`` (``window=(start, end)``, for one) pass
    to ``HecDss.Open``. With ``use_junction`` None the file opens through a junction to its
    folder when :func:`needs_junction` says so; True or False forces the choice. The junction
    is removed on exit, also on error. A missing file raises ``FileNotFoundError`` unless
    ``create`` is set, since ``HecDss.Open`` would create an empty one.
    """
    dss_path = Path(dss_path)
    if not create and not dss_path.is_file():
        raise FileNotFoundError(f"DSS file not found: {dss_path}")
    if use_junction is None:
        use_junction = needs_junction(dss_path)

    if use_junction:
        link = create_junction(dss_path.parent)
        work_path = str(link / dss_path.name)
    else:
        work_path = str(dss_path)

    try:
        with HecDss.Open(work_path, version=version,
                         catalog_flag=catalog_flag, **open_kwargs) as dss:
            yield dss
    finally:
        if use_junction:
            remove_junction(link)


# -- Timestamp / sentinel helpers ---------------------------------------------

def eom_index(pytimes) -> pd.DatetimeIndex:
    """The month ends of the months that pydsstools monthly times close.

    pydsstools dates a monthly value at the end of its period, the first instant of the next
    month (31JAN 24:00 reads as 01FEB 00:00), so each time maps to the last day of the month
    before it.
    """
    return (pd.to_datetime(pytimes).to_period("M") - 1).to_timestamp("M")


def apply_sentinel(values, sentinel: float = -900):
    """Return a float array with ``values <= sentinel`` replaced by NaN."""
    vals = np.asarray(values, dtype=float)
    return np.where(vals <= sentinel, np.nan, vals)


def month_end_range(start, end=None, **kwargs) -> pd.DatetimeIndex:
    """Month-end DatetimeIndex (pandas 2.2+ ``freq="ME"``)."""
    return pd.date_range(start, end, freq="ME", **kwargs)


# -- Pathname text --------------------------------------------------------------

def clean_text(value) -> str:
    """A pathname part or CSV cell as stripped text; '' for a blank or NaN cell."""
    if pd.isna(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def norm_token(value) -> str:
    """:func:`clean_text` upper-cased, the form in which the readers match pathname parts."""
    return clean_text(value).upper()


# -- Filesystem helper --------------------------------------------------------

def safe_makedirs(path):
    r"""``os.makedirs(path, exist_ok=True)`` with the ``\\?\`` long-path prefix stripped: on
    Python 3.8 and Windows, ``os.makedirs`` cannot resolve the root of a ``\\?\X:\`` path and
    recurses without end."""
    s = str(path)
    if s.startswith("\\\\?\\"):
        s = s[4:]
    os.makedirs(s, exist_ok=True)


# -- Reader variant A: dict of month-end Series -------------------------------

def read_monthly_series(dss, requested, dss_read_start, dss_read_end):
    """Monthly series of the ``(B_upper, C_upper)`` keys of ``requested`` in the open DSS
    ``dss``, matched against the catalog's parts upper-cased.

    Every ``/*/*/*/*/1MON/*`` record of a key is read, in D-part then pathname order, onto one
    month-end index from ``dss_read_start`` to ``dss_read_end``; values <= -900 become NaN, and
    a later record overwrites the months where it has a value.

    Returns ``dict[(B_upper, C_upper)] -> pd.Series`` of the keys with at least one non-NaN
    value.
    """
    if not requested:
        return {}

    full_idx = month_end_range(dss_read_start, dss_read_end)
    out = {}

    paths = dss.getPathnameList("/*/*/*/*/1MON/*")
    bucket = {}
    for path in paths:
        parts = path.strip("/").split("/")
        if len(parts) != 6:
            continue
        key = (parts[1].strip().upper(), parts[2].strip().upper())
        if key in requested:
            bucket.setdefault(key, []).append(path)

    for key in sorted(requested):
        if key not in bucket:
            continue
        master = pd.Series(index=full_idx, dtype=float)
        for path in sorted(bucket[key],
                           key=lambda x: (x.strip("/").split("/")[3], x)):
            ts = dss.read_ts(path, trim_missing=True)
            vals = apply_sentinel(ts.values)
            idx = eom_index(ts.pytimes)
            master.update(pd.Series(vals, index=idx))
        if master.notna().any():
            out[key] = master

    return out


def read_monthly_pairs(dss_file, pairs, read_start, read_end):
    """:func:`read_monthly_series` of the DSS file ``dss_file`` (opened with :func:`open_dss`)
    over ``pairs``, (Part B, Part C) as written, matched with :func:`norm_token`; a pair that
    lacks either part is left out.

    Returns ``dict[(B_upper, C_upper)] -> pd.Series`` on month ends from ``read_start`` to
    ``read_end``; only pairs with a value.
    """
    requested = {(norm_token(b), norm_token(c)) for b, c in pairs
                 if clean_text(b) and clean_text(c)}
    if not requested:
        return {}
    with open_dss(dss_file) as dss:
        return read_monthly_series(dss, requested, read_start, read_end)


def read_monthly_columns(dss, keys, read_start="1900-01-31", read_end="2100-12-31"):
    """:func:`read_monthly_series` of an open DSS as a DataFrame with one column per Part B,
    over the months from the first to the last with a value in any column."""
    series = read_monthly_series(dss, keys, read_start, read_end)
    df = pd.DataFrame({part_b: s for (part_b, _), s in sorted(series.items())})
    return df.loc[df.first_valid_index():df.last_valid_index()]


# -- Reader variant B: wide DataFrame -----------------------------------------

def read_monthly_frame(dss, excel_partcs):
    """Monthly series of the open DSS ``dss`` as a wide DataFrame, one column per inventory SV.

    ``excel_partcs`` maps a ``"B/C"`` key (B upper-cased, C as written) to its column name.
    The ``/*/*/*/*/1MON/*/`` records of the keys it holds are read, or of every key when it
    holds none, each key's records in D-part order with values <= -900 as NaN, a later record
    overwriting every month it holds, NaN included. Columns not in ``excel_partcs`` keep their
    key as name; the index is the sorted union of the month ends read.
    """
    data_dict = {}
    all_paths = dss.getPathnameList("/*/*/*/*/1MON/*/")
    print(f"    Catalog: {len(all_paths)} monthly paths found")

    buckets = {}
    for p in all_paths:
        parts = p.strip("/").split("/")
        key = parts[1].upper() + "/" + parts[2]
        buckets.setdefault(key, []).append(p)

    wanted = {k: v for k, v in buckets.items() if k in excel_partcs}
    if not wanted:
        print("    No inventory match -- reading all paths")
        wanted = buckets
    else:
        print(f"    Matched {len(wanted)} of {len(excel_partcs)} inventory SVs")

    for part_BC, plist in wanted.items():
        master = {}
        for p in sorted(plist, key=lambda x: x.strip("/").split("/")[3]):
            ts = dss.read_ts(p, trim_missing=True)
            vals = np.asarray(ts.values, dtype=float)
            vals[vals <= -900] = np.nan
            idx = eom_index(ts.pytimes)
            s = pd.Series(vals, index=idx)
            master.update(s.to_dict())
        if master:
            series = pd.Series(master).sort_index()
            series.name = excel_partcs.get(part_BC, part_BC)
            data_dict[series.name] = series

    df = pd.DataFrame(data_dict).sort_index()
    print(f"    Result: {df.shape[1]} variables, {len(df)} timesteps")
    return df
