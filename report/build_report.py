"""
Build the Report PDF
====================

Converts the repository's ``CHANGELOG.md`` into the report's changelog with pandoc, compiles the
TikZ diagrams in ``diagrams/`` and then ``report.tex`` with LuaLaTeX, three passes so the
contents, lists and cross-references settle. The class (``dwrreport.cls``) needs the Verdana Pro,
Consolas and Cambria Math fonts and a LaTeX kernel of 2026-11-01 or later for the tagged
(PDF/UA-2) output.

``--draft`` makes one untagged pass for editing into ``build/draft/``, with the figures drawn as
boxes (about 15 s) or included (about 1.5 min); the tagged release build takes about 5 minutes
a pass. A draft compiles only the diagrams whose PDF is missing or older than its source.

Inputs
------
- ``report.tex``, the chapter and appendix files it inputs, ``figures/`` and ``dwr-seal.jpg``
- ``diagrams/*.tex`` (standalone TikZ pictures sharing ``diagrams/diagram-style.tex``)
- ``../CHANGELOG.md``, printed after the contents as an unnumbered chapter (label ``ch:changelog``)

Outputs
-------
- ``build/report.pdf``; ``build/`` is git-ignored and also holds ``changelog.tex``, the diagram
  PDFs, the logs and ``draft/report.pdf`` (with SyncTeX)

Usage
-----
    python report/build_report.py
    python report/build_report.py --passes 1         # one tagged pass
    python report/build_report.py --draft boxes      # quick untagged draft, figures as boxes
    python report/build_report.py --draft figures    # untagged draft with the figures
"""
import argparse
import os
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


def lualatex(tex, outdir, cwd, options=(), code=""):
    """Run one LuaLaTeX pass, with ``code`` (TeX) read before the file; stop with the log's tail
    on an error."""
    r = subprocess.run([LUALATEX, "-interaction=nonstopmode", "-halt-on-error", *options,
                        f"-output-directory={outdir}", f"-jobname={tex.stem}",
                        f"{code}\\input{{{tex.name}}}" if code else tex.name],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        log = outdir / (tex.stem + ".log")
        tail = log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.exists() else r.stdout[-3000:]
        sys.exit(f"lualatex failed on {tex.name}:\n{tail}")


def main():
    parser = argparse.ArgumentParser(description="Build report/build/report.pdf.")
    parser.add_argument("--passes", type=int, default=3, help="report passes (default 3)")
    parser.add_argument("--draft", choices=["boxes", "figures"],
                        help="one untagged pass into build/draft/, figures drawn as boxes or included")
    args = parser.parse_args()

    (BUILD / "diagrams").mkdir(parents=True, exist_ok=True)
    changelog_tex()
    style = HERE / "diagrams" / "diagram-style.tex"
    for tex in sorted((HERE / "diagrams").glob("*.tex")):
        if tex == style:
            continue
        pdf = BUILD / "diagrams" / (tex.stem + ".pdf")
        if args.draft and pdf.exists() and pdf.stat().st_mtime > max(tex.stat().st_mtime, style.stat().st_mtime):
            continue
        lualatex(tex, BUILD / "diagrams", HERE / "diagrams")
        print("diagram", tex.stem)
    if args.draft:
        (BUILD / "draft").mkdir(exist_ok=True)
        lualatex(HERE / "report.tex", BUILD / "draft", HERE, ["-synctex=1"], f"\\def\\reportdraft{{{args.draft}}}")
        print(BUILD / "draft" / "report.pdf")
        return
    for k in range(args.passes):
        lualatex(HERE / "report.tex", BUILD, HERE)
        print("report pass", k + 1)
    print(BUILD / "report.pdf")


LUALATEX = shutil.which("lualatex") or sys.exit("lualatex not found on PATH")
# pandoc from PATH, else from the environment of this Python (run without activating it)
PANDOC = (shutil.which("pandoc") or shutil.which("pandoc", path=f"{sys.prefix}/Library/bin{os.pathsep}{sys.prefix}/bin")
          or sys.exit("pandoc not found on PATH or in this Python's environment (environment.yml installs it)"))

if __name__ == "__main__":
    main()
