"""
Apply the Sub-Arc Refinement
============================
Refines the sub-arcs in the rim-inflow model's arc flows of one climate set with the fitted
parameters (subarc_refinement.py; utils.paths.SUBARC_FIT_DIR, written by
_3_fit_subarc_refinement.py). With ``subarc_refinement`` on (the default) the rim-inflow
builder reads these flows (utils.paths.get_arc_inflows); with it off, the model's own.

Historical_Unsplit and Product A are centered on WY1950-2015, as in the fit. Product B is
refined once over its 10 chunks taken in stamp order as one run (chunk k+1 follows chunk k in
the record), centered on the whole record, the stationary climate's counterpart of the fit
years.

Checks
------
- The model's flows come from a run of the configured model at its pin, unrefined
  (utils.paths.require_pinned_run).
- The parameters were fitted on that model at that pin (``fit.json``); refit with
  _3_fit_subarc_refinement.py after a pin moves.
- Each system's sub-arcs sum to the model's system flow over every water year (relative
  difference at most 1e-9).

Inputs
------
- <generated>/mod_forcing/inflows/output/_2_run_product/<set>/arc_inflow_monthly.csv and
  run_manifest.json (utils.paths.get_model_arc_flows)
- mod_forcing/inflows/reference/subarc_systems.csv, reference/subarc_refinement/parameters.csv
  and fit.json

Outputs
-------
- <generated>/mod_forcing/inflows/output/_4_apply_subarc_refinement/<Historical_Unsplit|Product_A/1|Product_B/1>/
  (deleted first)
  - arc_inflow_monthly.csv  the columns of the model's table (date, WY, month, arc, taf, kind;
                            Product B adds chunk first) with ``taf`` refined on the sub-arcs,
                            ``kind`` from subarc_systems.csv (sub-arc, single-arc system,
                            non-anchor; the model's kind elsewhere) and ``model_taf``, the
                            model's flow (utils.paths.get_refined_arc_flows)
  - run_manifest.json       the model run's manifest with a ``subarc_refinement`` record:
                            the parameters and their sha256, the fit they come from, the
                            centering and the closure check

Dependencies
------------
mod_forcing.inflows.subarc_refinement, utils.paths; pandas, numpy

Usage
-----
    python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing historical
    python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing A
    python mod_forcing/inflows/_4_apply_subarc_refinement.py --forcing B
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mod_forcing.inflows.subarc_refinement import (FIT_JSON, FIT_WY, PARAMETERS_CSV, SUBARC,
                                                   apply, closure_error, load_systems,
                                                   read_parameters)
from utils.paths import (CLIMATE_SETS, INFLOW_PROVENANCE, REPO_ROOT, SUBARC_FIT_DIR,
                         get_generated_dir, get_inflow_model, get_inflow_pin, get_model_arc_flows,
                         get_refined_arc_flows, get_subarc_refinement, remove_tree,
                         require_pinned_run, sha256_text)

CLOSURE_TOL = 1e-9
CHUNK_YEARS = 100       # a Product B chunk's label years; chunk k is offset by (k - 1) * 100


def run_frame(arcs: pd.DataFrame) -> pd.DataFrame:
    """The model's flows as the refinement reads them: ``arc``, ``month`` (monthly Period),
    ``wy`` and ``sim``, one row per row of ``arcs``. Product B's chunks are laid end to end,
    chunk k shifted (k - 1) * 100 years, so the months run on in stamp order."""
    date = pd.to_datetime(arcs["date"])
    shift = (arcs["chunk"] - 1) * CHUNK_YEARS if "chunk" in arcs else 0
    return pd.DataFrame({
        "arc": arcs["arc"].to_numpy(),
        "month": pd.PeriodIndex.from_fields(year=(date.dt.year + shift).to_numpy(),
                                            month=date.dt.month.to_numpy(),
                                            freq="M"),  # period-resample
        "wy": (arcs["WY"] + shift).to_numpy(),
        "sim": arcs["taf"].to_numpy(float)})


def refine(arcs: pd.DataFrame, par: dict, systems: pd.DataFrame, center_wy):
    """The model's table ``arcs`` with the sub-arcs refined (module docstring), and the largest
    closure difference."""
    frame = run_frame(arcs)
    out = apply(par, frame, systems, center_wy)
    err = closure_error(out, systems)
    if err > CLOSURE_TOL:
        raise SystemExit(f"closure: a system's water-year volume moves by {err:.2e} of itself")
    out = frame.merge(out[["arc", "month", "taf", "kind"]], on=["arc", "month"], how="left")
    res = arcs.copy()
    res["model_taf"] = res["taf"]
    res["taf"] = out["taf"].to_numpy()
    res["kind"] = out["kind"].fillna(pd.Series(arcs["kind"].to_numpy())).to_numpy()
    cols = [c for c in arcs.columns if c != "kind"] + ["kind", "model_taf"]
    return res[cols], err


def main():
    ap = argparse.ArgumentParser(description="Refine the sub-arcs of one climate set.")
    ap.add_argument("--forcing", choices=list(CLIMATE_SETS), required=True)
    args = ap.parse_args()
    if not get_subarc_refinement():
        raise SystemExit("subarc_refinement is off in the config: the rim-inflow builder reads "
                         "the model's own flows")

    src = get_model_arc_flows(args.forcing)
    manifest = require_pinned_run(src.parent, refined=False)
    if not (SUBARC_FIT_DIR / PARAMETERS_CSV).exists():
        raise SystemExit(f"{SUBARC_FIT_DIR}: no fitted parameters; run "
                         "_3_fit_subarc_refinement.py at this pin")
    par, fit = read_parameters(SUBARC_FIT_DIR)
    fitted = (fit.get("inflow_model"), fit.get("model_pin"))
    if fitted != (get_inflow_model(), get_inflow_pin()):
        raise SystemExit(f"{SUBARC_FIT_DIR / FIT_JSON}: fitted on {fitted[0]} at {fitted[1]}, "
                         f"but the config names {get_inflow_model()} at {get_inflow_pin()}; "
                         "refit with _3_fit_subarc_refinement.py")
    systems = load_systems()
    center = "all" if args.forcing == "B" else FIT_WY
    arcs = pd.read_csv(src)
    out, err = refine(arcs, par, systems, center)
    n_sub = out.loc[out["kind"] == SUBARC, "arc"].nunique()
    print(f"{n_sub} sub-arcs refined ("
          f"{'climate-response' if fit.get('climate_response') else 'current-climate'} fit, "
          f"mu {par['mu']}), centered on "
          f"{'the whole record' if center == 'all' else f'WY{center[0]}-{center[1]}'}; closure "
          f"{err:.1e}")

    dest = get_refined_arc_flows(args.forcing)
    remove_tree(dest.parent)
    dest.parent.mkdir(parents=True)
    out.to_csv(dest, index=False, float_format="%.8g")
    manifest["subarc_refinement"] = {
        "tool": "mod_forcing/inflows/_4_apply_subarc_refinement.py",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parameters": (SUBARC_FIT_DIR / PARAMETERS_CSV).relative_to(REPO_ROOT).as_posix(),
        "parameters_sha256": sha256_text(SUBARC_FIT_DIR / PARAMETERS_CSV),
        "fit": {k: fit.get(k) for k in ("inflow_model", "model_pin", "climate_response", "mu",
                                        "target", "fit_wy", "holdout_wy", "written_utc")},
        "center_wy": center,
        "sub_arcs": int(n_sub),
        "closure_max_rel_diff": err,
        "model_flows": src.relative_to(get_generated_dir()).as_posix(),
    }
    (dest.parent / INFLOW_PROVENANCE).write_text(json.dumps(manifest, indent=1))
    print(f"Wrote {dest.parent}")


if __name__ == "__main__":
    main()
