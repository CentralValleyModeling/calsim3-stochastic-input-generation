"""
Upper Watershed Quantile Mapping
================================
Quantile-maps each target of reference/qmap_pairs.csv (C_NFA048_SV, C_SFY007_SV, C_DER001_SV)
from its rim-inflow predictor through utils.qmap_driver, whose docstring gives the method, inputs
and output files.

Inputs
------
- reference/qmap_pairs.csv: target_part_b, target_part_c, predictor_part_b, predictor_part_c,
  fit, allow_negative, lower_bound, upper_bound

Outputs
-------
The files of utils.qmap_driver under <generated>/mod_other/upper_watershed/output/, with <step>
_2_qmap.

Dependencies
------------
utils.qmap_driver

Usage
-----
    python mod_other/upper_watershed/_2_qmap.py --product historical
    python mod_other/upper_watershed/_2_qmap.py --product A
    python mod_other/upper_watershed/_2_qmap.py --product B
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.qmap_driver import qmap_main

if __name__ == "__main__":
    qmap_main("mod_other/upper_watershed", "_2_qmap", "Upper Watershed",
              Path(__file__).resolve().parent / "reference" / "qmap_pairs.csv")
