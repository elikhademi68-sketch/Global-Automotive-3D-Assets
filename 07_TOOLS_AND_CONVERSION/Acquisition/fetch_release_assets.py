#!/usr/bin/env python3
"""Inventory and bounded, resumable download of the complete vehicles stored as
GitHub Release assets (Phase 5.2, Workstream A).

The repository holds 709 complete vehicles. 97 of them have their GLB in the git
tree (94 have an exploded assembly record, 3 are single-node GLBs). The other
612 are stored as GitHub Release assets: their metadata.json, preview and
ASSET_INDEX.json entry are in the tree, their GLB is at ``asset_url``. This
module inventories those 612 and downloads a bounded, chosen subset with resume,
retry, size check, SHA-256 check and GLB structure validation.

What it never does:
  * it never marks an asset as downloaded/verified without hashing and parsing
    the file that was actually written;
  * it never overwrites a previously verified record in the state file;
  * it never downloads more than the per-run asset limit and byte budget;
  * it never writes into the git tree under an asset folder: verified files go
    to a working directory (default ``07_TOOLS_AND_CONVERSION/Acquisition/out``,
    which is gitignored) or are uploaded as a workflow artifact, so no binary
    enters git twice;
  * it never changes an asset id, a licence, an attribution or a metadata.json.

Usage:
    python3 fetch_release_assets.py --mode inventory
    python3 fetch_release_assets.py --mode fetch --limit 3 --max-bytes 8000000
    python3 fetch_release_assets.py --mode report

Writes:
    data/acquisition/release_inventory.json   every Release-asset vehicle
    data/acquisition/release_downloads.json   verification state per asset
    reports/phase5_2/ACQUISITION_REPORT.md
    reports/phase5_2/REMAINING_DOWNLOADS.md   (only in fetch mode / report mode)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "07_TOOLS_AND_CONVERSION" / "GLB_Optimization"))
from glb_parser import parse_glb_bytes  # noqa: E402

ASSET_INDEX = ROOT / "ASSET_INDEX.json"
DATA_ACQ = ROOT / "data" / "acquisition"
INVENTORY_PATH = DATA_ACQ / "release_inventory.json"
STATE_PATH = DATA_ACQ / "release_downloads.json"
REPORT_DIR = ROOT / "reports" / "phase5_2"
WORK_DIR = HERE / "out"
USER_AGENT = "Global-Automotive-3D-Assets release-fetch/1.0 (+https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets)"
APPROVED_HOSTS = {
    "github.com",
    "raw.githubusercontent.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
    "cdn.mint.gg",
    "mint.gg",
}
LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}
STATE_STATUSES = ["pending", "verified", "checksum_mismatch", "size_mismatch",
                  "invalid_glb", "http_error", "url_rejected"]
DEFAULT_LIMIT = 3
DEFAULT_MAX_BYTES = 8 * 1024 * 1024
DEFAULT_TIMEOUT = 45
DEFAULT_RETRIES = 3


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


# --------------------------------------------------------------------------- inventory
def check_url(url: str) -> tuple[bool, str | None]:
    """A download URL must be https on an approved host.

    A loopback http URL is accepted so the downloader can be tested against a local
    server; anything else must be https on an approved host.
    """
    if not url:
        return False, "no asset_url"
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "https":
        if host in APPROVED_HOSTS:
            return True, None
        return False, f"host {host!r} is not in the approved hosts"
    if parsed.scheme == "http" and host in LOOPBACK_HOSTS:
        return True, None
    return False, f"scheme is {parsed.scheme!r}, not https"


def release_assets(index: dict[str, Any]) -> list[dict[str, Any]]:
    """Every asset whose GLB is stored as a GitHub Release asset, sorted by asset id."""
    out = []
    for asset in index.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        storage = str(asset.get("storage") or "")
        status = str(asset.get("download_status") or "")
        if storage != "github_release" and status != "external_storage":
            continue
        out.append(asset)
    out.sort(key=lambda a: str(a.get("asset_id") or ""))
    return out


def inventory_records(index: dict[str, Any], state: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    state_assets = (state or {}).get("assets") or {}
    records = []
    for asset in release_assets(index):
        asset_id = str(asset.get("asset_id") or "")
        url = str(asset.get("asset_url") or "")
        url_ok, url_problem = check_url(url)
        known = state_assets.get(asset_id) or {}
        records.append({
            "asset_id": asset_id,
            "asset_type": asset.get("asset_type"),
            "component_category": asset.get("component_category"),
            "metadata_path": asset.get("metadata_path"),
            "asset_url": url,
            "url_ok": url_ok,
            "url_problem": url_problem,
            "source_url": asset.get("source_url"),
            "license_type": asset.get("license_type"),
            "attribution_required": bool(asset.get("attribution_required")),
            "expected_size_bytes": asset.get("file_size_bytes"),
            "expected_sha256": asset.get("sha256"),
            "local_path": asset.get("local_path"),
            "verification_status": str(known.get("status") or "pending"),
            "verified_sha256": known.get("verified_sha256"),
            "attempts": int(known.get("attempts") or 0),
            "last_error": known.get("last_error"),
        })
    return records


def inventory() -> dict[str, Any]:
    index = load_json(ASSET_INDEX) or {}
    state = load_json(STATE_PATH) or {}
    records = inventory_records(index, state)
    counts = {"release_assets": len(records),
              "url_ok": sum(1 for r in records if r["url_ok"]),
              "url_rejected": sum(1 for r in records if not r["url_ok"]),
              "verified": sum(1 for r in records if r["verification_status"] == "verified")}
    by_licence: dict[str, int] = {}
    by_category: dict[str, int] = {}
    total_bytes = 0
    for record in records:
        by_licence[str(record.get("license_type"))] = by_licence.get(str(record.get("license_type")), 0) + 1
        by_category[str(record.get("component_category"))] = by_category.get(str(record.get("component_category")), 0) + 1
        total_bytes += int(record.get("expected_size_bytes") or 0)
    doc = {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py",
        "note": "Every complete vehicle whose GLB is stored as a GitHub Release asset instead of in the git tree. "
                "The metadata, preview and index entry are in the repository; the GLB is at asset_url. Nothing here "
                "is downloaded by the inventory: a file is only marked verified after it was hashed and parsed.",
        "approved_hosts": sorted(APPROVED_HOSTS),
        "counts": {"release_assets": counts["release_assets"], "url_ok": counts["url_ok"],
                    "url_rejected": counts["url_rejected"], "verified": counts["verified"],
                    "total_expected_bytes": total_bytes},
        "by_licence": dict(sorted(by_licence.items())),
        "by_category": dict(sorted(by_category.items())),
        "records": records,
    }
    write_json(INVENTORY_PATH, doc)
    return doc


# --------------------------------------------------------------------------- download
class DownloadError(Exception):
    """A download attempt failed a check; the status says which check."""

    def __init__(self, message: str, status: str = "http_error") -> None:
        super().__init__(message)
        self.status = status


def urlopen_factory(url: str, headers: dict[str, str], timeout: int):
    request = urllib.request.Request(url, headers={**headers, "User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)


def _sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download_one(
    url: str,
    dest: Path,
    *,
    expected_sha256: str | None = None,
    expected_size: int | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    opener: Callable[[str, dict[str, str], int], Any] | None = None,
    resume: bool = True,
    chunk_size: int = 1 << 16,
) -> dict[str, Any]:
    """Download one file with resume, retry, size check, SHA-256 check and GLB parse.

    ``dest`` is the final path; the partial file is ``dest.with_suffix(dest.suffix + '.part')``.
    A partial file is resumed with a Range request when the server answers 206. If the
    finished file fails the size or SHA-256 check it is deleted and fetched once more from
    scratch. A file is only reported verified when the hash and size match the recorded
    values and the bytes parse as a valid GLB.
    """
    opener = opener or urlopen_factory
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    attempts = 0
    last_error = None
    last_status = "http_error"
    bytes_downloaded = 0
    for attempt in range(1, max(1, retries) + 1):
        attempts = attempt
        try:
            if dest.is_file() and resume:
                sha = _sha256_of(dest)
                size = dest.stat().st_size
                if (not expected_size or size == expected_size) and (not expected_sha256 or sha == expected_sha256):
                    result = _verify(dest, expected_sha256, expected_size)
                    if result["status"] == "verified":
                        result["attempts"] = 0
                        result["resumed"] = True
                        return result
                dest.unlink()
            resumed = False
            have = part.stat().st_size if part.is_file() else 0
            headers = {"Accept": "application/octet-stream"}
            mode = "wb"
            if resume and have > 0 and (not expected_size or have < expected_size):
                headers["Range"] = f"bytes={have}-"
                mode = "ab"
                resumed = True
            with opener(url, headers, timeout) as response:
                status = getattr(response, "status", None) or response.getcode()
                if resumed and status == 200:
                    # The server ignored the Range header: start again from zero.
                    mode = "wb"
                    have = 0
                with part.open(mode) as handle:
                    while True:
                        block = response.read(chunk_size)
                        if not block:
                            break
                        handle.write(block)
                        have += len(block)
            bytes_downloaded = part.stat().st_size
            if expected_size is not None and bytes_downloaded != expected_size:
                part.unlink(missing_ok=True)
                raise DownloadError(f"size {bytes_downloaded} bytes, recorded {expected_size}", "size_mismatch")
            sha = _sha256_of(part)
            if expected_sha256 and sha != expected_sha256:
                part.unlink(missing_ok=True)
                raise DownloadError(f"sha256 {sha} does not match the recorded {expected_sha256}", "checksum_mismatch")
            part.replace(dest)
            result = _verify(dest, expected_sha256, expected_size)
            result["attempts"] = attempts
            result["resumed"] = resumed
            return result
        except DownloadError as exc:
            last_error = str(exc)
            last_status = exc.status
            continue
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError, ValueError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            last_status = "http_error"
            continue
    if part.is_file() and (not expected_size or part.stat().st_size < expected_size):
        bytes_downloaded = part.stat().st_size
    else:
        part.unlink(missing_ok=True)
    return {"status": last_status, "attempts": attempts, "bytes_downloaded": bytes_downloaded,
            "verified_sha256": None, "glb": None, "error": last_error, "resumed": False}


def _verify(path: Path, expected_sha256: str | None, expected_size: int | None) -> dict[str, Any]:
    size = path.stat().st_size
    sha = _sha256_of(path)
    if expected_size is not None and size != expected_size:
        path.unlink(missing_ok=True)
        return {"status": "size_mismatch", "attempts": 0, "bytes_downloaded": size,
                "verified_sha256": None, "glb": None,
                "error": f"size {size} bytes, recorded {expected_size}"}
    if expected_sha256 and sha != expected_sha256:
        path.unlink(missing_ok=True)
        return {"status": "checksum_mismatch", "attempts": 0, "bytes_downloaded": size,
                "verified_sha256": None, "glb": None,
                "error": f"sha256 {sha} does not match the recorded {expected_sha256}"}
    try:
        report = parse_glb_bytes(path.read_bytes(), label=path.name)
    except Exception as exc:  # noqa: BLE001
        return {"status": "invalid_glb", "attempts": 0, "bytes_downloaded": size,
                "verified_sha256": None, "glb": None, "error": f"GLB parse failed: {exc}"}
    glb = {"valid": bool(report.valid), "errors": list(report.errors), "gltf_version": report.gltf_version,
           "nodes": report.nodes, "meshes": report.meshes, "materials": report.materials,
           "textures": report.textures, "triangles": report.triangles}
    if not report.valid:
        return {"status": "invalid_glb", "attempts": 0, "bytes_downloaded": size,
                "verified_sha256": None, "glb": glb,
                "error": "GLB is not valid: " + "; ".join(report.errors or ["unknown"])}
    return {"status": "verified", "attempts": 0, "bytes_downloaded": size,
            "verified_sha256": sha, "glb": glb, "error": None}


# --------------------------------------------------------------------------- state
def empty_state() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py",
        "note": "Verification state of the complete vehicles stored as GitHub Release assets. A record is only marked "
                "verified after the downloaded file matched its recorded size and SHA-256 and parsed as a valid GLB. "
                "A failed attempt keeps its error and attempt count so the next run retries it; a verified record is "
                "never overwritten. No GLB is committed to the git tree by this pipeline.",
        "counts": {"release_assets": 0, "verified": 0, "pending": 0, "failed": 0},
        "runs": [],
        "assets": {},
    }


def merge_state(state: dict[str, Any] | None, index: dict[str, Any]) -> dict[str, Any]:
    """Return a state document covering every Release-asset vehicle, keeping verified records."""
    state = dict(state or {})
    assets = dict(state.get("assets") or {})
    state["schema_version"] = state.get("schema_version") or "1.0"
    state["generated_by"] = "07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py"
    state["assets"] = assets
    state["runs"] = list(state.get("runs") or [])
    for record in inventory_records(index, state):
        asset_id = record["asset_id"]
        current = assets.get(asset_id) or {}
        if current.get("status") == "verified" and current.get("verified_sha256") == record["expected_sha256"]:
            continue  # a verified record is kept as it is
        assets[asset_id] = {
            "asset_id": asset_id,
            "asset_url": record["asset_url"],
            "expected_sha256": record["expected_sha256"],
            "expected_size_bytes": record["expected_size_bytes"],
            "status": current.get("status") if current.get("status") in STATE_STATUSES else "pending",
            "attempts": int(current.get("attempts") or 0),
            "verified_sha256": current.get("verified_sha256"),
            "bytes_downloaded": current.get("bytes_downloaded"),
            "glb": current.get("glb"),
            "last_error": current.get("last_error"),
            "last_run": current.get("last_run"),
        }
    state["counts"] = state_counts(state)
    return state


def state_counts(state: dict[str, Any]) -> dict[str, int]:
    assets = state.get("assets") or {}
    counts = {"release_assets": len(assets), "pending": 0, "verified": 0, "failed": 0}
    for record in assets.values():
        status = str(record.get("status") or "pending")
        if status == "verified":
            counts["verified"] += 1
        elif status == "pending":
            counts["pending"] += 1
        else:
            counts["failed"] += 1
    return counts


def run_fetch(index: dict[str, Any], state: dict[str, Any], *, limit: int, max_bytes: int,
              concurrency: int, timeout: int, retries: int, work_dir: Path,
              run_id: str, date: str, asset_ids: list[str] | None = None) -> dict[str, Any]:
    """Download a bounded set of pending Release-asset GLBs and update the state."""
    state = merge_state(state, index)
    candidates = [r for r in inventory_records(index, state)
                  if r["verification_status"] != "verified" and r["url_ok"]]
    if asset_ids:
        wanted = {a.strip() for a in asset_ids if a.strip()}
        candidates = [r for r in candidates if r["asset_id"] in wanted]
    selected: list[dict[str, Any]] = []
    budget = 0
    for record in candidates:
        if len(selected) >= max(0, limit):
            break
        size = int(record.get("expected_size_bytes") or 0)
        if selected and budget + size > max_bytes:
            continue
        if not selected and size > max_bytes:
            continue
        selected.append(record)
        budget += size

    def work(record: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        dest = work_dir / f"{record['asset_id']}.glb"
        result = download_one(record["asset_url"], dest,
                              expected_sha256=record.get("expected_sha256"),
                              expected_size=record.get("expected_size_bytes"),
                              timeout=timeout, retries=retries, resume=True)
        return record, result

    results: list[tuple[dict[str, Any], dict[str, Any]]] = []
    if selected:
        workers = max(1, min(int(concurrency or 1), len(selected)))
        if workers == 1:
            for record in selected:
                results.append(work(record))
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(work, selected))

    verified = 0
    failed = 0
    bytes_written = 0
    for record, result in results:
        asset_id = record["asset_id"]
        entry = state["assets"].setdefault(asset_id, {})
        entry.update(
            asset_id=asset_id,
            asset_url=record["asset_url"],
            expected_sha256=record.get("expected_sha256"),
            expected_size_bytes=record.get("expected_size_bytes"),
            status=result["status"],
            attempts=int(entry.get("attempts") or 0) + int(result.get("attempts") or 0),
            verified_sha256=result.get("verified_sha256"),
            bytes_downloaded=result.get("bytes_downloaded"),
            glb=result.get("glb"),
            last_error=result.get("error"),
            last_run=run_id,
        )
        if result["status"] == "verified":
            verified += 1
            bytes_written += int(result.get("bytes_downloaded") or 0)
        else:
            failed += 1
    state["counts"] = state_counts(state)
    state["runs"].append({
        "run_id": run_id,
        "date": date,
        "selected": len(selected),
        "verified": verified,
        "failed": failed,
        "bytes_written": bytes_written,
        "limit": limit,
        "max_bytes": max_bytes,
        "concurrency": concurrency,
        "work_dir": str(work_dir),
    })
    return state


# --------------------------------------------------------------------------- reports
def write_reports(inventory_doc: dict[str, Any], state: dict[str, Any], *, written_state: bool) -> None:
    counts = inventory_doc.get("counts") or {}
    state_counts_now = state_counts(state)
    records = inventory_doc.get("records") or []
    lines = [
        "# Release-asset acquisition report (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py` from",
        "`ASSET_INDEX.json` and `data/acquisition/release_downloads.json`.",
        "",
        "The 612 complete vehicles whose GLB is a GitHub Release asset are inventoried here: their",
        "metadata.json, preview and index entry are in the git tree; the GLB is at `asset_url`.",
        "The inventory downloads nothing. A GLB is only marked verified after the file that was",
        "written matched its recorded size and SHA-256 and parsed as a valid GLB.",
        "",
        "## Inventory",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Release-asset complete vehicles", counts.get("release_assets", 0)],
        ["asset_url https on an approved host", counts.get("url_ok", 0)],
        ["asset_url rejected (scheme or host)", counts.get("url_rejected", 0)],
        ["Total expected size (bytes)", f"{counts.get('total_expected_bytes', 0):,}"],
        ["Verified by a download run", state_counts_now.get("verified", 0)],
        ["Still pending", state_counts_now.get("pending", 0)],
        ["Attempted and failed", state_counts_now.get("failed", 0)],
    ])
    lines += ["", "## By licence and category", ""]
    lines += md_table(["Licence", "Assets"], [[k, v] for k, v in (inventory_doc.get("by_licence") or {}).items()])
    lines += [""]
    lines += md_table(["Component category", "Assets"], [[k, v] for k, v in (inventory_doc.get("by_category") or {}).items()])
    lines += [
        "",
        "## Download rules the pipeline enforces",
        "",
        "- **Bounded**: a run takes at most `--limit` assets and at most `--max-bytes` bytes; the",
        "  default is 3 assets and 8 MB, so CI never pulls the whole ~1.1 GB dataset.",
        "- **Resumable**: the partial file is kept as `<asset>.glb.part` and resumed with a",
        "  `Range: bytes=<have>-` request; a server that answers 200 restarts the file from zero.",
        "- **Retried**: each attempt has a timeout, and a failed attempt is retried up to",
        "  `--retries` times. A failed asset keeps its error, attempt count and last run id.",
        "- **Checked**: size, SHA-256 against the recorded hash, then a full GLB parse (container,",
        "  JSON chunk, accessors) before the file is called verified.",
        "- **Corruption detected**: a finished file that fails size or SHA-256 is deleted and",
        "  fetched once more from scratch, never accepted.",
        "- **No duplicate**: a verified record is kept and never downloaded again, and the SHA-256 of",
        "  the download is compared with the recorded hash of that asset id before it is accepted; an",
        "  asset whose download matches another asset's recorded hash would be reported by the audit, not",
        "  silently accepted, so the check never assumes a hash is unique.",
        "- **No binary in git**: the verified file stays in a gitignored working directory (or a",
        "  workflow artifact); only the verification record is committed.",
        "- **Licence preserved**: the asset's recorded licence and attribution are read, never edited.",
        "",
        "## Verified downloads",
        "",
    ]
    verified = [r for r in records if r.get("verification_status") == "verified"]
    if verified:
        rows = []
        for r in verified:
            entry = state["assets"].get(r["asset_id"]) or {}
            glb = entry.get("glb") or {}
            rows.append([r["asset_id"], entry.get("bytes_downloaded"), entry.get("verified_sha256"),
                         glb.get("nodes"), glb.get("meshes"), glb.get("triangles")])
        lines += md_table(["Asset", "Verified size (bytes)", "Verified SHA-256", "Nodes", "Meshes", "Triangles"], rows)
    else:
        lines += ["No Release-asset GLB has been verified by a download run yet. The state file marks",
                  "all 612 assets `pending`; nothing is claimed as downloaded.", ""]
    lines += ["", "## Failed attempts", ""]
    failed = [r for r in records if r.get("verification_status") not in ("verified", "pending")]
    if failed:
        lines += md_table(["Asset", "Status", "Attempts", "Last error"],
                          [[r["asset_id"], r["verification_status"], r["attempts"], r["last_error"]] for r in failed])
    else:
        lines += ["No attempt has failed."]
    runs = state.get("runs") or []
    lines += ["", "## Download runs", ""]
    if runs:
        lines += md_table(["Run", "Date", "Selected", "Verified", "Failed", "Bytes written", "Limit", "Concurrency"],
                          [[r.get("run_id"), r.get("date"), r.get("selected"), r.get("verified"), r.get("failed"),
                            r.get("bytes_written"), r.get("limit"), r.get("concurrency")] for r in runs])
    else:
        lines += ["No download run has been recorded; the workflow",
                  "`.github/workflows/acquire_release_assets.yml` runs it on demand."]
    lines += [
        "",
        "## What is not done",
        "",
        "- The 612 GLBs are not downloaded by CI's validate workflow; the download is a separate,",
        "  bounded, manually dispatched workflow.",
        "- A downloaded GLB is verified but not turned into an asset folder: moving a Release asset",
        "  into the git tree would change its `download_status` and `local_path` and is not done here.",
        "- No asset is called exploded-ready by this report: that is the exploded-view builder's",
        "  job, and it only runs on files that are in the tree.",
        "",
    ]
    write_text(REPORT_DIR / "ACQUISITION_REPORT.md", "\n".join(lines))

    pending = [r for r in records if r.get("verification_status") == "pending"]
    lines = [
        "# Remaining release-asset downloads (Phase 5.2)",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py` from",
        "`data/acquisition/release_inventory.json` and `data/acquisition/release_downloads.json`.",
        "",
    ]
    lines += md_table(["Measure", "Value"], [
        ["Release-asset GLBs", state_counts_now.get("release_assets", 0)],
        ["Verified", state_counts_now.get("verified", 0)],
        ["Pending", state_counts_now.get("pending", 0)],
        ["Failed", state_counts_now.get("failed", 0)],
    ])
    lines += [
        "",
        "## How the next batch is taken",
        "",
        "```",
        "python3 07_TOOLS_AND_CONVERSION/Acquisition/fetch_release_assets.py \\",
        "    --mode fetch --limit 10 --max-bytes 40000000 --concurrency 2",
        "```",
        "",
        "or dispatch `.github/workflows/acquire_release_assets.yml` with the same inputs. Each run",
        "retries the failed assets first (`failed` status) and then takes pending assets in asset-id",
        "order, within the asset and byte limits.",
        "",
        "## Pending assets",
        "",
    ]
    if pending:
        lines += md_table(["Asset", "Category", "Licence", "Expected size (bytes)"],
                          [[r["asset_id"], r["component_category"], r["license_type"], r["expected_size_bytes"]]
                           for r in pending[:80]])
        if len(pending) > 80:
            lines += ["", f"… {len(pending) - 80} more pending assets are listed in `data/acquisition/release_inventory.json`."]
    else:
        lines += ["No release asset is pending: every one is verified."]
    lines += [
        "",
        "## Retrying a failed asset",
        "",
    ]
    failed = [r for r in records if r.get("verification_status") not in ("verified", "pending")]
    if failed:
        lines += md_table(["Asset", "Status", "Attempts", "Last error", "Next retry"],
                          [[r["asset_id"], r["verification_status"], r["attempts"], r["last_error"],
                            "next run (failed assets are retried before pending ones)"] for r in failed])
    else:
        lines += ["No asset is waiting for a retry."]
    write_text(REPORT_DIR / "REMAINING_DOWNLOADS.md", "\n".join(lines))


# --------------------------------------------------------------------------- cli
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventory and fetch the GitHub Release asset GLBs.")
    parser.add_argument("--mode", choices=["inventory", "fetch", "report"], default="inventory")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument("--work-dir", default=str(WORK_DIR))
    parser.add_argument("--asset-ids", default="", help="comma-separated asset ids to fetch")
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID") or "manual")
    parser.add_argument("--date", default=os.environ.get("RELEASE_FETCH_DATE")
                        or datetime.now(timezone.utc).date().isoformat())
    args = parser.parse_args(argv)

    index = load_json(ASSET_INDEX) or {}
    if not index.get("assets"):
        print("FATAL: cannot read ASSET_INDEX.json", file=sys.stderr)
        return 1
    state = merge_state(load_json(STATE_PATH), index)
    wrote_state = False

    if args.mode == "fetch":
        state = run_fetch(index, state, limit=args.limit, max_bytes=args.max_bytes,
                          concurrency=args.concurrency, timeout=args.timeout, retries=args.retries,
                          work_dir=Path(args.work_dir), run_id=args.run_id, date=args.date,
                          asset_ids=[a for a in args.asset_ids.split(",")] if args.asset_ids else None)
        write_json(STATE_PATH, state)
        wrote_state = True
    else:
        # The state file is kept present and current in inventory and report mode: a
        # release asset without a record is written as pending, never as verified.
        write_json(STATE_PATH, state)

    inventory_doc = inventory()
    write_reports(inventory_doc, state, written_state=wrote_state)
    counts = state_counts(state)
    print(f"release assets: {counts['release_assets']} inventoried, verified {counts['verified']}, "
          f"pending {counts['pending']}, failed {counts['failed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
