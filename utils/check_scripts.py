"""
Pipeline Script Convention Check
================================
Checks the pipeline scripts against the repo's script convention; CI runs it on every push and
pull request (.github/workflows/lint.yml). It checks the scripts of SINGLE_SERIES_SCRIPTS (the
single-series and shared scripts) and PRODUCT_B_SCRIPTS, or the paths given; EXEMPT_SCRIPTS
(diagnostics) are not checked.

Rules of each checked script:

  1. ASCII only: no character above 0x7F.
  2. No Jupyter cell markers (``# %%``, ``#%%``).
  3. A module docstring with the ``===`` title underline.
  4. pyflakes-clean.
  5. No raw ``HecDss.Open``: DSS files open through ``utils.dss_io.open_dss``
     (long-path junction, the 256-character Fortran path limit).
  6. No hard-coded ``../data`` path: data locations come from utils.paths.
  7. Every ``"reference" / "X.csv"`` the script names exists in its reference/ folder.
  8. No deprecated pandas offset aliases in ``freq=`` or ``.resample(`` ('ME', 'YE',
     'QE', 'YS-OCT', not 'M', 'A', 'AS-OCT'); a line marked ``# period-resample`` passes.
  9. PBIAS as ``100 * sum(sim - obs) / sum(obs)``, never ``(obs - sim)``.
 10. No ``np.random.seed``: quantile-map determinism comes from
     ``utils.quantile_mapping.QMAP_SEED``.

A run without paths also checks manifest drift: every numbered ``_N_*.py`` (or ``_Nb_*.py``)
under mod_*/ and every ``*.py`` under postprocessing/ must be in one of the three lists, and
every listed path under those roots must exist.

Inputs
------
- The scripts of SINGLE_SERIES_SCRIPTS and PRODUCT_B_SCRIPTS, or the paths given; the reference/
  folder beside each

Outputs
-------
- A report on stdout; exit code 0 when every check passes, 1 otherwise

Dependencies
------------
Standard library; pyflakes, run as ``python -m pyflakes`` by the same interpreter

Usage
-----
    python utils/check_scripts.py
    python utils/check_scripts.py mod_hydrology/calsimhydro/_1_compile_precip.py
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Single-series pipeline, Historical_Unsplit and Product A, with the scripts Product B shares
# (Product_A_Validation_Manifest.md section A "End-to-end ordering"); no utils/ modules.
SINGLE_SERIES_SCRIPTS = [
    "mod_reservoir/evaporation/_0_extract_reservoir_database.py",
    "mod_other/miscellaneous/_0_extract_others.py",
    "mod_other/upper_watershed/_0_load_sv.py",
    "mod_forcing/inflows/_1_build_forcing.py",
    "mod_forcing/inflows/_2_run_product.py",
    "mod_forcing/inflows/_3_fit_subarc_refinement.py",
    "mod_forcing/inflows/_4_apply_subarc_refinement.py",
    "mod_forcing/climate/_1_pp_point_locations.py",
    "mod_forcing/climate/_2_uhh_basin_averages.py",
    "mod_forcing/climate/_3_refet_f1_factors.py",
    "mod_forcing/climate/_4_refet_product_et.py",
    "mod_hydrology/calsimhydro/_1_compile_precip.py",
    "mod_hydrology/calsimhydro/_2b_compile_pan_evap.py",
    "mod_hydrology/calsimhydro_ee/_1_compile_precip_EE.py",
    "mod_hydrology/delta_channel_depletion/_1_compile_precip_DETAW.py",
    "mod_hydrology/delta_channel_depletion/_1b_prepare_dcd_run.py",
    "mod_hydrology/delta_channel_depletion/_1c_build_cs3sv_dss.py",
    "mod_hydrology/small_watersheds/_1_compile_precip_sws.py",
    "mod_hydrology/rim_inflow/_1_build_rim_inflow.py",
    "mod_hydrology/water_year_types/_1_calc_WYTs.py",
    "mod_hydrology/calsimhydro/_3_postprocess_single.py",
    "mod_hydrology/calsimhydro_ee/_2_postprocess_single.py",
    "mod_hydrology/delta_channel_depletion/_2_postprocess_single.py",
    "mod_hydrology/small_watersheds/_2_postprocess_single.py",
    "mod_hydrology/tulare_gw_terms/_1_wyt_monthlyavg.py",
    "mod_reservoir/evaporation/_2_run_reservoir_evap.py",
    "mod_reservoir/storage_curves/_1_wyt_index_curves.py",
    "mod_reservoir/storage_curves/_2_qmap.py",
    "mod_reservoir/storage_curves/_3_oroville_daily_precip.py",
    "mod_reservoir/storage_curves/_4_oroville_level5.py",
    "mod_other/instream_flows/_1_min_flow_feather.py",
    "mod_other/instream_flows/_2_sjr_rest_req.py",
    "mod_other/miscellaneous/_1_wyt_monthlyavg.py",
    "mod_other/miscellaneous/_2_DeltaAccretionForNDOI.py",
    "mod_other/miscellaneous/_3_hybrid.py",
    "mod_other/miscellaneous/_4_qmap.py",
    "mod_other/upper_watershed/_1_wyt_monthlyavg.py",
    "mod_other/upper_watershed/_2_qmap.py",
    "mod_other/upper_watershed/_3_hybrid.py",
    "mod_other/upper_watershed/_4_pge_wy_allocation.py",
    "mod_other/upper_watershed/_5_dnp_evaporation.py",
    "mod_other/closure_terms/_1_ct_calculation.py",
    "postprocessing/sv_compile/single_series_compilation.py",
    "postprocessing/calsim_runs/_single_pickle_builder.py",
    "postprocessing/calsim_runs/_single_postproc.py",
    "postprocessing/calsim_runs/_historical_modified_pickle_builder.py",
    "postprocessing/calsim_runs/_historical_modified_postproc.py",
]


# Product B pipeline (Product_B_Production_Manifest.md section A "End-to-end ordering"): the
# scripts only Product B runs; those it shares with the single series are in the list above.
PRODUCT_B_SCRIPTS = [
    "mod_hydrology/calsimhydro/_4_postprocess_product_b.py",
    "mod_hydrology/calsimhydro_ee/_3_postprocess_product_b.py",
    "mod_hydrology/delta_channel_depletion/_3_postprocess_product_b.py",
    "mod_hydrology/small_watersheds/_3_postprocess_product_b.py",
    "mod_other/day_volume_fractions/_2_generate_product_b.py",
    "postprocessing/sv_compile/product_b_compilation.py",
    "postprocessing/calsim_runs/_productB_pickle_builder.py",
    "postprocessing/calsim_runs/_productB_postproc.py",
]


# Diagnostic, exploration and validation scripts outside both pipelines: not checked against
# the rules, listed so the drift check knows them.
EXEMPT_SCRIPTS = [
    "mod_hydrology/rim_inflow/_0_stochastic_inflow_explore.py",     # exploration
    "mod_hydrology/rim_inflow/_0_stochastic_precipitation.py",      # exploration
    "mod_hydrology/small_watersheds/_1b_check_precip_output.py",    # diagnostic
    "mod_hydrology/water_year_types/_2_compare_wyts.py",            # diagnostic
    "mod_other/day_volume_fractions/_1_vol_fractions_analysis.py",  # diagnostic
    "mod_reservoir/evaporation/_1_excel_to_python_validation.py",   # validation tool
    "postprocessing/calsim_runs/infeasibilities/build_v10_extract.py",  # v1.0 data of the diagnostics
    "postprocessing/calsim_runs/infeasibilities/n09.py",            # chunk-specific infeasibility debug
    "postprocessing/calsim_runs/infeasibilities/n10.py",            # chunk-specific infeasibility debug
    "postprocessing/calsim_runs/infeasibilities/n1_n4_n5_n6.py",    # chunk-specific infeasibility debug
    "postprocessing/calsim_runs/infeasibilities/n3_n7.py",          # chunk-specific infeasibility debug
]


# The drift check counts as pipeline scripts the ``_N_*.py`` and ``_Nb_*.py`` files under mod_*/
# and, since postprocessing names its scripts freely, every .py under postprocessing/ but
# __init__.py.
_NUMBERED_RE = re.compile(r"^_\d+[a-z]?_.+\.py$")
_MODULE_ROOTS = ("mod_forcing", "mod_hydrology", "mod_reservoir", "mod_other")
_PIPELINE_ROOTS = _MODULE_ROOTS + ("postprocessing",)


def check_ascii(rel, text):
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        for j, ch in enumerate(line, 1):
            if ord(ch) > 127:
                bad.append(f"{rel}:{i}:{j}: non-ASCII U+{ord(ch):04X} {ch!r}")
                break
    return bad


def check_no_cells(rel, text):
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.lstrip()
        if s.startswith("# %%") or s.startswith("#%%"):
            bad.append(f"{rel}:{i}: Jupyter cell marker '{line.strip()}'")
    return bad


def check_header(rel, text):
    try:
        doc = ast.get_docstring(ast.parse(text))
    except SyntaxError as exc:
        return [f"{rel}: SyntaxError parsing for docstring: {exc}"]
    if not doc:
        return [f"{rel}: missing module docstring"]
    if "===" not in doc:
        return [f"{rel}: module docstring lacks the '===' title underline"]
    return []


def check_pyflakes(path):
    proc = subprocess.run([sys.executable, "-m", "pyflakes", str(path)],
                           capture_output=True, text=True)
    if proc.returncode == 0:
        return []
    out = (proc.stdout + proc.stderr).strip().splitlines()
    return [f"  pyflakes: {ln}" for ln in out] or ["  pyflakes: failed"]


def check_no_raw_hecdss(rel, text):
    """Rule 5: a ``HecDss.Open(...)`` call, found in the AST so comments and strings never
    match. utils/dss_io.py and utils/dss_pickle_builder.py, which are not listed, open DSS
    files themselves."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []  # parse errors are reported by check_header / check_pyflakes
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if (isinstance(func, ast.Attribute) and func.attr == "Open"
                and isinstance(func.value, ast.Name)
                and func.value.id == "HecDss"):
            bad.append(
                f"{rel}:{func.lineno}: raw HecDss.Open(...) -- "
                f"use utils.dss_io.open_dss() instead"
            )
    return bad


_DATA_PATH_RE = re.compile(r"\.\.[\\/]+(?:\.\.[\\/]+)*data\b")


def check_no_hardcoded_data_paths(rel, text):
    """Rule 6: a ``../data`` path with forward slashes or backslashes, outside comment lines."""
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if _DATA_PATH_RE.search(line):
            bad.append(
                f"{rel}:{i}: hard-coded relative data/ path -- "
                f"use utils.paths.get_base_dir() / get_generated_dir() / "
                f"get_module_generated_dir()"
            )
    return bad


_REF_CSV_RE = re.compile(r"""["']reference["']\s*/\s*["']([^"']+\.csv)["']""")


def check_reference_csvs(rel, text):
    """Rule 7: each ``"reference" / "X.csv"`` the script names exists. Only that pathlib form
    is matched; a reference path built another way is not checked."""
    bad = []
    ref_dir = (REPO / rel).parent / "reference"
    for m in _REF_CSV_RE.finditer(text):
        name = m.group(1)
        if not (ref_dir / name).is_file():
            bad.append(
                f"{rel}: references reference/{name} which does not exist "
                f"(expected at {ref_dir / name})"
            )
    return bad


# Offset aliases pandas 2.2 deprecates, compared on the part before any '-' anchor ('A-OCT'
# matches 'A'). 'YS' replaces 'AS' and stays valid.
_DEPRECATED_FREQ = {
    "M", "A", "Q", "Y", "AS", "BM", "BA", "BAS", "BQ", "BY",
    "H", "T", "S", "L", "U", "N",
}
# Only ``freq=`` and ``.resample(`` are checked: ``PeriodIndex.asfreq('M')`` takes a period
# alias, still valid, and a static check cannot tell a PeriodIndex from a DatetimeIndex.
_FREQ_CALL_RE = re.compile(
    r"""(?:freq\s*=\s*|\.resample\(\s*)["']([A-Za-z][A-Za-z\-]*)["']"""
)


def check_pandas_freq_aliases(rel, text):
    """Rule 8: a deprecated alias as ``freq=`` or the first argument of ``.resample(``. A line
    marked ``# period-resample`` passes, since a PeriodIndex resample takes 'M', not 'ME'."""
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if "# period-resample" in line:
            continue
        for m in _FREQ_CALL_RE.finditer(line):
            alias = m.group(1)
            if alias.split("-")[0] in _DEPRECATED_FREQ:
                bad.append(
                    f"{rel}:{i}: deprecated pandas freq alias '{alias}' -- "
                    f"use the pandas 2.2 form (e.g. 'ME','YE','QE','YS-OCT')"
                )
    return bad


def check_pbias_sign(rel, text):
    """Rule 9: a line assigning ``pbias``, joined with the next two, with an ``obs - sim`` term
    and no ``sim - obs`` term."""
    bad = []
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        if not re.search(r"\bpbias\b\s*=", line, re.IGNORECASE):
            continue
        window = " ".join(lines[i - 1:i + 2])
        has_obs_sim = re.search(r"\bobs\s*-\s*sim\b", window)
        has_sim_obs = re.search(r"\bsim\s*-\s*obs\b", window)
        if has_obs_sim and not has_sim_obs:
            bad.append(
                f"{rel}:{i}: PBIAS appears to use (obs - sim); the convention "
                f"is 100 * sum(sim - obs) / sum(obs)"
            )
    return bad


def check_no_random_seed(rel, text):
    """Rule 10: ``np.random.seed(`` outside comment lines; re-seeding the global generator
    would break the QM determinism of ``QMAP_SEED``."""
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        if "np.random.seed(" in line or "numpy.random.seed(" in line:
            bad.append(
                f"{rel}:{i}: np.random.seed(...) -- QM determinism is via "
                f"utils.quantile_mapping QMAP_SEED; do not re-seed elsewhere"
            )
    return bad


def check_drift():
    """Pipeline scripts on disk that no list names, and listed paths under the pipeline roots
    that are not on disk."""
    on_disk = set()
    for module_root in _MODULE_ROOTS:
        root = REPO / module_root
        if not root.is_dir():
            continue
        for path in root.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue
            if _NUMBERED_RE.match(path.name):
                on_disk.add(str(path.relative_to(REPO)).replace("\\", "/"))
    pp_root = REPO / "postprocessing"
    if pp_root.is_dir():
        for path in pp_root.rglob("*.py"):
            if "__pycache__" in path.parts or path.name == "__init__.py":
                continue
            on_disk.add(str(path.relative_to(REPO)).replace("\\", "/"))

    known = {p.replace("\\", "/") for p in
             SINGLE_SERIES_SCRIPTS + PRODUCT_B_SCRIPTS + EXEMPT_SCRIPTS}

    bad = []
    for rel in sorted(on_disk - known):
        bad.append(
            f"{rel}: on disk but not in SINGLE_SERIES_SCRIPTS / "
            f"PRODUCT_B_SCRIPTS / EXEMPT_SCRIPTS (drift)"
        )
    for rel in sorted(known - on_disk):
        # only entries the walk above could have found
        if rel.startswith(_PIPELINE_ROOTS) and not rel.endswith("/__init__.py"):
            bad.append(
                f"{rel}: listed in manifest but not on disk (stale entry)"
            )
    return bad


def main(argv):
    rels = argv or (SINGLE_SERIES_SCRIPTS + PRODUCT_B_SCRIPTS)
    failures = []
    if not argv:
        failures.extend(check_drift())
    checked = 0
    for rel in rels:
        rel = rel.replace("\\", "/")
        path = REPO / rel
        if not path.is_file():
            failures.append(f"{rel}: MISSING (stale list entry or moved)")
            continue
        checked += 1
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        file_fail = []
        file_fail += check_ascii(rel, text)
        file_fail += check_no_cells(rel, text)
        file_fail += check_header(rel, text)
        file_fail += check_pyflakes(path)
        file_fail += check_no_raw_hecdss(rel, text)
        file_fail += check_no_hardcoded_data_paths(rel, text)
        file_fail += check_reference_csvs(rel, text)
        file_fail += check_pandas_freq_aliases(rel, text)
        file_fail += check_pbias_sign(rel, text)
        file_fail += check_no_random_seed(rel, text)
        if file_fail:
            failures.extend(file_fail)

    print(f"check_scripts: {checked} script(s) checked, "
          f"{len(rels)} listed")
    if failures:
        print("RESULT: FAIL")
        for f in failures:
            print("  - " + f)
        return 1
    print("RESULT: PASS - all pipeline scripts conform "
          "(see module docstring for the full rule list)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
