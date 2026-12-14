"""
Miscellaneous Quantile Mapping
==============================
Quantile-maps each target of reference/qmap_pairs.csv (TULE_WET_INDX from I_PEDRO) from its
rim-inflow predictor through utils.qmap_driver, whose docstring gives the method, inputs and
output files.

Inputs
------
- reference/qmap_pairs.csv: target_part_b, target_part_c, predictor_part_b, predictor_part_c,
  fit, lower_bound, upper_bound

Outputs
-------
The files of utils.qmap_driver under <generated>/mod_other/miscellaneous/output/, with <step>
_4_qmap.

Dependencies
------------
utils.qmap_driver

Usage
-----
    python mod_other/miscellaneous/_4_qmap.py --product historical
    python mod_other/miscellaneous/_4_qmap.py --product A
    python mod_other/miscellaneous/_4_qmap.py --product B
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.qmap_driver import qmap_main

if __name__ == "__main__":
    qmap_main("mod_other/miscellaneous", "_4_qmap", "Miscellaneous",
              Path(__file__).resolve().parent / "reference" / "qmap_pairs.csv")
