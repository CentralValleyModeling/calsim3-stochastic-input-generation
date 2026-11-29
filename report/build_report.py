"""
Build the Report PDF
====================

Converts the repository's ``CHANGELOG.md`` into the report's changelog with pandoc, writes RGB
copies of the figures, compiles the TikZ diagrams in ``diagrams/`` and then ``report.tex`` with
LuaLaTeX, three passes so the contents, lists and cross-references settle; all but the last pass
run in draft mode, which writes no PDF. The release build takes about 2 minutes. The class
(``dwrreport.cls``) needs the Verdana Pro, Consolas and Cambria Math fonts and a LaTeX kernel of
2026-11-01 or later for the tagged (PDF/UA-2) output.

The figures are matplotlib RGBA PNGs, which LuaTeX must decode and recompress on every pass
(about 5 minutes a tagged pass); ``build/figures/`` holds RGB copies on white, which it embeds
as they are (about 40 s a tagged pass), and ``report.tex`` takes a figure from its copy when the
copy is at least as new. Only copies older than their source are rewritten, and only diagrams
whose PDF is missing or older than its source are compiled.

``--draft`` makes one untagged pass for editing into ``build/draft/``, with SyncTeX, in about
20 s; an editor that compiles ``report.tex`` under its own job name gets the same draft.

Inputs
------
- ``report.tex``, the chapter and appendix files it inputs, ``figures/`` and ``dwr-seal.jpg``
- ``diagrams/*.tex`` (standalone TikZ pictures sharing ``diagrams/diagram-style.tex``)
- ``../CHANGELOG.md``, printed after the contents as an unnumbered chapter (label ``ch:changelog``)

Outputs
-------
- ``build/report.pdf``; ``build/`` is git-ignored and also holds ``changelog.tex``, the RGB figure
  copies, the diagram PDFs, the logs and ``draft/report.pdf`` (with SyncTeX)

Usage
-----
    python report/build_report.py
    python report/build_report.py --passes 1    # one tagged pass, about 1 minute
    python report/build_report.py --draft       # one untagged pass for editing, about 20 s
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


def rgb_figures():
    """Write build/figures/<path>.png, an RGB copy on white of each figures/<path>.png that is
    missing or older than its source."""
    from PIL import Image

    n = 0
    for src in (HERE / "figures").rglob("*.png"):
        dst = BUILD / "figures" / src.relative_to(HERE / "figures")
        if dst.exists() and dst.stat().st_mtime > src.stat().st_mtime:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            rgba = im.convert("RGBA")
            flat = Image.new("RGB", im.size, "white")
            flat.paste(rgba, mask=rgba.getchannel("A"))
            flat.save(dst, dpi=im.info.get("dpi", (300, 300)))
        n += 1
    if n:
        print("RGB figure copies", n)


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
    parser.add_argument("--draft", action="store_true", help="one untagged pass into build/draft/")
    args = parser.parse_args()

    (BUILD / "diagrams").mkdir(parents=True, exist_ok=True)
    changelog_tex()
    rgb_figures()
    style = HERE / "diagrams" / "diagram-style.tex"
    for tex in sorted((HERE / "diagrams").glob("*.tex")):
        if tex == style:
            continue
        pdf = BUILD / "diagrams" / (tex.stem + ".pdf")
        if pdf.exists() and pdf.stat().st_mtime > max(tex.stat().st_mtime, style.stat().st_mtime):
            continue
        lualatex(tex, BUILD / "diagrams", HERE / "diagrams")
        print("diagram", tex.stem)
    if args.draft:
        (BUILD / "draft").mkdir(exist_ok=True)
        lualatex(HERE / "report.tex", BUILD / "draft", HERE, ["-synctex=1"], "\\def\\reportdraft{}")
        print(BUILD / "draft" / "report.pdf")
        return
    for k in range(args.passes):
        last = k == args.passes - 1
        lualatex(HERE / "report.tex", BUILD, HERE, [] if last else ["-draftmode"])
        print("report pass", k + 1, "" if last else "(draft mode)")
    print(BUILD / "report.pdf")


LUALATEX = shutil.which("lualatex") or sys.exit("lualatex not found on PATH")
# pandoc from PATH, else from the environment of this Python (run without activating it)
PANDOC = (shutil.which("pandoc") or shutil.which("pandoc", path=f"{sys.prefix}/Library/bin{os.pathsep}{sys.prefix}/bin")
          or sys.exit("pandoc not found on PATH or in this Python's environment (environment.yml installs it)"))

if __name__ == "__main__":
    main()
