"""
Quantile-Mapping Script Driver
==============================
Command line and run of the modules' quantile-mapping scripts (mod_other/miscellaneous/_4_qmap.py,
mod_other/upper_watershed/_2_qmap.py, mod_reservoir/storage_curves/_2_qmap.py). Each target of the
script's qmap_pairs.csv is quantile-mapped from its rim-inflow predictor: by
utils.qmap_single_from_pairs for Historical_Unsplit and Product A over WY1922-2018, by
utils.qmap_product_b_from_pairs for the 10 Product B chunks.

Each map is fitted on WY1950-2018 by the pair's fit (utils.qmap_fit): pass trains on the CalSim3
predictor, absorb on the rim-inflow model's Historical_Unsplit predictor; the target is CalSim3's.
A predictor written I_A+I_B is the sum of those SVs on both sides. Mapped values are clipped to
the pair's bounds.

``qmap_main(module, step, label, pair_csv)`` parses ``--product historical|A|B``.

Inputs
------
- pair_csv: target_part_b, target_part_c, predictor_part_b, predictor_part_c, fit; optional
  allow_negative (single series only), lower_bound, upper_bound (utils.qmap_fit.read_qmap_pairs)
- <base>/CalSim3/__calsim_sv_default__.dss: targets and the predictors of pass fits
- Rim-inflow SVs (utils.paths.get_rim_inflow_outputs): _riminflow_historicalUnsplit_1922_2018.csv,
  _riminflow_productA_1922_2018.csv, or <Part B>_qmo_n01.csv ... _n10.csv for Product B; the
  Historical_Unsplit calsim_qmap_validation_TS.csv for absorb fits

Outputs
-------
Under <generated>/<module>/output/:
- <step>/<historical_unsplit|product_a>/<target>_qmap_validation.csv and figures/
  <target>_timeseries.png, <target>_monthly_error.png, <target>_monthly_pct_error.png
- _historical_unsplit_validation/<target>_historicalUnsplit_1922_2018.csv,
  _product_a_validation/<target>_productA_1922_2018.csv
- <step>/product_b/<target>_qmap_n01.csv ... _n10.csv: Product B detail
- _product_b_final/<target>_productB_n01.csv ... _n10.csv

Delivery and chunk CSVs: Part B, Part C, Year, Month, Value.

Dependencies
------------
utils.paths, utils.qmap_single_from_pairs, utils.qmap_product_b_from_pairs (utils.qmap_fit,
utils.quantile_mapping); pydsstools
"""
from __future__ import annotations

import argparse
from pathlib import Path

from utils.paths import (CLIMATE_SETS, delivery_dir, get_base_dir, get_module_generated_dir,
                         get_rim_inflow_outputs)
from utils.qmap_single_from_pairs import run_single_qmap_from_pairs
from utils.qmap_product_b_from_pairs import run_product_b_qmap_from_pairs, write_product_b_sv

#: For a blank or absent allow_negative cell of qmap_pairs.csv (single series only)
ALLOW_NEGATIVE = False


def qmap_main(module: str, step: str, label: str, pair_csv: Path, argv=None) -> None:
    """Run the quantile maps of ``pair_csv`` for the climate set ``--product`` names (``argv``,
    by default the command line) into <generated>/``module``/output/, ``step`` naming the
    script's subfolder; ``label`` names the module in the help text."""
    parser = argparse.ArgumentParser(description=f"{label} quantile mapping")
    parser.add_argument(
        "--product", choices=list(CLIMATE_SETS), required=True,
        help="Climate set: historical (Historical_Unsplit) or A (1922-2018), or B (10 "
             "stochastic chunks); all use the WY1950-2018 fit.",
    )
    args = parser.parse_args(argv)

    gen = get_module_generated_dir(module)
    dss_file = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"

    if args.product != "B":
        run_single_qmap_from_pairs(
            product=args.product,
            pair_csv=pair_csv,
            dss_file=dss_file,
            rim_csv=get_rim_inflow_outputs(args.product)["sv"],
            output_dir=gen / "output" / step / CLIMATE_SETS[args.product]["slug"],
            validation_dir=delivery_dir(gen / "output", args.product),
            allow_negative=ALLOW_NEGATIVE,
        )
        return

    out_dir = gen / "output" / step / "product_b"
    final_dir = gen / "output" / "_product_b_final"
    run_product_b_qmap_from_pairs(
        pair_csv=str(pair_csv),
        dss_file=str(dss_file),
        sim_in_dir=str(get_rim_inflow_outputs("B")["dir"]),
        out_dir=str(out_dir),
        output_tag="qmap",
    )

    print("\nWriting final Product B CSVs ...")
    total = write_product_b_sv(out_dir, final_dir, pair_csv, "productB")
    print(f"  Product B final: {total} file(s) written to {final_dir}")
