"""
Build the Bend Bridge Valley Floor GridInfo
===========================================
Grid weights of the valley floor of the Sacramento River at Bend Bridge (CalSim node SAC257,
anchor of UNIMP_SRBB): the CT_BENDBRIDGE valley floor (WBA 02 and 03) rasterized onto the
1/16-degree grid.

Method
------
Rasterize the gpkg polygons with CT_Name == "CT_BENDBRIDGE" and Type == "Valley" in California
Albers (EPSG:3310): f1 (full cell area) and f2 (area inside the valley floor, capped at f1) in
km^2 per cell. Cells found in another committed GridInfo keep its id and f1; valley-only cells
get a computed f1 and a synthetic id from 900001 (``VALLEY_ID_BASE``). Routing matches cells by
lat/lon, so the id is informational.

Build-time only; run when the valley delineation changes.

Inputs
------
- every reference/GridInfo/CS3_*_GridInfo.txt but the output, for canonical ids and f1
- calsim3.gpkg, layer CalSim3_And_GooseLake (--gpkg; default <base>/CalSim3/calsim3.gpkg,
  utils.paths)

Outputs
-------
- reference/GridInfo/CS3_I_SRBB_VAL_GridInfo.txt (tab-separated id, lat, lon, f1, f2): the
  valley node I_SRBB_VAL of adapters/vic.py (UNIMP_SRBB is the 8 rim arcs plus this node)

Dependencies
------------
geopandas, shapely (csstochastic env); utils.paths

Usage
-----
    python mod_forcing/climate/reference/build_srbb_val_gridinfo.py
    python mod_forcing/climate/reference/build_srbb_val_gridinfo.py --gpkg /path/to/calsim3.gpkg
"""

import argparse
import glob
import math
import os
import sys
from collections import Counter

import geopandas as gpd
from shapely.geometry import box

HERE = os.path.dirname(os.path.abspath(__file__))
GI = os.path.join(HERE, "GridInfo")
REPO_ROOT = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir, os.pardir))
sys.path.insert(0, REPO_ROOT)
from utils.paths import get_base_dir  # noqa: E402

GPKG_LAYER = "CalSim3_And_GooseLake"
VALLEY_NAME = "CS3_I_SRBB_VAL_GridInfo.txt"

RES = 0.0625                 # VIC grid resolution (degrees)
AREA_EPSG = 3310             # California Albers (meters); equal-area, km^2 via /1e6
KM2_PER_SQMI = 2.589988
VALLEY_ID_BASE = 900001      # reserved synthetic-id block for valley-only cells
MIN_CELL_KM2 = 1e-6          # ignore slivers


def _load_known():
    """(lat, lon) -> id and (lat, lon) -> the longest f1 string, from every committed GridInfo
    but this script's output."""
    known_id, known_f1 = {}, {}
    for path in glob.glob(os.path.join(GI, "CS3_*_GridInfo.txt")):
        if os.path.basename(path) == VALLEY_NAME:
            continue
        with open(path) as fh:
            for line in fh:
                if not line.strip():
                    continue
                cid, lat, lon, f1, _f2 = line.rstrip("\n").split("\t")
                key = (round(float(lat), 5), round(float(lon), 5))
                known_id[key] = int(cid)
                if key not in known_f1 or len(f1) > len(known_f1[key]):
                    known_f1[key] = f1
    return known_id, known_f1


def _grid_centers(lo, hi):
    """The 1/16-degree cell centers of the VIC grid (offset .03125) spanning [lo, hi]."""
    start = math.floor((lo - 0.03125) / RES) * RES + 0.03125
    out, x = [], start
    while x < hi + RES:
        out.append(round(x, 5))
        x += RES
    return out


def compute_valley_cells(gpkg_path):
    """The valley cells (module docstring) as [{id, lat, lon, f1, f2, canonical}, ...], north
    to south, then west to east."""
    known_id, known_f1 = _load_known()

    valley = gpd.read_file(gpkg_path, layer=GPKG_LAYER)
    sel = valley[(valley["CT_Name"] == "CT_BENDBRIDGE") & (valley["Type"] == "Valley")]
    if sel.empty:
        raise ValueError("No CT_BENDBRIDGE Type=Valley polygons found in " + gpkg_path)
    diss_geo = sel.union_all()                      # EPSG:4326, for the overlap test
    diss_area = sel.to_crs(AREA_EPSG).union_all()   # EPSG:3310, for areas
    minx, miny, maxx, maxy = diss_geo.bounds

    # every cell whose footprint touches the valley
    cand = [(la, lo)
            for la in _grid_centers(miny, maxy)
            for lo in _grid_centers(minx, maxx)
            if box(lo - RES / 2, la - RES / 2, lo + RES / 2, la + RES / 2).intersects(diss_geo)]

    boxes = gpd.GeoSeries(
        [box(lo - RES / 2, la - RES / 2, lo + RES / 2, la + RES / 2) for la, lo in cand],
        crs=4326,
    ).to_crs(AREA_EPSG)

    rows, derived = [], 0
    for (la, lo), cell in zip(cand, boxes):
        inter_km2 = cell.intersection(diss_area).area / 1e6
        if inter_km2 <= MIN_CELL_KM2:
            continue
        key = (la, lo)
        f1_str = known_f1[key] if key in known_f1 else f"{cell.area / 1e6:.2f}"
        f2 = min(inter_km2, float(f1_str))
        if key in known_id:
            cid = known_id[key]
        else:
            cid = VALLEY_ID_BASE + derived
            derived += 1
        rows.append({"id": cid, "lat": la, "lon": lo, "f1": f1_str, "f2": f2,
                     "canonical": key in known_id})

    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        dupes = [i for i, c in Counter(ids).items() if c > 1]
        raise AssertionError(f"Duplicate valley cell ids produced: {dupes}")

    rows.sort(key=lambda r: (-r["lat"], r["lon"]))
    return rows


def build(gpkg_path):
    """Write CS3_I_SRBB_VAL_GridInfo.txt."""
    valley_rows = compute_valley_cells(gpkg_path)
    out = os.path.join(GI, VALLEY_NAME)
    with open(out, "w", newline="") as fh:
        for r in valley_rows:
            fh.write(f"{r['id']}\t{r['lat']:.5f}\t{r['lon']:.5f}\t{r['f1']}\t{r['f2']!r}\n")
    valley_total = sum(r["f2"] for r in valley_rows)
    print(f"Wrote {out} ({len(valley_rows)} cells, {valley_total / KM2_PER_SQMI:.1f} sq mi)")


def main():
    ap = argparse.ArgumentParser(description="Build the Bend Bridge valley floor GridInfo (I_SRBB_VAL).")
    ap.add_argument("--gpkg", default=str(get_base_dir() / "CalSim3" / "calsim3.gpkg"),
                    help="Path to calsim3.gpkg (default: <base>/CalSim3/calsim3.gpkg).")
    args = ap.parse_args()
    build(args.gpkg)


if __name__ == "__main__":
    main()
