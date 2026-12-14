"""
Storage Curves Quantile Mapping
===============================
Quantile-maps the targets of reference/qmap_pairs.csv (MAMMOTH_STORAGE from I_MLRTN, a pass fit)
through utils.qmap_driver.qmap_main.

Inputs
------
- reference/qmap_pairs.csv: target_part_b, target_part_c, predictor_part_b, predictor_part_c,
  fit, allow_negative, lower_bound, upper_bound
- <base>/CalSim3/__calsim_sv_default__.dss and the rim-inflow SVs of the set
  (utils.paths.get_rim_inflow_outputs)

Outputs
-------
Under <generated>/mod_reservoir/storage_curves/output/:
- _2_qmap/<historical_unsplit|product_a>/<target>_qmap_validation.csv and figures/
  <target>_timeseries.png, <target>_monthly_error.png, <target>_monthly_pct_error.png
- _historical_unsplit_validation/<target>_historicalUnsplit_1922_2018.csv,
  _product_a_validation/<target>_productA_1922_2018.csv
- _2_qmap/product_b/<target>_qmap_n01.csv ... _n10.csv: Product B detail
- _product_b_final/<target>_productB_n01.csv ... _n10.csv

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.qmap_driver; pydsstools

Usage
-----
    python mod_reservoir/storage_curves/_2_qmap.py --product historical
    python mod_reservoir/storage_curves/_2_qmap.py --product A
    python mod_reservoir/storage_curves/_2_qmap.py --product B
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.qmap_driver import qmap_main

if __name__ == "__main__":
    qmap_main("mod_reservoir/storage_curves", "_2_qmap", "Storage Curves",
              Path(__file__).resolve().parent / "reference" / "qmap_pairs.csv")
