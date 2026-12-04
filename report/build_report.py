"""
Build the Report PDF
====================

Converts the repository's ``CHANGELOG.md`` into the report's changelog with pandoc, compiles the
TikZ diagrams in ``diagrams/`` and then ``report.tex`` with LuaLaTeX, three passes so the
contents, lists and cross-references settle. The class (``dwrreport.cls``) needs the Verdana Pro,
Consolas and Cambria Math fonts and a LaTeX kernel of 2026-11-01 or later for the tagged
(PDF/UA-2) output.

Inputs
------
- ``report.tex``, the chapter and appendix files it inputs, ``figures/`` and ``dwr-seal.jpg``
- ``diagrams/*.tex`` (standalone TikZ pictures sharing ``diagrams/diagram-style.tex``)
- ``../CHANGELOG.md``, printed after the contents as an unnumbered chapter (label ``ch:changelog``)

Outputs
-------
- ``build/report.pdf``; ``build/`` is git-ignored and also holds ``changelog.tex``, the diagram
  PDFs and the logs

Usage
-----
    python report/build_report.py
    python report/build_report.py --passes 1    # one report pass, for a quick look
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"


def changelog_tex():
    """Write build/changelog.tex from CHANGELOG.md: unnumbered headings, and the level-1 heading
    as a chapter listed in the contents."""
    r = subprocess.run([PANDOC, str(HERE.parent / "CHANGELOG.md"), "-f", "gfm+smart-gfm_auto_identifiers",
                        "-t", "latex", "--top-level-division=chapter", "--wrap=preserve"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"pandoc failed on CHANGELOG.md:\n{r.stderr}")
    tex = r.stdout.replace("\\tightlist\n", "")
    tex = re.sub(r"\\(section|subsection)\{", r"\\\1*{", tex)
    tex, n = re.subn(r"\\chapter\{(.+?)\}\n", lambda m: (
        f"\\chapter*{{{m[1]}}}\\markboth{{{m[1]}}}{{}}\\phantomsection\\label{{ch:changelog}}\n"
        f"\\addcontentsline{{toc}}{{chapter}}{{{m[1]}}}\n"), tex)
    if n != 1:
        sys.exit("CHANGELOG.md needs exactly one level-1 heading")
    (BUILD / "changelog.tex").write_text(tex, encoding="utf-8")


def lualatex(tex, outdir, cwd):
    """Run one LuaLaTeX pass; stop with the log's tail on an error."""
    r = subprocess.run([LUALATEX, "-interaction=nonstopmode", "-halt-on-error",
                        f"-output-directory={outdir}", tex.name],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        log = outdir / (tex.stem + ".log")
        tail = log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.exists() else r.stdout[-3000:]
        sys.exit(f"lualatex failed on {tex.name}:\n{tail}")


def main():
    parser = argparse.ArgumentParser(description="Build report/build/report.pdf.")
    parser.add_argument("--passes", type=int, default=3, help="report passes (default 3)")
    args = parser.parse_args()

    (BUILD / "diagrams").mkdir(parents=True, exist_ok=True)
    changelog_tex()
    for tex in sorted((HERE / "diagrams").glob("*.tex")):
        if tex.name == "diagram-style.tex":
            continue
        lualatex(tex, BUILD / "diagrams", HERE / "diagrams")
        print("diagram", tex.stem)
    for k in range(args.passes):
        lualatex(HERE / "report.tex", BUILD, HERE)
        print("report pass", k + 1)
    print(BUILD / "report.pdf")


LUALATEX = shutil.which("lualatex") or sys.exit("lualatex not found on PATH")
PANDOC = shutil.which("pandoc") or sys.exit("pandoc not found on PATH (environment.yml installs it)")

if __name__ == "__main__":
    main()
