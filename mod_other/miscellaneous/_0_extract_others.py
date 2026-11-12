"""
Extract "Other" baseline monthly series from the CalSim3 SV DSS
===============================================================
Every monthly series of the CalSim3 baseline whose Part B is an SV of the master inventory with
an Input_Category (column I of sheet MASTER) starting with "Other", over the whole record, in one
workbook.

Inputs
------
- <base>/CalSim3/__calsim_sv_default__.dss
- inventory/_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx, sheet MASTER

Outputs
-------
- <generated>/mod_other/miscellaneous/output/_0_extract_others/other_monthly_from_dss.xlsx,
  sheet OtherMonthly: one column per SV, month-end dates

Dependencies
------------
utils.paths, utils.dss_io; pydsstools, openpyxl

Usage
-----
    python mod_other/miscellaneous/_0_extract_others.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Add repo root to path for utils imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.paths import get_base_dir, get_module_generated_dir, get_inventory_dir
from utils import dss_io


# -- Paths --------------------------------------------------------------------
_GEN_DIR = get_module_generated_dir("mod_other/miscellaneous")

DEFAULT_DSS        = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
script_name = Path(__file__).stem
DEFAULT_OUTDIR     = _GEN_DIR / "output" / script_name
DEFAULT_MASTER_XLS = get_inventory_dir() / "_MASTER_INVENTORY_FOR_STOCHASTIC_INPUT_GENERATION_.xlsx"

# Output file names
OUT_XLSX = DEFAULT_OUTDIR / "other_monthly_from_dss.xlsx"


def excel_to_part_b(name: str) -> str:
    """Map an Excel name to DSS Part B convention."""
    return str(name).upper().replace(" ", "_")


def extract_other_monthlies_from_dss(dss_path: Path, master_xls_path: Path) -> pd.DataFrame:
    """
    Every month of the DSS monthly series whose Part B is an SV of sheet MASTER (column C)
    with an Input_Category (column I) starting with 'Other', one column per SV.
    """
    sheet_name = "MASTER"
    print(f"Reading master inventory: {master_xls_path.name}")
    df_master = pd.read_excel(master_xls_path, sheet_name=sheet_name)

    mask_other = (
        df_master.iloc[:, 8]  # column I, Input_Category
        .astype(str).str.strip().str.lower().str.startswith("other", na=False)
    )
    other_rows  = df_master[mask_other]
    other_names = [str(name).strip() for name in other_rows.iloc[:, 2].tolist()]
    print(f"  Found {len(other_names)} 'Other' entries in MASTER inventory")

    excel_partbs = {excel_to_part_b(n): n for n in other_names}

    dss_monthly = {}
    print(f"Opening DSS: {dss_path.name}")
    with dss_io.open_dss(str(dss_path), version=6, catalog_flag=False) as dss:
        all_paths = dss.getPathnameList("/*/*/*/*/1MON/*/")
        print(f"  {len(all_paths)} monthly paths found in DSS catalog")

        # The records of a Part B, merged below into one series
        buckets = {}
        for p in all_paths:
            parts  = p.strip("/").split("/")
            if len(parts) < 6:
                continue
            part_b = parts[1].upper()
            buckets.setdefault(part_b, []).append(p)

        wanted_keys = sorted(set(excel_partbs).intersection(buckets))
        if not wanted_keys:
            print("Warning: No 'Other...' entries from MASTER matched DSS Part B paths.")
        else:
            print(f"  {len(wanted_keys)} matching Part B keys to extract")

        for part_b in wanted_keys:
            plist = buckets[part_b]

            # Records sorted by Part D; where they overlap, the later one wins
            master = pd.Series(dtype="float64")

            for p in sorted(plist, key=lambda x: x.strip("/").split("/")[3]):
                ts = dss.read_ts(p, trim_missing=True)
                vals = np.asarray(ts.values, dtype=float)
                vals[vals <= -900] = np.nan  # DSS missing-value sentinel

                # Month-end dates
                idx = (pd.to_datetime(ts.pytimes).to_period("M") - 1).to_timestamp("M")

                s = pd.Series(vals, index=idx)
                master = s.combine_first(master)

            if master.notna().any():
                series_name = excel_partbs.get(part_b, part_b)
                master.name = series_name
                dss_monthly[series_name] = master
                print(f"    Extracted: {series_name}  ({master.notna().sum()} months)")

    df = pd.DataFrame(dss_monthly).sort_index()
    print(f"Extraction complete: {df.shape[1]} series, {df.shape[0]} months")
    return df


def main():
    DEFAULT_OUTDIR.mkdir(parents=True, exist_ok=True)

    df_other = extract_other_monthlies_from_dss(
        dss_path=DEFAULT_DSS,
        master_xls_path=DEFAULT_MASTER_XLS,
    )

    print(f"Writing output: {OUT_XLSX}")
    with pd.ExcelWriter(OUT_XLSX) as xw:
        df_other.to_excel(xw, sheet_name="OtherMonthly", index_label="date")
    print("Done.")


if __name__ == "__main__":
    main()
