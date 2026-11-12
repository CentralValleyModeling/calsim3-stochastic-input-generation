"""
Build the no-Goose-Lake Shasta GridInfo
=======================================
GridInfo of the Shasta inflow without the cells outside the drainage of the CalSim3 watershed
layer: CS3_I_SHSTA reaches into the endorheic Goose Lake basin, which is not part of the routed
Shasta inflow.

Targets
-------
- I_SHSTA : CS3_I_SHSTA_GridInfo.txt to CS3_I_SHSTA_no_gooselake_GridInfo.txt; mask the
            Connect_No SHSTA polygon

Per target, drops every cell whose 1/16-degree footprint does not touch the mask and clips the
f2 (basin area) of an edge cell to its area inside the mask (EPSG:3310); other lines are copied
unchanged. Build-time only.

Inputs
------
- reference/GridInfo/<source> above
- calsim3.gpkg, layer CalSim3_And_GooseLake (--gpkg; default <base>/CalSim3/calsim3.gpkg,
  utils.paths)

Outputs
-------
- reference/GridInfo/<output> above (tab-separated id, lat, lon, f1, f2); adapters/vic.py
  routes I_SHSTA through CS3_I_SHSTA_no_gooselake

Dependencies
------------
geopandas, shapely (csstochastic env); utils.paths

Usage
-----
    python mod_forcing/climate/reference/build_no_gooselake_gridinfo.py
    python mod_forcing/climate/reference/build_no_gooselake_gridinfo.py --gpkg /path/to/calsim3.gpkg
"""

import argparse
import os
import sys

import geopandas as gpd
from shapely.geometry import box

HERE = os.path.dirname(os.path.abspath(__file__))
GI = os.path.join(HERE, "GridInfo")
REPO_ROOT = os.path.abspath(os.path.join(HERE, os.pardir, os.pardir, os.pardir))
sys.path.insert(0, REPO_ROOT)
from utils.paths import get_base_dir  # noqa: E402

GPKG_LAYER = "CalSim3_And_GooseLake"

RES = 0.0625
KM2_PER_SQMI = 2.589988
AREA_EPSG = 3310             # California Albers (meters); equal-area, km^2 via /1e6

# Per target: source and output GridInfo, and the gpkg rows whose union is the drainage.
TARGETS = {
    "I_SHSTA": {
        "source": "CS3_I_SHSTA_GridInfo.txt",
        "output": "CS3_I_SHSTA_no_gooselake_GridInfo.txt",
        "mask": lambda g: g[g["Connect_No"] == "SHSTA"],
        "label": "Shasta inflow component",
    },
}


def build_target(name, layer):
    spec = TARGETS[name]
    source_path = os.path.join(GI, spec["source"])
    output_path = os.path.join(GI, spec["output"])
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"Missing source GridInfo: {source_path}")

    mask_sel = spec["mask"](layer)
    if mask_sel.empty:
        raise ValueError(f"No mask polygons found for target {name} in the gpkg.")
    mask = mask_sel.union_all()  # EPSG:4326, same CRS as the cell footprints below
    mask_area = mask_sel.to_crs(AREA_EPSG).union_all()

    with open(source_path) as fh:
        rows = [line.rstrip("\n").split("\t") for line in fh if line.strip()]
    footprints = [box(float(lo) - RES / 2, float(la) - RES / 2, float(lo) + RES / 2,
                      float(la) + RES / 2) for _cid, la, lo, _f1, _f2 in rows]
    inside_km2 = gpd.GeoSeries(footprints, crs=4326).to_crs(AREA_EPSG).intersection(mask_area).area / 1e6

    kept, dropped_area, clipped_area, n_clipped = [], 0.0, 0.0, 0
    for (cid, lat, lon, f1, f2), footprint, inside in zip(rows, footprints, inside_km2):
        if not mask.intersects(footprint):
            dropped_area += float(f2)
            continue
        if float(f2) > inside:
            clipped_area += float(f2) - inside
            n_clipped += 1
            f2 = repr(float(inside))
        kept.append(f"{cid}\t{lat}\t{lon}\t{f1}\t{f2}\n")

    with open(output_path, "w", newline="") as fh:
        fh.writelines(kept)

    print(f"[{name}] wrote {os.path.basename(output_path)} ({spec['label']})")
    print(f"  kept {len(kept)} of {len(rows)} cells; "
          f"eliminated {len(rows) - len(kept)} Goose Lake cells "
          f"({dropped_area / KM2_PER_SQMI:.1f} sq mi); clipped {n_clipped} edge cells to the "
          f"drainage ({clipped_area / KM2_PER_SQMI:.1f} sq mi)")


def main():
    ap = argparse.ArgumentParser(description="Build the no-Goose-Lake Shasta GridInfo.")
    ap.add_argument("--gpkg", default=str(get_base_dir() / "CalSim3" / "calsim3.gpkg"),
                    help="Path to calsim3.gpkg (default: <base>/CalSim3/calsim3.gpkg).")
    args = ap.parse_args()

    layer = gpd.read_file(args.gpkg, layer=GPKG_LAYER)
    for name in TARGETS:
        build_target(name, layer)


if __name__ == "__main__":
    main()
