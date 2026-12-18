#!/usr/bin/env python3
"""OBD Automotive Audio — Phase 1 acquisition pipeline (standard library only).

Discovers, downloads, verifies and indexes REAL automotive audio recordings
from openly licensed public sources:

  * Internet Archive audio items (licenseurl CC0 / CC BY / Public Domain mark)
  * Wikimedia Commons audio files (LicenseShortName CC0 / CC BY / Public domain)
  * Hugging Face datasets (licence tag cc0-1.0 / cc-by-4.0, audio modality only)
  * GitHub repositories (repository licence cc0-1.0 only)
  * Freesound (API v2 needs a token; the HQ preview MP3s are openly served)
  * BBC Sound Effects (term-limited licence: recorded, not acquired)

Rules:
  * a file is stored only after its bytes were downloaded and parsed by
    tools/audio_probe.py; a file that does not parse is rejected, not stored;
  * every stored recording keeps its original bytes and its SHA-256;
  * a recording is only accepted from a source that states a redistribution
    permitting licence (CC0 1.0, CC BY any version, CC BY-SA, Public Domain);
  * a fault label is never inferred from a file name alone: the source's own
    text is classified into confirmed_fault / suspected_fault /
    normal_operation / synthetic_sound / unknown and the evidence is recorded;
  * existing recordings are never overwritten and duplicate SHA-256 is refused;
  * the pipeline is bounded (MAX_FILES / MAX_TOTAL / MAX_FILE) and incremental.

Usage:
    python3 audio_acquire.py [--check] [--max-files 40] [--no-preview]
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
AUDIO_ROOT = HERE.parent
REPO_ROOT = AUDIO_ROOT.parent
sys.path.insert(0, str(HERE))
from audio_probe import AUDIO_EXTENSIONS, probe_file  # noqa: E402

USER_AGENT = "OBD-Automotive-Audio/1.0 (dataset acquisition; https://github.com/elikhademi68-sketch)"
RETRY_EVENTS: list[dict[str, Any]] = []
MAX_FILE_BYTES = 6_000_000
MAX_TOTAL_BYTES = 90_000_000
PREVIEW_LIMIT = 60

QUERIES: list[tuple[str, str]] = [
    ("engine idle", "normal_engine_idle"),
    ("car engine idling", "normal_engine_idle"),
    ("engine knocking", "engine_knocking"),
    ("engine misfire", "engine_misfire"),
    ("valve train noise", "valvetrain_noise"),
    ("timing chain noise", "timing_chain_noise"),
    ("bearing noise", "bearing_noise"),
    ("starter motor", "starter_motor"),
    ("alternator", "alternator"),
    ("fuel pump", "fuel_pump"),
    ("fuel injector", "fuel_injector"),
    ("turbocharger", "turbocharger"),
    ("exhaust leak", "exhaust_leak"),
    ("transmission noise", "transmission_noise"),
    ("brake squeal", "brake_squeal"),
    ("wheel bearing", "wheel_bearing"),
    ("suspension knock", "suspension_knock"),
    ("electric car motor sound", "hybrid_ev_motor"),
]

FAULT_PATTERNS: list[tuple[str, list[str]]] = [
    ("wheel_bearing", ["wheel bearing", "wheel hub bearing"]),
    ("engine_knocking", ["knock", "knocking", "rod knock"]),
    ("engine_misfire", ["misfire", "misfiring"]),
    ("valvetrain_noise", ["valve train", "valvetrain", "tappet", "lifter", "valve noise", "ticking valve"]),
    ("timing_chain_noise", ["timing chain", "timing belt"]),
    ("bearing_noise", ["bearing noise", "noisy bearing", "bearing whine", "bearing"]),
    ("brake_squeal", ["brake squeal", "squeaky brake", "squealing brake", "squealing brakes", "brake squeak"]),
    ("exhaust_leak", ["exhaust leak", "leaking exhaust", "exhaust blowing"]),
    ("transmission_noise", ["transmission noise", "gearbox noise", "transmission whine", "gearbox whine"]),
    ("suspension_knock", ["suspension knock", "suspension rattle"]),
]
FAULT_CATEGORIES = {name for name, _ in FAULT_PATTERNS}
COMPONENT_PATTERNS: list[tuple[str, list[str]]] = [
    ("starter_motor", ["starter motor", "starter"]),
    ("alternator", ["alternator"]),
    ("fuel_pump", ["fuel pump"]),
    ("fuel_injector", ["fuel injector", "injector"]),
    ("turbocharger", ["turbocharger", "turbo"]),
    ("transmission_operation", ["transmission", "gearbox", "gear shift", "gear"]),
    ("exhaust_sound", ["exhaust"]),
    ("brake_operation", ["brake"]),
    ("normal_engine_idle", ["idle", "idling", "tickover", "stationary"]),
    ("engine_start", ["start", "startup", "ignition"]),
    ("engine_revving", ["rev", "revving", "accelerat", "throttle", "launch"]),
]
HYBRID_PATTERNS = ["electric car", "electric vehicle", "hybrid", "electric motor", " ev", "ev ", "tesla"]
NORMAL_CATEGORIES = {name for name, _ in COMPONENT_PATTERNS} | {"hybrid_ev_motor"}
AUTOMOTIVE_RE = re.compile(
    r"car|cars|vehicle|engine|truck|bus|van|motorcycle|motorbike|diesel|petrol|gasoline|brake|tyre|tire|"
    r"transmission|gearbox|exhaust|clutch|gear|turbo|injector|alternator|starter|suspension|bearing|axle|"
    r"drivetrain|automobile|suv|pickup|hybrid|motoring|road|traffic|skid|ambulance",
    re.I,
)
SYMPTOM_RE = re.compile(r"noise|rattle|whine|grind|fail|fault|broken|leak|bad ", re.I)


def is_automotive(text: str) -> bool:
    """A recording is automotive only when the source's own text says so."""
    return bool(AUTOMOTIVE_RE.search(text or ""))

LICENCE_MAP = [
    (re.compile(r"publicdomain/zero|creativecommons\.org/zero|\bcc0\b|cc-zero", re.I), "CC0-1.0"),
    (re.compile(r"publicdomain/mark|public domain|\bpd\b", re.I), "Public-Domain"),
    (re.compile(r"licenses/by-sa/", re.I), "CC-BY-SA-4.0"),
    (re.compile(r"licenses/by/|\bcc[ -]?by\b(?![- ]?nc)", re.I), "CC-BY-4.0"),
]
ALLOWED_LICENCES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "Public-Domain", "CC-BY-3.0", "CC-BY-2.5", "CC-BY-2.0", "CC-BY-1.0"}
LEGACY_CATEGORY = {
    "01_ENGINE_NORMAL": ("normal_engine_operation", "normal_operation"),
    "02_ENGINE_FAILURES": ("engine_start_fault", "suspected_fault"),
    "04_TRANSMISSION": ("transmission_noise", "normal_operation"),
    "06_BRAKES": ("brake_squeal", "suspected_fault"),
    "09_EXHAUST": ("exhaust_sound", "normal_operation"),
    "12_TIRES_WHEELS": ("tire_squeal", "normal_operation"),
    "13_BODY_INTERIOR": ("body_door_sound", "normal_operation"),
    "14_WARNING_ALERTS": ("warning_alert_sound", "normal_operation"),
    "16_ENVIRONMENTAL": ("traffic_ambience", "normal_operation"),
}


# ----------------------------------------------------------------------------- utils
def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url: str, max_bytes: int = 8_000_000, timeout: int = 45, retries: int = 2) -> tuple[int, dict, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    last: Exception | None = None
    timeout = int(os.environ.get("AUDIO_HTTP_TIMEOUT", timeout))
    retries = max(retries, 4)
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                body = response.read(max_bytes + 1) if max_bytes else response.read()
                return status, dict(response.headers), body
        except urllib.error.HTTPError as exc:
            headers_out = dict(exc.headers or {})
            if exc.code in (429, 500, 502, 503, 504):
                wait = None
                raw_wait = str((exc.headers or {}).get("Retry-After") or "").strip()
                if raw_wait.isdigit():
                    wait = float(min(int(raw_wait), 30))
                if wait is None:
                    wait = float(min(2.0 ** attempt, 16.0))
                RETRY_EVENTS.append({"url": url, "status": exc.code, "attempt": attempt + 1,
                                      "wait_s": wait, "retry_after": raw_wait or None})
                if attempt < retries:
                    time.sleep(wait)
                    continue
            return exc.code, headers_out, b""
        except Exception as exc:  # noqa: BLE001
            last = exc
            if attempt < retries:
                time.sleep(float(min(1.5 * (attempt + 1), 16.0)))
    return 0, {}, b""


def fetch_json(url: str, max_bytes: int = 4_000_000) -> Any:
    status, _, body = fetch(url, max_bytes=max_bytes)
    if status != 200 or not body:
        raise RuntimeError(f"HTTP {status} from {url}")
    return json.loads(body.decode("utf-8"))


def strip_html(text: Any) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))).strip()


def slug(text: str, limit: int = 60) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return (cleaned or "recording")[:limit].strip("-")


def normalise_licence(value: str | None) -> str | None:
    if not value:
        return None
    for pattern, name in LICENCE_MAP:
        if pattern.search(value):
            return name
    return None


def classify(text: str) -> tuple[str, str, str]:
    """Return (category, label, label_evidence) from the source's own text only."""
    low = re.sub(r"\s+", " ", (text or "").lower())
    if re.search(r"synthe|midi|computer-generated|computer generated|ai-generated|ai generated", low):
        return "synthetic_sound", "synthetic_sound", "the source text says the sound is generated/synthetic"
    category = None
    for name, words in FAULT_PATTERNS:
        if any(word in low for word in words):
            category = name
            break
    if category is None and any(word in low for word in HYBRID_PATTERNS):
        category = "hybrid_ev_motor"
    if category is None:
        for name, words in COMPONENT_PATTERNS:
            if any(word in low for word in words):
                category = name
                break
    category = category or "other_automotive_sound"
    if re.search(r"\b(confirmed|diagnosed)\b", low):
        return category, "confirmed_fault", "the source text states the fault was confirmed/diagnosed"
    if category in FAULT_CATEGORIES:
        return category, "suspected_fault", "the source text names the symptom; no diagnostic confirmation is stated"
    if SYMPTOM_RE.search(low):
        return category, "suspected_fault", "the source text names a noise/fault symptom for this component"
    if category in NORMAL_CATEGORIES:
        return category, "normal_operation", "the source text describes normal operation of a vehicle or a component"
    return category, "unknown", "the source text names no condition"


def candidate(source: str, short: str, text: str, **fields: Any) -> dict[str, Any]:
    item = {
        "source": source,
        "source_id": "",
        "recording_id": "",
        "title": "",
        "creator": None,
        "source_url": "",
        "download_url": "",
        "licence": None,
        "licence_url": None,
        "licence_evidence": "",
        "size_bytes": None,
        "filename": "",
        "text": "",
        "query_category": None,
        "extra": {},
    }
    item.update(fields)
    item["text"] = text
    item["short"] = short
    return item


# ----------------------------------------------------------------------------- discovery
def discover_archive() -> tuple[list[dict], dict]:
    ledger: dict[str, Any] = {"source": "internet_archive", "method": "advancedsearch + metadata API",
                              "queries": [], "errors": [], "restrictions": "none for public items; licence must be CC0/CC BY/Public Domain"}
    out: list[dict] = []
    for query, intended in QUERIES:
        entry = {"query": query, "intended_category": intended, "results": 0, "accessible": 0, "downloadable": 0}
        url = ("https://archive.org/advancedsearch.php?q="
               + urllib.parse.quote(f'("{query}") AND mediatype:audio AND licenseurl:*creativecommons*')
               + "&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=licenseurl&rows=6&output=json")
        try:
            doc = fetch_json(url, 1_000_000)
            docs = (doc.get("response") or {}).get("docs") or []
        except Exception as exc:  # noqa: BLE001
            ledger["errors"].append(f"{query}: {exc}")
            ledger["queries"].append(entry)
            continue
        entry["results"] = len(docs)
        for row in docs:
            identifier = str(row.get("identifier") or "")
            if not identifier:
                continue
            entry["accessible"] += 1
            if len(out) >= 24:
                continue
            try:
                meta = fetch_json(f"https://archive.org/metadata/{urllib.parse.quote(identifier)}", 2_000_000)
            except Exception:  # noqa: BLE001
                continue
            info = meta.get("metadata") or {}
            licence_raw = str(info.get("licenseurl") or row.get("licenseurl") or "")
            licence = normalise_licence(licence_raw)
            if licence not in ALLOWED_LICENCES:
                continue
            title = strip_html(info.get("title") or row.get("title") or identifier)
            creator = strip_html(info.get("creator") or "") or None
            files = [f for f in (meta.get("files") or []) if isinstance(f, dict)]
            pick = None
            for f in files:
                name = str(f.get("name") or "")
                fmt = str(f.get("format") or "")
                suffix = Path(name).suffix.lower()
                if suffix not in {".mp3", ".wav", ".flac", ".ogg"}:
                    continue
                try:
                    size = int(f.get("size") or 0)
                except ValueError:
                    size = 0
                if size <= 0 or size > MAX_FILE_BYTES:
                    continue
                score = 0 if suffix == ".mp3" else 1 if suffix == ".wav" else 2
                if pick is None or score < pick[0]:
                    pick = (score, f, size)
            if not pick:
                continue
            _s, chosen, size = pick
            entry["downloadable"] += 1
            text = f"{title} {chosen.get('name', '')}"
            out.append(candidate(
                "internet_archive", "ia", text,
                source_id=identifier,
                title=title,
                creator=creator,
                source_url=f"https://archive.org/details/{identifier}",
                download_url=f"https://archive.org/download/{urllib.parse.quote(identifier)}/{urllib.parse.quote(str(chosen.get('name')))}",
                licence=licence,
                licence_url=licence_raw,
                licence_evidence=f"archive.org metadata licenseurl ({licence_raw})",
                size_bytes=size,
                filename=str(chosen.get("name") or ""),
                query_category=intended,
                extra={"item_title": title, "file_format": chosen.get("format")},
            ))
        ledger["queries"].append(entry)
    ledger["accessible_recordings"] = sum(q["accessible"] for q in ledger["queries"])
    ledger["downloadable_recordings"] = sum(q["downloadable"] for q in ledger["queries"])
    ledger["licence_available"] = "CC0 1.0, CC BY (2.0-4.0), Public Domain (source licenseurl)"
    return out, ledger


def discover_commons() -> tuple[list[dict], dict]:
    ledger: dict[str, Any] = {"source": "wikimedia_commons", "method": "MediaWiki API (search + imageinfo extmetadata)",
                              "queries": [], "errors": [],
                              "restrictions": "only files whose own LicenseShortName is CC0/CC BY/Public domain are accepted"}
    out: list[dict] = []
    for query, intended in QUERIES:
        entry = {"query": query, "intended_category": intended, "results": 0, "accessible": 0, "downloadable": 0}
        url = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search"
               f"&gsrsearch={urllib.parse.quote('filetype:audio ' + query)}&gsrnamespace=6&gsrlimit=6"
               "&prop=imageinfo&iiprop=url%7Csize%7Cmime%7Cextmetadata")
        try:
            doc = fetch_json(url, 2_000_000)
        except Exception as exc:  # noqa: BLE001
            ledger["errors"].append(f"{query}: {exc}")
            ledger["queries"].append(entry)
            continue
        pages = ((doc.get("query") or {}).get("pages") or {})
        entry["results"] = len(pages)
        for page in pages.values():
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            entry["accessible"] += 1
            meta = info.get("extmetadata") or {}
            licence_name = strip_html((meta.get("LicenseShortName") or {}).get("value"))
            licence_url = strip_html((meta.get("LicenseUrl") or {}).get("value"))
            licence = normalise_licence(licence_name) or normalise_licence(licence_url)
            if licence not in ALLOWED_LICENCES:
                continue
            size = int(info.get("size") or 0)
            if size <= 0 or size > MAX_FILE_BYTES:
                continue
            title = strip_html(page.get("title") or "").replace("File:", "")
            creator = strip_html((meta.get("Artist") or {}).get("value")) or None
            entry["downloadable"] += 1
            out.append(candidate(
                "wikimedia_commons", "wm", title,
                source_id=str(page.get("title") or ""),
                title=title,
                creator=creator,
                source_url="https://commons.wikimedia.org/wiki/" + urllib.parse.quote(str(page.get("title") or "").replace(" ", "_")),
                download_url=str(info.get("url") or ""),
                licence=licence,
                licence_url=licence_url or None,
                licence_evidence=f"Commons extmetadata LicenseShortName={licence_name!r} LicenseUrl={licence_url!r}",
                size_bytes=size,
                filename=Path(str(info.get("url") or "file")).name,
                query_category=intended,
                extra={"mime": info.get("mime")},
            ))
        ledger["queries"].append(entry)
    ledger["accessible_recordings"] = sum(q["accessible"] for q in ledger["queries"])
    ledger["downloadable_recordings"] = sum(q["downloadable"] for q in ledger["queries"])
    ledger["licence_available"] = "CC0, CC BY, Public domain (per-file extmetadata)"
    return out, ledger


def discover_huggingface() -> tuple[list[dict], dict]:
    ledger: dict[str, Any] = {"source": "huggingface_datasets", "method": "datasets search API + tree API",
                              "queries": [], "errors": [],
                              "restrictions": "only datasets tagged audio with a cc0-1.0/cc-by-4.0 licence tag and not gated"}
    out: list[dict] = []
    scanned = 0
    for query, intended in QUERIES[:8]:
        entry = {"query": query, "intended_category": intended, "results": 0, "accessible": 0, "downloadable": 0}
        try:
            rows = fetch_json("https://huggingface.co/api/datasets?" + urllib.parse.urlencode({"search": query, "limit": 6}), 1_000_000)
        except Exception as exc:  # noqa: BLE001
            ledger["errors"].append(f"{query}: {exc}")
            ledger["queries"].append(entry)
            continue
        entry["results"] = len(rows)
        for row in rows:
            if scanned >= 8 or len(out) >= 12:
                break
            tags = [str(t) for t in (row.get("tags") or [])]
            if not any("audio" in t or "speech" in t or "sound" in t for t in tags):
                continue
            licence = None
            for tag in tags:
                if tag in ("license:cc0-1.0", "license:cc-by-4.0", "license:cc-by-sa-4.0"):
                    licence = {"license:cc0-1.0": "CC0-1.0", "license:cc-by-4.0": "CC-BY-4.0",
                               "license:cc-by-sa-4.0": "CC-BY-SA-4.0"}[tag]
            if licence is None or row.get("gated") not in (False, None, "auto"):
                continue
            dataset = str(row.get("id") or "")
            if not dataset:
                continue
            scanned += 1
            entry["accessible"] += 1
            try:
                tree = fetch_json(f"https://huggingface.co/api/datasets/{dataset}/tree/main?recursive=true", 2_000_000)
            except Exception:  # noqa: BLE001
                continue
            taken = 0
            for node in tree if isinstance(tree, list) else []:
                path = str(node.get("path") or "")
                if node.get("type") != "file" or Path(path).suffix.lower() not in {".wav", ".mp3", ".flac", ".ogg"}:
                    continue
                size = int(node.get("size") or 0)
                if size <= 0 or size > MAX_FILE_BYTES or taken >= 3:
                    continue
                taken += 1
                entry["downloadable"] += 1
                name = Path(path).stem
                title = f"{dataset} {path}"
                out.append(candidate(
                    "huggingface_datasets", "hf", title,
                    source_id=f"{dataset}/{path}",
                    title=title,
                    creator=dataset,
                    source_url=f"https://huggingface.co/datasets/{dataset}/blob/main/{urllib.parse.quote(path)}",
                    download_url=f"https://huggingface.co/datasets/{dataset}/resolve/main/{urllib.parse.quote(path)}",
                    licence=licence,
                    licence_url="https://creativecommons.org/publicdomain/zero/1.0/" if licence == "CC0-1.0" else "https://creativecommons.org/licenses/by/4.0/",
                    licence_evidence=f"Hugging Face dataset card tag license:{licence.lower()} on {dataset}",
                    size_bytes=size,
                    filename=Path(path).name,
                    query_category=intended,
                    extra={"dataset": dataset, "path": path, "stem": name},
                ))
        ledger["queries"].append(entry)
    ledger["accessible_recordings"] = sum(q["accessible"] for q in ledger["queries"])
    ledger["downloadable_recordings"] = sum(q["downloadable"] for q in ledger["queries"])
    ledger["licence_available"] = "cc0-1.0, cc-by-4.0, cc-by-sa-4.0 tags only"
    return out, ledger


def discover_github() -> tuple[list[dict], dict]:
    ledger: dict[str, Any] = {"source": "github", "method": "GitHub repository search + git tree + raw download",
                              "queries": [], "errors": [],
                              "restrictions": "only repositories whose detected licence is CC0-1.0 are accepted"}
    out: list[dict] = []
    repos_scanned = 0
    for query, intended in QUERIES[:10]:
        entry = {"query": query, "intended_category": intended, "results": 0, "accessible": 0, "downloadable": 0}
        url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": f"{query} sound audio", "per_page": 4})
        try:
            doc = fetch_json(url, 1_000_000)
        except Exception as exc:  # noqa: BLE001
            ledger["errors"].append(f"{query}: {exc}")
            ledger["queries"].append(entry)
            continue
        items = doc.get("items") or []
        entry["results"] = len(items)
        for repo in items:
            if repos_scanned >= 4 or len(out) >= 8:
                break
            licence_info = repo.get("license") or {}
            if str(licence_info.get("spdx_id") or "").lower() != "cc0-1.0":
                continue
            full_name = str(repo.get("full_name") or "")
            branch = str(repo.get("default_branch") or "main")
            repos_scanned += 1
            entry["accessible"] += 1
            try:
                tree = fetch_json(f"https://api.github.com/repos/{full_name}/git/trees/{branch}?recursive=1", 3_000_000)
            except Exception:  # noqa: BLE001
                continue
            taken = 0
            for node in tree.get("tree") or []:
                path = str(node.get("path") or "")
                if node.get("type") != "blob" or Path(path).suffix.lower() not in {".wav", ".mp3", ".flac", ".ogg"}:
                    continue
                size = int(node.get("size") or 0)
                if size <= 0 or size > MAX_FILE_BYTES or taken >= 2:
                    continue
                taken += 1
                entry["downloadable"] += 1
                title = f"{full_name} {path}"
                out.append(candidate(
                    "github", "gh", title,
                    source_id=f"{full_name}/{path}",
                    title=title,
                    creator=full_name,
                    source_url=f"https://github.com/{full_name}/blob/{branch}/{urllib.parse.quote(path)}",
                    download_url=f"https://raw.githubusercontent.com/{full_name}/{branch}/{urllib.parse.quote(path)}",
                    licence="CC0-1.0",
                    licence_url=str(licence_info.get("html_url") or ""),
                    licence_evidence=f"GitHub repository licence for {full_name}: CC0-1.0",
                    size_bytes=size,
                    filename=Path(path).name,
                    query_category=intended,
                    extra={"repository": full_name, "path": path},
                ))
        ledger["queries"].append(entry)
    ledger["accessible_recordings"] = sum(q["accessible"] for q in ledger["queries"])
    ledger["downloadable_recordings"] = sum(q["downloadable"] for q in ledger["queries"])
    ledger["licence_available"] = "CC0-1.0 repository licence only"
    return out, ledger


def probe_freesound() -> tuple[list[dict], dict]:
    ledger: dict[str, Any] = {"source": "freesound", "method": "Freesound API v2 (search/text) + HQ preview MP3",
                              "queries": [], "errors": [],
                              "licence_available": "CC0 1.0 and CC BY 4.0 per sound (field 'license')",
                              "restrictions": "API v2 requires an authentication token; the HQ preview MP3 on cdn.freesound.org is openly served"}
    key = os.environ.get("FREESOUND_API_KEY", "").strip()
    out: list[dict] = []
    if not key:
        status, _, _ = fetch("https://freesound.org/apiv2/sounds/128160/?fields=name")
        ledger["errors"].append(f"Freesound API v2 without a token: HTTP {status} (401 = credentials required)")
        ledger["queries"].append({"query": "(all)", "results": 0, "accessible": 0, "downloadable": 0,
                                  "note": "no FREESOUND_API_KEY set; nothing acquired from Freesound in this run"})
        ledger["accessible_recordings"] = 0
        ledger["downloadable_recordings"] = 0
        return out, ledger
    for query, intended in QUERIES:
        entry = {"query": query, "intended_category": intended, "results": 0, "accessible": 0, "downloadable": 0}
        url = ("https://freesound.org/apiv2/search/text/?" + urllib.parse.urlencode(
            {"query": query, "fields": "id,name,username,license,duration,previews,description,filesize", "page_size": 5})
            + "&token=" + urllib.parse.quote(key))
        try:
            doc = fetch_json(url, 2_000_000)
        except Exception as exc:  # noqa: BLE001
            ledger["errors"].append(f"{query}: {exc}")
            ledger["queries"].append(entry)
            continue
        results = doc.get("results") or []
        entry["results"] = len(results)
        for sound in results:
            entry["accessible"] += 1
            licence_raw = str(sound.get("license") or "")
            licence = normalise_licence(licence_raw)
            if licence not in ALLOWED_LICENCES:
                continue
            preview = (sound.get("previews") or {}).get("preview-hq-mp3")
            if not preview:
                continue
            entry["downloadable"] += 1
            sound_id = sound.get("id")
            title = str(sound.get("name") or sound_id)
            out.append(candidate(
                "freesound", "fs", f"{title} {sound.get('description') or ''}",
                source_id=str(sound_id),
                title=title,
                creator=str(sound.get("username") or "") or None,
                source_url=f"https://freesound.org/s/{sound_id}/",
                download_url=str(preview),
                licence=licence,
                licence_url="https://creativecommons.org/publicdomain/zero/1.0/" if licence == "CC0-1.0" else "https://creativecommons.org/licenses/by/4.0/",
                licence_evidence=f"Freesound API field license={licence_raw!r}",
                size_bytes=None,
                filename=f"{slug(title)}.mp3",
                query_category=intended,
                extra={"freesound_id": sound_id, "freesound_duration_s": sound.get("duration")},
            ))
        ledger["queries"].append(entry)
    ledger["accessible_recordings"] = sum(q["accessible"] for q in ledger["queries"])
    ledger["downloadable_recordings"] = sum(q["downloadable"] for q in ledger["queries"])
    return out, ledger


def probe_bbc() -> dict:
    status, _, _ = fetch("https://sound-effects.bbcrewind.co.uk/", 400_000)
    return {
        "source": "bbc_sound_effects",
        "method": "public site probe only (no file acquired)",
        "queries": [{"query": "(site reachable check)", "results": None, "accessible": None, "downloadable": None}],
        "http_status": status,
        "accessible_recordings": None,
        "downloadable_recordings": None,
        "licence_available": "RemArc licence (personal, educational and research use); commercial use is not clearly granted by that licence",
        "restrictions": "the terms page is not machine-readable (JavaScript-rendered) and commercial use is not granted by the published licence; no BBC recording is acquired until the licence is verified",
        "errors": [],
    }


# ----------------------------------------------------------------------------- acquisition
def unique_recording_id(item: dict, used: set[str]) -> str:
    base = f"{item['short']}_{slug(item['source_id'], 80)}"
    rec_id, n = base, 1
    while rec_id in used:
        n += 1
        rec_id = f"{base}_{n:02d}"
    return rec_id


def download_and_store(item: dict, used_ids: set[str], seen_shas: dict[str, str], total: list[int]) -> dict[str, Any]:
    rec_id = unique_recording_id(item, used_ids)
    outcome: dict[str, Any] = {"candidate": item, "recording_id": rec_id, "status": "failed", "reason": None}
    if not is_automotive(item["text"]):
        outcome.update(status="rejected", reason="the source text names no automotive subject")
        return outcome
    budget = MAX_FILE_BYTES
    status, _, data = fetch(item["download_url"], max_bytes=budget + 1)
    if status != 200 or not data:
        outcome["reason"] = f"HTTP {status}"
        return outcome
    if len(data) > budget:
        outcome.update(status="rejected", reason=f"file larger than {budget} bytes")
        return outcome
    with tempfile.TemporaryDirectory() as tmp:
        probe_path = Path(tmp) / (Path(item["filename"]).name or "audio.bin")
        probe_path.write_bytes(data)
        probe = probe_file(probe_path)
    if not probe["valid"]:
        outcome.update(status="rejected", reason="not a valid audio file: " + "; ".join(probe.get("errors") or ["unknown"]))
        return outcome
    if probe["sha256"] in seen_shas:
        outcome.update(status="duplicate", reason=f"SHA-256 already stored as {seen_shas[probe['sha256']]}")
        return outcome
    if total[0] + len(data) > MAX_TOTAL_BYTES:
        outcome.update(status="skipped_budget", reason="byte budget for this run reached")
        return outcome
    category, label, label_evidence = classify(item["text"])
    folder = AUDIO_ROOT / "recordings" / category / label / rec_id
    folder.mkdir(parents=True, exist_ok=True)
    suffix = Path(item["filename"]).suffix.lower()
    if suffix not in AUDIO_EXTENSIONS:
        suffix = "." + ("mp3" if probe["container"] == "mp3" else probe["container"])
    filename = slug(Path(item["filename"]).stem) + suffix
    audio_path = folder / filename
    if audio_path.exists():
        outcome.update(status="duplicate", reason="a recording with this id is already stored")
        return outcome
    audio_path.write_bytes(data)
    relative = audio_path.relative_to(AUDIO_ROOT).as_posix()
    metadata = {
        "schema_version": "1.0",
        "recording_id": rec_id,
        "title": item["title"],
        "category": category,
        "label": label,
        "label_evidence": label_evidence,
        "query_category": item["query_category"],
        "source": item["source"],
        "source_id": item["source_id"],
        "source_url": item["source_url"],
        "download_url": item["download_url"],
        "creator": item["creator"],
        "licence": item["licence"],
        "licence_url": item["licence_url"],
        "licence_evidence": item["licence_evidence"],
        "licence_status": "verified_from_source",
        "local_path": relative,
        "original_filename": item["filename"],
        "bytes": probe["bytes"],
        "sha256": probe["sha256"],
        "container": probe["container"],
        "codec": probe["codec"],
        "duration_s": probe["duration_s"],
        "sample_rate_hz": probe["sample_rate_hz"],
        "channels": probe["channels"],
        "bitrate_kbps": probe["bitrate_kbps"],
        "duration_source": probe["duration_source"],
        "preview_waveform_png": None,
        "preview_spectrogram_png": None,
        "acquisition": item.get("extra") or {},
        "date_added": now_iso()[:10],
    }
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    seen_shas[probe["sha256"]] = rec_id
    total[0] += len(data)
    outcome.update(status="acquired", metadata=metadata)
    return outcome


def make_previews(metadata: dict[str, Any]) -> None:
    """Render a waveform and a spectrogram PNG with ffmpeg when it is installed."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return
    audio = AUDIO_ROOT / metadata["local_path"]
    preview_dir = AUDIO_ROOT / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    waveform = preview_dir / f"{metadata['recording_id']}_waveform.png"
    spectrogram = preview_dir / f"{metadata['recording_id']}_spectrogram.png"
    if not waveform.exists():
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(audio), "-filter_complex",
                        "showwavespic=s=640x120:colors=0x4fc3f7", "-frames:v", "1", str(waveform)],
                       check=False, timeout=60)
    if not spectrogram.exists():
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(audio), "-lavfi",
                        "showspectrumpic=s=640x240:legend=1", "-frames:v", "1", str(spectrogram)],
                       check=False, timeout=60)
    if waveform.exists():
        metadata["preview_waveform_png"] = waveform.relative_to(AUDIO_ROOT).as_posix()
    if spectrogram.exists():
        metadata["preview_spectrogram_png"] = spectrogram.relative_to(AUDIO_ROOT).as_posix()


def index_existing() -> list[dict[str, Any]]:
    """Load the metadata.json records that are already committed under recordings/."""
    records: list[dict[str, Any]] = []
    root = AUDIO_ROOT / "recordings"
    if not root.is_dir():
        return records
    for meta_path in sorted(root.rglob("metadata.json")):
        try:
            records.append(json.loads(meta_path.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            continue
    return records


def legacy_entries() -> list[dict[str, Any]]:
    """Index pre-existing Freesound preview files that sit outside recordings/."""
    out: list[dict[str, Any]] = []
    for path in sorted(AUDIO_ROOT.rglob("*.mp3")):
        if "recordings" in path.parts or "previews" in path.parts:
            continue
        relative = path.relative_to(AUDIO_ROOT).as_posix()
        top = relative.split("/")[0]
        category, label = LEGACY_CATEGORY.get(top, ("other_automotive_sound", "unknown"))
        parts = relative.split("/")
        if any("Suspected" in p for p in parts):
            label = "suspected_fault"
        try:
            probe = probe_file(path)
        except Exception:  # noqa: BLE001
            continue
        out.append({
            "recording_id": "legacy_" + slug(path.stem, 90),
            "title": path.stem.replace("_", " "),
            "category": category,
            "label": label,
            "label_evidence": "category read from the pre-existing folder path only; no source text was recorded with the file",
            "query_category": None,
            "source": "freesound_preview_filename_only",
            "source_id": None,
            "source_url": None,
            "download_url": None,
            "creator": None,
            "licence": "Unverified",
            "licence_url": None,
            "licence_evidence": "none recorded: the file was already present without a metadata record (the Freesound id is in the file name only)",
            "licence_status": "unverified",
            "local_path": relative,
            "original_filename": path.name,
            "bytes": probe["bytes"],
            "sha256": probe["sha256"],
            "container": probe["container"],
            "codec": probe["codec"],
            "duration_s": probe["duration_s"],
            "sample_rate_hz": probe["sample_rate_hz"],
            "channels": probe["channels"],
            "bitrate_kbps": probe["bitrate_kbps"],
            "duration_source": probe["duration_source"],
            "preview_waveform_png": None,
            "preview_spectrogram_png": None,
            "acquisition": {"legacy": True},
            "date_added": None,
        })
    return out


# ----------------------------------------------------------------------------- reports
def build_reports(recordings: list[dict[str, Any]], ledger: dict[str, Any],
                  pruned: list[str] | None = None) -> dict[str, Any]:
    by_category: dict[str, dict[str, int]] = {}
    by_source: dict[str, int] = {}
    by_label: dict[str, int] = {}
    by_licence: dict[str, int] = {}
    shas: dict[str, list[str]] = {}
    quality: dict[str, int] = {"verified_valid": 0, "with_duration": 0, "with_sample_rate": 0,
                              "mono": 0, "stereo": 0, "multi_channel": 0, "with_waveform": 0,
                              "with_spectrogram": 0, "under_10s": 0, "over_600s": 0}
    for rec in recordings:
        cat = str(rec.get("category") or "unknown")
        by_category.setdefault(cat, {})
        by_category[cat][str(rec.get("label") or "unknown")] = by_category[cat].get(str(rec.get("label") or "unknown"), 0) + 1
        by_source[str(rec.get("source"))] = by_source.get(str(rec.get("source")), 0) + 1
        by_label[str(rec.get("label"))] = by_label.get(str(rec.get("label")), 0) + 1
        by_licence[str(rec.get("licence"))] = by_licence.get(str(rec.get("licence")), 0) + 1
        if rec.get("sha256"):
            shas.setdefault(rec["sha256"], []).append(rec["recording_id"])
        if rec.get("container") not in (None, "unknown", "m4a"):
            quality["verified_valid"] += 1
        if rec.get("duration_s"):
            quality["with_duration"] += 1
            if rec["duration_s"] < 10:
                quality["under_10s"] += 1
            if rec["duration_s"] > 600:
                quality["over_600s"] += 1
        if rec.get("sample_rate_hz"):
            quality["with_sample_rate"] += 1
        channels = rec.get("channels")
        if channels == 1:
            quality["mono"] += 1
        elif channels == 2:
            quality["stereo"] += 1
        elif isinstance(channels, int):
            quality["multi_channel"] += 1
        if rec.get("preview_waveform_png"):
            quality["with_waveform"] += 1
        if rec.get("preview_spectrogram_png"):
            quality["with_spectrogram"] += 1
    duplicates = {sha: ids for sha, ids in shas.items() if len(ids) > 1}
    target_categories = [c for _q, c in QUERIES]
    missing = sorted(set(target_categories) - set(by_category))
    weak = sorted(c for c in set(target_categories) if by_category.get(c, {}) and sum(by_category[c].values()) < 2)
    imbalance = {
        "normal_operation": sum(by_label.get("normal_operation", 0) for _ in [0]),
        "suspected_fault": by_label.get("suspected_fault", 0),
        "confirmed_fault": by_label.get("confirmed_fault", 0),
        "synthetic_sound": by_label.get("synthetic_sound", 0),
        "unknown": by_label.get("unknown", 0),
    }
    counts = {
        "recordings_listed": len(recordings),
        "acquired_with_verified_licence": sum(1 for r in recordings if r.get("licence_status") == "verified_from_source"),
        "legacy_unverified_licence": sum(1 for r in recordings if r.get("licence_status") == "unverified"),
        "bytes_total": sum(int(r.get("bytes") or 0) for r in recordings),
        "duplicate_sha_groups": len(duplicates),
        "categories_with_recordings": len([c for c, v in by_category.items() if sum(v.values())]),
        "target_categories": len(set(target_categories)),
        "missing_categories": len(missing),
        "total_duration_s": round(sum(float(r.get("duration_s") or 0) for r in recordings), 1),
    }
    manifest = {
        "schema_version": "1.0",
        "generated_by": "OBD_AUTOMOTIVE_AUDIO/tools/audio_acquire.py",
        "generated_utc": now_iso(),
        "note": "Master audio manifest. A label is never a confirmed mechanical fault unless the source text states a confirmation; "
                "a licence recorded as Unverified was not obtained from the source by this pipeline.",
        "counts": counts,
        "by_category": by_category,
        "by_label": by_label,
        "by_source": by_source,
        "by_licence": by_licence,
        "duplicates": duplicates,
        "pruned_in_last_run": pruned or [],
        "recordings": sorted(recordings, key=lambda r: str(r.get("recording_id"))),
    }
    (AUDIO_ROOT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (AUDIO_ROOT / "SOURCE_LEDGER.json").write_text(
        json.dumps({"schema_version": "1.0", "generated_utc": manifest["generated_utc"], "sources": ledger},
                   indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # LICENSE_AUDIT.md
    lines = ["# OBD Automotive Audio — licence audit", "",
             "Generated from `MANIFEST.json` and `SOURCE_LEDGER.json`. A licence is recorded only from the source's own record.", "",
             "| Licence | Recordings |", "| --- | ---: |"]
    for licence, count in sorted(by_licence.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {licence} | {count} |")
    lines += ["", "## Sources", ""]
    for entry in ledger.values():
        lines += [f"### {entry.get('source')}", "",
                  f"- Method: {entry.get('method')}",
                  f"- Licence availability: {entry.get('licence_available')}",
                  f"- Restrictions: {entry.get('restrictions')}",
                  f"- Queries: {len(entry.get('queries') or [])} · accessible recordings: {entry.get('accessible_recordings')} · downloadable: {entry.get('downloadable_recordings')}"]
        for err in entry.get("errors") or []:
            lines.append(f"- Note: {err}")
        lines.append("")
    lines += ["## Unverified licences", "",
              "These files were already present in the audio folder when this pipeline ran. Their Freesound id is visible in the file name only, "
              "so no licence was verified from the source and they are not counted as licence-approved.", ""]
    for rec in sorted(recordings, key=lambda r: str(r.get("recording_id"))):
        if rec.get("licence_status") != "verified_from_source":
            lines.append(f"- `{rec['recording_id']}` — {rec.get('local_path')} — licence {rec.get('licence')}")
    (AUDIO_ROOT / "LICENSE_AUDIT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # AUDIO_QUALITY_REPORT.md
    lines = ["# OBD Automotive Audio — audio quality report", "",
             "Every figure is computed from the stored files by `tools/audio_probe.py` (container bytes, not file names).", "",
             "| Measure | Value |", "| --- | ---: |"]
    for key, value in quality.items():
        lines.append(f"| {key.replace('_', ' ')} | {value} |")
    lines += ["", f"- Duplicate SHA-256 groups: **{len(duplicates)}**",
              f"- Total duration: **{counts['total_duration_s']} s**",
              f"- Total bytes: **{counts['bytes_total']}**", "",
              "## Quality limitations", "",
              "- Duration for MP3 files is taken from the Xing/Info header or estimated from the first frame bitrate and file size.",
              "- M4A/MP4 containers are recognised but their duration and sample rate are not parsed.",
              "- Waveform and spectrogram PNGs are rendered with ffmpeg when the acquisition runner has it; a recording without them is listed with null paths.",
              "- Freesound HQ preview MP3s are transcoded previews (about 128 kbit/s), not the original upload."]
    (AUDIO_ROOT / "AUDIO_QUALITY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # COVERAGE_MATRIX.md
    labels = ["normal_operation", "suspected_fault", "confirmed_fault", "synthetic_sound", "unknown"]
    lines = ["# OBD Automotive Audio — category coverage matrix", "",
             "Counts per category and label. Empty cells are zero.", "",
             "| Category | " + " | ".join(labels) + " | Total |", "| --- | " + " | ".join("---:" for _ in labels) + " | ---: |"]
    for category in sorted(by_category):
        row = [str(by_category[category].get(label, 0)) for label in labels]
        lines.append(f"| {category} | " + " | ".join(row) + f" | {sum(by_category[category].values())} |")
    lines += ["", "| Label | Recordings |", "| --- | ---: |"]
    for label in labels:
        lines.append(f"| {label} | {by_label.get(label, 0)} |")
    lines += ["", "| Source | Recordings |", "| --- | ---: |"]
    for source, count in sorted(by_source.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {source} | {count} |")
    (AUDIO_ROOT / "COVERAGE_MATRIX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # MISSING_DATA.md
    lines = ["# OBD Automotive Audio — missing data report", "",
             f"Target categories: **{counts['target_categories']}**. Categories with no verified recording: **{len(missing)}**.", "",
             "## Categories with no recording", ""]
    lines += [f"- `{c}`" for c in missing] or ["- none"]
    lines += ["", "## Categories with only one recording (insufficient verified examples)", ""]
    lines += [f"- `{c}` ({sum(by_category[c].values())} recording)" for c in weak] or ["- none"]
    lines += ["", "## Normal vs abnormal imbalance", "",
              f"- normal_operation: **{imbalance['normal_operation']}**",
              f"- suspected_fault: **{imbalance['suspected_fault']}**",
              f"- confirmed_fault: **{imbalance['confirmed_fault']}**",
              f"- synthetic_sound: **{imbalance['synthetic_sound']}**",
              f"- unknown: **{imbalance['unknown']}**",
              "", "## Vehicle type coverage", "",
              f"- Recordings whose source text names a vehicle type: **{sum(1 for r in recordings if re.search(r'car|truck|diesel|petrol|motorcycle|bus|van|ev|hybrid', str(r.get('title') or ''), re.I))}** of {len(recordings)}",
              "- No source states a VIN, make, model or year for its recording unless the title does; nothing is assigned here.", "",
              "## Sources still restricted", ""]
    for entry in ledger.values():
        if entry.get("restrictions"):
            lines.append(f"- **{entry.get('source')}**: {entry.get('restrictions')}")
    (AUDIO_ROOT / "MISSING_DATA.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest


def run_check() -> int:
    """Validate the committed manifest and files (used by the workflow and tests)."""
    manifest_path = AUDIO_ROOT / "MANIFEST.json"
    if not manifest_path.is_file():
        print("MANIFEST.json is missing", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    seen: dict[str, str] = {}
    for rec in manifest.get("recordings") or []:
        path = AUDIO_ROOT / str(rec.get("local_path") or "")
        if not path.is_file():
            errors.append(f"{rec.get('recording_id')}: missing file {rec.get('local_path')}")
            continue
        probe = probe_file(path)
        if probe["sha256"] != rec.get("sha256"):
            errors.append(f"{rec.get('recording_id')}: sha256 mismatch")
        if probe["bytes"] != rec.get("bytes"):
            errors.append(f"{rec.get('recording_id')}: size mismatch")
        if not probe["valid"]:
            errors.append(f"{rec.get('recording_id')}: invalid audio file")
        key = str(rec.get("sha256"))
        if key in seen:
            errors.append(f"{rec.get('recording_id')}: duplicate SHA-256 of {seen[key]}")
        seen[key] = str(rec.get("recording_id"))
        if not rec.get("licence"):
            errors.append(f"{rec.get('recording_id')}: no licence recorded")
        if rec.get("label") not in {"confirmed_fault", "suspected_fault", "normal_operation", "synthetic_sound", "unknown"}:
            errors.append(f"{rec.get('recording_id')}: label {rec.get('label')!r} not allowed")
        if rec.get("label") == "confirmed_fault" and not str(rec.get("label_evidence") or "").strip():
            errors.append(f"{rec.get('recording_id')}: confirmed_fault without evidence")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    print(f"audio check: {len(manifest.get('recordings') or [])} recordings, {len(errors)} error(s)")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acquire real automotive audio recordings from openly licensed sources.")
    parser.add_argument("--check", action="store_true", help="only validate the committed manifest and files")
    parser.add_argument("--max-files", type=int, default=40)
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args(argv)
    os.chdir(AUDIO_ROOT)
    if args.check:
        return run_check()

    ledger: dict[str, dict] = {}
    candidates: list[dict] = []
    for name, worker in (("internet_archive", discover_archive), ("wikimedia_commons", discover_commons),
                         ("huggingface_datasets", discover_huggingface), ("github", discover_github),
                         ("freesound", probe_freesound)):
        try:
            found, source_ledger = worker()
        except Exception as exc:  # noqa: BLE001
            source_ledger = {"source": name, "queries": [], "errors": [f"discovery failed: {exc}"],
                             "accessible_recordings": 0, "downloadable_recordings": 0}
            found = []
        candidates.extend(found)
        ledger[name] = source_ledger
        print(f"{name}: {len(found)} candidates (accessible {source_ledger.get('accessible_recordings')}, "
              f"downloadable {source_ledger.get('downloadable_recordings')})")
    ledger["bbc_sound_effects"] = probe_bbc()

    existing = index_existing()
    pruned: list[str] = []
    kept: list[dict[str, Any]] = []
    for meta in existing:
        text = str(meta.get("title") or "")
        if not is_automotive(text):
            shutil.rmtree(AUDIO_ROOT / Path(str(meta.get("local_path") or "")).parent, ignore_errors=True)
            pruned.append(str(meta.get("recording_id")))
            continue
        category, label, evidence = classify(text)
        if category != meta.get("category") or label != meta.get("label"):
            old_folder = AUDIO_ROOT / Path(str(meta["local_path"])).parent
            new_folder = AUDIO_ROOT / "recordings" / category / label / str(meta["recording_id"])
            new_folder.parent.mkdir(parents=True, exist_ok=True)
            if old_folder != new_folder and old_folder.is_dir():
                if new_folder.exists():
                    shutil.rmtree(new_folder, ignore_errors=True)
                shutil.move(str(old_folder), str(new_folder))
                meta["local_path"] = (new_folder / Path(str(meta["local_path"])).name).relative_to(AUDIO_ROOT).as_posix()
            meta["category"] = category
            meta["label"] = label
            meta["label_evidence"] = evidence
            (new_folder / "metadata.json").write_text(
                json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        kept.append(meta)
    print(f"existing recordings: {len(kept)} kept, {len(pruned)} pruned as not automotive")
    used_ids = {str(r["recording_id"]) for r in kept}
    seen_shas = {str(r["sha256"]): str(r["recording_id"]) for r in kept if r.get("sha256")}
    total = [0]
    acquired = duplicate = rejected = failed = 0
    failure_records: list[dict[str, Any]] = []
    rejection_records: list[dict[str, Any]] = []
    for item in candidates:
        if acquired >= args.max_files:
            break
        outcome = download_and_store(item, used_ids, seen_shas, total)
        status = outcome["status"]
        if status == "acquired":
            acquired += 1
            used_ids.add(outcome["recording_id"])
        elif status == "duplicate":
            duplicate += 1
        elif status == "failed":
            failed += 1
        else:
            rejected += 1
        if status == "failed":
            failure_records.append({"recording_id": outcome["recording_id"], "source": item["source"],
                                    "url": item["download_url"], "source_url": item["source_url"],
                                    "error": outcome.get("reason"), "retries": len([e for e in RETRY_EVENTS if e["url"] == item["download_url"]]),
                                    "timestamp": now_iso()})
        elif status == "rejected":
            rejection_records.append({"recording_id": outcome["recording_id"], "source": item["source"],
                                      "url": item["download_url"], "reason": outcome.get("reason"),
                                      "timestamp": now_iso()})
        print(f"  {status}: {outcome['recording_id']}" + (f" ({outcome['reason']})" if outcome.get("reason") else ""))

    if not args.no_preview:
        rendered = 0
        for meta in index_existing():
            if rendered >= PREVIEW_LIMIT:
                break
            if meta.get("preview_waveform_png") and meta.get("preview_spectrogram_png"):
                continue
            make_previews(meta)
            rendered += 1
            meta_path = AUDIO_ROOT / Path(str(meta["local_path"])).parent / "metadata.json"
            if meta_path.is_file():
                meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    recordings = index_existing() + legacy_entries()
    manifest = build_reports(recordings, ledger, pruned)
    run_record = {
        "schema_version": "1.0",
        "run_utc": now_iso(),
        "acquired": acquired, "duplicates": duplicate, "rejected": rejected, "failed": failed,
        "pruned": pruned,
        "retry_events": RETRY_EVENTS,
        "http_429_retries": len([e for e in RETRY_EVENTS if e.get("status") == 429]),
        "failures": failure_records,
        "rejections": rejection_records,
        "note": "A transient download failure (HTTP 429/5xx or timeout, bounded retries) is recorded here and never "
                "stops QA, validation or tests; invalid files, licence violations and test failures still fail CI.",
    }
    (AUDIO_ROOT / "download_failures.json").write_text(json.dumps(run_record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"recording run: acquired {acquired}, duplicates {duplicate}, rejected {rejected}, failed {failed}, "
          f"429 retries {run_record['http_429_retries']}; recordings in manifest {manifest['counts']['recordings_listed']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
