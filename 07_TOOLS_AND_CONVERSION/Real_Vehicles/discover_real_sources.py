#!/usr/bin/env python3
"""Milestone 1 discovery for the Real Automotive GLB Master Collection.

Queries public APIs/catalogues and checks source pages with HEAD/GET (metadata
only - no 3D asset collection is downloaded), then writes the source discovery
database, licensing matrix, vehicle coverage matrix, internal component coverage
matrix, acquisition-ready shortlist, missing coverage report, candidates,
manifest and report.

Unknown licensing stays null (never permitted). No model is marked verified,
no real production vehicle is claimed from a name or repository description, and
no X-Ray Ready claim is made for a model whose GLB was not inspected.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
DATA = BASE / "data"
REPORTS = BASE / "reports"
REGISTRY = BASE / "source_registry.json"
EVIDENCE_DATE = "2026-12-21"
USER_AGENT = "Global-Automotive-3D-Assets-real-discovery/1.0"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
MAX_BYTES = 600_000
FORMAT_TOKENS = ["glb", "gltf", "fbx", "obj", "usd", "usdz", "stl", "blend", "step", "iges", "3ds", "dae"]
UNKNOWN_LICENCE_STATUSES = {
    "per_model_declared_unverified", "account_gated_unverified", "marketplace_per_model_unverified",
    "per_dataset_licence_tag_unverified", "not_stated_in_readme", "not_stated", "unverified",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def dump(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def norm(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()


def norm_key(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")


def sha1(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def http_request(url: str, method: str = "GET", max_bytes: int = MAX_BYTES, timeout: int = 15) -> dict:
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/html, */*"}
    if GITHUB_TOKEN and "api.github.com" in url:
        headers["Authorization"] = "Bearer " + GITHUB_TOKEN
    request = urllib.request.Request(url, headers=headers, method=method)
    result = {"url": url, "method": method, "ok": False, "status": None, "error": None,
              "content_type": "", "bytes_read": 0, "body": b"", "final_url": url}
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = b"" if method == "HEAD" else response.read(max_bytes)
            result.update(ok=True, status=response.status, final_url=response.geturl(),
                          content_type=response.headers.get("Content-Type", ""),
                          bytes_read=len(body), body=body)
    except urllib.error.HTTPError as exc:
        result.update(status=exc.code, error=f"HTTP {exc.code}")
    except Exception as exc:  # noqa: BLE001
        result.update(error=str(exc))
    return result


def get_json(url: str, max_bytes: int = MAX_BYTES) -> tuple[object | None, dict]:
    result = http_request(url, "GET", max_bytes=max_bytes)
    if not result["ok"]:
        return None, result
    try:
        return json.loads(result["body"].decode("utf-8", "replace")), result
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        result.update(ok=False, error=f"invalid JSON: {exc}")
        return None, result


def licence_record(name: object, reference: list[dict]) -> dict | None:
    if name is None:
        return None
    wanted = norm(name)
    if not wanted:
        return None
    aliases = {
        "cc0 1 0": "cc0 1 0", "cc0": "cc0 1 0", "cc0 1 0 universal": "cc0 1 0",
        "cc by 4 0": "cc by 4 0", "cc by 4": "cc by 4 0",
        "cc by sa 4 0": "cc by sa 4 0", "cc by nc 4 0": "cc by nc 4 0",
        "public domain": "public domain", "pd": "public domain",
        "mit": "mit", "apache 2 0": "apache 2 0",
    }
    wanted = aliases.get(wanted, wanted)
    for item in reference:
        if norm(item.get("id")) == wanted:
            return item
    return None


def licence_fields(licence_name: object, licence_status: str, reference: list[dict], evidence: str,
                   licence_url: object) -> dict:
    rec = licence_record(licence_name, reference) if licence_status not in UNKNOWN_LICENCE_STATUSES else None
    if rec is None:
        return {"licence": licence_name if licence_name else None,
                "licence_status": licence_status,
                "licence_url": licence_url if isinstance(licence_url, str) and licence_url.startswith("https://") else None,
                "commercial_use_allowed": None, "redistribution_allowed": None, "attribution_required": None,
                "licence_evidence": evidence, "evidence_date": EVIDENCE_DATE}
    return {"licence": rec["id"], "licence_status": licence_status,
            "licence_url": licence_url if isinstance(licence_url, str) and licence_url.startswith("https://") else None,
            "commercial_use_allowed": rec["commercial"],
            "redistribution_allowed": rec["redistribution"],
            "attribution_required": rec["attribution"],
            "licence_evidence": evidence, "evidence_date": EVIDENCE_DATE}


def detect_formats(text: str) -> list[str]:
    found = []
    low = f" {norm(text)} "
    for token in FORMAT_TOKENS:
        if f" {token} " in low:
            found.append(token)
    return sorted(set(found))


def project_vehicles(registry: dict) -> list[dict]:
    """Load every project vehicle record and dedupe by make/model/generation/year."""
    by_key: dict[str, dict] = {}
    for source in registry["project_vehicle_sources"]:
        rel = source["file"]
        data = load(rel)
        for v in data.get("vehicles") or []:
            if source["kind"] == "complete_vehicle_collection":
                make = v.get("brand") or v.get("manufacturer")
                model = v.get("model")
                generation = v.get("generation")
                year = v.get("model_years")
                record_id = v.get("vehicle_id")
                existing_glb = bool(v.get("glb"))
                existing_images = len(v.get("images") or [])
                existing_note = "collection record; GLB present only if the stored collection entry has a glb object"
            else:
                make = v.get("manufacturer_name") or v.get("manufacturer")
                model = v.get("model")
                generation = v.get("generation")
                year = v.get("model_year")
                record_id = v.get("vehicle_id")
                existing_glb = False
                existing_images = 0
                existing_note = f"existing project record; brand_verified_assets={v.get('brand_verified_assets', 0)}"
            key = norm_key(f"{make} {model} {generation or 'generation-unspecified'} {year or 'year-unspecified'}")
            if not key:
                key = norm_key(f"{source['kind']} {record_id}")
            if key not in by_key:
                by_key[key] = {
                    "coverage_id": key, "make": make, "model": model, "generation": generation,
                    "model_year": year, "sources": [], "existing_context_asset_count": 0,
                    "existing_images_count": 0, "brand_verified_assets": 0,
                    "existing_note": existing_note,
                }
            entry = by_key[key]
            entry["sources"].append({"file": rel, "kind": source["kind"], "record_id": record_id,
                                     "existing_context_glb": existing_glb,
                                     "existing_images": existing_images})
            entry["existing_context_asset_count"] += 1 if existing_glb else 0
            entry["existing_images_count"] += existing_images
            if source["kind"] != "complete_vehicle_collection":
                entry["brand_verified_assets"] += int(v.get("brand_verified_assets") or 0)
    return [by_key[k] for k in sorted(by_key)]


def project_duplicate_records(registry: dict) -> list[dict]:
    """Record project vehicle records that collapse to the same coverage key."""
    seen: dict[str, dict] = {}
    out: list[dict] = []
    for source in registry["project_vehicle_sources"]:
        data = load(source["file"])
        for v in data.get("vehicles") or []:
            if source["kind"] == "complete_vehicle_collection":
                make, model = v.get("brand") or v.get("manufacturer"), v.get("model")
                generation, year, rid = v.get("generation"), v.get("model_years"), v.get("vehicle_id")
            else:
                make, model = v.get("manufacturer_name") or v.get("manufacturer"), v.get("model")
                generation, year, rid = v.get("generation"), v.get("model_year"), v.get("vehicle_id")
            key = norm_key(f"{make} {model} {generation or 'generation-unspecified'} {year or 'year-unspecified'}")
            if not key:
                key = norm_key(f"{source['kind']} {rid}")
            rec = {"coverage_id": key, "file": source["file"], "record_id": rid,
                   "make": make, "model": model, "generation": generation, "model_year": year}
            if key in seen:
                out.append({**rec, "duplicate_of_record_id": seen[key]["record_id"],
                            "duplicate_of_file": seen[key]["file"]})
            else:
                seen[key] = rec
    return out


def base_candidate(candidate_id: str, name: str, source_id: str, source_page_url: str, **extra: object) -> dict:
    candidate = {
        "candidate_id": candidate_id, "name": name, "source_id": source_id,
        "source_page_url": source_page_url, "download_url": None, "formats": [],
        "make": None, "model": None, "generation": None, "production_year": None,
        "acquisition_status": "discovered_only_not_downloaded", "downloaded": False,
        "model_verified": False, "real_production_vehicle": None,
        "url_verified": False, "duplicate_of": None, "matched_queries": [],
        "notes": "",
    }
    candidate.update(extra)
    return candidate


def discover(verify_remote: bool) -> dict:
    registry = load(str(REGISTRY.relative_to(ROOT)))
    refs = registry["licence_reference"]
    sources = registry["sources"]
    queries = registry["discovery_queries"]
    candidates: list[dict] = []
    source_results: list[dict] = []
    dynamic: dict[str, object] = {}
    remote_errors: list[dict] = []

    def add_source_check(source: dict) -> dict:
        check_url = source.get("url") or source.get("api_url")
        result = {"source_id": source["source_id"], "checked_url": check_url, "checked_on": now_iso()}
        if verify_remote and check_url:
            r = http_request(check_url, "HEAD")
            if not r["ok"] and r.get("status") in (403, 405, None):
                r = http_request(check_url, "GET", max_bytes=200_000)
            result.update(ok=r["ok"], http_status=r["status"], error=r["error"],
                          content_type=r["content_type"], final_url=r["final_url"])
            if not r["ok"]:
                remote_errors.append({"source_id": source["source_id"], "url": check_url, "error": r["error"]})
        else:
            result.update(ok=False, http_status=None, error="remote verification not requested",
                          content_type="", final_url=check_url)
        return result

    def add_candidate(c: dict) -> None:
        if any(x["candidate_id"] == c["candidate_id"] for x in candidates):
            return
        candidates.append(c)

    for source in sources:
        sid = source["source_id"]
        source_results.append(add_source_check(source))
        status = source_results[-1]

        if sid == "khronos-gltf-sample-assets" and verify_remote:
            data, r = get_json(source["api_url"])
            names = [item.get("name", "") for item in (data if isinstance(data, list) else [])]
            matched = [n for n in names if any(t in n.lower() for t in ("car", "toy", "vehicle"))]
            raw_base = "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/main/Models/"
            for n in matched:
                readme = http_request(raw_base + urllib.parse.quote(n) + "/README.md", max_bytes=200_000)
                text = readme["body"].decode("utf-8", "replace") if readme["ok"] else ""
                licence_name = "CC-BY-4.0" if "CC-BY-4.0" in text or "CC BY 4.0" in text else (
                    "CC0-1.0" if "CC0" in text or "public domain" in text.lower() else None)
                licence_status = "per_model_verified_in_readme" if licence_name else "not_stated_in_readme"
                fields = licence_fields(licence_name, licence_status, refs,
                                        f"Model README Legal section read at {readme['url'] if readme['ok'] else 'unavailable'}; "
                                        "concept/toy sample, not a production vehicle.", raw_base + n + "/README.md")
                if n.lower() == "carconcept":
                    identity = {"authenticity": "concept_model", "real_production_vehicle": False,
                                "interior_component_coverage": "full interior, 97 named meshes (existing stored metadata)",
                                "x_ray_suitability": "concept_named_parts_verified",
                                "misleading_generic": True}
                    note = "Fictional concept car; never label it as a real production vehicle."
                    cid = "cand-khronos-carconcept"
                elif n.lower() == "toycar":
                    identity = {"authenticity": "toy_model", "real_production_vehicle": False,
                                "interior_component_coverage": "toy model; no complete car interior evidence",
                                "x_ray_suitability": "toy_generic_parts_only",
                                "misleading_generic": True}
                    note = "A toy car; never label it as a real production vehicle."
                    cid = "cand-khronos-toycar"
                else:
                    identity = {"authenticity": "concept_or_sample_model", "real_production_vehicle": None,
                                "interior_component_coverage": "unknown until the GLB is inspected",
                                "x_ray_suitability": "unknown_requires_glb_inspection",
                                "misleading_generic": True}
                    note = "Khronos sample model; not production vehicle by name alone."
                    cid = "cand-khronos-" + norm_key(n)[:40]
                cand = base_candidate(
                    cid, n, sid, source["url"], formats=["glb", "gltf"], formats_declared_in_metadata=["glb", "gltf"],
                    matched_queries=["car", "vehicle", "toy"], **identity, **fields)
                cand["notes"] = note + " NOT downloaded; no X-Ray Ready claim in milestone 1."
                add_candidate(cand)
            status.update(api_checked=True, listed_models=len(names), car_related_models=matched,
                          candidates_added=len(matched))
        elif sid == "mint-originals-ai" and verify_remote:
            r = http_request(source["api_url"], "GET", max_bytes=2_000_000)
            rows = []
            if r["ok"]:
                try:
                    reader = csv.DictReader(io.StringIO(r["body"].decode("utf-8", "replace")))
                    rows = [row for row in reader if any((row.get(k) or "").strip() for k in row)]
                except csv.Error as exc:
                    r.update(ok=False, error=f"CSV error: {exc}")
            status.update(csv_checked=r["ok"], http_status=r["status"], catalogue_rows=len(rows),
                          error=r["error"])
            if r["ok"]:
                fields = licence_fields("CC0-1.0", "declared_by_source_catalogue", refs,
                                        "Existing approved acquisition plan and catalog README declare the Mint catalog and listed models CC0 1.0. Rows are AI-generated generic vehicles.",
                                        source["licence_url"])
                add_candidate(base_candidate(
                    "cand-mint-ai-generic-vehicles", "Mint AI-generated generic vehicles catalogue", sid,
                    source["url"], formats=["glb"], licence_status=fields["licence_status"],
                    licence=fields["licence"], licence_url=fields["licence_url"],
                    commercial_use_allowed=True, redistribution_allowed=True, attribution_required=False,
                    licence_evidence=fields["licence_evidence"], evidence_date=EVIDENCE_DATE,
                    authenticity="generic_ai_generated", real_production_vehicle=False,
                    interior_component_coverage="AI-generated exterior total-shape proxies; no verified interior parts",
                    x_ray_suitability="unknown_requires_glb_inspection", misleading_generic=True,
                    catalog_rows=len(rows),
                    notes="AI-generated generic vehicles; never label one as a real make/model. Not downloaded."))
        elif sid == "polyhaven-models" and verify_remote:
            data, r = get_json(source["api_url"], max_bytes=2_000_000)
            matches = []
            if isinstance(data, dict):
                for asset_id, info in data.items():
                    hay = norm(" ".join([asset_id, str(info.get("name", "")), str(info.get("category", "")),
                                         " ".join(info.get("categories", [])), " ".join(info.get("tags", [])),
                                         str(info.get("description", ""))]))
                    if any(t in hay for t in ("car ", " car", "vehicle", "automotive", "tire", "tyre")):
                        matches.append({"asset_id": asset_id, "name": info.get("name"),
                                        "category": info.get("category")})
            status.update(api_checked=r["ok"], assets_scanned=len(data) if isinstance(data, dict) else 0,
                          vehicle_or_workshop_matches=matches[:20], match_count=len(matches), error=r["error"])
        elif sid == "ambientcg-catalogue" and verify_remote:
            data, r = get_json(source["api_url"], max_bytes=2_000_000)
            assets = (data or {}).get("foundAssets", []) if isinstance(data, dict) else []
            names = [str(a.get("assetId") or a.get("name") or "") for a in assets]
            car = [n for n in names if "car" in n.lower() or "vehicle" in n.lower()]
            status.update(api_checked=r["ok"], assets_scanned=len(assets), car_named_assets=car[:20],
                          match_count=len(car), error=r["error"])
        elif sid == "github-repository-search" and verify_remote:
            found: list[dict] = []
            errors: list[dict] = []
            for query in queries["github_repositories"]:
                url = ("https://api.github.com/search/repositories?q="
                       + urllib.parse.quote(query) + "&per_page=4&sort=stars&order=desc")
                data, r = get_json(url, max_bytes=1_500_000)
                if not isinstance(data, dict):
                    errors.append({"query": query, "error": r.get("error")})
                    continue
                for repo in data.get("items") or []:
                    full_name = repo.get("full_name") or ""
                    if any(x["full_name"] == full_name for x in found):
                        continue
                    spdx = ((repo.get("license") or {}).get("spdx_id") if isinstance(repo.get("license"), dict) else None)
                    if spdx in (None, "NOASSERTION"):
                        spdx = None
                    fields = licence_fields(
                        spdx, "declared_by_github_license_api" if spdx else "not_stated", refs,
                        ("GitHub license API spdx_id " + str(spdx) + " (repository-level, not per-model evidence)"
                         if spdx else "GitHub license API has no detected licence; unknown licence is not permitted"),
                        repo.get("html_url"))
                    desc = repo.get("description") or ""
                    formats = detect_formats(desc + " " + " ".join(repo.get("topics") or []))
                    c = base_candidate(
                        "cand-gh-" + sha1(full_name.lower())[:14], full_name, sid, repo.get("html_url") or "",
                        source_repo=full_name, description=desc, formats=formats,
                        formats_declared_in_metadata=formats, license_spdx=spdx,
                        make=None, model=None, generation=None, production_year=None,
                        authenticity="unverified_repository_candidate", real_production_vehicle=None,
                        interior_component_coverage="unknown until repository files are inspected",
                        x_ray_suitability="unknown_requires_glb_inspection",
                        misleading_generic=None,
                        matched_queries=[query],
                        **fields,
                        notes="Repository metadata only; no model file URL was inspected or downloaded. "
                              "A GitHub licence alone does not verify a real vehicle or an X-Ray Ready model.")
                    add_candidate(c)
                    found.append({"full_name": full_name, "html_url": repo.get("html_url"),
                                  "description": desc, "license": spdx, "query": query,
                                  "stargazers": repo.get("stargazers_count"), "size_kb": repo.get("size")})
            status.update(queries_run=len(queries["github_repositories"]), api_checked=True,
                          candidates_found=len(found), errors=errors)
            dynamic["github_search"] = {"queries": queries["github_repositories"], "repositories": found[:80],
                                        "errors": errors}
        elif sid == "huggingface-dataset-search" and verify_remote:
            results: list[dict] = []
            errors = []
            for query in queries["huggingface_datasets"]:
                url = "https://huggingface.co/api/datasets?search=" + urllib.parse.quote(query) + "&limit=5"
                data, r = get_json(url, max_bytes=1_500_000)
                if not isinstance(data, list):
                    errors.append({"query": query, "error": r.get("error")})
                    continue
                for ds in data:
                    dsid = ds.get("id") or ""
                    if any(x["id"] == dsid for x in results):
                        continue
                    tags = ds.get("tags") or []
                    licence_tag = next((t.split(":", 1)[1] for t in tags if str(t).lower().startswith("license:")), None)
                    fields = licence_fields(licence_tag, "per_dataset_licence_tag_unverified", refs,
                                            "Dataset licence tag is an uploader declaration; it needs the dataset card check before acquisition.",
                                            "https://huggingface.co/datasets/" + dsid if dsid else None)
                    add_candidate(base_candidate(
                        "cand-hf-" + sha1(dsid.lower())[:14], dsid, sid,
                        "https://huggingface.co/datasets/" + dsid if dsid else "https://huggingface.co/datasets",
                        source_dataset=dsid, formats=[], authenticity="unverified_dataset_candidate",
                        real_production_vehicle=None, interior_component_coverage="unknown until dataset files are inspected",
                        x_ray_suitability="unknown_requires_glb_inspection", misleading_generic=None,
                        matched_queries=[query], **fields,
                        notes="Dataset title/tags only; no files inspected or downloaded; licence tag is unverified."))
                    results.append({"id": dsid, "query": query, "tags": tags[:12],
                                    "downloads": ds.get("downloads"), "licence_tag": licence_tag})
            status.update(queries_run=len(queries["huggingface_datasets"]), api_checked=True,
                          datasets_found=len(results), errors=errors)
            dynamic["huggingface"] = {"queries": queries["huggingface_datasets"], "datasets": results, "errors": errors}
        elif sid == "wikimedia-commons-3d" and verify_remote:
            results = []
            errors = []
            for query in queries["wikimedia_commons"]:
                url = ("https://commons.wikimedia.org/w/api.php?action=query&list=search&srsearch="
                       + urllib.parse.quote(query) + "&srnamespace=6&srlimit=4&format=json")
                data, r = get_json(url)
                if not isinstance(data, dict) or "query" not in data:
                    errors.append({"query": query, "error": (data or {}).get("error", {}).get("info") if isinstance(data, dict) and isinstance((data or {}).get("error"), dict) else r.get("error")})
                    continue
                titles = [x.get("title") for x in data["query"].get("search", []) if x.get("title")]
                for title in titles:
                    info_url = ("https://commons.wikimedia.org/w/api.php?action=query&titles="
                                + urllib.parse.quote(title) + "&prop=imageinfo&iiprop=url|mime|size|extmetadata&format=json")
                    meta, mr = get_json(info_url)
                    page = {}
                    if isinstance(meta, dict):
                        pages = (meta.get("query") or {}).get("pages", {})
                        page = next(iter(pages.values()), {}) if isinstance(pages, dict) else {}
                    imageinfo = (page.get("imageinfo") or [{}])[0] if isinstance(page, dict) else {}
                    extmeta = imageinfo.get("extmetadata") or {}
                    short = ((extmeta.get("LicenseShortName") or {}).get("value") if isinstance(extmeta, dict) else None)
                    lic_url = ((extmeta.get("LicenseUrl") or {}).get("value") if isinstance(extmeta, dict) else None)
                    mime = imageinfo.get("mime") or ""
                    file_url = imageinfo.get("url")
                    ext = title.rsplit(".", 1)[-1].lower() if "." in title else ""
                    formats = [ext] if ext in FORMAT_TOKENS else (["stl"] if "sla" in mime else (["glb"] if "gltf" in mime else []))
                    fields = licence_fields(short, "per_file_verified_via_api_extmetadata" if short else "not_stated", refs,
                                            f"Commons imageinfo extmetadata for {title}; mime {mime or 'unknown'}; not downloaded or inspected.",
                                            lic_url if isinstance(lic_url, str) and lic_url.startswith("https://") else "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")))
                    add_candidate(base_candidate(
                        "cand-commons-" + sha1(title.lower())[:14], title, sid,
                        "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                        download_url=file_url if isinstance(file_url, str) and file_url.startswith("https://") else None,
                        url_verified=False, formats=formats, formats_observed_in_api=formats,
                        mime=mime, file_size_bytes=imageinfo.get("size"), authenticity="unverified_commons_file",
                        real_production_vehicle=None, interior_component_coverage="unknown until the 3D file is inspected",
                        x_ray_suitability="unknown_requires_glb_inspection", misleading_generic=None,
                        matched_queries=[query], **fields,
                        notes="Commons search/file metadata only; licence read from extmetadata; file not downloaded or inspected."))
                    results.append({"title": title, "query": query, "licence": short, "licence_url": lic_url,
                                    "mime": mime, "size": imageinfo.get("size"), "formats": formats})
            status.update(queries_run=len(queries["wikimedia_commons"]), api_checked=True,
                          files_found=len(results), errors=errors)
            dynamic["wikimedia_commons"] = {"queries": queries["wikimedia_commons"], "files": results, "errors": errors}
        elif sid == "oem-press-portals" and verify_remote:
            pages = []
            for page_url in queries["oem_press_pages"]:
                r = http_request(page_url, "GET", max_bytes=500_000)
                text = r["body"].decode("utf-8", "replace").lower() if r["ok"] else ""
                hits = {t: text.count(t) for t in ("3d model", "glb", "gltf", "fbx", "usd", "download 3d")}
                pages.append({"url": page_url, "ok": r["ok"], "status": r["status"], "error": r["error"],
                              "bytes_read": r["bytes_read"], "term_counts": hits,
                              "mentions_3d_model_terms": any(v > 0 for v in hits.values())})
            status.update(pages_checked=len(pages), pages_with_3d_terms=sum(1 for p in pages if p["mentions_3d_model_terms"]),
                          api_checked=True)
            dynamic["oem_press_pages"] = pages

    # Deduplicate discovered candidates by exact normalized URL or normalized name+source.
    url_seen: dict[str, str] = {}
    dups: list[dict] = []
    for c in candidates:
        key = norm_key(c.get("source_page_url") or c.get("source_url") or "")
        name_key = norm_key(c.get("name") or "")
        c["duplicate_key"] = "url:" + key if key else "name:" + name_key
        if key and key in url_seen:
            c["duplicate_of"] = url_seen[key]
            dups.append({"candidate_id": c["candidate_id"], "duplicate_of": url_seen[key],
                         "key": c["duplicate_key"]})
        elif key:
            url_seen[key] = c["candidate_id"]

    vehicles = project_vehicles(registry)
    project_dups = project_duplicate_records(registry)
    candidate_index = {c["candidate_id"]: c for c in candidates}
    all_groups = registry["component_groups"]
    vehicle_rows = []
    internal_rows = []
    for v in vehicles:
        matched = []
        for c in candidates:
            text = norm(" ".join([c.get("name") or "", c.get("description") or "",
                                  " ".join(c.get("matched_queries") or [])]))
            make = norm(v.get("make"))
            model = norm(v.get("model"))
            if make and model and make in text and model in text:
                matched.append(c["candidate_id"])
        matched = sorted(set(matched))[:12]
        real_status = "unverified_candidate_only" if matched else "not_found_in_checked_sources"
        vehicle_rows.append({
            "coverage_id": v["coverage_id"], "make": v["make"], "model": v["model"],
            "generation": v["generation"], "model_year": v["model_year"],
            "project_sources": v["sources"], "existing_context_asset_count": v["existing_context_asset_count"],
            "existing_images_count": v["existing_images_count"],
            "brand_verified_assets": v["brand_verified_assets"],
            "existing_note": v["existing_note"],
            "real_model_found": False, "real_model_status": real_status,
            "real_model_candidate_ids": matched,
            "licence_status": "not_acquired_no_model",
            "internal_component_status": "missing_all_groups",
            "x_ray_ready": False,
            "notes": "No real brand-specific complete model has been acquired or verified yet; "
                     "generic/concept sources and repository search hits are not counted as real.",
        })
        internal_rows.append({
            "coverage_id": v["coverage_id"], "make": v["make"], "model": v["model"],
            "generation": v["generation"], "model_year": v["model_year"],
            "present_groups": [], "missing_groups": list(all_groups),
            "x_ray_ready": False,
            "blocker": "No real complete vehicle GLB acquired or inspected; X-Ray Ready needs separated interior/mechanical meshes.",
            "candidate_ids": matched,
        })

    # Rank sources by authenticity, completeness, licensing clarity and feasibility.
    authenticity = {"github_sample_library": 2, "github_mirror_public": 2, "github_parts_library": 1,
                    "catalog_public": 1, "public_asset_api": 1, "dynamic_search": 3, "community_model_library": 3,
                    "marketplace": 3, "cad_library": 2, "oem_portal": 2}
    completeness = {"concept_named_parts_verified": 4, "full_interior": 4, "generic_parts_only": 2,
                    "unknown_requires_glb_inspection": 2, "prop_only_not_vehicle": 1, "not_applicable": 0}
    feasibility = {"direct_download_verified": 5, "direct_url_but_licence_unverified": 4, "catalogue_only": 3,
                   "search_only": 3, "portal_page_check_only": 3, "account_required": 2, "paid_marketplace": 1}
    ranking = []
    for s in sources:
        sid = s["source_id"]
        auth = authenticity.get(s["category"], 2)
        if s.get("contains_real_production_vehicles") is False:
            auth = min(auth, 2)
        comp = completeness.get(s.get("x_ray_suitability", "unknown_requires_glb_inspection"), 2)
        if "concept" in s.get("interior_coverage", "").lower() and "full interior" in s.get("interior_coverage", "").lower():
            comp = 4
        lic_status = s.get("licence_status", "")
        if lic_status in ("verified_in_licence_file", "verified_on_source_page"):
            lic = 5
        elif lic_status == "per_model_verified_in_readme":
            lic = 4
        elif lic_status in ("declared_by_source_catalogue", "declared_by_github_license_api",
                            "per_file_verified_via_api_extmetadata"):
            lic = 3
        elif lic_status in ("per_model_declared_unverified", "per_model_declared_unverified"):
            lic = 2
        elif lic_status in UNKNOWN_LICENCE_STATUSES:
            lic = 1
        else:
            lic = 0
        feas = feasibility.get(s.get("acquisition_feasibility"), 2)
        total = round(auth * 0.30 + comp * 0.25 + lic * 0.25 + feas * 0.20, 2)
        if s.get("misleading_generic_model_risk") == "high":
            total = round(max(0.0, total - 0.3), 2)
        ranking.append({
            "source_id": sid, "name": s["name"], "category": s["category"],
            "authenticity_score": auth, "completeness_score": comp, "licensing_clarity_score": lic,
            "acquisition_feasibility_score": feas, "weighted_score": total,
            "role": ("concept_reference" if sid == "khronos-gltf-sample-assets" else
                     "generic_component_source" if sid in ("nvidia-simready-parts", "kayquer-car-parts", "kayquer-wheels-tires") else
                     "generic_proxy_source" if sid == "mint-originals-ai" else
                     "workshop_prop_source" if sid in ("polyhaven-models", "ambientcg-catalogue") else
                     "real_brand_review_only" if s.get("real_brand_models_may_exist") else
                     "component_cad_review_only" if s["category"] == "cad_library" else
                     "oem_portal_review_only" if s["category"] == "oem_portal" else
                     "dynamic_search_source"),
            "rationale": "No source has verified real-production complete car files yet; this score ranks discovery readiness, not vehicle authenticity of a stored asset.",
        })
    ranking.sort(key=lambda x: (-x["weighted_score"], x["source_id"]))
    for i, item in enumerate(ranking, 1):
        item["rank"] = i

    licensing_sources = []
    for s in sources:
        licensing_sources.append({
            "source_id": s["source_id"], "name": s["name"],
            "licence_status": s["licence_status"], "licence": s["licence"],
            "licence_url": s.get("licence_url"), "licence_evidence": s["licence_evidence"],
            "evidence_date": s["evidence_date"], "commercial_use_allowed": s["commercial_use_allowed"],
            "redistribution_allowed": s["redistribution_allowed"],
            "attribution_required": s["attribution_required"],
            "access": s["access"], "notes": s["notes"],
        })

    shortlist_sources = []
    for s in sources:
        ready = (s.get("access") == "direct_no_account" and s.get("direct_download_verified") is True
                 and s.get("licence_status") not in UNKNOWN_LICENCE_STATUSES
                 and s.get("commercial_use_allowed") is not None
                 and s.get("redistribution_allowed") is not None)
        shortlist_sources.append({
            "source_id": s["source_id"], "name": s["name"], "category": s["category"],
            "acquisition_ready": ready,
            "role": ranking[[x["source_id"] for x in ranking].index(s["source_id"])]["role"],
            "licence": s["licence"], "commercial_use_allowed": s["commercial_use_allowed"],
            "redistribution_allowed": s["redistribution_allowed"],
            "formats": s["formats"],
            "reason": ("Direct download URL and licence evidence recorded; usable for concept/component/generic acquisition in later milestones."
                       if ready else
                       "Not acquisition-ready yet: access/locked licence or unverified per-model/download evidence."),
        })
    shortlist_sources.sort(key=lambda x: (not x["acquisition_ready"],
                                         next((r["rank"] for r in ranking if r["source_id"] == x["source_id"]), 99)))

    # Shortlisted candidates: only those whose source is acquisition-ready and whose licence is clear.
    ready_ids = {x["source_id"] for x in shortlist_sources if x["acquisition_ready"]}
    shortlist_candidates = []
    for c in candidates:
        if c["source_id"] in ready_ids and c.get("commercial_use_allowed") is not None \
                and c.get("redistribution_allowed") is not None:
            shortlist_candidates.append({
                "candidate_id": c["candidate_id"], "name": c["name"], "source_id": c["source_id"],
                "source_page_url": c["source_page_url"], "download_url": c.get("download_url"),
                "formats": c["formats"], "licence": c["licence"],
                "commercial_use_allowed": c["commercial_use_allowed"],
                "redistribution_allowed": c["redistribution_allowed"],
                "real_production_vehicle": c.get("real_production_vehicle"),
                "authenticity": c.get("authenticity"),
                "acquisition_role": ("generic_proxy_only" if c.get("real_production_vehicle") is False else
                                     "unverified_real_vehicle_candidate"),
                "requires_before_acquisition": "Inspect the model file, confirm per-model licence and interior/part meshes; this milestone did not download it.",
                "notes": c.get("notes", ""),
            })

    real_shortlist = [c for c in shortlist_candidates
                      if c.get("real_production_vehicle") is True and c.get("authenticity", "").endswith("verified")]
    misleading = [{"candidate_id": c["candidate_id"], "name": c["name"], "source_id": c["source_id"],
                   "note": c.get("notes") or c.get("misleading_generic_note") or ""}
                  for c in candidates if c.get("misleading_generic") is True]

    counts = {
        "project_vehicles": len(vehicle_rows),
        "sources_registered": len(sources),
        "sources_direct_no_account": sum(1 for s in sources if s["access"] == "direct_no_account"),
        "sources_account_or_paid": sum(1 for s in sources if s["access"] not in ("direct_no_account", "public_web_account_not_required")),
        "sources_licence_verified_clear": sum(1 for s in sources if s["licence_status"] not in UNKNOWN_LICENCE_STATUSES),
        "sources_licence_unverified_or_unknown": sum(1 for s in sources if s["licence_status"] in UNKNOWN_LICENCE_STATUSES),
        "sources_acquisition_ready": sum(1 for x in shortlist_sources if x["acquisition_ready"]),
        "candidates_discovered": len(candidates),
        "candidates_unverified_real_brand": sum(1 for c in candidates if c.get("real_production_vehicle") is None),
        "candidates_generic_or_concept": sum(1 for c in candidates if c.get("real_production_vehicle") is False),
        "candidates_misleading_generic": len(misleading),
        "duplicates_detected": len(dups) + len(project_dups),
        "real_complete_vehicles_acquired": 0,
        "real_complete_vehicles_verified": 0,
        "real_x_ray_ready_vehicles": 0,
        "vehicles_without_real_model": sum(1 for v in vehicle_rows if not v["real_model_found"]),
        "remote_errors": len(remote_errors),
    }

    source_db = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "verification_mode": "remote API/HEAD/page metadata checks only; no 3D asset file downloaded",
        "project_vehicle_records": len(vehicles), "counts": counts,
        "sources": [{**s, "discovery_check": next((x for x in source_results if x["source_id"] == s["source_id"]), {})}
                    for s in sources],
        "dynamic_queries": dynamic,
        "candidates": candidates,
        "duplicates": dups,
        "project_record_duplicates": project_dups,
        "misleading_generic_models": misleading,
        "source_ranking": ranking,
        "remote_errors": remote_errors,
        "notes": [
            "No GLB/glTF/FBX/OBJ/USD file was downloaded in this milestone.",
            "Candidates are discovered_only_not_downloaded; they are never counted as stored assets or verified models.",
            "Unknown licensing is stored as null, never true.",
            "No real production vehicle is claimed from a name, repository description or search result.",
            "X-Ray Ready is not claimed for any model in this milestone; it requires an acquired-GLB inspection and separated interior parts.",
        ],
    }
    licensing = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "rule": "Unknown licensing is null and is never recorded as permitted. A licence is a source/candidate-level statement; it does not verify a model file.",
        "licence_reference": refs,
        "counts": {"sources": len(licensing_sources),
                   "licence_verified_clear": counts["sources_licence_verified_clear"],
                   "licence_unverified_or_unknown": counts["sources_licence_unverified_or_unknown"],
                   "candidates_with_licence": sum(1 for c in candidates if c.get("licence")),
                   "candidates_unknown_licence": sum(1 for c in candidates if not c.get("licence") or c.get("commercial_use_allowed") is None)},
        "sources": licensing_sources,
        "candidates": [{"candidate_id": c["candidate_id"], "name": c["name"], "source_id": c["source_id"],
                        "licence_status": c.get("licence_status"), "licence": c.get("licence"),
                        "licence_url": c.get("licence_url"), "licence_evidence": c.get("licence_evidence"),
                        "evidence_date": c.get("evidence_date"),
                        "commercial_use_allowed": c.get("commercial_use_allowed"),
                        "redistribution_allowed": c.get("redistribution_allowed"),
                        "attribution_required": c.get("attribution_required")}
                       for c in candidates],
    }
    vehicle_matrix = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "rule": "Every project vehicle record is listed. real_model_found is false unless a real brand-specific complete vehicle GLB was acquired and verified; no model is claimed from a name.",
        "counts": {"vehicles": len(vehicle_rows),
                   "with_real_complete_model": 0,
                   "without_real_model": counts["vehicles_without_real_model"],
                   "with_unverified_candidate_only": sum(1 for v in vehicle_rows if v["real_model_status"] == "unverified_candidate_only"),
                   "with_existing_generic_or_context_glb": sum(1 for v in vehicle_rows if v["existing_context_asset_count"] > 0)},
        "vehicles": vehicle_rows,
    }
    internal_matrix = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "rule": "A component group is present only after a real vehicle GLB was acquired and its separated meshes inspected. Missing groups are listed explicitly; no placeholder is counted.",
        "component_groups": all_groups,
        "counts": {"vehicles": len(internal_rows), "fully_covered_vehicles": 0,
                   "vehicles_missing_all_groups": len(internal_rows), "x_ray_ready_vehicles": 0},
        "source_candidate_coverage": [{"candidate_id": c["candidate_id"], "name": c["name"],
                                       "source_id": c["source_id"],
                                       "interior_component_coverage": c.get("interior_component_coverage"),
                                       "x_ray_suitability": c.get("x_ray_suitability"),
                                       "x_ray_ready": False,
                                       "evidence": "Discovery metadata only; no GLB inspected or downloaded in milestone 1."}
                                      for c in candidates],
        "vehicles": internal_rows,
    }
    shortlist = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "rule": "Acquisition-ready means a direct, no-account source URL was verified and its licence evidence permits redistribution/commercial use. It does not mean a real vehicle model has been acquired or verified.",
        "counts": {"sources_acquisition_ready": counts["sources_acquisition_ready"],
                   "shortlisted_candidates": len(shortlist_candidates),
                   "real_vehicle_candidates_verified": len(real_shortlist)},
        "real_vehicle_acquisition_ready": real_shortlist,
        "real_vehicle_shortlist_note": "No real brand-specific complete vehicle candidate is verified yet; GitHub/HF/Commons hits need file and per-model licence checks before acquisition. The list is intentionally empty rather than filled from a name.",
        "sources": shortlist_sources,
        "candidates": shortlist_candidates,
        "excluded_reasons": [
            "Account-gated sources (Sketchfab, Free3D, GrabCAD, 3D Warehouse, Blend Swap) are review-only until login and per-model licence checks are recorded.",
            "Paid marketplaces (TurboSquid, CGTrader, Hum3D) are not redistributable by default.",
            "OEM press portals are checked for 3D/GLB mentions only; no download URL or licence verified.",
            "Repository-search/Hugging Face/Commons candidates have no file URL + per-model licence + interior inspection yet.",
        ],
    }
    missing = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "phase_complete": False,
        "gate_reason": "Coverage is not complete: no real brand-specific complete vehicle GLB has been acquired or verified; every project vehicle lacks real internal-part coverage and X-Ray readiness evidence.",
        "counts": counts,
        "missing_part_groups": all_groups,
        "vehicles_without_real_model": [v["coverage_id"] for v in vehicle_rows if not v["real_model_found"]],
        "vehicles_with_unverified_candidate_only": [v["coverage_id"] for v in vehicle_rows if v["real_model_status"] == "unverified_candidate_only"],
        "sources_without_verified_real_vehicle": [s["source_id"] for s in sources if s.get("contains_real_production_vehicles") is not True],
        "sources_without_interior_or_mechanical_coverage": [s["source_id"] for s in sources if s.get("x_ray_suitability") not in ("concept_named_parts_verified",)],
        "oem_3d_library_gap": "No OEM press portal page was verified to offer a public downloadable complete-vehicle 3D model and licence in this milestone.",
        "next_acquisition_targets": [
            {"source_ids": [s["source_id"] for s in shortlist_sources if s["acquisition_ready"]],
             "purpose": "Confirm file URL, per-model licence and actual interior/part meshes; do not count concept/generic as real production.",
             "blocked_by": "Milestone 2 (automated acquisition) and per-model file inspection."},
            {"source_ids": [s["source_id"] for s in sources if s.get("access") != "direct_no_account"],
             "purpose": "Account-gated/paid review only; needs the source's per-model licence and download URL recorded before acquisition.",
             "blocked_by": "Account/paid access and per-model licence evidence."},
        ],
    }
    manifest = {
        "schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
        "title": registry["title"], "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
        "milestone_status": "registry_licensing_evidence_and_coverage_gaps_documented_pending_validation",
        "phase_complete": False,
        "phase_gate": "The phase stays open until real vehicle coverage and file quality are documented; this milestone has registry/candidates only and has downloaded no 3D assets.",
        "storage_layout": registry["storage_layout"],
        "deliverables": {
            "source_discovery_database": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/source_discovery.json",
            "licensing_matrix": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/licensing_matrix.json",
            "vehicle_coverage_matrix": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/vehicle_coverage_matrix.json",
            "internal_component_coverage": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/internal_component_coverage.json",
            "acquisition_shortlist": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/acquisition_shortlist.json",
            "missing_coverage_report": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/missing_coverage_report.json",
            "candidates": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/candidates.json",
            "report": "07_TOOLS_AND_CONVERSION/Real_Vehicles/reports/MILESTONE_1_REPORT.md",
        },
        "counts": counts,
        "validation_command": "python3 07_TOOLS_AND_CONVERSION/Real_Vehicles/validate_real_registry.py --write",
        "validation_report": "07_TOOLS_AND_CONVERSION/Real_Vehicles/data/validation_report.json",
        "tests": "tests.test_real_vehicle_sources",
        "limitations": [
            "No real production vehicle GLB was acquired or verified in this milestone.",
            "No X-Ray Ready real vehicle is claimed.",
            "Repository search and dataset hits are unverified candidates, not stored assets.",
        ],
    }

    return {
        "source_discovery": source_db, "licensing": licensing, "vehicles": vehicle_matrix,
        "internal": internal_matrix, "shortlist": shortlist, "missing": missing,
        "candidates": {"schema_version": "1.0", "phase": registry["phase"], "milestone": "1",
                       "generated_on": now_iso(), "evidence_date": EVIDENCE_DATE,
                       "counts": counts, "candidates": candidates},
        "manifest": manifest,
    }


def write_report(outputs: dict) -> str:
    counts = outputs["manifest"]["counts"]
    ranking = outputs["source_discovery"]["source_ranking"]
    lines = [
        "# Milestone 1 — Real vehicle GLB source discovery report",
        "",
        f"Evidence date: {EVIDENCE_DATE}. No 3D asset collection was downloaded in this milestone.",
        "This milestone documents the source registry, licence evidence and coverage gaps; the phase is **not COMPLETE**.",
        "",
        "## Counts",
        "",
        f"- Project vehicles covered by the matrices: **{counts['project_vehicles']}**",
        f"- Sources registered: **{counts['sources_registered']}** "
        f"(direct no-account: {counts['sources_direct_no_account']}, "
        f"account/paid: {counts['sources_account_or_paid']})",
        f"- Sources with clear verified licence evidence: **{counts['sources_licence_verified_clear']}**; "
        f"unverified/unknown licence: **{counts['sources_licence_unverified_or_unknown']}**",
        f"- Acquisition-ready sources: **{counts['sources_acquisition_ready']}**",
        f"- Discovered candidates (not downloaded): **{counts['candidates_discovered']}**; "
        f"duplicates detected: **{counts['duplicates_detected']}**",
        f"- Real complete vehicle GLBs acquired: **{counts['real_complete_vehicles_acquired']}**; "
        f"X-Ray Ready real vehicles: **{counts['real_x_ray_ready_vehicles']}**",
        f"- Project vehicles without a real model: **{counts['vehicles_without_real_model']}** of {counts['project_vehicles']}",
        f"- Remote check errors recorded: **{counts['remote_errors']}** (errors are evidence gaps, not verified assets)",
        "",
        "## Source ranking (discovery readiness, not vehicle authenticity)",
        "",
        "| Rank | Source | Auth | Complete | Licence | Feasibility | Score | Role |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in ranking:
        lines.append(f"| {r['rank']} | {r['name']} | {r['authenticity_score']} | {r['completeness_score']} | "
                     f"{r['licensing_clarity_score']} | {r['acquisition_feasibility_score']} | {r['weighted_score']} | {r['role']} |")
    lines += [
        "",
        "## Honest findings",
        "",
        "- Khronos CarConcept is a fictional concept car with a full interior and named meshes; it is a concept/X-Ray reference, not a real production vehicle. ToyCar is a toy.",
        "- NVIDIA SimReady and Kayquer are generic/measured component sources, not complete vehicles; Mint originals are AI-generated generic vehicle proxies.",
        "- Poly Haven and ambientCG are props/materials sources, not complete cars.",
        "- GitHub/Hugging Face/Wikimedia Commons searches produce unverified candidates only; no file, per-model licence or interior geometry was inspected in this milestone.",
        "- Account-gated and paid marketplaces (Sketchfab, Free3D, Blend CAD/3D Warehouse, TurboSquid, CGTrader, Hum3D, GrabCAD, TraceParts, 3Dfindit) are review-only until login/licence evidence is recorded.",
        "- OEM press portals were page-checked for 3D/GLB mentions; no public OEM complete-vehicle download URL or licence is claimed unless recorded in `source_discovery.json`.",
        "",
        "## Gate",
        "",
        outputs["missing"]["gate_reason"],
        "",
        "Milestone 2 (automated acquisition and conversion) must acquire and inspect real files; the phase stays open.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    verify = "--verify-remote" in os.environ.get("REAL_VEHICLES_VERIFY", "") or "--verify-remote" in __import__("sys").argv
    outputs = discover(verify_remote=verify)
    DATA.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    names = {
        "source_discovery": "source_discovery.json",
        "licensing": "licensing_matrix.json",
        "vehicles": "vehicle_coverage_matrix.json",
        "internal": "internal_component_coverage.json",
        "shortlist": "acquisition_shortlist.json",
        "missing": "missing_coverage_report.json",
        "candidates": "candidates.json",
        "manifest": "manifest.json",
    }
    for key, name in names.items():
        dump(DATA / name, outputs[key])
    (REPORTS / "MILESTONE_1_REPORT.md").write_text(write_report(outputs), encoding="utf-8")
    print(json.dumps({"status": "generated", "verify_remote": verify,
                      "counts": outputs["manifest"]["counts"],
                      "files_written": [str((DATA / n).relative_to(ROOT)) for n in names.values()]},
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
