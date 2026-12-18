#!/usr/bin/env python3
"""Probe the approved sources for Phase 3 candidate pools and write a compact inventory.

Writes 06_METADATA/Acquisition/source_probe.json with:
  * Hugging Face SimReady GLB directory: prefix histogram, keyword hits for
    HVAC / fasteners / engine / electrical terms, and the automotive prefixes
    already mapped;
  * Mint CC0 catalog: keyword buckets, size buckets and the smallest unstored
    car models with their download URLs;
  * kayquer GitHub repos: every repo that looks automotive, its license and
    GLB count;
  * GitHub repository search for manufacturer-specific models (BMW, Mercedes,
    Toyota, Hyundai, Kia, Peugeot, Iran Khodro, SAIPA, Pars Khodro ...): top
    matches with their declared licence;
  * vinish.dev packs: slugs decoded from the page's embedded data blob.
Never downloads a model file; it only reads catalog and metadata APIs.
"""
from __future__ import annotations

import base64
import csv
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "06_METADATA" / "Acquisition" / "source_probe.json"
USER_AGENT = "Global-Automotive-3D-Assets probe/1.0"
PERMITTED = {"cc0-1.0", "cc-by-4.0", "cc-by-sa-4.0", "mit", "apache-2.0", "other", "public-domain"}

KEYWORDS = {
    "hvac": ["hvac", "air condition", "ac compressor", "evaporator", "condenser", "blower", "heater core", "duct", "climate", "vent"],
    "fasteners": ["bolt", "nut", "washer", "clip", "bracket", "connector", "fastener", "screw", "rivet", "clamp", "stud"],
    "engine": ["crankshaft", "camshaft", "cylinder head", "valve", "timing chain", "timing belt", "oil pump", "water pump", "fuel injector", "turbocharger", "intercooler", "intake manifold", "exhaust manifold", "piston", "flywheel", "engine"],
    "electrical": ["ecu", "tcu", "abs module", "sensor", "alternator", "starter", "wiring harness", "harness", "inverter", "electric motor", "battery module", "battery pack", "battery", "control module", "bms"],
}
BRANDS = ["BMW", "Mercedes-Benz", "Toyota", "Hyundai", "Kia", "Peugeot", "Iran Khodro", "SAIPA", "Pars Khodro"]
VINISH_PACKS = ["car-parts", "engines-and-motors", "low-poly-cars", "classic-cars", "drift-and-drag-cars", "quad-bikes-and-atvs"]


def fetch(url: str, timeout: int = 60, retries: int = 2) -> tuple[int, dict, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    last = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers or {}), b""
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (attempt + 1))
    return 0, {}, b""


def next_link(link_header: str | None, base: str) -> str | None:
    for part in (link_header or "").split(","):
        if 'rel="next"' in part:
            return urllib.parse.urljoin(base, part.split(";")[0].strip().strip("<>"))
    return None


def probe_hf() -> dict:
    url = "https://huggingface.co/api/datasets/codepawl/simready-glb/tree/main/glb?limit=1000"
    entries: list[dict] = []
    for _ in range(12):
        status, headers, body = fetch(url)
        if status != 200:
            return {"error": f"HTTP {status}"}
        entries.extend(json.loads(body.decode("utf-8")))
        nxt = next_link(headers.get("Link") or headers.get("link"), url)
        if not nxt:
            break
        url = nxt
    prefixes: dict[str, dict] = defaultdict(lambda: {"count": 0, "bytes": 0, "examples": []})
    keyword_hits: dict[str, list[dict]] = {name: [] for name in KEYWORDS}
    total_bytes = 0
    for entry in entries:
        path = entry.get("path", "")
        if not path.lower().endswith(".glb"):
            continue
        stem = Path(path).stem
        size = int(entry.get("size") or 0)
        total_bytes += size
        prefix = stem.split("_")[0].lower()
        bucket = prefixes[prefix]
        bucket["count"] += 1
        bucket["bytes"] += size
        if len(bucket["examples"]) < 4:
            bucket["examples"].append(stem)
        low = stem.lower()
        for name, words in KEYWORDS.items():
            if any(word.replace(" ", "_") in low or word in low for word in words):
                if len(keyword_hits[name]) < 400:
                    keyword_hits[name].append({"id": stem, "bytes": size, "prefix": prefix})
    top = sorted(prefixes.items(), key=lambda kv: -kv[1]["count"])
    return {
        "glb_file_count": sum(v["count"] for v in prefixes.values()),
        "glb_total_bytes": total_bytes,
        "prefix_count": len(prefixes),
        "prefixes_top": [{"prefix": k, "count": v["count"], "bytes": v["bytes"], "examples": v["examples"]} for k, v in top[:70]],
        # Every prefix, compact: "prefix:count:bytes:example-id". Used by the
        # Phase 4 discovery coverage so a missing keyword is checked against
        # every prefix and the first example file name can be quoted.
        "prefixes_all": [
            f"{k}:{v['count']}:{v['bytes']}:{v['examples'][0] if v['examples'] else ''}"
            for k, v in top
        ],
        "prefixes_other_count": sum(v["count"] for k, v in top[70:]),
        "keyword_hits": {k: {"count": len(v), "sample": v[:20]} for k, v in keyword_hits.items()},
    }


def probe_mint(existing_sources: set[str]) -> dict:
    status, _, body = fetch("https://mint.gg/free-3d-models/category/cars/vehicles.csv")
    if status != 200:
        return {"error": f"HTTP {status}"}
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    buckets: dict[str, dict] = {name: {"count": 0, "bytes": 0, "samples": []} for name in KEYWORDS}
    size_buckets = {"<=1MB": [0, 0], "1-2MB": [0, 0], "2-3MB": [0, 0], ">3MB": [0, 0]}
    smallest: list[dict] = []
    remaining_bytes = 0
    remaining_count = 0
    for row in rows:
        name = (row.get("vehicle") or "").strip()
        page = (row.get("source_page") or "").strip()
        slug = page.rstrip("/").rsplit("/", 1)[-1]
        size = int(row["glb_bytes"]) if (row.get("glb_bytes") or "").isdigit() else 0
        low = name.lower()
        for bucket_name, words in KEYWORDS.items():
            if any(word in low for word in words):
                bucket = buckets[bucket_name]
                bucket["count"] += 1
                bucket["bytes"] += size
                if len(bucket["samples"]) < 12:
                    bucket["samples"].append({"name": name, "slug": slug, "bytes": size})
        if f"https://mint.gg/free-3d-models/{slug}" in existing_sources:
            continue
        remaining_count += 1
        remaining_bytes += size
        key = "<=1MB" if size <= 1_000_000 else "1-2MB" if size <= 2_000_000 else "2-3MB" if size <= 3_000_000 else ">3MB"
        size_buckets[key][0] += 1
        size_buckets[key][1] += size
        if not any(word in low for word in KEYWORDS["hvac"] + KEYWORDS["fasteners"]):
            smallest.append({"slug": slug, "name": name, "bytes": size, "glb_url": (row.get("glb_url") or "").strip()})
    smallest.sort(key=lambda item: item["bytes"])
    return {
        "csv_rows": len(rows),
        "unstored_count": remaining_count,
        "unstored_bytes": remaining_bytes,
        "unstored_by_size": {k: {"count": v[0], "bytes": v[1]} for k, v in size_buckets.items()},
        "keyword_buckets": buckets,
        "smallest_unstored": smallest[:60],
    }


def probe_kayquer() -> list[dict]:
    status, _, body = fetch("https://api.github.com/users/kayquer/repos?per_page=100")
    if status != 200:
        return []
    repos = json.loads(body.decode("utf-8"))
    interesting = []
    for repo in repos:
        name = repo.get("name", "")
        description = (repo.get("description") or "")
        if not re.search(r"car|auto|vehicle|rally|engine|tire|wheel|tiro|roda", f"{name} {description}", re.I):
            continue
        license_key = (repo.get("license") or {}).get("spdx_id")
        tree_status, _, tree_body = fetch(
            f"https://api.github.com/repos/kayquer/{name}/git/trees/{repo.get('default_branch', 'main')}?recursive=1"
        )
        glbs = 0
        glb_bytes = 0
        if tree_status == 200:
            for entry in json.loads(tree_body.decode("utf-8")).get("tree", []):
                if entry.get("type") == "blob" and entry.get("path", "").lower().endswith(".glb"):
                    glbs += 1
                    glb_bytes += int(entry.get("size") or 0)
        interesting.append({
            "repo": name,
            "license": license_key,
            "glb_count": glbs,
            "glb_bytes": glb_bytes,
            "description": description[:160],
        })
    return sorted(interesting, key=lambda r: -r["glb_count"])


def probe_brands() -> dict:
    results: dict[str, list[dict]] = {}
    for brand in BRANDS:
        query = urllib.parse.quote(f"{brand} 3d model glb")
        status, _, body = fetch(f"https://api.github.com/search/repositories?q={query}&sort=stars&per_page=8")
        matches: list[dict] = []
        if status == 200:
            for repo in json.loads(body.decode("utf-8")).get("items", []):
                license_key = ((repo.get("license") or {}).get("spdx_id") or "").lower()
                matches.append({
                    "repo": repo.get("full_name"),
                    "license": license_key or "none-declared",
                    "license_ok": license_key in PERMITTED,
                    "stars": repo.get("stargazers_count"),
                    "size_kb": repo.get("size"),
                    "description": (repo.get("description") or "")[:140],
                })
        results[brand] = matches
        time.sleep(2.0)
    return results


def probe_vinish() -> dict:
    out: dict[str, dict] = {}
    for pack in VINISH_PACKS:
        url = f"https://vinish.dev/free-3d-models/{pack}"
        status, _, body = fetch(url)
        if status != 200:
            out[pack] = {"error": f"HTTP {status}"}
            continue
        html = body.decode("utf-8", errors="replace")
        slugs: set[str] = set()
        for blob in re.findall(r"data:text/javascript;base64,([A-Za-z0-9+/=]+)", html):
            try:
                text = base64.b64decode(blob).decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                continue
            for match in re.finditer(r"https://[a-z0-9.-]*vinish[^\"\\\\]*?/([a-z0-9-]+)/([a-z0-9-]+)\.(?:webp|png|jpg)", text):
                if match.group(1) == pack:
                    slugs.add(match.group(2))
        out[pack] = {"slug_count": len(slugs), "slugs": sorted(slugs)[:40]}
    return out


def probe_polyhaven() -> dict:
    """Poly Haven models: 522 CC0 models, read from the public assets API."""
    status, _, body = fetch("https://api.polyhaven.com/assets?t=models")
    if status != 200:
        return {"error": f"HTTP {status}"}
    catalogue = json.loads(body.decode("utf-8"))
    words = ("automotive", "car", "vehicle", "garage", "workshop", "multimeter", "voltmeter",
             "oscilloscope", "obd", "scanner", "diagnostic", "tyre", "tire", "wheel", "battery",
             "compressor", "generator", "wrench", "fuel", "radiator", "hose", "cable", "sensor")
    categories: dict[str, int] = defaultdict(int)
    relevant: list[dict] = []
    for ident, entry in catalogue.items():
        if not isinstance(entry, dict):
            continue
        category = str(entry.get("category") or "")
        categories[category.split("/")[0] or "unknown"] += 1
        haystack = f"{ident} {' '.join(str(t) for t in entry.get('tags') or [])} {category}".lower()
        if any(word in haystack for word in words):
            relevant.append({
                "id": ident,
                "name": entry.get("name"),
                "category": category,
                "polycount": entry.get("polycount"),
            })
    return {
        "model_count": len(catalogue),
        "top_categories": [{"category": k, "count": v}
                           for k, v in sorted(categories.items(), key=lambda kv: -kv[1])[:12]],
        "automotive_related_count": len(relevant),
        "automotive_related": sorted(relevant, key=lambda r: str(r["id"]))[:80],
        "license": "CC0-1.0",
        "license_evidence_url": "https://polyhaven.com/license",
        "note": "The Poly Haven licence page states that all of its assets are CC0 1.0 (public domain, "
                "credit appreciated but not required). The public API is used under its API Terms. A name or "
                "tag match is a candidate only and is never acquired without its licence and file check.",
    }


def probe_ambientcg() -> dict:
    """ambientCG: CC0 1.0 PBR materials and 3D models, counted from its public API."""
    out: dict = {}
    for kind, key in (("Material", "materials"), ("3DModel", "models_3d")):
        status, _, body = fetch(f"https://ambientcg.com/api/v2/full_json?type={kind}&limit=1")
        if status != 200:
            out[key] = {"error": f"HTTP {status}"}
            continue
        document = json.loads(body.decode("utf-8"))
        out[key] = {"asset_count": document.get("numberOfResults")}
    out.update({
        "license": "CC0-1.0",
        "license_evidence_url": "https://docs.ambientcg.com/license/",
        "note": "ambientCG publishes its textures and 3D models under CC0 1.0 (credit optional). Only the "
                "catalogue counts are read here; its assets are PBR materials and props, not vehicle parts, "
                "and none is stored yet.",
    })
    return out


def probe_openverse() -> dict:
    """Openverse: a CC-licensed 2D image index, queried for workshop and dashboard subjects."""
    terms = ["obd-ii scanner", "elm327 adapter", "multimeter", "car instrument cluster",
             "car dashboard", "engine sensor"]
    hits: dict[str, dict] = {}
    for term in terms:
        query = urllib.parse.urlencode({"q": term, "license": "cc0,by", "page_size": 1})
        status, _, body = fetch(f"https://api.openverse.org/v1/images/?{query}")
        if status != 200:
            hits[term] = {"error": f"HTTP {status}"}
            continue
        document = json.loads(body.decode("utf-8"))
        hits[term] = {"result_count": document.get("result_count")}
    return {
        "queries": hits,
        "license_filter": "cc0,by (CC0 1.0 and CC BY only)",
        "license_evidence_url": "https://openverse.org/",
        "note": "Openverse indexes CC-licensed 2D images (not 3D models). It is a candidate source for the "
                "2D illustration and dashboard-image groups: each image's own licence and creator must be read "
                "from the record before any acquisition, and no image is stored yet.",
    }


def probe_hf_search() -> dict:
    """Hugging Face datasets: search terms for automotive 3D datasets and their licence tags."""
    terms = ["automotive 3d", "car parts glb", "vehicle glb", "obd diagnostics"]
    hits: dict[str, dict] = {}
    for term in terms:
        query = urllib.parse.urlencode({"search": term, "limit": 20})
        status, _, body = fetch(f"https://huggingface.co/api/datasets?{query}")
        if status != 200:
            hits[term] = {"error": f"HTTP {status}"}
            continue
        rows = json.loads(body.decode("utf-8"))
        licences: dict[str, int] = {}
        for row in rows:
            for tag in row.get("tags") or []:
                if isinstance(tag, str) and tag.startswith("license:"):
                    key = tag.split(":", 1)[1]
                    licences[key] = licences.get(key, 0) + 1
        hits[term] = {
            "datasets": len(rows),
            "licence_tags": dict(sorted(licences.items())),
            "example_datasets": [row.get("id") for row in rows[:5]],
        }
    return {
        "queries": hits,
        "note": "Dataset search only. A dataset licence tag is the uploader's declaration and still has to "
                "be checked against the dataset card before any file is acquired.",
    }


def probe_khronos() -> dict:
    """KhronosGroup/glTF-Sample-Assets: the sample models and their per-model licence policy."""
    status, _, body = fetch("https://api.github.com/repos/KhronosGroup/glTF-Sample-Assets/contents/Models")
    if status != 200:
        return {"error": f"HTTP {status}"}
    entries = json.loads(body.decode("utf-8"))
    names = sorted(str(entry.get("name")) for entry in entries if entry.get("type") == "dir")
    automotive = [name for name in names if re.search(r"car|vehicle|wheel|tire|tyre|motor", name, re.I)]
    return {
        "model_count": len(names),
        "automotive_named": automotive,
        "license": "per model (each model README has a Legal section: CC0 1.0 or CC BY 4.0)",
        "license_evidence_url": "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept",
        "note": "A model is only acquired when its own README states a redistribution-permitting licence; "
                "the repository already stores the Khronos concept car and toy car.",
    }


def main() -> int:
    existing = set()
    for meta_path in sorted(ROOT.rglob("metadata.json")):
        if "07_TOOLS_AND_CONVERSION" in meta_path.parts:
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(meta.get("source_url"), str):
            existing.add(meta["source_url"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        hf_future = pool.submit(probe_hf)
        mint_future = pool.submit(probe_mint, existing)
        kayquer_future = pool.submit(probe_kayquer)
        brands_future = pool.submit(probe_brands)
        vinish_future = pool.submit(probe_vinish)
        polyhaven_future = pool.submit(probe_polyhaven)
        ambientcg_future = pool.submit(probe_ambientcg)
        openverse_future = pool.submit(probe_openverse)
        hf_search_future = pool.submit(probe_hf_search)
        khronos_future = pool.submit(probe_khronos)
        probe = {
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "note": "Inventory only: no model file was downloaded. Licences still need to be verified per asset before any acquisition.",
            "huggingface_simready": hf_future.result(),
            "mint_catalog": mint_future.result(),
            "kayquer_repos": kayquer_future.result(),
            "github_brand_search": brands_future.result(),
            "vinish_packs": vinish_future.result(),
            "polyhaven_models": polyhaven_future.result(),
            "ambientcg": ambientcg_future.result(),
            "openverse_images": openverse_future.result(),
            "huggingface_dataset_search": hf_search_future.result(),
            "khronos_sample_assets": khronos_future.result(),
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(probe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    hf = probe["huggingface_simready"]
    print("HF glb files:", hf.get("glb_file_count"), "prefixes:", hf.get("prefix_count"))
    fastener_words = ("bolt", "nut", "screw", "washer", "clip", "bracket", "connector", "fasten")
    print("fastener-named prefixes:", [
        entry for entry in hf.get("prefixes_all", [])
        if entry.split(":")[0].startswith(fastener_words)
    ])
    print("kayquer repos:", len(probe["kayquer_repos"]))
    print("vinish:", {k: v.get("slug_count") for k, v in probe["vinish_packs"].items()})
    print("polyhaven models:", probe["polyhaven_models"].get("model_count"),
          "automotive-related:", probe["polyhaven_models"].get("automotive_related_count"))
    print("ambientcg:", probe["ambientcg"].get("materials"), probe["ambientcg"].get("models_3d"))
    print("khronos models:", probe["khronos_sample_assets"].get("model_count"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
