"""
Data Sync and Acquire
=====================
Moves the data folders between this machine and Box as zip archives.

- sync: zips BASE and the configured GENERATED folder into the Box Drive folder ``--box-dir``.
  BASE gives one zip per folder of ``BASE_TARGETS`` plus ``BASE/_loose_files.zip`` for
  ``BASE_LOOSE_FILES``; GENERATED gives one zip per folder two levels down (each forcing
  folder of mod_forcing/inflows on its own) and goes to the Box folder of its own name
  (``generated_dir``: GENERATED, or a chain's own such as GENERATED_vic), which must sit beside
  BASE. A zip is rebuilt only when a source file is newer than the zip or its file set differs
  from the manifest of the last sync; unchanged members are copied from the old zip without
  recompressing. Left out: folders whose name contains "archive", __pycache__,
  .ipynb_checkpoints, Thumbs.db, .DS_Store and .pyc files.
- acquire: downloads the zips that ``data_links.json`` names through the Box API and unpacks them
  under ``--data-dir``; an entry whose folder already holds files is skipped unless ``--force``.
  Bulk requests skip unpublished archives. A failed download or an unavailable archive named
  on the command line returns exit code 1. ``--dry-run`` checks the selection without downloading.

Inputs
------
- sync: <base>/ and <generated>/ (utils.paths); .sync_cache/ (manifests of the last sync)
- acquire: data_links.json (key to Box shared link); a Box token (``--token`` or ``BOX_TOKEN``)

Outputs
-------
- sync: <box-dir>/BASE/<target>.zip, <box-dir>/BASE/_loose_files.zip,
  <box-dir>/<GENERATED folder>/<folder>.zip; .sync_cache/<section>/*.json
- acquire: <data-dir>/<key>/ (``BASE/_loose_files`` unpacks into <data-dir>/BASE/)

Dependencies
------------
Standard library; utils.paths for sync and for the default ``--data-dir`` (``data_dir``; <repo>/data when
utils.paths does not load)

Usage
-----
    python data_management.py sync --dry-run
    python data_management.py sync --box-dir <Box Drive folder>
    python data_management.py acquire --token <Box token>
    python data_management.py acquire --dry-run BASE/CalSim3
"""

import os
import sys
import json
import zipfile
import shutil
import struct
import tempfile
import argparse
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parent

BOX_DEFAULT = Path(
    r"C:\Users\warnold_la\Box\Wyatt Arnold - User Folder\CalSim-Stochastic-Data"
)

# Zip targets under BASE, in zip order; they mirror the Box folders.
BASE_TARGETS = [
    "CalSim3",
    "CIMIS",
    "Historical_Climate_LTO",
    "PRISM",
    "PyCUP",
    "WGEN/Historical_Unsplit",
    "WGEN/Product_A/1",
    "WGEN/Product_B/1",
]

# Files under BASE that no BASE_TARGETS folder holds (e.g. directly under WGEN/). They go into
# one BASE/_loose_files.zip with names relative to BASE, so acquire unpacks them in place.
BASE_LOOSE_FILES = [
    "WGEN/resampled.dates_Product_B_1000yr.csv",
    "WGEN/resampled.dates_Product_B_1000yr.xlsx",
    "WGEN/README.md",
    "WGEN/Product_A/missing grids.txt",
]
LOOSE_FILES_KEY = "BASE/_loose_files"  # data_links.json key + Box zip stem

# One GENERATED zip per folder this many levels down, except below a subtree of
# GENERATED_DEPTH_OVERRIDES (forward slashes), where its own depth applies. Each forcing folder
# of mod_forcing/inflows (output/<step>/<forcing>) zips on its own, so the model inputs
# _1_build_forcing builds (SAC-SMA's Product B stores, 6.8 GB; VIC's forcing files, up to 32 GB
# a forcing) upload only when they change.
GENERATED_DEPTH = 2
GENERATED_DEPTH_OVERRIDES = {"mod_forcing/inflows": 6}

IGNORE_DIR_NAMES = {"__pycache__", ".ipynb_checkpoints"}
IGNORE_FILE_NAMES = {"Thumbs.db", ".DS_Store"}
IGNORE_SUFFIXES = {".pyc"}

LINKS_FILE = _REPO_ROOT / "data_links.json"
CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB per download chunk
BOX_TOKEN_ENV = "BOX_TOKEN"  # env var for Box access token
CACHE_ROOT = _REPO_ROOT / ".sync_cache"  # local per-zip manifests for change detection
DEFAULT_COMPRESSLEVEL = 6  # DEFLATE level; lower = faster but larger archives

# ---------------------------------------------------------------------------
# Sync helpers
# ---------------------------------------------------------------------------

def is_ignored_dir(name: str) -> bool:
    if name in IGNORE_DIR_NAMES:
        return True
    if "archive" in name.lower():
        return True
    return False


def should_skip_file(rel_path: Path) -> bool:
    """Return True if rel_path (relative to its source_dir) should be excluded."""
    for part in rel_path.parts[:-1]:
        if is_ignored_dir(part):
            return True
    if rel_path.name in IGNORE_FILE_NAMES:
        return True
    if rel_path.suffix in IGNORE_SUFFIXES:
        return True
    return False


def discover_targets(root: Path, max_depth: int = 2, depth_overrides: dict | None = None) -> list:
    """The directories to zip under root, max_depth levels down, or the depth of
    depth_overrides below a directory it names (relative to root, forward slashes). Reports the
    files a directory split into zips of its subdirectories leaves out."""
    depth_overrides = depth_overrides or {}

    def _recurse(directory: Path, depth: int, limit: int) -> list:
        limit = depth_overrides.get(directory.relative_to(root).as_posix(), limit)
        subdirs = [
            d for d in sorted(directory.iterdir())
            if d.is_dir() and not is_ignored_dir(d.name)
        ]

        if not subdirs or depth >= limit:
            return [directory]

        loose = [p.name for p in directory.iterdir()
                 if p.is_file() and not should_skip_file(Path(p.name))]
        if loose:
            print(f"  WARNING: not synced, files beside the zipped folders of "
                  f"{directory.relative_to(root)}: {', '.join(sorted(loose))}")
        result = []
        for d in subdirs:
            result.extend(_recurse(d, depth + 1, limit))
        return result

    if not root.exists():
        return []

    result = []
    for d1 in sorted(root.iterdir()):
        if not d1.is_dir() or is_ignored_dir(d1.name):
            continue
        result.extend(_recurse(d1, 1, max_depth))
    return result


def scan_source(source_dir: Path) -> tuple[set, float]:
    """(relative posix paths, latest mtime) of the files under source_dir that create_zip
    would store."""
    files = set()
    latest = 0.0
    for path in source_dir.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(source_dir)
        if should_skip_file(rel):
            continue
        files.add(rel.as_posix())
        mtime = path.stat().st_mtime
        if mtime > latest:
            latest = mtime
    return files, latest


def read_manifest(manifest_path: Path | None) -> set | None:
    """Return the file set recorded for a zip at its last sync, or None when no
    manifest exists or it cannot be read."""
    if manifest_path is None or not manifest_path.exists():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return set(data.get("files", []))
    except (OSError, ValueError):
        return None


def write_manifest(manifest_path: Path, source_dir: Path, dest_zip: Path) -> None:
    """Record source_dir's file set locally, so the next sync detects deletions without
    reading the zip."""
    files, _ = scan_source(source_dir)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"zip_mtime": dest_zip.stat().st_mtime, "files": sorted(files)}
    tmp = manifest_path.parent / (manifest_path.name + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(manifest_path)


def needs_update(
    source_dir: Path, dest_zip: Path, manifest_path: Path | None = None
) -> bool:
    """True if dest_zip is missing or out of date. It never reads the zip, which on a Box Drive
    mount would force a download: a source file newer than the zip catches additions and
    edits, and the file set against the manifest of the last sync catches deletions."""
    if not dest_zip.exists():
        return True
    current_files, latest_mtime = scan_source(source_dir)
    if latest_mtime > dest_zip.stat().st_mtime:
        return True
    stored = read_manifest(manifest_path)
    return stored is not None and current_files != stored


def create_zip(
    source_dir: Path, dest_zip: Path, compresslevel: int = DEFAULT_COMPRESSLEVEL
) -> int:
    """Zip source_dir to dest_zip and return the number of files zipped. The zip is built on
    local disk and moved into place, so the writes skip the cloud-synced folder; a file that
    cannot be read (e.g. a OneDrive cloud-only placeholder) is skipped with a warning."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)

    tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".zip.tmp")
    tmp_path = Path(tmp_path_str)
    file_count = 0
    try:
        os.close(tmp_fd)
        with zipfile.ZipFile(
            tmp_path, "w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=compresslevel,
        ) as zf:
            for path in sorted(source_dir.rglob("*")):
                if not path.is_file():
                    continue
                rel = path.relative_to(source_dir)
                if should_skip_file(rel):
                    continue
                try:
                    zf.write(str(path), rel.as_posix())
                    file_count += 1
                except OSError as e:
                    print(f"\n    [SKIP] {rel}: {e}", flush=True)
        shutil.move(str(tmp_path), dest_zip)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return file_count


def _copy_member_raw(
    zin: zipfile.ZipFile, zout: zipfile.ZipFile, info: zipfile.ZipInfo
) -> None:
    """Append info's compressed bytes from zin to zout without recompressing them. Uses
    ZipFile internals (fp, filelist, NameToInfo, start_dir); on any failure the caller
    recompresses the member."""
    in_fp = zin.fp
    out_fp = zout.fp
    if in_fp is None or out_fp is None:
        raise zipfile.BadZipFile("zip file object unavailable")

    # Locate the compressed payload: a fixed 30-byte local file header, then
    # variable-length filename and extra fields, then the data itself.
    in_fp.seek(info.header_offset)
    header = in_fp.read(30)
    if header[0:4] != b"PK\x03\x04":
        raise zipfile.BadZipFile(f"bad local header for {info.filename}")
    fname_len, extra_len = struct.unpack("<HH", header[26:30])
    in_fp.seek(info.header_offset + 30 + fname_len + extra_len)
    data = in_fp.read(info.compress_size)
    if len(data) != info.compress_size:
        raise zipfile.BadZipFile(f"short read for {info.filename}")

    # Rebuild a ZipInfo carrying the original compression and metadata, then
    # write the local header + raw bytes and register it in the destination.
    zi = zipfile.ZipInfo(filename=info.filename, date_time=info.date_time)
    zi.compress_type = info.compress_type
    zi.create_system = info.create_system
    zi.external_attr = info.external_attr
    zi.internal_attr = info.internal_attr
    zi.flag_bits = info.flag_bits & ~0x08  # no trailing data descriptor
    zi.CRC = info.CRC
    zi.compress_size = info.compress_size
    zi.file_size = info.file_size
    zi.header_offset = zout.start_dir

    out_fp.seek(zout.start_dir)
    out_fp.write(zi.FileHeader())
    out_fp.write(data)
    zout.start_dir = out_fp.tell()
    zout.filelist.append(zi)
    zout.NameToInfo[zi.filename] = zi


def _incremental_zip(
    source_dir: Path, dest_zip: Path, compresslevel: int = DEFAULT_COMPRESSLEVEL
) -> int:
    """Rebuild dest_zip, copying the members of unchanged files (in the zip and not newer than
    it) and compressing new or modified ones; deleted files drop out. Raises on any structural
    problem, so update_zip falls back to a full recompress."""
    old_mtime = dest_zip.stat().st_mtime
    current, _ = scan_source(source_dir)

    tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".zip.tmp")
    tmp_path = Path(tmp_path_str)
    os.close(tmp_fd)
    file_count = 0
    reused = 0
    try:
        with zipfile.ZipFile(dest_zip, "r") as zin, zipfile.ZipFile(
            tmp_path, "w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=compresslevel,
        ) as zout:
            stored = {i.filename: i for i in zin.infolist() if not i.is_dir()}
            for rel in sorted(current):
                local_path = source_dir.joinpath(*rel.split("/"))
                info = stored.get(rel)
                if info is not None and local_path.stat().st_mtime <= old_mtime:
                    try:
                        _copy_member_raw(zin, zout, info)
                        reused += 1
                        file_count += 1
                        continue
                    except Exception:
                        pass  # raw copy failed -> recompress this one member
                try:
                    zout.write(str(local_path), rel)
                    file_count += 1
                except OSError as e:
                    print(f"\n    [SKIP] {rel}: {e}", flush=True)

        # Verify the rebuilt archive's manifest before replacing the original.
        with zipfile.ZipFile(tmp_path) as zcheck:
            built = {i.filename for i in zcheck.infolist() if not i.is_dir()}
        if built != current:
            raise zipfile.BadZipFile(
                f"rebuilt manifest mismatch ({len(built)} vs {len(current)} files)"
            )
        shutil.move(str(tmp_path), dest_zip)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    if reused:
        print(
            f"    [reuse] {dest_zip.name}: {reused}/{file_count} members "
            f"copied without recompressing",
            flush=True,
        )
    return file_count


def update_zip(
    source_dir: Path,
    dest_zip: Path,
    manifest_path: Path | None = None,
    compresslevel: int = DEFAULT_COMPRESSLEVEL,
) -> int:
    """Refresh dest_zip from source_dir (_incremental_zip, or create_zip when the zip is
    missing or the incremental update fails), then write its manifest to manifest_path."""
    if not dest_zip.exists():
        n = create_zip(source_dir, dest_zip, compresslevel)
    else:
        try:
            n = _incremental_zip(source_dir, dest_zip, compresslevel)
        except Exception as e:
            print(
                f"\n    [rebuild] {dest_zip.name}: incremental update failed "
                f"({e}); recompressing in full",
                flush=True,
            )
            n = create_zip(source_dir, dest_zip, compresslevel)
    if manifest_path is not None:
        try:
            write_manifest(manifest_path, source_dir, dest_zip)
        except OSError as e:
            print(f"\n    [warn] manifest {manifest_path.name}: {e}", flush=True)
    return n


def sync_section(
    source_root: Path,
    box_root: Path,
    *,
    label: str,
    explicit_targets: list | None = None,
    max_depth: int = 2,
    depth_overrides: dict | None = None,
    cache_root: Path | None = None,
    compresslevel: int = DEFAULT_COMPRESSLEVEL,
    workers: int | None = None,
    force: bool,
    dry_run: bool,
) -> tuple[int, int]:
    """Sync one data section to its Box folder: the folders of explicit_targets (BASE), or those
    discover_targets finds (GENERATED), zipped by ``workers`` processes (None: one per CPU)."""
    if explicit_targets is not None:
        source_dirs = []
        for t in explicit_targets:
            d = source_root / t
            if d.exists():
                source_dirs.append(d)
            else:
                print(f"  [{label}] WARNING: configured target not found: {t}")
    else:
        source_dirs = discover_targets(source_root, max_depth, depth_overrides)

    if not source_dirs:
        print(f"  [{label}] No targets found under {source_root}")
        return 0, 0

    updated = 0
    skipped = 0
    to_zip = []  # (source_dir, dest_zip, rel, manifest_path)

    for source_dir in source_dirs:
        rel = source_dir.relative_to(source_root)
        dest_zip = box_root / rel.parent / (rel.name + ".zip")
        manifest_path = (
            cache_root / rel.parent / (rel.name + ".json")
            if cache_root is not None else None
        )

        if force or needs_update(source_dir, dest_zip, manifest_path):
            reason = "new" if not dest_zip.exists() else "changed"
            if dry_run:
                print(f"  [would update] {rel}  ({reason})")
            else:
                to_zip.append((source_dir, dest_zip, rel, manifest_path))
            updated += 1
        else:
            print(f"  [up-to-date]   {rel}")
            skipped += 1
            # seed a missing manifest, so the next sync detects deletions
            if manifest_path is not None and not dry_run and not manifest_path.exists():
                try:
                    write_manifest(manifest_path, source_dir, dest_zip)
                except OSError:
                    pass

    if dry_run or not to_zip:
        return updated, skipped

    n_workers = workers if workers is not None else (os.cpu_count() or 1)
    n_workers = min(n_workers, len(to_zip))
    print(f"  [{label}] zipping {len(to_zip)} target(s) with {n_workers} worker(s) ...")

    with ProcessPoolExecutor(max_workers=n_workers) as executor:
        futures = {
            executor.submit(update_zip, sd, dz, mp, compresslevel): (rel, dz)
            for sd, dz, rel, mp in to_zip
        }
        for future in as_completed(futures):
            rel, dz = futures[future]
            try:
                n = future.result()
                size_mb = dz.stat().st_size / 1_048_576
                print(f"  [done]         {rel}  ({n} files, {size_mb:.1f} MB)")
            except Exception as exc:
                print(f"  [ERROR]        {rel}: {exc}")

    return updated, skipped


def _write_loose_manifest(manifest_path: Path, rel_set: set, dest_zip: Path) -> None:
    """write_manifest for the loose files."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"zip_mtime": dest_zip.stat().st_mtime, "files": sorted(rel_set)}
    tmp = manifest_path.parent / (manifest_path.name + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    tmp.replace(manifest_path)


def sync_loose_files(
    base_root: Path,
    box_base_root: Path,
    rel_files: list,
    *,
    label: str = "BASE",
    cache_root: Path | None = None,
    compresslevel: int = DEFAULT_COMPRESSLEVEL,
    force: bool = False,
    dry_run: bool = False,
) -> tuple[int, int]:
    """Zip the loose files ``rel_files`` under ``base_root`` into
    ``box_base_root/_loose_files.zip``, names relative to ``base_root``, when it is out of date
    by the test of ``needs_update``."""
    present = []
    for rel in rel_files:
        p = base_root / Path(*rel.split("/"))
        if p.is_file():
            present.append((p, rel))
        else:
            print(f"  [{label}] WARNING: loose file not found: {rel}")
    if not present:
        return 0, 0

    rel_set = {rel for _, rel in present}
    latest = max(p.stat().st_mtime for p, _ in present)
    dest_zip = box_base_root / (LOOSE_FILES_KEY.split("/")[-1] + ".zip")
    manifest_path = (cache_root / "_loose_files.json") if cache_root is not None else None

    def _stale() -> bool:
        if not dest_zip.exists():
            return True
        if latest > dest_zip.stat().st_mtime:
            return True
        stored = read_manifest(manifest_path)
        return stored is not None and rel_set != stored

    if not force and not _stale():
        print(f"  [up-to-date]   {LOOSE_FILES_KEY}")
        # seed a missing manifest
        if manifest_path is not None and not dry_run and not manifest_path.exists():
            try:
                _write_loose_manifest(manifest_path, rel_set, dest_zip)
            except OSError:
                pass
        return 0, 1

    if dry_run:
        reason = "new" if not dest_zip.exists() else "changed"
        print(f"  [would update] {LOOSE_FILES_KEY}  ({reason}, {len(present)} file(s))")
        return 1, 0

    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".zip.tmp")
    tmp_path = Path(tmp_path_str)
    os.close(tmp_fd)
    try:
        with zipfile.ZipFile(
            tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=compresslevel
        ) as zf:
            for p, rel in present:
                try:
                    zf.write(str(p), rel)
                except OSError as e:
                    print(f"\n    [SKIP] {rel}: {e}", flush=True)
        shutil.move(str(tmp_path), dest_zip)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    if manifest_path is not None:
        try:
            _write_loose_manifest(manifest_path, rel_set, dest_zip)
        except OSError as e:
            print(f"\n    [warn] manifest {manifest_path.name}: {e}", flush=True)

    size_mb = dest_zip.stat().st_size / 1_048_576
    print(f"  [done]         {LOOSE_FILES_KEY}  ({len(present)} files, {size_mb:.1f} MB)")
    return 1, 0

# ---------------------------------------------------------------------------
# Acquire helpers
# ---------------------------------------------------------------------------

def _default_data_dir() -> Path:
    """The configured data_dir, or <repo>/data when utils.paths does not load (it stops a Python
    without the pipeline's environment, and a bad config)."""
    try:
        sys.path.insert(0, str(_REPO_ROOT))
        from utils.paths import get_data_dir
        return get_data_dir()
    except (Exception, SystemExit) as exc:
        reason = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        print(f"utils.paths did not load ({reason}); data root {_REPO_ROOT / 'data'}")
        return _REPO_ROOT / "data"


def load_links(
    keys_filter: set | None,
    base_only: bool,
    generated_only: bool,
) -> dict:
    """Keep unpublished entries so acquire can distinguish them from unknown keys."""
    if not LINKS_FILE.exists():
        print(f"ERROR: {LINKS_FILE} not found.")
        print("Create it from the template in the repo and fill in Box shared links.")
        sys.exit(1)

    with open(LINKS_FILE, encoding="utf-8") as f:
        raw = json.load(f)

    result = {}
    for key, url in raw.items():
        if key.startswith("_"):
            continue
        if base_only and not key.startswith("BASE/"):
            continue
        if generated_only and not key.startswith("GENERATED"):    # GENERATED/, GENERATED_vic/, GENERATED_v1.0/
            continue
        if keys_filter and key not in keys_filter:
            continue
        result[key] = (url or "").strip()

    return result


def is_populated(directory: Path) -> bool:
    if not directory.exists():
        return False
    return next((True for p in directory.rglob("*") if p.is_file()), False)


def _box_stream(shared_url: str, dest: Path, token: str | None, label: str) -> None:
    """Download a Box shared file to dest through the Box API, with the BoxApi header and an
    optional Bearer token: /2.0/shared_items gives the file ID, /2.0/files/{id}/content the
    bytes."""
    headers = {"BoxApi": f"shared_link={shared_url}"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        req = urllib.request.Request(
            "https://api.box.com/2.0/shared_items",
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            file_id = json.loads(resp.read())["id"]
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise PermissionError(
                "Box authentication required. Provide a token via --token or "
                f"the {BOX_TOKEN_ENV} environment variable. "
                "Generate a Developer Token at developer.box.com (valid 60 min)."
            ) from e
        raise

    # Box redirects to its CDN; urllib follows
    req = urllib.request.Request(
        f"https://api.box.com/2.0/files/{file_id}/content",
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        with open(dest, "wb") as f:
            while chunk := resp.read(CHUNK_SIZE):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = 100 * downloaded / total
                    print(
                        f"\r  [downloading]  {label}  "
                        f"{downloaded/1_048_576:.0f}/{total/1_048_576:.0f} MB"
                        f" ({pct:.0f}%)",
                        end="", flush=True,
                    )
    print()


def acquire(
    key: str,
    url: str,
    data_root: Path,
    *,
    force: bool,
    dry_run: bool,
    token: str | None = None,
) -> str:
    """Return the archive status for the command summary."""
    # The loose-file zip unpacks into its root (BASE), not a folder named after the key, and
    # has no populated check: it is small, so every run refreshes it.
    is_loose = key == LOOSE_FILES_KEY
    extract_root = (
        data_root / key.split("/")[0] if is_loose else data_root / Path(*key.split("/"))
    )

    if not is_loose and not force and is_populated(extract_root):
        print(f"  [exists]       {key}")
        return "existing"

    if dry_run:
        if is_loose:
            status = "refresh"
        else:
            status = "re-download" if is_populated(extract_root) else "new"
        print(f"  [would fetch]  {key}  ({status})")
        return "planned"

    extract_root.mkdir(parents=True, exist_ok=True)
    tmp = extract_root.parent / f".{extract_root.name}.zip.tmp"

    try:
        _box_stream(url, tmp, token, key)

        with open(tmp, "rb") as f:
            if f.read(4) != b"PK\x03\x04":
                raise ValueError("Downloaded content is not a valid zip file.")

        print(f"  [extracting]   {key} ...", end="", flush=True)
        with zipfile.ZipFile(tmp) as zf:
            n = sum(1 for m in zf.namelist() if not m.endswith("/"))
            zf.extractall(extract_root)

        size_mb = tmp.stat().st_size / 1_048_576
        print(f"\r  [done]         {key}  ({n} files from {size_mb:.1f} MB zip)")
        return "fetched"

    except Exception as e:
        print(f"\n  [ERROR]        {key}: {e}")
        return "failed"

    finally:
        tmp.unlink(missing_ok=True)

# ---------------------------------------------------------------------------
# Subcommand entry points
# ---------------------------------------------------------------------------

def generated_name(generated: Path, data_dir: Path) -> str:
    """The name of the GENERATED folder sync publishes, and of its Box folder (config
    ``generated_dir``, e.g. ``GENERATED_vic``). The folder must sit beside BASE, where acquire
    unpacks its zips."""
    if os.path.normcase(str(generated.parent)) != os.path.normcase(str(data_dir)):
        raise SystemExit(f"{generated} is not a folder of {data_dir}; sync publishes only a "
                         "GENERATED folder beside BASE")
    return generated.name


def cmd_sync(args) -> None:
    sys.path.insert(0, str(_REPO_ROOT))
    from utils.paths import get_base_dir, get_data_dir, get_generated_dir

    do_base = not args.generated_only
    do_generated = not args.base_only
    total_updated = 0
    total_skipped = 0

    if do_base:
        print("BASE/")
        u, s = sync_section(
            get_base_dir(),
            args.box_dir / "BASE",
            label="BASE",
            explicit_targets=BASE_TARGETS,
            cache_root=CACHE_ROOT / "BASE",
            compresslevel=args.compresslevel,
            workers=args.workers,
            force=args.force,
            dry_run=args.dry_run,
        )
        total_updated += u
        total_skipped += s

        u, s = sync_loose_files(
            get_base_dir(),
            args.box_dir / "BASE",
            BASE_LOOSE_FILES,
            label="BASE",
            cache_root=CACHE_ROOT / "BASE",
            compresslevel=args.compresslevel,
            force=args.force,
            dry_run=args.dry_run,
        )
        total_updated += u
        total_skipped += s

    if do_generated:
        generated = get_generated_dir()
        name = generated_name(generated, get_data_dir())
        print(f"{name}/")
        u, s = sync_section(
            generated,
            args.box_dir / name,
            label=name,
            max_depth=GENERATED_DEPTH,
            depth_overrides=GENERATED_DEPTH_OVERRIDES,
            cache_root=CACHE_ROOT / name,
            compresslevel=args.compresslevel,
            workers=args.workers,
            force=args.force,
            dry_run=args.dry_run,
        )
        total_updated += u
        total_skipped += s

    action = "would update" if args.dry_run else "updated"
    print(f"\nDone: {total_updated} {action}, {total_skipped} up-to-date")


def cmd_acquire(args) -> None:
    links = load_links(
        keys_filter=set(args.keys) if args.keys else None,
        base_only=args.base_only,
        generated_only=args.generated_only,
    )

    unavailable = set(args.keys) - links.keys()
    for key in sorted(unavailable):
        print(f"  [unavailable]  {key}  (unknown key or excluded by the selected filter)")
    unpublished = [key for key, url in links.items() if not url]
    for key in unpublished:
        print(f"  [no link]      {key}  (unpublished)")

    if args.data_dir is None:
        args.data_dir = _default_data_dir()
    print(f"Data root: {args.data_dir}\n")

    token = None if args.dry_run else args.token or os.environ.get(BOX_TOKEN_ENV)
    if not token and not args.dry_run and any(links.values()):
        print(
            f"WARNING: no Box token provided. Set --token or {BOX_TOKEN_ENV} env var.\n"
            "         Generate a Developer Token at developer.box.com (valid 60 min).\n"
        )

    counts = {"existing": 0, "planned": 0, "fetched": 0, "failed": 0}
    for key, url in links.items():
        if url:
            status = acquire(key, url, args.data_dir, force=args.force, dry_run=args.dry_run, token=token)
            counts[status] += 1

    action = "planned" if args.dry_run else "fetched"
    print(f"\nDone: {counts[action]} {action}, {counts['existing']} existing, "
          f"{len(unpublished)} unpublished, {len(unavailable)} unavailable, {counts['failed']} failed")
    if counts["failed"] or unavailable or (args.keys and unpublished):
        raise SystemExit(1)

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="data_management.py",
        description="CalSim 3 stochastic data management (sync to Box / acquire from Box).",
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    # -- sync -----------------------------------------------------------------
    p_sync = sub.add_parser(
        "sync",
        help="Zip changed local data into the Box Drive folder (--box-dir) as module-level archives.",
        description="Zip data/BASE and the GENERATED folder into module-level archives in the Box "
                    "Drive folder --box-dir. Only modules whose source files changed are re-zipped.",
    )
    p_sync.add_argument("--force", action="store_true",
                        help="Re-zip all modules regardless of mtime")
    p_sync.add_argument("--dry-run", action="store_true",
                        help="Print what would change without writing")
    p_sync.add_argument("--base-only", action="store_true",
                        help="Only sync BASE/")
    p_sync.add_argument("--generated-only", action="store_true",
                        help="Only sync the configured GENERATED folder (config generated_dir)")
    p_sync.add_argument("--box-dir", type=Path, default=BOX_DEFAULT,
                        help=f"Box destination directory (default: {BOX_DEFAULT})")
    p_sync.add_argument("--compresslevel", type=int, choices=range(0, 10),
                        default=DEFAULT_COMPRESSLEVEL, metavar="{0-9}",
                        help=f"DEFLATE level 0-9 (default: {DEFAULT_COMPRESSLEVEL}); "
                             "lower is faster but produces larger archives")
    p_sync.add_argument("--workers", type=int, default=None,
                        help="Parallel zip workers (default: cpu count)")
    p_sync.set_defaults(func=cmd_sync)

    # -- acquire --------------------------------------------------------------
    p_acq = sub.add_parser(
        "acquire",
        help="Download and unpack zips from Box shared links (data_links.json).",
        description="Download module zips from Box shared links and extract them "
                    "into the local data directory. Skips entries that are already "
                    "populated unless --force is given.",
    )
    p_acq.add_argument("--data-dir", type=Path, default=None,
                       help="Root directory to unpack data into (default: data_dir of the "
                            "config, or <repo>/data when utils.paths does not load)")
    p_acq.add_argument("--force", action="store_true",
                       help="Re-download even if destination already has files")
    p_acq.add_argument("--dry-run", action="store_true",
                       help="Show what would be downloaded without doing it")
    p_acq.add_argument("--base-only", action="store_true",
                       help="Only download BASE/ entries")
    p_acq.add_argument("--generated-only", action="store_true",
                       help="Only download GENERATED/, GENERATED_vic/ and GENERATED_v1.0/ entries")
    p_acq.add_argument(
        "--token", default=None,
        help=(
            f"Box access token (or set {BOX_TOKEN_ENV} env var). "
            "Generate a Developer Token at developer.box.com (valid 60 min), "
            "or use a long-lived service account token from the Box admin console."
        ),
    )
    p_acq.add_argument("keys", nargs="*",
                       help="Specific keys to download (e.g. BASE/CalSim3). Default: all.")
    p_acq.set_defaults(func=cmd_acquire)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
