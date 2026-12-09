"""
Fit the Sub-Arc Refinement
==========================
Fits the sub-arc refinement (subarc_refinement.py) of the configured rim-inflow model at its
pin and writes its parameters into the repository (utils.paths.SUBARC_FIT_DIR), which
_4_apply_subarc_refinement.py applies to each climate set. Run it once per pin: after the pin
moves, _4 refuses the old parameters.

The fit is for the current climate: it reads the model's Historical_Unsplit flows of
_2_run_product.py and runs no model, so it takes a few minutes. ``--climate-response`` also
holds the arcs' response to a changed climate near the model's, which needs 16 more passes of
the model (subarc_refinement.py, "Climate response").

Steps
-----
1. The model's flows: _2_run_product.py's Historical_Unsplit table, from a run of the
   configured model at its pin (utils.paths.require_pinned_run).
2. The target: the baseline's INFLOW series of the rim arcs, in
   <base>/CalSim3/__calsim_sv_default__.dss.
3. Out of fold over 7 blocks of training water years, the timing factor against the model's
   split; then the final fit on every training year and the scores.

With ``--climate-response``:

1. The model must also be at its pin with no modified files, in an environment that runs it
   from ``inflow_repo`` (as _2_run_product.py checks), unless ``--passes`` names passes
   already run.
2. The passes: the model on Historical_Unsplit at the 11 training and 5 validation climate
   points (adapter ``run_climate_points``), or ``--passes``, a folder with one folder per
   point.
3. ``mu`` selected out of fold (or ``--mu``), the final fit with the penalty and the response
   gate at the validation points.

Inputs
------
- <generated>/mod_forcing/inflows/output/_2_run_product/Historical_Unsplit/
  arc_inflow_monthly.csv and run_manifest.json (utils.paths.get_model_arc_flows)
- <base>/CalSim3/__calsim_sv_default__.dss
- mod_forcing/inflows/reference/subarc_systems.csv

Outputs
-------
- mod_forcing/inflows/reference/subarc_refinement/ (tracked, utils.paths.SUBARC_FIT_DIR)
  - parameters.csv     per sub-arc: a, w_<input>, k, eps, floor
  - fit.json           the inputs, their scaling and mu (0: no penalty), and the record of
                       the fit: model, pin, the model's flows, target, water years, whether
                       the climate response was fitted, scores by kind of arc; with
                       ``--climate-response`` also the passes, the climate points and the gate
  - selection.csv      the out-of-fold candidates with the median and p10 arc KGE: the
                       model's split and the timing factor; with ``--climate-response`` each
                       mu and the response misses at the training points
  - response_gate.csv  with ``--climate-response``: per validation point, the misses and the
                       gates
  - scores.csv         per rim arc, monthly KGE against the baseline of the model's flow and of
                       the refined flow, on WY1976-85 (holdout) and on the other fit years
                       (train)
- <generated>/mod_forcing/inflows/output/_3_fit_subarc_refinement/passes/ (with
  ``--climate-response``, not with ``--passes``): the passes, one folder each, and passes.json
  (the pin and the climate points). The 16 passes take about 50 minutes each; a run that
  stopped goes on from the passes it finished, and the folder is emptied when the pin or the
  points change.

Dependencies
------------
mod_forcing.inflows.adapters, mod_forcing.inflows.subarc_refinement, utils.paths, utils.dss_io;
pandas, numpy

Usage
-----
    python mod_forcing/inflows/_3_fit_subarc_refinement.py
    python mod_forcing/inflows/_3_fit_subarc_refinement.py --climate-response
    python mod_forcing/inflows/_3_fit_subarc_refinement.py --climate-response --passes <folder>
    python mod_forcing/inflows/_3_fit_subarc_refinement.py --climate-response --mu 0.03
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mod_forcing.inflows import subarc_refinement as S
from mod_forcing.inflows.adapters import load
from utils import dss_io
from utils.paths import (SUBARC_FIT_DIR, get_base_dir, get_generated_dir, get_inflow_env,
                         get_inflow_model, get_inflow_pin, get_inflow_repo, get_model_arc_flows,
                         get_module_generated_dir, remove_tree, require_pinned_run, sha256_file)

BASELINE_DSS = get_base_dir() / "CalSim3" / "__calsim_sv_default__.dss"
TARGET_PART_C = "INFLOW"
PASSES = get_module_generated_dir("mod_forcing/inflows") / "output" / "_3_fit_subarc_refinement" / "passes"
GATE_CSV = "response_gate.csv"


def model_flows() -> tuple[pd.DataFrame, dict]:
    """The model's Historical_Unsplit flows of _2_run_product.py at the pin, as ``arc, month``
    (monthly Period), ``sim``, and the record of the table."""
    src = get_model_arc_flows("historical")
    manifest = require_pinned_run(src.parent, refined=False)
    t = pd.read_csv(src)
    month = pd.PeriodIndex.from_fields(year=pd.to_datetime(t["date"]).dt.year.to_numpy(),
                                       month=t["month"].to_numpy(), freq="M")  # period-resample
    frame = pd.DataFrame({"arc": t["arc"].to_numpy(), "month": month,
                          "sim": t["taf"].to_numpy(float)})
    return frame, {"file": src.relative_to(get_generated_dir()).as_posix(),
                   "sha256": sha256_file(src), "run_written_utc": manifest.get("written_utc")}


def pass_frame(d: pd.DataFrame) -> pd.DataFrame:
    """An adapter's pass flows as ``arc, month`` (monthly Period), ``sim``."""
    month = pd.PeriodIndex.from_fields(year=d["year"].to_numpy(), month=d["month"].to_numpy(),
                                       freq="M")  # period-resample
    return pd.DataFrame({"arc": d["arc"].to_numpy(), "month": month,
                         "sim": d["taf"].to_numpy(float)})


def passes_folder(pin: str, points: dict) -> Path:
    """``PASSES``, emptied unless it holds the passes of this pin and these climate points, so
    a run that stopped between passes goes on from the ones it finished."""
    marker = PASSES / "passes.json"
    want = json.loads(json.dumps({"model_pin": pin, "points": points}))
    if not (marker.exists() and json.loads(marker.read_text()) == want):
        remove_tree(PASSES)
        PASSES.mkdir(parents=True)
        marker.write_text(json.dumps(want, indent=1))
    return PASSES


def climate_passes(model, pin: str, given: Path | None) -> Path:
    """The folder of the climate points' passes: ``given``, or ``PASSES`` after running the
    passes it lacks, which needs the model at its pin."""
    if given is not None:
        return given
    if not hasattr(model, "run_climate_points"):
        raise SystemExit(f"{model.LABEL}: its adapter runs no climate points; fit without "
                         "--climate-response")
    repo, env = get_inflow_repo(), get_inflow_env()
    found = model.version(repo)
    environment = model.check_environment(repo, env)
    if found["version"] != pin or found["modified"] or not environment["ok"]:
        raise SystemExit(f"{model.LABEL} at {found['version']} ({len(found['modified'])} modified "
                         f"files, environment {environment}), but the pin is {pin}")
    points = {**S.TRAIN_POINTS, **S.VALIDATION_POINTS}
    folder = passes_folder(pin, points)
    model.run_climate_points(repo, env, points, folder)
    return folder


def read_target(arcs) -> pd.DataFrame:
    """The baseline's series of ``arcs`` as ``arc, month, ref`` (TAF)."""
    got = dss_io.read_monthly_pairs(str(BASELINE_DSS), [(a, TARGET_PART_C) for a in arcs],
                                    "1921-10-31", "2021-09-30")
    missing = sorted(set(arcs) - {b for b, _ in got})
    if missing:
        raise SystemExit(f"{BASELINE_DSS.name}: no {TARGET_PART_C} series of {missing}")
    parts = [pd.DataFrame({"arc": b, "month": s.index.to_period("M"), "ref": s.to_numpy(float)})
             for (b, _), s in got.items()]
    return pd.concat(parts, ignore_index=True)


def score_table(base: pd.DataFrame, refined: pd.DataFrame, target: pd.DataFrame,
                systems: pd.DataFrame) -> pd.DataFrame:
    """Per rim arc, monthly KGE against the baseline of the model's flow and of the refined flow
    (``refined``: ``arc, month, out`` on the sub-arcs; the model's flow elsewhere) on the
    held-out water years and on the other fit years."""
    d = (base[base.arc.isin(systems.index)].merge(target, on=["arc", "month"])
         .merge(refined, on=["arc", "month"], how="left"))
    d["out"] = d["out"].where(d["out"].notna(), d["sim"])
    wy = d.month.dt.year + (d.month.dt.month >= 10)
    ho = (wy >= S.HOLDOUT_WY[0]) & (wy <= S.HOLDOUT_WY[1])
    fit = (wy >= S.FIT_WY[0]) & (wy <= S.FIT_WY[1])
    out = pd.DataFrame({"kind": systems.kind})
    for tag, mask in (("holdout", ho), ("train", fit & ~ho)):
        for who, col in (("model", "sim"), ("refined", "out")):
            g = d[mask].groupby("arc")
            out[f"kge_{who}_{tag}"] = g.apply(lambda x: S.kge(x[col].to_numpy(), x.ref.to_numpy()),
                                              include_groups=False)
    return out.rename_axis("arc")


def summary(scores: pd.DataFrame, col: str) -> dict:
    def row(v):
        return {"n": int(v.notna().sum()), "median": round(float(v.median()), 4),
                "mean": round(float(v.mean()), 4), "p10": round(float(v.quantile(.1)), 4),
                "below_0": int((v < 0).sum())}
    out = {k: row(g[col]) for k, g in scores.groupby("kind")}
    out["all rim arcs"] = row(scores[col])
    return out


def main():
    ap = argparse.ArgumentParser(description="Fit the sub-arc refinement of the configured model.")
    ap.add_argument("--climate-response", action="store_true",
                    help="also hold the arcs' climate response near the model's: runs the model "
                         "at 16 climate points (about 50 minutes each) and fits with the penalty")
    ap.add_argument("--passes", type=Path, default=None,
                    help="with --climate-response: a folder of the climate points' passes "
                         "already run (one folder per point)")
    ap.add_argument("--mu", type=float, default=None,
                    help="with --climate-response: fix mu instead of selecting it")
    args = ap.parse_args()
    if not args.climate_response and (args.passes is not None or args.mu is not None):
        ap.error("--passes and --mu belong to --climate-response")
    t0 = time.time()

    model = load(get_inflow_model())
    pin = get_inflow_pin()
    base, base_record = model_flows()
    passes = {"base": base}
    record = {
        "inflow_model": get_inflow_model(), "model_pin": pin, "model": model.LABEL,
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "climate_response": args.climate_response, "model_flows": base_record,
    }
    if args.climate_response:
        passes_dir = climate_passes(model, pin, args.passes)
        points = {**S.TRAIN_POINTS, **S.VALIDATION_POINTS}
        record.update(passes=str(passes_dir),
                      pass_records=model.climate_point_records(passes_dir, points),
                      train_points=S.TRAIN_POINTS, validation_points=S.VALIDATION_POINTS)
        passes.update({n: pass_frame(f)
                       for n, f in model.climate_point_flows(passes_dir, list(points)).items()})
    systems = S.load_systems()
    target = read_target(systems.index.tolist())

    F = S.Fit(systems, passes, target)
    print(f"{len(F.arcs)} sub-arcs in {len(F.systems)} systems, {len(F.B):,} arc-months, "
          f"WY{S.FIT_WY[0]}-{S.FIT_WY[1]} less WY{S.HOLDOUT_WY[0]}-{S.HOLDOUT_WY[1]}"
          + (f"; {len(F.train_points)} training and {len(F.validation_points)} validation points"
             if args.climate_response else "; current climate"), flush=True)
    rng = np.random.default_rng(S.SEED)
    cand = None
    mu = args.mu
    if mu is None:
        print(f"out-of-fold selection ({S.N_BLOCKS} blocks of training water years):", flush=True)
        mu, cand = S.select(F, rng)
        print("  selected: " + ("the model split (no timing factor)" if mu is None
                                else f"the timing factor, mu {mu:g}"))
    par, Q = S.fit_parameters(F, mu, rng)

    refined = F.B[["arc", "month"]].assign(out=Q["base"])
    scores = score_table(base, refined, target, systems)
    record.update({
        "target": {"dss": BASELINE_DSS.relative_to(get_base_dir()).as_posix(),
                   "part_c": TARGET_PART_C, "sha256": sha256_file(BASELINE_DSS)},
        "fit_wy": list(S.FIT_WY), "holdout_wy": list(S.HOLDOUT_WY),
        "epochs": S.EPOCHS, "seed": S.SEED,
        "selection_rule": None if cand is None else str(cand["rule"].iloc[0]),
        "kge_holdout": {who: summary(scores, f"kge_{who}_holdout") for who in ("model", "refined")},
        "kge_train": {who: summary(scores, f"kge_{who}_train") for who in ("model", "refined")},
    })
    G = None
    if args.climate_response:
        G = S.gate_table(F.misses(Q, F.validation_points, np.ones(len(F.B), bool)))
        record["validation_full_gate"] = bool(G.V_full.all() and G.AJ_full.all())
    S.write_parameters(par, record, SUBARC_FIT_DIR)
    for name, table, kw in (("selection.csv", cand, {"index": False}), (GATE_CSV, G, {})):
        if table is None:
            (SUBARC_FIT_DIR / name).unlink(missing_ok=True)
        else:
            table.to_csv(SUBARC_FIT_DIR / name, lineterminator="\n", **kw)
    scores.to_csv(SUBARC_FIT_DIR / "scores.csv", float_format="%.6g", lineterminator="\n")

    ho = record["kge_holdout"]
    print(f"held-out WY{S.HOLDOUT_WY[0]}-{S.HOLDOUT_WY[1]}, median monthly KGE of the sub-arcs: "
          f"model {ho['model'][S.SUBARC]['median']}, refined {ho['refined'][S.SUBARC]['median']}")
    if G is not None:
        print("response misses at the validation points:\n"
              + G[["medV", "p90V", "medAJ", "p90AJ"]].to_string(float_format=lambda v: f"{v:.2f}")
              + f"\nfull gate: {'PASS' if record['validation_full_gate'] else 'FAIL'}")
    print(f"Wrote {SUBARC_FIT_DIR} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
