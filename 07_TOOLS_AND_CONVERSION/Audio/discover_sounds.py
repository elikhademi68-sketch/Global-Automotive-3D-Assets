#!/usr/bin/env python3
"""Discover automotive audio candidates from the approved public sources.

The script reads OBD_AUTOMOTIVE_AUDIO/manifests/taxonomy.json to learn every
sound it should look for, rotates through that query queue incrementally and
queries the sources registered in audio_sources.json.  It only records
candidates; it never downloads audio and never marks a fault as confirmed.

Run:
    python 07_TOOLS_AND_CONVERSION/Audio/discover_sounds.py --max-queries 20
    python 07_TOOLS_AND_CONVERSION/Audio/discover_sounds.py --verify-remote

Environment (all optional):
    OPENVERSE_ACCESS_TOKEN, FREESOUND_API_KEY, GITHUB_TOKEN, HF_TOKEN
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_common import (  # noqa: E402
    ALLOWED_EXTENSIONS, CANDIDATES_PATH, DATA_DIR, DISCOVERY_STATE_PATH,
    MAX_FILE_BYTES, SOURCES_PATH, USER_AGENT, load_json, normalize_license,
    now_iso, save_json, slugify, taxonomy_sounds,
)

STOP_WORDS = {
    "with", "from", "that", "this", "have", "into", "your", "sound", "sounds",
    "audio", "recording", "recordings", "video", "mp3", "wav", "aif", "flac",
}
LAST_REQUEST_BY_HOST: dict[str, float] = {}
SOURCE_STATS: dict[str, dict[str, Any]] = {}


def source_stat(name: str) -> dict[str, Any]:
    return SOURCE_STATS.setdefault(name, {"requests": 0, "candidates": 0, "errors": 0, "notes": []})


def http_request(url: str, method: str = "GET", timeout: int = 25,
                 retries: int = 3, headers: dict[str, str] | None = None) -> tuple[int, dict[str, str], bytes]:
    """Polite HTTP request with per-host spacing, retry and exponential backoff."""
    host = urllib.parse.urlsplit(url).netloc
    request_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        request_headers.update(headers)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        wait = time.monotonic() - LAST_REQUEST_BY_HOST.get(host, 0.0)
        if wait < 0.9:
            time.sleep(0.9 - wait)
        LAST_REQUEST_BY_HOST[host] = time.monotonic()
        request = urllib.request.Request(url, headers=request_headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, dict(response.headers.items()), response.read()
        except urllib.error.HTTPError as exc:
            body = exc.read() if hasattr(exc, "read") else b""
            if exc.code == 429 or 500 <= exc.code < 600:
                last_error = exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if retry_after and retry_after.isdigit() else min(20, 2 ** attempt)
                time.sleep(min(delay, 20))
                continue
            return exc.code, dict(exc.headers.items()) if exc.headers else {}, body
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            time.sleep(min(8, 2 ** attempt))
    raise RuntimeError(f"request failed after {retries} attempts: {last_error}")


def json_request(url: str, headers: dict[str, str] | None = None) -> Any:
    status, _, body = http_request(url, headers=headers)
    if status != 200:
        raise RuntimeError(f"HTTP {status} for {url}")
    return json.loads(body.decode("utf-8", errors="replace"))


def significant_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [token for token in tokens if len(token) >= 3 and token not in STOP_WORDS]


def text_matches_query(title: str, tags: list[str], query: str) -> list[str]:
    haystack = " ".join([title or "", " ".join(tags or []), query]).lower()
    wanted = significant_tokens(query)
    return [token for token in wanted if token in haystack]


def candidate_allowed(license_id: str | None) -> bool:
    return license_id in {
        "CC0-1.0", "CC-BY-2.0", "CC-BY-3.0", "CC-BY-4.0",
        "CC-BY-SA-2.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0",
        "PDM-1.0", "Public-Domain",
    }


def build_candidate(source: str, source_item_id: str, title: str, creator: str | None,
                     creator_url: str | None, landing_url: str | None, download_url: str,
                     alternate_urls: list[dict[str, Any]], filetype: str | None,
                     filesize: int | None, duration_ms: int | None,
                     sample_rate_hint: int | None, license_raw: str | None,
                     license_url: str | None, attribution: str | None,
                     tags: list[str], description: str | None, query: str,
                     taxonomy_entry: dict[str, Any], matched_tokens: list[str],
                     extra: dict[str, Any] | None = None) -> dict[str, Any]:
    license_id = normalize_license(license_raw, license_url)
    allowed = candidate_allowed(license_id) and (not filesize or filesize <= MAX_FILE_BYTES)
    is_fault = taxonomy_entry.get("kind") == "fault"
    if is_fault:
        classification = "suspected_fault"
    elif taxonomy_entry.get("kind") == "normal":
        classification = "normal_operation"
    else:
        classification = "unknown"
    evidence = (
        f"Returned by {source} search for query '{query}' for taxonomy sound "
        f"'{taxonomy_entry.get('title')}' ({taxonomy_entry.get('id')}); "
        f"title/tags matched: {', '.join(matched_tokens) or 'source relevance only'}. "
        "Automatic search match only; label is not verified."
    )
    candidate = {
        "asset_id": None,
        "source": source,
        "source_item_id": str(source_item_id),
        "title": title or None,
        "creator": creator,
        "creator_url": creator_url,
        "landing_url": landing_url,
        "download_url": download_url,
        "alternate_urls": alternate_urls,
        "filetype": filetype,
        "filesize": filesize,
        "duration": round(duration_ms / 1000, 3) if duration_ms else None,
        "sample_rate_hint": sample_rate_hint,
        "license": license_id,
        "license_raw": license_raw,
        "license_url": license_url,
        "attribution": attribution,
        "tags": tags,
        "description": description,
        "taxonomy_sound_id": taxonomy_entry.get("id"),
        "category_folder": taxonomy_entry.get("folder"),
        "component": taxonomy_entry.get("component"),
        "condition": taxonomy_entry.get("condition"),
        "fault_type": taxonomy_entry.get("fault_type"),
        "kind": taxonomy_entry.get("kind"),
        "classification": classification,
        "confidence_level": "low",
        "label_evidence": evidence,
        "query": query,
        "matched_tokens": matched_tokens,
        "acquisition_allowed": bool(allowed),
        "acquisition_reason": "eligible" if allowed else (
            f"licence {license_id or 'unknown'} is not commercial-use compatible" if license_id
            not in ("CC0-1.0", "CC-BY-2.0", "CC-BY-3.0", "CC-BY-4.0", "CC-BY-SA-2.0",
                     "CC-BY-SA-3.0", "CC-BY-SA-4.0", "PDM-1.0", "Public-Domain")
            else f"file size {filesize} exceeds {MAX_FILE_BYTES} byte cap"
        ),
        "acquisition_status": "candidate",
        "first_seen": now_iso(),
        "last_seen": now_iso(),
    }
    if extra:
        candidate.update(extra)
    return candidate


def make_id(source: str, item_id: str, extra: str = "") -> str:
    prefix = {"freesound": "fs", "openverse": "ov", "internet_archive": "ia",
              "wikimedia": "wm", "github": "gh", "huggingface": "hf"}.get(source, "src")
    ident = re.sub(r"[^A-Za-z0-9]+", "_", str(item_id)).strip("_")[:40]
    suffix = f"_{extra}" if extra else ""
    return f"aud_{prefix}_{ident}{suffix}"


# --------------------------------------------------------------------------- #
# Openverse
# --------------------------------------------------------------------------- #

def adapter_openverse(query: str, entry: dict[str, Any], per_query: int) -> list[dict[str, Any]]:
    params = {
        "q": query,
        "license": "cc0,by,by-sa,pdm",
        "page_size": str(max(1, min(per_query, 20))),
    }
    url = "https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode(params)
    headers = {}
    token = os.environ.get("OPENVERSE_ACCESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    payload = json_request(url, headers=headers)
    source_stat("openverse")["requests"] += 1
    results = payload.get("results", []) if isinstance(payload, dict) else []
    candidates: list[dict[str, Any]] = []
    for result in results:
        title = result.get("title") or ""
        tags = [tag.get("name", "") for tag in (result.get("tags") or []) if isinstance(tag, dict)]
        matched = text_matches_query(title, tags, query)
        if not matched:
            continue
        provider = result.get("source") or result.get("provider") or "openverse"
        landing = result.get("foreign_landing_url") or result.get("detail_url")
        freesound_id = None
        match = re.search(r"/sounds/(\d+)", landing or "")
        if match:
            freesound_id = match.group(1)
        if provider == "freesound" and freesound_id:
            asset_id = make_id("freesound", freesound_id)
            source_name = "freesound"
            item_id = freesound_id
        else:
            asset_id = make_id("openverse", result.get("id", hashlib.sha1((landing or title).encode()).hexdigest()[:12]))
            source_name = provider
            item_id = result.get("id") or landing or title
        alternates = []
        for alt in result.get("alt_files") or []:
            alt_url = alt.get("url")
            if alt_url:
                alternates.append({
                    "url": alt_url, "filetype": alt.get("filetype"),
                    "filesize": alt.get("filesize"), "sample_rate": alt.get("sample_rate"),
                    "bit_rate": alt.get("bit_rate"),
                })
        candidate = build_candidate(
            source=source_name,
            source_item_id=item_id,
            title=title,
            creator=result.get("creator"),
            creator_url=result.get("creator_url"),
            landing_url=landing,
            download_url=result.get("url"),
            alternate_urls=alternates,
            filetype=result.get("filetype"),
            filesize=result.get("filesize"),
            duration_ms=result.get("duration"),
            sample_rate_hint=result.get("sample_rate"),
            license_raw=result.get("license"),
            license_url=result.get("license_url"),
            attribution=result.get("attribution"),
            tags=tags,
            description=result.get("description"),
            query=query,
            taxonomy_entry=entry,
            matched_tokens=matched,
            extra={"provider": result.get("provider"), "openverse_id": result.get("id")},
        )
        candidate["asset_id"] = asset_id
        candidates.append(candidate)
    source_stat("openverse")["candidates"] += len(candidates)
    return candidates


# --------------------------------------------------------------------------- #
# Freesound (API key required)
# --------------------------------------------------------------------------- #

def adapter_freesound(query: str, entry: dict[str, Any], per_query: int) -> list[dict[str, Any]]:
    token = os.environ.get("FREESOUND_API_KEY")
    if not token:
        source_stat("freesound")["notes"].append("skipped: FREESOUND_API_KEY is not set")
        return []
    fields = "id,name,username,license,url,previews,description,duration,samplerate,filesize,type,tags"
    params = {"query": query, "token": token, "fields": fields, "page_size": str(per_query)}
    url = "https://freesound.org/apiv2/search/text/?" + urllib.parse.urlencode(params)
    payload = json_request(url)
    source_stat("freesound")["requests"] += 1
    results = payload.get("results", []) if isinstance(payload, dict) else []
    candidates: list[dict[str, Any]] = []
    for result in results:
        tags = [str(tag) for tag in (result.get("tags") or [])]
        matched = text_matches_query(result.get("name") or "", tags, query)
        if not matched:
            continue
        previews = result.get("previews") or {}
        download_url = previews.get("preview-hq-ogg") or previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
        if not download_url:
            continue
        filetype = "ogg" if download_url.endswith(".ogg") else "mp3"
        landing = result.get("url") or f"https://freesound.org/people/{result.get('username', '')}/sounds/{result.get('id')}/"
        candidate = build_candidate(
            source="freesound", source_item_id=str(result.get("id")),
            title=result.get("name"), creator=result.get("username"),
            creator_url=f"https://freesound.org/people/{result.get('username', '')}/",
            landing_url=landing, download_url=download_url, alternate_urls=[],
            filetype=filetype, filesize=None,
            duration_ms=int(float(result.get("duration", 0)) * 1000) if result.get("duration") else None,
            sample_rate_hint=result.get("samplerate"),
            license_raw=result.get("license"), license_url=normalize_license(result.get("license")),
            attribution=None, tags=tags, description=result.get("description"),
            query=query, taxonomy_entry=entry, matched_tokens=matched,
        )
        candidate["asset_id"] = make_id("freesound", result.get("id"))
        if candidate["license"] and not candidate["license_url"]:
            candidate["license_url"] = None
        candidate["attribution"] = (
            f"\"{result.get('name')}\" by {result.get('username')} — licence {candidate['license']} (see {landing})"
            if candidate["license"] else None
        )
        candidates.append(candidate)
    source_stat("freesound")["candidates"] += len(candidates)
    return candidates


# --------------------------------------------------------------------------- #
# Internet Archive
# --------------------------------------------------------------------------- #

def adapter_internet_archive(query: str, entry: dict[str, Any], per_query: int) -> list[dict[str, Any]]:
    params = [
        ("q", f"({query}) AND mediatype:(audio)"),
        ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "licenseurl"),
        ("fl[]", "creator"), ("fl[]", "description"),
        ("rows", str(per_query)), ("page", "1"), ("output", "json"),
    ]
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params)
    payload = json_request(url)
    source_stat("internet_archive")["requests"] += 1
    docs = ((payload.get("response") or {}).get("docs") or []) if isinstance(payload, dict) else []
    candidates: list[dict[str, Any]] = []
    for doc in docs:
        identifier = doc.get("identifier")
        if not identifier:
            continue
        try:
            metadata = json_request(f"https://archive.org/metadata/{urllib.parse.quote(identifier)}")
        except Exception as exc:  # noqa: BLE001
            source_stat("internet_archive")["errors"] += 1
            source_stat("internet_archive")["notes"].append(f"{identifier}: {exc}")
            continue
        meta = metadata.get("metadata") or {}
        files = metadata.get("files") or []
        license_raw = meta.get("licenseurl") or meta.get("license")
        license_id = normalize_license(license_raw)
        creator = meta.get("creator")
        if isinstance(creator, list):
            creator = "; ".join(str(item) for item in creator)
        title = meta.get("title") or doc.get("title") or identifier
        tags = [str(item) for item in (meta.get("subject") or []) if item]
        description = meta.get("description")
        if isinstance(description, list):
            description = " ".join(str(item) for item in description)
        matched = text_matches_query(title, tags, query)
        if not matched and query.lower() not in str(description or "").lower():
            continue
        best = None
        for file_info in files:
            name = file_info.get("name") or ""
            suffix = Path(name).suffix.lower()
            if suffix.lstrip(".") not in {"wav", "flac", "ogg", "mp3"}:
                continue
            try:
                size = int(file_info.get("size") or 0)
            except ValueError:
                size = 0
            if size and size > MAX_FILE_BYTES:
                continue
            priority = {"flac": 0, "wav": 1, "ogg": 2, "mp3": 3}.get(suffix.lstrip("."), 9)
            if best is None or priority < best[0]:
                best = (priority, file_info, size)
        if not best:
            continue
        _, file_info, size = best
        name = file_info["name"]
        filetype = Path(name).suffix.lower().lstrip(".")
        download_url = f"https://archive.org/download/{urllib.parse.quote(identifier)}/{urllib.parse.quote(name)}"
        landing = f"https://archive.org/details/{urllib.parse.quote(identifier)}"
        asset_id = make_id("internet_archive", identifier, hashlib.sha1(name.encode()).hexdigest()[:8])
        candidate = build_candidate(
            source="internet_archive", source_item_id=f"{identifier}/{name}",
            title=title, creator=creator, creator_url=None, landing_url=landing,
            download_url=download_url, alternate_urls=[], filetype=filetype,
            filesize=size or None, duration_ms=None, sample_rate_hint=None,
            license_raw=license_raw, license_url=license_raw if license_raw and "creativecommons" in license_raw else None,
            attribution=f"\"{title}\" — Internet Archive item {identifier}; licence: {license_id or 'not stated'} (metadata: {license_raw or 'none'})",
            tags=tags, description=description, query=query, taxonomy_entry=entry,
            matched_tokens=matched,
            extra={"archive_identifier": identifier, "original_filename": name},
        )
        candidate["asset_id"] = asset_id
        candidates.append(candidate)
    source_stat("internet_archive")["candidates"] += len(candidates)
    return candidates


# --------------------------------------------------------------------------- #
# Wikimedia Commons
# --------------------------------------------------------------------------- #

def strip_html(value: Any) -> str | None:
    if value is None:
        return None
    text = re.sub(r"<[^>]+>", " ", str(value))
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    return text or None


def adapter_wikimedia(query: str, entry: dict[str, Any], per_query: int) -> list[dict[str, Any]]:
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrnamespace": "6", "gsrsearch": f"filetype:audio {query}",
        "gsrlimit": str(per_query), "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for attempt in range(1, 4):
        status, _, body = http_request(url, headers={"Accept": "application/json"})
        if status == 200:
            break
        if status == 429 or 500 <= status < 600:
            time.sleep(3 * attempt)
            continue
        raise RuntimeError(f"Wikimedia HTTP {status}")
    payload = json.loads(body.decode("utf-8", errors="replace"))
    source_stat("wikimedia")["requests"] += 1
    pages = (payload.get("query") or {}).get("pages", {}) if isinstance(payload, dict) else {}
    candidates: list[dict[str, Any]] = []
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        title = page.get("title", "").replace("File:", "")
        url_audio = info.get("url")
        if not url_audio:
            continue
        suffix = Path(urllib.parse.urlparse(url_audio).path).suffix.lower()
        if suffix.lstrip(".") not in {"wav", "flac", "ogg", "oga", "mp3"}:
            continue
        size = info.get("size")
        if size and int(size) > MAX_FILE_BYTES:
            continue
        extmeta = {key: value.get("value") for key, value in (info.get("extmetadata") or {}).items()}
        license_raw = extmeta.get("LicenseShortName") or extmeta.get("UsageTerms")
        license_url = extmeta.get("LicenseUrl")
        license_id = normalize_license(license_raw, license_url)
        artist = strip_html(extmeta.get("Artist")) or strip_html(extmeta.get("Credit"))
        description = strip_html(extmeta.get("ImageDescription"))
        matched = text_matches_query(title, [], query)
        if not matched and query.lower() not in (description or "").lower():
            continue
        candidate = build_candidate(
            source="wikimedia", source_item_id=str(page.get("pageid") or title),
            title=title, creator=artist, creator_url=None,
            landing_url=f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(title.replace(' ', '_'))}",
            download_url=url_audio, alternate_urls=[], filetype=suffix.lstrip("."),
            filesize=int(size) if size else None, duration_ms=None, sample_rate_hint=None,
            license_raw=license_raw, license_url=license_url,
            attribution=f"\"{title}\" — Wikimedia Commons; {license_raw or 'licence not stated'}; creator: {artist or 'not stated'}",
            tags=[], description=description, query=query, taxonomy_entry=entry,
            matched_tokens=matched,
        )
        candidate["asset_id"] = make_id("wikimedia", str(page.get("pageid") or hashlib.sha1(url_audio.encode()).hexdigest()[:10]))
        candidates.append(candidate)
    source_stat("wikimedia")["candidates"] += len(candidates)
    return candidates


# --------------------------------------------------------------------------- #
# GitHub and Hugging Face
# --------------------------------------------------------------------------- #

GITHUB_ALLOWED = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "Unlicense"}


def adapter_github(queries: list[dict[str, Any]], per_query: int) -> list[dict[str, Any]]:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    candidates: list[dict[str, Any]] = []
    seen_repos: set[str] = set()
    search_terms = ["automotive sound dataset", "engine sound dataset", "car audio dataset"]
    for term in search_terms:
        try:
            payload = json_request(
                "https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": term, "per_page": max(1, min(per_query, 10))}),
                headers=headers,
            )
            source_stat("github")["requests"] += 1
        except Exception as exc:  # noqa: BLE001
            source_stat("github")["errors"] += 1
            source_stat("github")["notes"].append(f"repository search failed: {exc}")
            break
        for repo in payload.get("items", []) if isinstance(payload, dict) else []:
            full_name = repo.get("full_name")
            if not full_name or full_name in seen_repos:
                continue
            seen_repos.add(full_name)
            licence = normalize_license((repo.get("license") or {}).get("spdx_id"))
            if licence not in GITHUB_ALLOWED:
                continue
            branch = repo.get("default_branch") or "main"
            try:
                tree_payload = json_request(
                    f"https://api.github.com/repos/{full_name}/git/trees/{urllib.parse.quote(branch)}?recursive=1",
                    headers=headers,
                )
                source_stat("github")["requests"] += 1
            except Exception as exc:  # noqa: BLE001
                source_stat("github")["errors"] += 1
                source_stat("github")["notes"].append(f"{full_name}: {exc}")
                continue
            for node in tree_payload.get("tree", []) if isinstance(tree_payload, dict) else []:
                if node.get("type") != "blob":
                    continue
                path = node.get("path") or ""
                suffix = Path(path).suffix.lower()
                if suffix.lstrip(".") not in {"wav", "flac", "ogg", "mp3"}:
                    continue
                size = node.get("size") or 0
                if size > MAX_FILE_BYTES or size <= 0:
                    continue
                query_entry = queries[0] if queries else None
                if not query_entry:
                    continue
                entry = query_entry["entry"]
                query = query_entry["query"]
                matched = text_matches_query(path, [full_name], query)
                if not matched:
                    continue
                download_url = f"https://raw.githubusercontent.com/{full_name}/{urllib.parse.quote(branch)}/{urllib.parse.quote(path)}"
                candidate = build_candidate(
                    source="github", source_item_id=f"{full_name}/{path}",
                    title=Path(path).name, creator=full_name, creator_url=f"https://github.com/{full_name}",
                    landing_url=f"https://github.com/{full_name}/blob/{urllib.parse.quote(branch)}/{urllib.parse.quote(path)}",
                    download_url=download_url, alternate_urls=[], filetype=suffix.lstrip("."),
                    filesize=int(size), duration_ms=None, sample_rate_hint=None,
                    license_raw=licence, license_url=None,
                    attribution=f"\"{Path(path).name}\" from {full_name}; repository licence: {licence}",
                    tags=[term], description=repo.get("description"), query=query,
                    taxonomy_entry=entry, matched_tokens=matched,
                    extra={"repository": full_name, "branch": branch, "original_filename": Path(path).name,
                           "license_scope_note": "repository-level licence; the audio file itself has no separate licence statement"},
                )
                candidate["asset_id"] = make_id("github", hashlib.sha1(f"{full_name}/{path}".encode()).hexdigest()[:12])
                candidates.append(candidate)
    source_stat("github")["candidates"] += len(candidates)
    return candidates


def adapter_huggingface(queries: list[dict[str, Any]], per_query: int) -> list[dict[str, Any]]:
    headers = {"Accept": "application/json"}
    token = os.environ.get("HF_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    for term in ["automotive audio", "engine sound", "car sound"]:
        try:
            payload = json_request(
                "https://huggingface.co/api/datasets?" + urllib.parse.urlencode({"search": term, "limit": max(1, min(per_query, 10))}),
                headers=headers,
            )
            source_stat("huggingface")["requests"] += 1
        except Exception as exc:  # noqa: BLE001
            source_stat("huggingface")["errors"] += 1
            source_stat("huggingface")["notes"].append(f"dataset search failed: {exc}")
            break
        for dataset in payload if isinstance(payload, list) else []:
            dataset_id = dataset.get("id")
            if not dataset_id or dataset_id in seen:
                continue
            seen.add(dataset_id)
            try:
                info = json_request(f"https://huggingface.co/api/datasets/{dataset_id}", headers=headers)
                source_stat("huggingface")["requests"] += 1
            except Exception as exc:  # noqa: BLE001
                source_stat("huggingface")["errors"] += 1
                source_stat("huggingface")["notes"].append(f"{dataset_id}: {exc}")
                continue
            card = info.get("cardData") or {}
            licence_id = normalize_license(card.get("license")) if card.get("license") else None
            if not licence_id:
                for tag in info.get("tags") or []:
                    if str(tag).startswith("license:"):
                        licence_id = normalize_license(str(tag).split(":", 1)[1])
                        break
            if licence_id not in {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "PDM-1.0"}:
                continue
            query_entry = queries[0] if queries else None
            if not query_entry:
                continue
            entry, query = query_entry["entry"], query_entry["query"]
            for sibling in info.get("siblings") or []:
                name = sibling.get("rfilename") or ""
                suffix = Path(name).suffix.lower()
                if suffix.lstrip(".") not in {"wav", "flac", "ogg", "mp3"}:
                    continue
                size = sibling.get("size") or 0
                if size > MAX_FILE_BYTES or size <= 0:
                    continue
                if not text_matches_query(name, [dataset_id], query):
                    continue
                download_url = f"https://huggingface.co/datasets/{dataset_id}/resolve/main/{urllib.parse.quote(name)}"
                candidate = build_candidate(
                    source="huggingface", source_item_id=f"{dataset_id}/{name}",
                    title=Path(name).name, creator=dataset_id, creator_url=f"https://huggingface.co/datasets/{dataset_id}",
                    landing_url=f"https://huggingface.co/datasets/{dataset_id}", download_url=download_url,
                    alternate_urls=[], filetype=suffix.lstrip("."), filesize=int(size),
                    duration_ms=None, sample_rate_hint=None, license_raw=licence_id, license_url=None,
                    attribution=f"\"{Path(name).name}\" from Hugging Face dataset {dataset_id}; dataset licence: {licence_id}",
                    tags=[term], description=card.get("title") or info.get("description"), query=query,
                    taxonomy_entry=entry, matched_tokens=text_matches_query(name, [dataset_id], query),
                    extra={"dataset": dataset_id, "original_filename": Path(name).name,
                           "license_scope_note": "dataset-level licence; per-clip licence is not stated"},
                )
                candidate["asset_id"] = make_id("huggingface", hashlib.sha1(f"{dataset_id}/{name}".encode()).hexdigest()[:12])
                candidates.append(candidate)
    source_stat("huggingface")["candidates"] += len(candidates)
    return candidates


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #

def verify_remote(candidates: list[dict[str, Any]]) -> None:
    for candidate in candidates:
        url = candidate.get("download_url")
        if not url:
            continue
        try:
            status, headers, _ = http_request(url, method="HEAD", retries=1, timeout=20)
            candidate["remote_status"] = status
            candidate["remote_content_type"] = headers.get("Content-Type")
        except Exception as exc:  # noqa: BLE001
            candidate["remote_status"] = 0
            candidate["remote_error"] = str(exc)


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover automotive sound candidates.")
    parser.add_argument("--out", default=str(CANDIDATES_PATH))
    parser.add_argument("--max-queries", type=int, default=24,
                        help="number of taxonomy queries to run this invocation")
    parser.add_argument("--per-query", type=int, default=8)
    parser.add_argument("--sources", default="openverse,freesound,internet_archive,wikimedia,github,huggingface",
                        help="comma separated source adapters to run")
    parser.add_argument("--verify-remote", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = Path.cwd() / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    registry = load_json(SOURCES_PATH, {}) or {}
    sources_cfg = {item["name"]: item for item in registry.get("sources", [])}
    requested_sources = {name.strip() for name in args.sources.split(",") if name.strip()}

    state = load_json(DISCOVERY_STATE_PATH, {}) or {}
    state.setdefault("queries", {})
    state.setdefault("runs", [])
    existing_payload = load_json(out_path, {}) or {}
    existing = {item["asset_id"]: item for item in existing_payload.get("candidates", []) if item.get("asset_id")}

    sounds = taxonomy_sounds()
    queue: list[dict[str, Any]] = []
    for entry in sounds:
        for query in entry.get("queries", []):
            queue.append({"query": query, "entry": entry})
    queue.sort(key=lambda item: (state["queries"].get(item["query"], {}).get("last_run") or "", item["query"]))
    selected = queue[: max(0, args.max_queries)]

    new_candidates: list[dict[str, Any]] = []
    run_started = now_iso()
    for item in queue[: max(0, args.max_queries)]:
        query, entry = item["query"], item["entry"]
        for source_name in ("openverse", "freesound", "internet_archive", "wikimedia"):
            if source_name not in requested_sources:
                continue
            config = sources_cfg.get(source_name, {})
            if not config.get("enabled", True):
                continue
            adapter = {
                "openverse": adapter_openverse, "freesound": adapter_freesound,
                "internet_archive": adapter_internet_archive, "wikimedia": adapter_wikimedia,
            }[source_name]
            try:
                source_stat(source_name)
                new_candidates.extend(adapter(query, entry, args.per_query))
            except Exception as exc:  # noqa: BLE001
                stat = source_stat(source_name)
                stat["errors"] += 1
                stat["notes"].append(f"query '{query}': {exc}")
        state["queries"][query] = {
            "last_run": now_iso(),
            "runs": int(state["queries"].get(query, {}).get("runs", 0)) + 1,
        }

    if "github" in requested_sources and sources_cfg.get("github", {}).get("enabled", True):
        try:
            new_candidates.extend(adapter_github(selected[:3], args.per_query))
        except Exception as exc:  # noqa: BLE001
            stat = source_stat("github")
            stat["errors"] += 1
            stat["notes"].append(str(exc))
    if "huggingface" in requested_sources and sources_cfg.get("huggingface", {}).get("enabled", True):
        try:
            new_candidates.extend(adapter_huggingface(selected[:3], args.per_query))
        except Exception as exc:  # noqa: BLE001
            stat = source_stat("huggingface")
            stat["errors"] += 1
            stat["notes"].append(str(exc))
    for discovery_only in ("bbc_sound_effects",):
        if discovery_only in requested_sources:
            source_stat(discovery_only)["notes"].append(
                "recorded as discovery-only: BBC RemArc licence is not commercial-use compatible"
            )

    for candidate in new_candidates:
        asset_id = candidate.get("asset_id")
        if not asset_id:
            continue
        if asset_id in existing:
            previous = existing[asset_id]
            previous["last_seen"] = candidate["last_seen"]
            previous["query"] = candidate["query"]
            previous["label_evidence"] = candidate["label_evidence"]
            previous["matched_tokens"] = candidate["matched_tokens"]
            for key in ("download_url", "alternate_urls", "license", "license_url",
                        "license_raw", "attribution", "filesize", "duration", "filetype"):
                if candidate.get(key) is not None:
                    previous[key] = candidate[key]
            previous["acquisition_allowed"] = candidate["acquisition_allowed"]
            previous["acquisition_reason"] = candidate["acquisition_reason"]
            existing[asset_id] = previous
        else:
            existing[asset_id] = candidate

    merged = list(existing.values())
    if args.verify_remote:
        verify_remote([c for c in merged if c.get("acquisition_status") != "acquired"][:60])

    payload = {
        "schema_version": "1.0",
        "generated_at": now_iso(),
        "candidate_count": len(merged),
        "acquirable_count": sum(1 for c in merged if c.get("acquisition_allowed") and c.get("acquisition_status") != "acquired"),
        "candidates": sorted(merged, key=lambda c: c.get("asset_id") or ""),
    }
    save_json(out_path, payload)

    state["runs"] = (state.get("runs") or [])[-30:]
    state["runs"].append({
        "started_at": run_started, "finished_at": now_iso(),
        "max_queries": args.max_queries, "queries_run": len(selected),
        "sources": SOURCE_STATS, "candidate_count": len(merged),
    })
    save_json(DISCOVERY_STATE_PATH, state)

    print(json.dumps({
        "queries_run": len(selected),
        "new_candidates": len(new_candidates),
        "total_candidates": len(merged),
        "acquirable": payload["acquirable_count"],
        "sources": SOURCE_STATS,
    }, indent=2))
    errors = sum(stat["errors"] for stat in SOURCE_STATS.values())
    if args.strict and errors and not merged:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
