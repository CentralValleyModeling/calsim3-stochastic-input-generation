"""
Single-Series CalSim 3 Run Pickle Cache Builder
===============================================
Builds a CalView-style pickle cache (``utils.dss_pickle_builder``) per single-series set
(Historical_Unsplit and Product A, ``--product``, default both) holding the CalSim 3 baseline DV
DSS and the DV DSS of the external CalSim 3 run on the set's compiled SVs. The run's scenario is
the set's ``CLIMATE_SETS`` label. ``_single_postproc.py`` reads each cache, and
``_productB_postproc.py`` takes the Product A series for the 1000-year figure. Stops when a DV
DSS is missing.

Inputs
------
- Baseline DV DSS (``--baseline-dss``, scenario ``--baseline-name``, default Historical):
  <base>/CalSim3/Studies/9.3.1_danube_hist/DSS/output/DCR2023_DV_9.3.1_Danube_Hist_v1.7.dss
- DV DSS of each set's run, on <HistoricalUnsplit|ProductA>_Historical_Validation_SV.dss:
  <generated>/postprocessing/calsim_runs/<historical_unsplit|product_a>/dv_out/
  DCR2023_DV_9.3.1_Danube_Hist_v1.7_<HistoricalUnsplit|ProductA>.dss (``--runs-dir`` replaces
  <generated>/postprocessing/calsim_runs)
- Metric definitions (``--metrics-csv``): postprocessing/calsim_runs/reference/metrics.csv

Outputs
-------
- <generated>/postprocessing/calsim_runs/<historical_unsplit|product_a>/pickle_files/:
  values.pkl, diffs.pkl, units.pkl, fields.pkl, meta.json

Dependencies
------------
utils.dss_pickle_builder, utils.paths; pandas, numpy, pydsstools

Usage
-----
    python postprocessing/calsim_runs/_single_pickle_builder.py
    python postprocessing/calsim_runs/_single_pickle_builder.py --product historical
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RUN_DIR = Path(__file__).resolve().parent
REPO_ROOT = RUN_DIR.parents[1]

sys.path.insert(0, str(REPO_ROOT))

from utils.dss_pickle_builder import Scenario, build_pickles_from_metrics_csv
from utils.paths import BASELINE_LABEL, DELIVERY, CLIMATE_SETS, get_base_dir, get_generated_dir


BASELINE_DSS = (
    get_base_dir() / "CalSim3" / "Studies" / "9.3.1_danube_hist" / "DSS" / "output"
    / "DCR2023_DV_9.3.1_Danube_Hist_v1.7.dss"
)
RUNS_DIR = get_generated_dir() / "postprocessing" / "calsim_runs"
METRICS_CSV = RUN_DIR / "reference" / "metrics.csv"


def run_dv_dss(product: str, runs_dir: Path = RUNS_DIR) -> Path:
    """Return the DV DSS of the CalSim 3 run on the compiled SVs of ``product`` (a key of
    ``DELIVERY``)."""
    tag = CLIMATE_SETS[product]["name"].replace("_", "")
    return (Path(runs_dir) / CLIMATE_SETS[product]["slug"] / "dv_out"
            / f"DCR2023_DV_9.3.1_Danube_Hist_v1.7_{tag}.dss")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a pickle cache of the CalSim 3 baseline and the run per single-series set."
    )
    parser.add_argument("--product", nargs="+", choices=list(DELIVERY), default=list(DELIVERY),
                        help="Sets whose caches to build (default: historical A)")
    parser.add_argument("--baseline-name", default=BASELINE_LABEL,
                        help="Scenario name of the baseline")
    parser.add_argument("--baseline-dss", default=str(BASELINE_DSS),
                        help="DV DSS of the CalSim 3 baseline")
    parser.add_argument("--metrics-csv", default=str(METRICS_CSV),
                        help="Metric definitions")
    parser.add_argument("--runs-dir", default=str(RUNS_DIR),
                        help="Folder holding <set>/dv_out/; each cache goes to <set>/pickle_files/")
    args = parser.parse_args()

    runs_dir = Path(args.runs_dir)
    products = [p for p in DELIVERY if p in args.product]
    dv = {p: run_dv_dss(p, runs_dir) for p in products}
    missing = [str(f) for f in [Path(args.baseline_dss), *dv.values()] if not f.is_file()]
    if missing:
        raise FileNotFoundError("DV DSS not found: " + ", ".join(missing))

    for p in products:
        outputs = build_pickles_from_metrics_csv(
            scenarios=[Scenario(args.baseline_name, args.baseline_dss),
                       Scenario(CLIMATE_SETS[p]["label"], str(dv[p]))],
            baseline_name=args.baseline_name,
            out_dir=str(runs_dir / CLIMATE_SETS[p]["slug"] / "pickle_files"),
            metrics_csv_path=args.metrics_csv,
        )
        print(f"{CLIMATE_SETS[p]['label']}:")
        for key, value in outputs.items():
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
