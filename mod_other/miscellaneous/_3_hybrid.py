"""
Miscellaneous Hybrid Terms = (WYT_avg + QMap) / 2
=================================================
Each term of reference/hybrid_terms_miscellaneous.csv (C_CBD001HIST, C_KLR005HIST) as the mean of
its WYT monthly average and its quantile map from a rim-inflow predictor, through
utils.hybrid_driver, whose docstring gives the method, inputs and output files.

Inputs
------
- reference/hybrid_terms_miscellaneous.csv: term_part_b, term_part_c, basin_wyt,
  predictor_part_b, predictor_part_c, fit, lower_bound, upper_bound

Outputs
-------
The files of utils.hybrid_driver under <generated>/mod_other/miscellaneous/output/, with <prefix>
miscellaneous.

Dependencies
------------
utils.hybrid_driver

Usage
-----
    python mod_other/miscellaneous/_3_hybrid.py --product historical
    python mod_other/miscellaneous/_3_hybrid.py --product A
    python mod_other/miscellaneous/_3_hybrid.py --product B
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.hybrid_driver import hybrid_main

if __name__ == "__main__":
    hybrid_main("mod_other/miscellaneous",
                Path(__file__).resolve().parent / "reference" / "hybrid_terms_miscellaneous.csv",
                "miscellaneous", "Miscellaneous")
