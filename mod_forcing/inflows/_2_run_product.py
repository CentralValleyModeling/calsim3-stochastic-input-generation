"""
Run the Rim-Inflow Model
========================
Runs the rim-inflow model on one forcing, checks the run, and writes the model's own monthly arc
flows: the table the rim-inflow SVs are built from, or with ``subarc_refinement`` on, the table
_4_apply_subarc_refinement.py refines. The model is ``inflow_model`` (adapters/sacsma.py:
SAC-SMA dPL-Calibrated; adapters/vic.py: VIC), run as an external command in its folder
``inflow_repo`` and environment ``inflow_env``, into a temporary folder. ``--run-dir`` names a
folder that stays instead: a run in segments (Product B, about 9 hours) that stops part way
goes on, with the same command, from the segments the folder holds.

Forcings
--------
- historical : Historical_Unsplit (SAC-SMA's training forcing): the reference for the absorb
               fits of the second stage
- A          : Product A, WGEN scenario 1
- B          : Product B, WGEN scenario 1, 1,008 stamp years, delivered as 10 chunks of 100
               water years (utils.wgen_calendar); SAC-SMA runs it in segments (adapters/sacsma.py)

Checks
------
- The model's version (adapter ``version``) must be the pin ``inflow_pin`` (SAC-SMA: a commit
  of its checkout; VIC: the sha256 of its files), with no modified files, and the environment
  must run the model from that folder; ``--allow-dirty`` runs anyway and the manifest records
  the state.
- Stops when this GENERATED folder holds another model's run (``utils.paths.require_chain_model``).
- Gate G2, before the run: forcing_identity.csv of _1_build_forcing.py must show a pass on
  every cell of every input file, for each file's current sha256.
- The adapter's gates, after the run: G1 (the series repeats the one the model tracks at the
  pin) where the model tracks one; G6 (each segment of a run in segments starts from the state
  the one before kept) for a run in segments. If G1 fails, the script writes only the manifest;
  if G6 fails, the adapter stops before the join and the script writes nothing.

Inputs
------
- model checkout ``inflow_repo`` and the files the run used
- <generated>/mod_forcing/inflows/output/_1_build_forcing/<Historical_Unsplit|Product_A/1|Product_B/1>/:
  forcing_identity.csv, and the inputs written there (forcings in the adapter's ``BUILT``)

Outputs
-------
- <generated>/mod_forcing/inflows/output/_2_run_product/<Historical_Unsplit|Product_A/1|Product_B/1>/
  (deleted first)
  - arc_inflow_monthly.csv  (date, WY, month, arc, taf, kind; Product B adds chunk first),
                            utils.paths.get_model_arc_flows: the model's arcs over the complete
                            water years of the run (for SAC-SMA the 199 arcs and the
                            Sacramento valley node I_SRBB_VAL); date is the month end, flows
                            in TAF per month. Product B's months carry the labels of their
                            chunk, WY1922-2021.
  - run_manifest.json       model, version, environment, sha256 of every file the run used,
                            forcing, water years, commands and every gate's result. The
                            rim-inflow builder reads only flows whose manifest names the
                            configured model and pin (utils.paths.require_pinned_run).

Dependencies
------------
mod_forcing.inflows.adapters, utils.paths, utils.wgen_calendar; pandas

Usage
-----
    python mod_forcing/inflows/_2_run_product.py --forcing historical
    python mod_forcing/inflows/_2_run_product.py --forcing A
    python mod_forcing/inflows/_2_run_product.py --forcing B
    python mod_forcing/inflows/_2_run_product.py --forcing B --run-dir <folder>   # can be taken up again
    python mod_forcing/inflows/_2_run_product.py --forcing A --allow-dirty   # off the pin, recorded
"""

import argparse
import json
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mod_forcing.inflows.adapters import label, load
from utils.paths import (CLIMATE_SETS, INFLOW_PROVENANCE, get_inflow_env, get_inflow_model,
                         get_inflow_pin, get_inflow_repo, get_model_arc_flows,
                         get_module_generated_dir, remove_tree, require_chain_model,
                         sha256_file)
from utils.wgen_calendar import chunk_months, water_year

_gen = get_module_generated_dir("mod_forcing/inflows")


def check_g2(forcing: str, input_sha: dict[str, str]) -> dict:
    """Gate G2: stop unless _1_build_forcing.py passed on every cell of each of these inputs
    (name -> sha256); return the record of it."""
    path = _gen / "output" / "_1_build_forcing" / CLIMATE_SETS[forcing]["wgen"] / "forcing_identity.csv"
    rerun = f"run _1_build_forcing.py --forcing {forcing} --cells all"
    if not path.exists():
        raise SystemExit(f"G2 has not been run on this input: {path} is missing; {rerun}")
    g2 = pd.read_csv(path)
    if not g2["pass"].all():
        raise SystemExit(f"{path}: G2 failed: the input differs from BASE")
    checked = dict(zip(g2["input"], g2["input_sha256"]))
    if checked != input_sha:
        raise SystemExit(f"{path}: G2 checked other inputs, or other versions of them; {rerun}")
    return {"inputs": len(input_sha), "pass": True}


@contextmanager
def run_folder(kept: Path | None, forcing: str, version: str, input_sha: dict[str, str]):
    """The folder the model runs in: a temporary one, or ``kept`` (--run-dir), which stays.
    ``kept`` holds one run: run_folder.json names its forcing, model version and inputs, and a
    folder of another run stops the script."""
    if kept is None:
        with tempfile.TemporaryDirectory(prefix="inflow_run_") as tmp:
            yield Path(tmp)
        return
    kept = kept.resolve()
    kept.mkdir(parents=True, exist_ok=True)
    record = {"forcing": forcing, "model": get_inflow_model(), "model_version": version,
              "inputs": input_sha}
    path = kept / "run_folder.json"
    if path.exists():
        if json.loads(path.read_text()) != record:
            raise SystemExit(f"{kept} holds another run ({path.name}); name an empty folder")
        print(f"Run folder {kept}: taking up the run it holds")
    elif any(kept.iterdir()):
        raise SystemExit(f"{kept} is not empty and holds no {path.name}; name an empty folder")
    else:
        path.write_text(json.dumps(record, indent=1))
    yield kept


def tidy(forcing: str, flows: pd.DataFrame) -> pd.DataFrame:
    """The adapter's flows, one row per arc and month, dated by month end and water year; for
    Product B, by the chunk and its label month."""
    if flows["taf"].isna().any():
        raise SystemExit(f"missing flows in {flows.loc[flows['taf'].isna(), 'arc'].unique()}")
    out = flows[["arc", "taf", "kind"]].copy()
    cols = ["date", "WY", "month", "arc", "taf", "kind"]
    keys = ["arc", "date"]
    if forcing == "B":
        lab = chunk_months(flows["year"], flows["month"])
        inside = (lab["chunk"] > 0).to_numpy()
        out, lab = out[inside].copy(), lab[inside]
        out["chunk"] = lab["chunk"].to_numpy()
        year, month = lab["Year"].to_numpy(), lab["Month"].to_numpy()
        cols, keys = ["chunk", *cols], ["chunk", *keys]
    else:
        year, month = flows["year"].to_numpy(), flows["month"].to_numpy()
    start = pd.to_datetime(pd.DataFrame({"year": year, "month": month, "day": 1}))
    out["date"] = (start + pd.offsets.MonthEnd(0)).to_numpy()
    out["WY"] = water_year(year, month)
    out["month"] = month
    return out[cols].sort_values(keys).reset_index(drop=True)


def main():
    model = load(get_inflow_model())
    ap = argparse.ArgumentParser(description=f"Run the rim-inflow model ({model.LABEL}) on one forcing.")
    ap.add_argument("--forcing", choices=list(model.FORCINGS), required=True)
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run even if the model is off the pin or has modified files")
    ap.add_argument("--run-dir", type=Path,
                    help="keep the model's run in this folder instead of a temporary one; a run "
                         "in segments takes up the segments the folder already holds")
    args = ap.parse_args()

    repo, env, pin = get_inflow_repo(), get_inflow_env(), get_inflow_pin()
    found = model.version(repo)
    environment = model.check_environment(repo, env)
    clean = found["version"] == pin and not found["modified"] and environment["ok"]
    print(f"{model.LABEL}: {repo}")
    print(f"  version {found['version']}, pin {pin}, modified files: {len(found['modified'])}")
    print(f"  environment: {environment}")
    if not clean and not args.allow_dirty:
        raise SystemExit(f"{model.LABEL} is not at the pin, has modified files, or env {env} "
                         "runs it from another folder; restore the pinned version "
                         "(config: inflow_pin) or pass --allow-dirty")

    build_dir = _gen / "output" / "_1_build_forcing" / CLIMATE_SETS[args.forcing]["wgen"]
    files = model.inputs(repo, args.forcing, build_dir)
    print("Hashing the model input ...")
    input_sha = {label(f, repo): sha256_file(f) for f in files}
    g2 = check_g2(args.forcing, input_sha)
    print(f"G2 PASS on every cell of {g2['inputs']} input(s)")

    out_dir = _gen / "output" / "_2_run_product" / CLIMATE_SETS[args.forcing]["wgen"]
    require_chain_model(args.forcing)
    remove_tree(out_dir)
    out_dir.mkdir(parents=True)

    with run_folder(args.run_dir, args.forcing, found["version"], input_sha) as run_dir:
        started = datetime.now(timezone.utc)
        cmds = model.run(repo, env, args.forcing, files, run_dir)
        shown = [[Path(c[0]).stem] + [a.replace(str(run_dir), "<run folder>") for a in c[1:]]
                 for c in cmds]

        info = model.describe(repo, args.forcing, run_dir)
        print("Hashing the model files ...")
        hashes = {rel: sha256_file(repo / rel) for rel in info["files"].values()}
        hashes.update(input_sha)
        gates = model.gates(repo, args.forcing, run_dir)
        passed = all(g["pass"] for g in gates.values())
        arcs = tidy(args.forcing, model.arc_flows(args.forcing, run_dir)) if passed else None

    manifest = {
        "tool": "mod_forcing/inflows/_2_run_product.py",
        "inflow_model": get_inflow_model(),
        "model": info["model"],
        "started_utc": started.isoformat(timespec="seconds"),
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model_repo": str(repo),
        "model_version": found["version"],
        "model_pin": pin,
        "model_clean": clean,
        "environment": environment,
        "forcing": args.forcing,
        "water_years": None if arcs is None else [int(arcs["WY"].min()), int(arcs["WY"].max())],
        "chunks": None if arcs is None or "chunk" not in arcs else int(arcs["chunk"].nunique()),
        "files": {**info["files"], "inputs": list(input_sha)},
        "sha256": hashes,
        "commands": shown,
        "run": info["run"],
        "gates": {"G2": g2, **gates},
    }
    (out_dir / INFLOW_PROVENANCE).write_text(json.dumps(manifest, indent=1))
    for name, g in gates.items():
        print(f"{name}: {'PASS' if g['pass'] else 'FAIL'}")
    if not passed:
        raise SystemExit(f"gate failed: {[n for n, g in gates.items() if not g['pass']]}; "
                         f"see {out_dir / INFLOW_PROVENANCE}")

    path = get_model_arc_flows(args.forcing)
    arcs.to_csv(path, index=False, date_format="%Y-%m-%d", float_format="%.8g")
    print(f"{arcs['arc'].nunique()} series, WY{arcs['WY'].min()}-{arcs['WY'].max()}"
          + (f" in {manifest['chunks']} chunks" if manifest["chunks"] else "")
          + f", {len(arcs):,} rows")
    print(f"Wrote {out_dir}")


if __name__ == "__main__":
    main()
