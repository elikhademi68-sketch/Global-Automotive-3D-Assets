#!/usr/bin/env python3
"""Phase 3 engine: autonomous global automotive GLB completion.

Standard library only. Builds on the Phase 2 engine and registry without
rewriting any previously validated record. Adds broader source discovery,
real-vehicle acquisition, explicit quality classes (A/B/C/D), licence
classification, X-Ray readiness scoring and coverage/generation analysis.
Unknown licensing is never assumed permitted.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "07_TOOLS_AND_CONVERSION" / "Real_Vehicles"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import acquire_real_vehicles as base  # noqa: E402
import acquire_global_vehicles as v1  # noqa: E402
import phase2_engine as eng  # noqa: E402

GLOBAL = ROOT / "GLOBAL_VEHICLE_ASSETS"
MANIFESTS = GLOBAL / "MANIFESTS"
REPORTS = GLOBAL / "REPORTS"
DEFAULT_RELEASE_TAG = "global-vehicle-glb-v3"
PHASE3_ORIGIN = "global_completion_phase3"
PHASE3_RELEASE_PREFIX = "global-vehicle-glb-v3"

VEHICLE_TOKENS_PHASE3 = set(eng.VEHICLE_TOKENS) | {
    "saloon", "hatch", "hatchback", "limo", "roadster", "convertible", "cabriolet",
    "offroad", "off roader", "pickuptruck", "dragster", "hotrod", "hot rod", "kart",
    "sportscar", "sports car", "musclecar", "muscle car", "classiccar", "classic car",
    "racecar", "race car", "track car", "street car", "concept car", "compact car",
    "family car", "city car", "luxury car", "police car", "rally car",
}
EXCLUDE_PATH_TOKENS_PHASE3 = set(eng.EXCLUDE_PATH_TOKENS) | {
    "texture", "textures", "material", "materials", "license", "licence", "readme",
    "thumbnail", "thumbnails", "preview", "previews", "screenshot", "screenshots",
    "icon", "icons", "image", "images", "photo", "photos", "texture_pack",
}
BLOCKED_SOURCES = [
    {
        "source_id": "nhtsa_vpic", "url": "https://vpic.nhtsa.dot.gov/api/",
        "kind": "catalog_only_source", "status": "blocked_http_403_or_catalog_only",
        "reason": "NHTSA vPIC is a catalog metadata source; it does not host downloadable GLBs. HTTP 403 responses are recorded as source health and never as missing coverage.",
    },
    {
        "source_id": "sketchfab", "url": "https://sketchfab.com/",
        "kind": "account_gated_asset_library", "status": "blocked_login_required",
        "reason": "Public Sketchfab API is used for metadata only; downloading the original GLB requires an authenticated session, so models are not counted as acquired.",
    },
    {
        "source_id": "poly-pizza", "url": "https://poly.pizza/",
        "kind": "asset_library", "status": "blocked_api_key_required",
        "reason": "Bulk models need an API key or manual download; no unauthenticated acquisition adapter exists in this standard-library pipeline.",
    },
    {
        "source_id": "free3d", "url": "https://free3d.com/",
        "kind": "account_gated_asset_library", "status": "blocked_login_and_licence_checks",
        "reason": "Account login and per-model licence checks are required before downloading and redistributing.",
    },
    {
        "source_id": "grabcad", "url": "https://grabcad.com/",
        "kind": "account_gated_asset_library", "status": "blocked_login_and_licence_checks",
        "reason": "Engineer/community CAD downloads need login and often have per-model terms; not acquired.",
    },
    {
        "source_id": "blend-swap", "url": "https://www.blendswap.com/",
        "kind": "account_gated_asset_library", "status": "blocked_login_required",
        "reason": "Login is required to download blends; conversion of blends is also outside the stdlib converter.",
    },
    {
        "source_id": "cgtrader-turbosquid", "url": "https://www.cgtrader.com/",
        "kind": "commercial_marketplace", "status": "blocked_paid_or_login",
        "reason": "Commercial marketplaces require purchase or an account; licence terms are per asset.",
    },
    {
        "source_id": "arnayg-redline-js", "url": "https://github.com/ArnayG/redline",
        "kind": "javascript_shape_catalogue", "status": "blocked_js_geometry_not_exported",
        "reason": "53 real manufacturer names are JavaScript shape definitions; no exported GLB is present and executing the geometry builder is not a reliable standard-library conversion. Remains queued, not counted.",
    },
    {
        "source_id": "tevy-dev-stale-v2", "url": "https://tevy.dev/models/",
        "kind": "cc0_generic_source", "status": "blocked_stale_urls",
        "reason": "Four previously recorded /v2/lod0.glb URLs returned HTTP 404; the current lod0.glb URL pattern was used for the remaining tevy models. Those four rejected stale candidates are not missing coverage.",
    },
    {
        "source_id": "noidex0-fh6-model-tools", "url": "https://github.com/noidex0/fh6-model-tools",
        "kind": "converter_tools_no_bundled_models", "status": "blocked_external_game_files",
        "reason": "The repository converts Forza Horizon 6 car models when the game files are supplied; it contains no bundled model binaries and the game files are not redistributable here.",
    },
    {
        "source_id": "salochi-oth-car-toolkit", "url": "https://github.com/Salochi/oth-car-toolkit",
        "kind": "converter_tools_no_bundled_models", "status": "blocked_external_game_files",
        "reason": "The repo contains Blender/Python conversion tools and profiles (4Runner, Tacoma, Baja Bug) but no GLB/glTF/OBJ/STL files are bundled in the tree.",
    },
    {
        "source_id": "joegaffey-car-model-workbench", "url": "https://github.com/joegaffey/car-model-workbench",
        "kind": "browser_model_workbench", "status": "blocked_no_bundled_model_blobs",
        "reason": "The workbench imports/edits user car meshes and stores model versions in its own store; no static model file is present in the repository tree.",
    },
    {
        "source_id": "babylonjs-assets-car", "url": "https://github.com/BabylonJS/Assets/blob/master/meshes/car.glb",
        "kind": "generic_asset_library", "status": "blocked_unverified_real_identity",
        "reason": "meshes/car.glb exists under the CC BY 4.0 asset library, but the model is a demo car whose make/model/real-production identity is not established; it is not counted as a real production vehicle.",
    },
    {
        "source_id": "khronos-toycar", "url": "https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/ToyCar",
        "kind": "generic_sample_asset", "status": "generic_not_real",
        "reason": "CC0 ToyCar is a generic toy car, not a real production vehicle; the generic ToyCar GLB was already acquired and classified as GENERIC, never inflating real coverage.",
    },
    {
        "source_id": "fbx-format", "url": "https://github.com/",
        "kind": "unsupported_format", "status": "blocked_converter_limitation",
        "reason": "The standard-library converter supports GLB, glTF, OBJ and STL only. Binary FBX candidates are queued; no fake GLB is generated from FBX.",
    },
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def write_json(path: Path, payload: Any) -> None:
    orig = eng.write_json
    orig(path, payload)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# Curated Phase 3 sources (verified from the repository trees and model pages)
# --------------------------------------------------------------------------
CURATED_CANDIDATES: list[dict[str, Any]] = [
    {
        "source_id": "github-mrdoob-threejs",
        "source_repo": "mrdoob/three.js",
        "source_branch": "dev",
        "source_candidate_id": "ferrari-458-italia",
        "source_name": "Ferrari 458 Italia",
        "brand": "Ferrari", "model": "458 Italia",
        "year": None, "generation": None, "variant": None,
        "country_hint": "Italy", "is_real": True, "is_concept": False,
        "source_kind": "github_explicit_real_model",
        "file_path": "examples/models/gltf/ferrari.glb",
        "source_url": "https://github.com/mrdoob/three.js/blob/dev/examples/models/gltf/ferrari.glb",
        "source_page": "https://threejs.org/examples/webgl_materials_car.html",
        "author": "vicent091036 (Sketchfab) / three.js authors",
        "credit": "Ferrari 458 Italia model by vicent091036 (Sketchfab), used in three.js examples; three.js repository MIT licence.",
        "license_raw": "MIT", "license_id": "MIT", "license_group": "COMMERCIAL_ALLOWED",
        "licence_info": v1.global_license_info("MIT"),
        "licence_evidence": "three.js LICENSE (MIT) https://github.com/mrdoob/three.js/blob/dev/LICENSE covers the repository; examples/webgl_materials_car.html explicitly says 'Ferrari 458 Italia model by vicent091036' and credits the Sketchfab model. Per-model licence is not separately stated, so the repository MIT licence is the recorded evidence.",
        "authenticity_evidence": "three.js official example page webgl_materials_car.html names 'Ferrari 458 Italia' and its model author vicent091036; file is examples/models/gltf/ferrari.glb; brand model identified as a real production Ferrari 458 Italia.",
        "thumbnail_url": None,
    },
    {
        "source_id": "github-esmailkeyhan24-car-showroom-3d",
        "source_repo": "EsmailKeyhan24/Car_Showroom_3D",
        "source_branch": "main",
        "source_candidate_id": "peugeot-207-car",
        "source_name": "Peugeot 207",
        "brand": "Peugeot", "model": "207",
        "year": None, "generation": None, "variant": None,
        "country_hint": "France", "is_real": True, "is_concept": False,
        "source_kind": "github_manual_unknown_license",
        "file_path": "model/207/glb/207car.glb",
        "source_url": "https://github.com/EsmailKeyhan24/Car_Showroom_3D/blob/main/model/207/glb/207car.glb",
        "source_page": "https://github.com/EsmailKeyhan24/Car_Showroom_3D",
        "author": "EsmailKeyhan24",
        "credit": "Car_Showroom_3D — per-asset licence not stated (UNKNOWN_OR_UNVERIFIED)",
        "license_raw": "unknown", "license_group": "UNKNOWN_OR_UNVERIFIED",
        "licence_info": eng.unknown_license_info("licence not stated", "https://github.com/EsmailKeyhan24/Car_Showroom_3D"),
        "licence_evidence": "No repository LICENSE and no model licence file for model/207; the repository README describes a virtual car showroom with GLTF models but states no per-asset licence. Recorded as UNKNOWN_OR_UNVERIFIED; commercial use is not assumed.",
        "authenticity_evidence": "File model/207/glb/207car.glb and directory model/207 identify the Peugeot 207, a real production vehicle; repository README describes exploring 3D car models. No OEM affiliation is claimed.",
        "thumbnail_url": None,
    },
    {
        "source_id": "github-esmailkeyhan24-car-showroom-3d",
        "source_repo": "EsmailKeyhan24/Car_Showroom_3D",
        "source_branch": "main",
        "source_candidate_id": "peugeot-207-saloon",
        "source_name": "Peugeot 207 Saloon",
        "brand": "Peugeot", "model": "207 Saloon",
        "year": None, "generation": None, "variant": "saloon",
        "country_hint": "France", "is_real": True, "is_concept": False,
        "source_kind": "github_manual_unknown_license",
        "file_path": "model/saloon/glb/Peugeot207saloon.glb",
        "source_url": "https://github.com/EsmailKeyhan24/Car_Showroom_3D/blob/main/model/saloon/glb/Peugeot207saloon.glb",
        "source_page": "https://github.com/EsmailKeyhan24/Car_Showroom_3D",
        "author": "EsmailKeyhan24",
        "credit": "Car_Showroom_3D — Peugeot 207 Saloon — per-asset licence not stated (UNKNOWN_OR_UNVERIFIED)",
        "license_raw": "unknown", "license_group": "UNKNOWN_OR_UNVERIFIED",
        "licence_info": eng.unknown_license_info("licence not stated", "https://github.com/EsmailKeyhan24/Car_Showroom_3D"),
        "licence_evidence": "No repository LICENSE and no per-model licence file for model/saloon; README states no licence. Recorded as UNKNOWN_OR_UNVERIFIED; commercial use and redistribution are not assumed.",
        "authenticity_evidence": "File model/saloon/glb/Peugeot207saloon.glb identifies the Peugeot 207 Saloon, a real production vehicle body style; repository README describes 3D car models in a showroom.",
        "thumbnail_url": None,
    },
    {
        "source_id": "github-esmailkeyhan24-car-showroom-3d",
        "source_repo": "EsmailKeyhan24/Car_Showroom_3D",
        "source_branch": "main",
        "source_candidate_id": "ford-mustang-rtr-spec-5-concept",
        "source_name": "2015 Ford Mustang RTR Spec 5 Concept",
        "brand": "Ford", "model": "Mustang RTR Spec 5",
        "year": 2015, "generation": None, "variant": "RTR Spec 5 Concept",
        "country_hint": "United States", "is_real": False, "is_concept": True,
        "source_kind": "github_concept_model_with_licence",
        "file_path": "model/lancrozar/scene.gltf",
        "source_url": "https://github.com/EsmailKeyhan24/Car_Showroom_3D/blob/main/model/lancrozar/scene.gltf",
        "source_page": "https://sketchfab.com/3d-models/2015-ford-mustang-rtr-spec-5-concept-a0bd597c9eee447f9bdbc232dbd909b8",
        "author": "Ddiaz Design (https://sketchfab.com/ddiaz-design)",
        "credit": "This work is based on '2015 Ford Mustang RTR Spec 5 Concept' by Ddiaz Design, licensed under CC-BY-NC-SA-4.0.",
        "license_raw": "CC-BY-NC-SA-4.0", "license_id": "CC-BY-NC-SA-4.0",
        "license_group": "NON_COMMERCIAL_ONLY",
        "licence_info": v1.global_license_info("CC-BY-NC-SA-4.0"),
        "licence_evidence": "model/lancrozar/license.txt (in the repository tree) states: title '2015 Ford Mustang RTR Spec 5 Concept', source Sketchfab, author Ddiaz Design, license type CC-BY-NC-SA-4.0, credit required, no commercial use, modified versions must carry the same license.",
        "authenticity_evidence": "model/lancrozar/license.txt identifies the asset as '2015 Ford Mustang RTR Spec 5 Concept' and credits Ddiaz Design; it is a concept/tuned show car based on the real Ford Mustang, so it is classified CONCEPT_VEHICLE and never counted as a production car.",
        "thumbnail_url": None,
    },
    {
        "source_id": "github-crazycompanyinc-nexus-3d-showcase",
        "source_repo": "crazycompanyinc/nexus-3d-showcase",
        "source_branch": "main",
        "source_candidate_id": "nissan-skyline-gt-r",
        "source_name": "Nissan Skyline GT-R",
        "brand": "Nissan", "model": "Skyline GT-R",
        "year": None, "generation": None, "variant": None,
        "country_hint": "Japan", "is_real": True, "is_concept": False,
        "source_kind": "github_stated_cc_attribution_vehicle",
        "file_path": "models/skyline.glb",
        "source_url": "https://github.com/crazycompanyinc/nexus-3d-showcase/blob/main/models/skyline.glb",
        "source_page": "https://github.com/crazycompanyinc/nexus-3d-showcase",
        "author": "NEXUS / crazycompanyinc (original Sketchfab author not stated on the page)",
        "credit": "Nissan Skyline GT-R — NEXUS 3D Model Showcase — index.html says models are from Sketchfab under CC Attribution",
        "license_raw": "CC-BY", "license_id": "CC-BY-4.0", "license_group": "COMMERCIAL_ALLOWED",
        "licence_info": v1.global_license_info("CC-BY-4.0"),
        "licence_evidence": "index.html footer says 'Models from Sketchfab (CC Attribution)' and the CTA says 'All Models Free on Sketchfab' and 'Download the models directly from Sketchfab (CC Attribution)'. The exact CC-BY version and per-model Sketchfab source page are not linked for skyline.glb; recorded as CC-BY-4.0 with attribution required.",
        "authenticity_evidence": "index.html model card names 'Nissan Skyline GT-R' with tag 'Vehicle' and 'Real 3D Models — Sketchfab'; models/skyline.glb is loaded by that card; identified as a real production Nissan Skyline GT-R.",
        "thumbnail_url": None,
    },
]


def curated_phase3_candidates(known: dict[str, tuple[str, str | None]],
                               previous: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], set[str]]:
    """Return verified curated candidates, source-health rows and their repo names."""
    existing_urls = {str(r.get("download_url")) for r in previous if r.get("download_url")}
    existing_keys = {(str(r.get("source_id")), str(r.get("source_candidate_id"))) for r in previous}
    tree_cache: dict[str, tuple[dict[str, dict[str, Any]], str | None]] = {}
    meta_cache: dict[str, tuple[dict[str, Any] | None, str | None]] = {}
    sources: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    repos_seen: set[str] = set()
    by_source: dict[str, list[dict[str, Any]]] = {}
    for spec in CURATED_CANDIDATES:
        repo = spec["source_repo"]
        if repo not in meta_cache:
            meta_cache[repo] = eng._repo_meta(repo)
            meta, _err = meta_cache[repo]
            branch = str((meta or {}).get("default_branch") or spec["source_branch"])
            tree_cache[repo] = eng._probe_tree(repo, branch)
            spec_branch = branch
            repos_seen.add(repo.lower())
            by_source.setdefault(spec["source_id"], []).append({})
            meta_info = meta or {}
            lic_obj = meta_info.get("license") if isinstance(meta_info.get("license"), dict) else {}
            sources.append({
                "source_id": spec["source_id"], "repo": repo, "branch": branch,
                "url": f"https://github.com/{repo}", "kind": spec["source_kind"],
                "health_status": "degraded" if (meta_cache[repo][1] or tree_cache[repo][1]) else "ok",
                "errors": [x for x in (meta_cache[repo][1], tree_cache[repo][1]) if x],
                "http_403_observed": False, "treated_as_missing": False,
                "license_status": "known" if spec.get("license_id") else "unknown",
                "license_evidence": spec.get("licence_evidence"),
                "api_spdx": lic_obj.get("spdx_id") if lic_obj else None,
                "candidates_found": 0, "acquired_models": 0, "rejected": 0,
                "checked_on": now_iso(),
                "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
            })
        meta, _meta_error = meta_cache[repo]
        tree, _tree_error = tree_cache[repo]
        branch = str((meta or {}).get("default_branch") or spec["source_branch"])
        path = str(spec["file_path"])
        info = tree.get(path)
        cand = copy.deepcopy(spec)
        cand["source_branch"] = branch
        cand["download_url"] = v1.raw_url(repo, branch, path)
        cand["original_filename"] = Path(path).name
        cand["file_exists_in_tree"] = bool(info) if tree else None
        cand["size_hint_bytes"] = (info or {}).get("size") if isinstance(info, dict) else None
        cand["licence_evidence_date"] = now_iso()[:10]
        if repo.lower() == "esmailkeyhan24/car_showroom_3d" and path.startswith("model/lancrozar/"):
            cand["size_hint_bytes"] = 994699 + 3260020
            cand["licence_evidence"] = cand["licence_evidence"]
        key = (str(cand["source_id"]), str(cand["source_candidate_id"]))
        if key in existing_keys or cand["download_url"] in existing_urls:
            continue
        candidates.append(cand)
    for src in sources:
        src["candidates_found"] = sum(1 for c in candidates if c.get("source_id") == src["source_id"])
    return candidates, sources, repos_seen


# --------------------------------------------------------------------------
# Broader dynamic GitHub discovery
# --------------------------------------------------------------------------
PHASE3_QUERIES = [
    "ferrari glb", "lamborghini glb", "porsche glb", "bmw glb", "mercedes benz glb",
    "audi glb", "tesla glb", "toyota glb", "honda glb", "nissan glb",
    "mustang glb", "corvette glb", "ford glb", "chevrolet glb", "volkswagen glb",
    "real car glb", "real vehicle glb", "car glb model", "vehicle glb model",
    "car 3d model glb", "supercar glb", "car gltf model", "vehicle gltf model",
    "car obj model", "car stl model", "car 3d assets", "automotive glb",
    "sports car glb", "racing car glb",
]


def dynamic_phase3_candidates(known: dict[str, tuple[str, str | None]],
                                skip_repos: set[str], max_repos: int = 48,
                                max_candidates: int = 32) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    sources: list[dict[str, Any]] = []
    real_candidates: list[dict[str, Any]] = []
    other_candidates: list[dict[str, Any]] = []
    query_log: list[dict[str, Any]] = []
    seen_repos: set[str] = set()
    seen_candidate_ids: set[str] = set()
    known_repo_keys = {str(x).lower() for x in skip_repos if x}
    manual_keys = {r.lower() for r in eng.MANUAL_REPOS}
    for query in PHASE3_QUERIES:
        if len(seen_repos) >= max_repos or len(real_candidates) + len(other_candidates) >= max_candidates:
            break
        url = ("https://api.github.com/search/repositories?q=" + urllib.parse.quote(query)
               + "&per_page=4&sort=stars")
        data, error = v1.github_json(url)
        item_log: dict[str, Any] = {"query": query, "error": error, "repositories": []}
        if error or not isinstance(data, dict):
            query_log.append(item_log)
            continue
        query_repos = 0
        for item in data.get("items") or []:
            if not isinstance(item, dict):
                continue
            full = str(item.get("full_name") or "")
            if not full:
                continue
            low = full.lower()
            if low in seen_repos or low in known_repo_keys or low in manual_keys:
                continue
            if query_repos >= 2:
                break
            seen_repos.add(low)
            item_log["repositories"].append(full)
            query_repos += 1
            if len(seen_repos) >= max_repos or len(real_candidates) + len(other_candidates) >= max_candidates:
                break
            repo_meta, meta_error = eng._repo_meta(full)
            if meta_error or not isinstance(repo_meta, dict):
                sources.append({
                    "source_id": "github-" + base.lower_slug(full), "repo": full,
                    "url": f"https://github.com/{full}", "kind": "github_phase3_discovery",
                    "health_status": "degraded", "errors": [meta_error or "no repository metadata"],
                    "http_403_observed": "403" in str(meta_error), "treated_as_missing": False,
                    "license_status": "unknown", "license_evidence": "repository metadata could not be read",
                    "candidates_found": 0, "acquired_models": 0, "rejected": 0,
                    "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
                continue
            branch = str(repo_meta.get("default_branch") or "main")
            tree, tree_error = eng._probe_tree(full, branch)
            if tree_error or not tree:
                sources.append({
                    "source_id": "github-" + base.lower_slug(full), "repo": full,
                    "branch": branch, "url": f"https://github.com/{full}",
                    "kind": "github_phase3_discovery", "health_status": "degraded",
                    "errors": [tree_error or "empty tree"], "http_403_observed": "403" in str(tree_error),
                    "treated_as_missing": False, "license_status": "unknown",
                    "license_evidence": "repository tree could not be read", "candidates_found": 0,
                    "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
                continue
            license_obj = repo_meta.get("license") if isinstance(repo_meta.get("license"), dict) else {}
            spdx = str(license_obj.get("spdx_id") or "") if license_obj else ""
            license_files = [p for p in tree if Path(p).name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))]
            supported = v1.global_license_info(spdx or "").get("supported") is True
            if "NOASSERTION" in spdx.upper():
                supported = False
            if supported and license_files:
                info = v1.global_license_info(spdx)
                group = eng.license_group_for(info.get("license_id"))
                evidence = (f"GitHub API repository licence {spdx}; tree contains {', '.join(license_files[:3])}; "
                            "persisted per-file evidence. Repository-level licence covers this file and is recorded; "
                            "any per-model author credit is kept in the record.")
            else:
                info = eng.unknown_license_info(spdx or "licence not stated", f"https://github.com/{full}")
                group = "UNKNOWN_OR_UNVERIFIED"
                evidence = (f"GitHub API licence: {spdx or 'none'}; licence files in tree: "
                            f"{', '.join(license_files) or 'none'}. Per-asset licence not verified; kept in "
                            "UNKNOWN_OR_UNVERIFIED and commercial use is never assumed.")
            source_id = "github-" + base.lower_slug(full)
            repo_added: list[dict[str, Any]] = []
            for path, blob in sorted(tree.items()):
                low_path = base.norm_text(path)
                if not str(path).lower().endswith((".glb", ".gltf", ".obj", ".stl")):
                    continue
                try:
                    if int(blob.get("size") or 0) > eng.MAX_FILE_BYTES:
                        continue
                except (TypeError, ValueError):
                    pass
                if any(base.has_token(low_path, t) for t in EXCLUDE_PATH_TOKENS_PHASE3):
                    continue
                if not any(base.has_token(low_path, t) for t in VEHICLE_TOKENS_PHASE3):
                    continue
                name = Path(path).stem.replace("_", " ").replace("-", " ").strip()
                if not name:
                    continue
                brand, model, country, is_real = v1.identify_vehicle(name, known)
                if is_real and base.norm_text(model) == base.norm_text(brand):
                    # A bare brand file name (e.g. ferrari.glb) does not identify a model;
                    # keep it as a generic vehicle rather than inventing a real model name.
                    is_real = False
                cand_id = Path(path).stem
                if cand_id in seen_candidate_ids:
                    continue
                cand = {
                    "source_id": source_id, "source_repo": full, "source_branch": branch,
                    "source_candidate_id": cand_id, "source_name": name,
                    "brand": brand if is_real else "Generic",
                    "model": model if is_real else name,
                    "year": None, "generation": None, "variant": None,
                    "country_hint": country, "is_real": is_real, "is_concept": False,
                    "source_kind": "github_phase3_discovery", "file_path": path,
                    "download_url": v1.raw_url(full, branch, path),
                    "source_url": f"https://github.com/{full}/blob/{branch}/{urllib.parse.quote(path, safe='/')}",
                    "source_page": f"https://github.com/{full}",
                    "author": full.split("/")[0],
                    "credit": f"{full} — {spdx or 'licence not stated'} ({'known' if supported else 'unknown'})",
                    "license_raw": spdx or "unknown", "license_group": group,
                    "licence_info": info, "licence_evidence": evidence + f" File path: {path}.",
                    "authenticity_evidence": (
                        f"Discovered vehicle file '{path}' in {full}; file name '{name}' identifies the "
                        f"{brand} {model} as a real production vehicle model. Identity is based on the source "
                        "file name and is not an OEM endorsement."
                        if is_real else
                        f"Discovered vehicle-like file '{path}' in {full}; name '{name}' did not match a known "
                        "production make, so it is treated as a generic vehicle and never counted as real."
                    ),
                    "original_filename": Path(path).name, "thumbnail_url": None,
                    "size_hint_bytes": blob.get("size"), "file_exists_in_tree": True,
                    "licence_evidence_date": now_iso()[:10],
                }
                repo_added.append(cand)
                if len(repo_added) >= 4:
                    break
            if repo_added:
                for cand in repo_added:
                    seen_candidate_ids.add(str(cand["source_candidate_id"]))
                    if cand.get("is_real") is True:
                        real_candidates.append(cand)
                    else:
                        other_candidates.append(cand)
                sources.append({
                    "source_id": source_id, "repo": full, "branch": branch,
                    "url": f"https://github.com/{full}", "kind": "github_phase3_discovery",
                    "health_status": "ok", "errors": [], "http_403_observed": False,
                    "treated_as_missing": False,
                    "license_status": "known" if supported else "unknown",
                    "license_evidence": evidence, "api_spdx": spdx or None,
                    "license_files": license_files, "candidates_found": len(repo_added),
                    "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
            else:
                sources.append({
                    "source_id": source_id, "repo": full, "branch": branch,
                    "url": f"https://github.com/{full}", "kind": "github_phase3_discovery",
                    "health_status": "ok_candidate_only_no_vehicle_file_matched", "errors": [],
                    "http_403_observed": False, "treated_as_missing": False,
                    "license_status": "known" if supported else "unknown",
                    "license_evidence": evidence, "api_spdx": spdx or None,
                    "license_files": license_files, "candidates_found": 0,
                    "acquired_models": 0, "rejected": 0, "checked_on": now_iso(),
                    "rate_limit_policy": "GitHub API with token, bounded retries; 403 is source health, never missing coverage",
                })
        query_log.append(item_log)
    # Real production candidates are prioritised; remaining slots may include generic
    # models but generic/concept assets never inflate real coverage.
    candidates = real_candidates[:max_candidates]
    room = max(0, min(8, max_candidates - len(candidates)))
    candidates.extend(other_candidates[:room])
    return candidates, sources, query_log


def collect_raw_discovery(known: dict[str, tuple[str, str | None]],
                            previous: list[dict[str, Any]],
                            include_dynamic: bool = True) -> dict[str, Any]:
    """Stage A: curated + blocked evidence + broad dynamic GitHub discovery."""
    curated, curated_sources, curated_repos = curated_phase3_candidates(known, previous)
    candidates = list(curated)
    sources = list(curated_sources)
    query_log: list[dict[str, Any]] = []
    previous_repos = {str(r.get("source_repo") or "").lower() for r in previous if r.get("source_repo")}
    dynamic_error: str | None = None
    if include_dynamic:
        try:
            dyn, dyn_sources, query_log = dynamic_phase3_candidates(
                known, previous_repos | curated_repos, max_repos=48, max_candidates=32)
            candidates.extend(dyn)
            sources.extend(dyn_sources)
        except Exception as exc:  # noqa: BLE001
            dynamic_error = str(exc)
    # Blocked-source evidence is always recorded, even though no GLB is counted.
    for item in BLOCKED_SOURCES:
        sources.append({
            "source_id": item["source_id"], "repo": item.get("url"), "url": item["url"],
            "kind": item["kind"], "health_status": item["status"], "errors": [item["reason"]],
            "http_403_observed": "403" in item["reason"], "treated_as_missing": False,
            "license_status": "not_applicable_or_unknown", "license_evidence": item["reason"],
            "candidates_found": 0, "acquired_models": 0, "rejected": 0,
            "checked_on": now_iso(),
            "rate_limit_policy": "source documented as blocked; never counted as missing coverage",
        })
    meta = {
        "generated_on": now_iso(), "github_search_queries": query_log,
        "queries": query_log, "dynamic_error": dynamic_error,
        "curated_candidates": len(curated), "dynamic_candidates": len(candidates) - len(curated),
        "blocked_sources": len(BLOCKED_SOURCES),
        "source_errors": [s for s in sources if s.get("errors")],
        "note": "Curated verified sources plus broader GitHub repository discovery; blocked sources are documented with exact reasons. No placeholder GLB is created.",
    }
    return {"meta": meta, "sources": sources, "candidates": candidates}


# --------------------------------------------------------------------------
# Quality, licence, X-Ray and mechanical classification
# --------------------------------------------------------------------------
def _part_text(parts: list[str] | None) -> str:
    return base.norm_text(" ".join(str(p) for p in (parts or [])))


def _any_token(text: str, tokens: tuple[str, ...] | set[str] | list[str]) -> bool:
    return any(base.has_token(text, token) for token in tokens)


def quality_class_for(glb: Any, checks: dict[str, Any], strict_all: bool, is_real: bool) -> str:
    """A engineering-grade, B manufacturer-grade, C complete visual exterior, D approximate."""
    if not is_real or not strict_all:
        return "D"
    triangles = int(getattr(glb, "triangles", 0) or 0)
    materials = int(getattr(glb, "materials", 0) or 0)
    textures = int(getattr(glb, "textures", 0) or 0) + int(getattr(glb, "images", 0) or 0)
    parts = [str(p) for p in (getattr(glb, "parts", []) or [])]
    if triangles >= 10000 and materials >= 3 and len(parts) >= 8 and (textures > 0 or materials >= 4):
        return "A"
    if triangles >= 3000 and materials >= 2 and len(parts) >= 2:
        return "B"
    return "C"


def mechanical_completeness_for(glb: Any, strict_all: bool) -> dict[str, Any]:
    text = _part_text(getattr(glb, "parts", []) or [])
    groups = base.detect_parts(getattr(glb, "parts", []) or [])
    tokens = {
        "interior": ("interior", "cabin", "seat", "seats", "dashboard", "steering", "cockpit"),
        "engine_bay": ("engine", "motor", "engine bay", "enginebay", "hood", "bonnet"),
        "transmission": ("transmission", "gearbox", "gearbox", "drivetrain", "driveshaft"),
        "suspension_brakes": ("suspension", "spring", "strut", "brake", "brakes", "caliper", "disc", "rotor", "axle", "differential"),
        "cooling_exhaust": ("radiator", "cooling", "exhaust", "muffler", "intercooler"),
        "battery_electrical": ("battery", "alternator", "electrical", "wiring"),
        "doors_movable_parts": ("door", "doors", "hood", "bonnet", "trunk", "boot", "tailgate", "hatch"),
        "lights_mirrors": ("light", "lights", "lamp", "headlight", "taillight", "mirror", "mirrors"),
    }
    present = {key: _any_token(text, values) for key, values in tokens.items()}
    present["chassis_frame"] = _any_token(text, ("chassis", "frame", "underbody", "floorpan"))
    present["wheels_tyres"] = "wheels" in groups or _any_token(text, ("wheel", "wheels", "tyre", "tire", "rim", "rims"))
    separated = [key for key, ok in present.items() if ok]
    return {
        "interior_parts_present": present["interior"],
        "engine_bay_present": present["engine_bay"],
        "transmission_present": present["transmission"],
        "suspension_brakes_present": present["suspension_brakes"],
        "cooling_exhaust_present": present["cooling_exhaust"],
        "battery_electrical_present": present["battery_electrical"],
        "doors_movable_parts_present": present["doors_movable_parts"],
        "chassis_frame_present": present["chassis_frame"],
        "separated_component_groups": separated,
        "separated_component_count": len(separated),
        "named_parts_count": len(getattr(glb, "parts", []) or []),
        "parts_sample": [str(p) for p in (getattr(glb, "parts", []) or [])][:40],
        "note": "Interior and mechanical groups are inferred only from named mesh/node parts in the GLB. Generic components are never claimed as OEM-compatible.",
    }


def x_ray_assessment_for(glb: Any, strict_all: bool, mechanical: dict[str, Any]) -> dict[str, Any]:
    """Score 0-5. 5 means all separated-assembly evidence exists; X-Ray Ready is never assumed."""
    score = 1 if strict_all else 0
    wheels = bool(mechanical.get("wheels_tyres"))
    interior = bool(mechanical.get("interior_parts_present"))
    mechanical_groups = [
        mechanical.get("engine_bay_present"), mechanical.get("transmission_present"),
        mechanical.get("suspension_brakes_present"), mechanical.get("cooling_exhaust_present"),
        mechanical.get("battery_electrical_present"), mechanical.get("chassis_frame_present"),
    ]
    mech_count = sum(1 for x in mechanical_groups if x)
    parts_count = int(mechanical.get("named_parts_count") or 0)
    if score >= 1 and interior and wheels:
        score = 2
    if score >= 2 and mech_count >= 3:
        score = 3
    if score >= 3 and all(mechanical_groups[:4]) and parts_count >= 15:
        score = 4
    if score >= 4 and mechanical.get("doors_movable_parts_present") and parts_count >= 25 \
            and mechanical.get("chassis_frame_present") and mechanical.get("transmission_present"):
        score = 5
    stages = {
        0: "not_complete_exterior",
        1: "complete_exterior_only",
        2: "complete_exterior_and_interior_parts",
        3: "separated_mechanical_components_identified",
        4: "mechanical_assembly_parts_identified_unverified",
        5: "separated_assembly_threshold_met_needs_rig_verification",
    }
    return {
        "x_ray_score": score, "x_ray_stage": stages[score],
        "x_ray_ready": False,
        "x_ray_status": (
            "not_ready: " + stages[score]
            + "; X-Ray Ready stays false unless separated mechanical assembly and rig evidence are verified"
        ),
        "x_ray_mechanical_groups": mechanical_groups,
        "x_ray_mechanical_group_count": mech_count,
        "x_ray_note": "Score 5 is the review threshold; x_ray_ready remains false in this release because no separated interior/engine assembly has been rig-verified.",
    }


def licence_class_for(info: dict[str, Any]) -> tuple[str, str]:
    group = eng.license_group_for(info.get("license_id"), info.get("licence"))
    mapping = {
        "COMMERCIAL_ALLOWED": "commercial_permitted",
        "NON_COMMERCIAL_ONLY": "non_commercial_only",
        "UNKNOWN_OR_UNVERIFIED": "unknown_or_unverified",
    }
    reason = (
        "licence evidence explicitly states commercial use permitted"
        if group == "COMMERCIAL_ALLOWED" else
        "licence evidence states non-commercial only" if group == "NON_COMMERCIAL_ONLY" else
        "licence not established; commercial_use_allowed and redistribution_allowed left null"
    )
    return mapping[group], reason


def make_record(glb_bytes: bytes, glb: Any, cand: dict[str, Any], staging_path: Path,
                release_tag: str, used_asset_ids: set[str], used_vehicle_ids: set[str],
                used_filenames: set[str], conversion_status: str) -> dict[str, Any]:
    sha = base.sha256_bytes(glb_bytes)
    size_bytes = len(glb_bytes)
    metrics = base.bbox_metrics(getattr(glb, "bounds_min", None), getattr(glb, "bounds_max", None))
    checks = eng.strict_complete_checks(glb, metrics, size_bytes)
    strict_all = eng.all_checks_true(checks)
    grade = eng.quality_grade(glb, checks, strict_all)
    is_concept = bool(cand.get("is_concept"))
    is_real = bool(cand.get("is_real")) and not is_concept
    name = str(cand.get("source_name") or "")
    brand = str(cand.get("brand") or "Generic")
    model = str(cand.get("model") or name)
    year = cand.get("year")
    generation = cand.get("generation")
    variant = str(cand.get("variant") or generation or "UNSPECIFIED")
    body_type = v1.body_type_from_name(name + " " + model)
    if is_concept:
        primary = "CONCEPT_VEHICLE"
        category_folder, vehicle_category = "CONCEPT_VEHICLES", "Concept / fictional vehicle"
        body_style = base.classify_category("Generic", model, body_type, year, generation)[1]
    elif not is_real:
        primary = "GENERIC_VEHICLE"
        category_folder, vehicle_category = "GENERIC_VEHICLES", "Generic vehicle"
        body_style = base.classify_category("Generic", model, body_type, year, generation)[1]
    else:
        primary = "COMPLETE_REAL_VEHICLE" if strict_all else "PARTIAL_REAL_VEHICLE"
        category_folder, vehicle_category = base.classify_category(brand, model, body_type, year, generation)
        body_style = vehicle_category
    classifications = [primary]
    if is_real and int(getattr(glb, "triangles", 0) or 0) <= v1.LOW_POLY_MAX_TRIANGLES:
        classifications.append("LOW_POLY_REAL_VEHICLE")
    if cand.get("source_id") in v1.GAME_READY_SOURCE_IDS:
        classifications.append("GAME_READY_VEHICLE")
    country = cand.get("country_hint")
    country_basis = "source_evidence" if country else "not_stated"
    if not country and is_real:
        country, country_basis = base.make_country(brand)
    licence = str(cand.get("licence") or "UNKNOWN")
    info = cand.get("licence_info") if isinstance(cand.get("licence_info"), dict) else eng.unknown_license_info(licence)
    groups = eng.availability_groups_for(licence, info)
    licence_group = eng.license_group_for(info.get("license_id"), licence)
    licence_class, licence_class_reason = licence_class_for(info)
    quality_class = quality_class_for(glb, checks, strict_all, is_real)
    mechanical = mechanical_completeness_for(glb, strict_all)
    xray = x_ray_assessment_for(glb, strict_all, mechanical)
    exterior_state = (
        "complete_exterior" if is_real and strict_all else
        "partial_exterior" if is_real else "not_applicable_generic_or_concept"
    )
    source_short = base.lower_slug(cand.get("source_id")) or "source"
    cid = str(cand.get("source_candidate_id") or "asset")
    asset_id = "GLOBAL-" + base.slug(cand.get("source_id")) + "-" + base.slug(cid)
    if asset_id in used_asset_ids:
        asset_id += "-" + sha[:8].upper()
    vehicle_id = ("real-" if is_real else ("concept-" if is_concept else "generic-")) + source_short + "-" + base.lower_slug(cid)
    if vehicle_id in used_vehicle_ids:
        vehicle_id += "-" + sha[:8].lower()
    used_asset_ids.add(asset_id)
    used_vehicle_ids.add(vehicle_id)
    year_label = str(year) if year else "YEAR_UNKNOWN"
    filename = f"{base.slug(brand)}_{base.slug(model)}_{year_label}_{base.slug(variant)}.glb"
    if len(filename) > 180:
        filename = f"{base.slug(brand)}_{base.slug(model)[:90]}_{year_label}_{base.slug(variant)}.glb"
    if filename in used_filenames:
        filename = f"{Path(filename).stem}_{sha[:8].upper()}.glb"
    used_filenames.add(filename)
    record: dict[str, Any] = {
        "source_id": cand.get("source_id"), "source_repo": cand.get("source_repo"),
        "source_branch": cand.get("source_branch"), "source_candidate_id": cid,
        "source_name": name, "source_kind": cand.get("source_kind"),
        "vehicle_id": vehicle_id, "asset_id": asset_id,
        "coverage_id": base.lower_slug(f"{brand}-{model}" + (f"-{year}" if year else "")),
        "brand": brand, "model": model,
        "vehicle_name": f"{brand} {model} {year or ''}".strip(),
        "year": year, "model_year": year, "year_label": year_label,
        "model_years": cand.get("model_years") or (str(year) if year else None),
        "year_basis": cand.get("year_basis") or "not_stated",
        "generation": generation, "variant": variant, "body_type": body_type,
        "body_style": body_style, "vehicle_category": vehicle_category,
        "category_folder": category_folder,
        "country": country, "country_basis": country_basis,
        "markets": ["global"] + (["indonesia"] if "pack1" in str(cand.get("source_id")) else []),
        "source_url": cand.get("source_url"), "source_page": cand.get("source_page"),
        "download_url": cand.get("download_url"),
        "original_file": cand.get("original_file") or cand.get("file_path"),
        "original_filename": cand.get("original_filename") or Path(str(cand.get("file_path") or "")).name,
        "author": cand.get("author"), "credit": cand.get("credit"),
        "license": licence, "licence": licence, "license_id": info.get("license_id"),
        "licence_url": info.get("licence_url") or cand.get("licence_url"),
        "license_raw_text": info.get("license_raw_text") or cand.get("license_raw"),
        "commercial_use_allowed": info.get("commercial_use_allowed"),
        "redistribution_allowed": info.get("redistribution_allowed"),
        "attribution_required": info.get("attribution_required"),
        "share_alike_required": info.get("share_alike_required"),
        "license_group": licence_group, "strict_license_group": licence_group,
        "licence_class": licence_class, "licence_class_reason": licence_class_reason,
        "availability_groups": groups,
        "licence_evidence": cand.get("licence_evidence"),
        "licence_evidence_date": cand.get("licence_evidence_date") or now_iso()[:10],
        "classification": primary, "global_classification": primary,
        "classifications": classifications,
        "partial_reasons": [k for k, v in checks.items() if isinstance(v, bool) and not v]
        if is_real and not strict_all else [],
        "exterior_completeness": exterior_state,
        "quality_class": quality_class,
        "quality_grade": grade,
        "mechanical_completeness": mechanical,
        "x_ray_score": xray["x_ray_score"], "x_ray_stage": xray["x_ray_stage"],
        "x_ray_status": xray["x_ray_status"], "x_ray_ready": False,
        "x_ray_mechanical_groups": xray["x_ray_mechanical_groups"],
        "requires_before_x_ray": "Separate real interior, engine, gearbox, chassis, suspension, brakes, wheels, cooling, exhaust, battery/electrical and body meshes and record their rig evidence.",
        "validation_status": "valid", "geometry_valid": True,
        "glb_errors": getattr(glb, "errors", []), "glb_warnings": getattr(glb, "warnings", [])[:30],
        "glb_report": {
            "valid": getattr(glb, "valid", False), "gltf_version": getattr(glb, "gltf_version", None),
            "generator": getattr(glb, "generator", None),
            "extensions_used": getattr(glb, "extensions_used", []),
            "extensions_required": getattr(glb, "extensions_required", []),
            "scenes": getattr(glb, "scenes", 0), "nodes": getattr(glb, "nodes", 0),
            "meshes": getattr(glb, "meshes", 0), "primitives": getattr(glb, "primitives", 0),
            "materials": getattr(glb, "materials", 0), "textures": getattr(glb, "textures", 0),
            "images": getattr(glb, "images", 0), "vertices": getattr(glb, "vertices", 0),
            "triangles": getattr(glb, "triangles", 0),
            "embedded_binary_chunk": getattr(glb, "embedded_binary_chunk", False),
        },
        "size_bytes": size_bytes, "sha256": sha, "vertex_count": getattr(glb, "vertices", 0),
        "triangle_count": getattr(glb, "triangles", 0), "mesh_count": getattr(glb, "meshes", 0),
        "primitive_count": getattr(glb, "primitives", 0), "node_count": getattr(glb, "nodes", 0),
        "material_count": getattr(glb, "materials", 0), "texture_count": getattr(glb, "textures", 0),
        "image_count": getattr(glb, "images", 0),
        "texture_available": bool(getattr(glb, "textures", 0) > 0 or getattr(glb, "images", 0) > 0),
        "mesh_names_sample": (getattr(glb, "parts", []) or [])[:40],
        "part_groups_present": base.detect_parts(getattr(glb, "parts", []) or []),
        "strict_complete_checks": checks, "complete_validation": {
            "applicable": bool(is_real), "all_checks_passed": bool(strict_all and is_real),
            "checks": checks,
            "note": "Complete exterior validation only: body, wheels, exterior parts, textures/materials and render budget; mechanical completeness is tracked separately." if is_real
            else "Not a real production vehicle; strict Complete exterior validation is not applicable.",
        },
        "visual_quality": eng.visual_quality_summary(glb, checks, grade),
        "bounding_box": metrics, "bounding_box_m": metrics["dimensions_m"],
        "conversion_status": conversion_status, "download_status": "downloaded",
        "model_verified": True, "real_production_vehicle": is_real,
        "authenticity_evidence": cand.get("authenticity_evidence"),
        "storage": "github_release", "local_path": None, "repository_path": None,
        "release_asset_name": filename, "release_tag": release_tag,
        "asset_url": v1.RELEASE_PREFIX + urllib.parse.quote(release_tag) + "/" + urllib.parse.quote(filename),
        "expected_local_path": (Path("GLOBAL_VEHICLE_ASSETS") / category_folder / base.slug(brand)
                                / base.slug(model) / filename).as_posix(),
        "filename": filename, "thumbnail_url": cand.get("thumbnail_url"),
        "thumbnail_status": "source_thumbnail" if cand.get("thumbnail_url") else "not_available",
        "thumbnail_source": "upstream source thumbnail" if cand.get("thumbnail_url") else None,
        "metadata_path": None, "garage_detail_path": None,
        "asset_origin": PHASE3_ORIGIN, "phase": "phase3_completion",
        "publication_status": "acquired_release_asset",
        "license_group": licence_group,
        "_staging_glb": str(staging_path),
    }
    return record


# --------------------------------------------------------------------------
# Index
# --------------------------------------------------------------------------
def _quality_class_of(r: dict[str, Any]) -> str:
    cls = str(r.get("quality_class") or "")
    if cls in {"A", "B", "C", "D"}:
        return cls
    if r.get("real_production_vehicle") is not True:
        return "D"
    return "C" if eng.all_checks_true(r.get("strict_complete_checks") or {}) else "D"


def _xray_score_of(r: dict[str, Any]) -> int:
    try:
        return int(r.get("x_ray_score") or 0)
    except (TypeError, ValueError):
        return 0


def build_global_index_v3(records: list[dict[str, Any]]) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for r in records:
        classification = r.get("global_classification") or r.get("classification")
        groups = r.get("availability_groups") or eng.availability_groups_for(
            r.get("licence"), {"license_id": r.get("license_id"),
                               "commercial_use_allowed": r.get("commercial_use_allowed"),
                               "attribution_required": r.get("attribution_required"),
                               "share_alike_required": r.get("share_alike_required")})
        year = r.get("year")
        model_years = r.get("model_years") or (str(year) if year is not None else None)
        licence_group = r.get("license_group") or eng.license_group_for(r.get("license_id"), r.get("licence"))
        strict_complete = bool((r.get("complete_validation") or {}).get("all_checks_passed")) \
            if isinstance(r.get("complete_validation"), dict) else False
        quality_class = _quality_class_of(r)
        xray_score = _xray_score_of(r)
        glb = {
            "file": r.get("local_path") or r.get("expected_local_path"),
            "local_path": r.get("local_path"), "asset_url": r.get("asset_url"),
            "licence": r.get("licence"), "licence_basis": "registered_source_licence_evidence",
            "licence_url": r.get("licence_url"), "licence_group": licence_group,
            "sha256": r.get("sha256"), "bytes": r.get("size_bytes"),
            "nodes": r.get("node_count"), "meshes": r.get("mesh_count"),
            "triangles": r.get("triangle_count"), "source": r.get("source_id"),
            "source_url": r.get("source_url"), "source_page": r.get("source_page") or r.get("source_url"),
            "asset_id": r.get("asset_id"),
            "match_kind": "source_catalog_real_brand" if r.get("real_production_vehicle") else "generic_or_concept_source",
            "classification": classification, "x_ray_ready": False,
            "quality_grade": r.get("quality_grade"), "strict_complete": strict_complete,
            "quality_class": quality_class, "x_ray_score": xray_score,
            "x_ray_stage": r.get("x_ray_stage"),
        }
        entries.append({
            "vehicle_id": r.get("vehicle_id"), "asset_id": r.get("asset_id"),
            "manufacturer": r.get("brand"), "brand": r.get("brand"), "model": r.get("model"),
            "generation": r.get("generation") or r.get("year_label") or "UNSPECIFIED",
            "variant": r.get("variant"),
            "model_years": model_years, "year": year,
            "body_style": r.get("body_style"), "category": r.get("vehicle_category") or r.get("category"),
            "category_folder": r.get("category_folder"),
            "fuel": "Electric / Hybrid" if r.get("category_folder") == "ELECTRIC_HYBRID" else "Not stated",
            "country": r.get("country"), "region": "Global", "catalog_vehicle": False,
            "availability": "glb_only", "images": [], "glb": glb,
            "metadata_path": r.get("metadata_path"), "detail_path": r.get("garage_detail_path"),
            "directory": r.get("storage_folder") or r.get("category_folder"),
            "name": r.get("vehicle_name") or f"{r.get('brand')} {r.get('model')}",
            "license": r.get("licence"), "licence": r.get("licence"), "license_id": r.get("license_id"),
            "license_group": licence_group, "strict_license_group": licence_group,
            "licence_class": r.get("licence_class") or licence_group,
            "local_path": r.get("local_path"), "asset_url": r.get("asset_url"),
            "triangle_count": r.get("triangle_count"), "polygon_count": r.get("triangle_count"),
            "mesh_count": r.get("mesh_count"), "material_count": r.get("material_count"),
            "texture_count": r.get("texture_count"), "quality_grade": r.get("quality_grade"),
            "quality_class": quality_class,
            "exterior_completeness": r.get("exterior_completeness") or (
                "complete_exterior" if strict_complete else "partial_exterior" if r.get("real_production_vehicle") else "not_applicable_generic_or_concept"),
            "strict_complete": strict_complete,
            "strict_complete_checks": r.get("strict_complete_checks", {}),
            "complete_validation": r.get("complete_validation", {}),
            "mechanical_completeness": r.get("mechanical_completeness") or {},
            "license_url": r.get("licence_url"), "source_url": r.get("source_url"),
            "author": r.get("author"), "credit": r.get("credit"),
            "licence_evidence": r.get("licence_evidence"),
            "authenticity_evidence": r.get("authenticity_evidence"),
            "supported_feature_count": 0, "compatibility_score": 5,
            "thumbnail_path": r.get("thumbnail_path"), "thumbnail_url": r.get("thumbnail_url"),
            "classification": classification, "global_classification": classification,
            "classifications": r.get("classifications", [classification]),
            "availability_groups": groups,
            "source_id": r.get("source_id"),
            "x_ray_ready": False, "x_ray_score": xray_score,
            "x_ray_stage": r.get("x_ray_stage") or "not_assessed",
            "market_tags": r.get("markets", []),
            "asset_origin": r.get("asset_origin"), "phase": r.get("phase"),
        })
    entries.sort(key=lambda x: (str(x.get("brand") or ""), str(x.get("model") or ""), str(x.get("year") or "")))
    real = [r for r in records if r.get("real_production_vehicle") is True]
    complete = [r for r in real if r.get("global_classification") == "COMPLETE_REAL_VEHICLE"]
    partial = [r for r in real if r.get("global_classification") == "PARTIAL_REAL_VEHICLE"]
    return {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Real_Vehicles/acquire_global_vehicles_phase3.py",
        "note": "Combined global real + generic/concept vehicle index for Phase 3. Viewer and Garage read this index. X-Ray Ready is false everywhere; x_ray_score is an explicit readiness score.",
        "counts": {
            "vehicles": len(entries),
            "real": len(real),
            "real_with_glb": len([r for r in real if r.get("sha256") and r.get("size_bytes")]),
            "complete_exterior": len([r for r in real if eng.all_checks_true(r.get("strict_complete_checks") or {})]),
            "complete_real": len(complete),
            "partial_real": len(partial),
            "generic": sum(1 for r in records if r.get("global_classification") == "GENERIC_VEHICLE"),
            "concept": sum(1 for r in records if r.get("global_classification") == "CONCEPT_VEHICLE"),
            "quality_class_A": sum(1 for r in records if _quality_class_of(r) == "A"),
            "quality_class_B": sum(1 for r in records if _quality_class_of(r) == "B"),
            "quality_class_C": sum(1 for r in records if _quality_class_of(r) == "C"),
            "quality_class_D": sum(1 for r in records if _quality_class_of(r) == "D"),
            "x_ray_ready": 0,
            "x_ray_score_0": sum(1 for r in records if _xray_score_of(r) == 0),
            "x_ray_score_1": sum(1 for r in records if _xray_score_of(r) == 1),
            "x_ray_score_2": sum(1 for r in records if _xray_score_of(r) == 2),
            "x_ray_score_3": sum(1 for r in records if _xray_score_of(r) == 3),
            "x_ray_score_4": sum(1 for r in records if _xray_score_of(r) == 4),
            "x_ray_score_5": sum(1 for r in records if _xray_score_of(r) == 5),
            "commercial_allowed": sum(1 for e in entries if e.get("license_group") == "COMMERCIAL_ALLOWED"),
            "non_commercial_only": sum(1 for e in entries if e.get("license_group") == "NON_COMMERCIAL_ONLY"),
            "unknown_or_unverified": sum(1 for e in entries if e.get("license_group") == "UNKNOWN_OR_UNVERIFIED"),
        },
        "vehicles": entries,
    }


# --------------------------------------------------------------------------
# Reconciliation and generation analysis
# --------------------------------------------------------------------------
def build_reconciliation(manifest: dict[str, Any], catalog: list[dict[str, Any]],
                          missing: list[dict[str, Any]], previous_counts: dict[str, Any]) -> dict[str, Any]:
    records = [r for r in manifest.get("vehicles") or [] if isinstance(r, dict)]
    baseline = load_json(ROOT / "REAL_VEHICLE_ASSETS" / "MANIFESTS" / "real_vehicle_manifest.json") or {}
    baseline_records = [r for r in baseline.get("vehicles") or [] if isinstance(r, dict)] if isinstance(baseline, dict) else []
    phase2_report = load_json(REPORTS / "global_vehicle_phase2_report.json") or {}
    index = load_json(MANIFESTS / "global_vehicle_index.json") or {}
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8", errors="replace") if (ROOT / "README.md").is_file() else ""
    collection = load_json(ROOT / "data" / "collection" / "index.json") or {}
    data_vehicles = load_json(ROOT / "data" / "vehicles" / "index.json") or {}
    iran_vehicles = load_json(ROOT / "data" / "iran_vehicles" / "index.json") or {}
    asset_index = load_json(ROOT / "ASSET_INDEX.json") or {}
    findings: list[str] = []
    if isinstance(phase2_report, dict) and phase2_report.get("counts"):
        c = phase2_report.get("counts") or {}
        if int(c.get("total_records") or 0) != len(records):
            findings.append(f"Phase 2 report total_records={c.get('total_records')} differs from current manifest {len(records)}; current manifest is authoritative and the new records are Phase 3 additions.")
    if isinstance(baseline, dict):
        bcounts = baseline.get("counts") or {}
        if bcounts.get("total_records") is not None and int(bcounts.get("total_records") or 0) != len(baseline_records):
            findings.append(f"Milestone 2 manifest counts total_records={bcounts.get('total_records')} differs from its vehicles list ({len(baseline_records)}); the vehicles list is authoritative.")
    findings.append("GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json is the authoritative source of truth for the global vehicle collection.")
    findings.append("REAL_VEHICLE_ASSETS/MANIFESTS/real_vehicle_manifest.json is the preserved 175-record Milestone 2 baseline and is never rewritten by this pipeline.")
    findings.append("ASSET_INDEX.json / README component library is a separate component inventory, not the global complete-vehicle collection.")
    findings.append("data/collection/index.json, data/vehicles/index.json and data/iran_vehicles/index.json are the separate project catalog/photo collection sources used for catalog matching.")
    findings.append("Old release assets global-vehicle-glb-v1, real-vehicle-glb-v1 and global-vehicle-glb-v2 are preserved and never overwritten; Phase 3 uses a new release tag.")
    duplicate_ids = len(records) - len({str(r.get("vehicle_id")) for r in records})
    sha_dupes = len(records) - len({str(r.get("sha256")) for r in records if r.get("sha256")})
    if duplicate_ids:
        findings.append(f"{duplicate_ids} duplicate vehicle_id value(s) found in the manifest.")
    if sha_dupes:
        findings.append(f"{sha_dupes} duplicate SHA-256 value(s) found in the manifest; canonical record rule must be applied.")
    component_index_counts = {}
    if isinstance(asset_index, dict):
        for key in ("counts", "summary", "stats"):
            if isinstance(asset_index.get(key), dict):
                component_index_counts = asset_index.get(key)
                break
    return {
        "schema_version": "1.0", "generated_on": now_iso(),
        "authoritative_manifest": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_manifest.json",
        "authoritative_index": "GLOBAL_VEHICLE_ASSETS/MANIFESTS/global_vehicle_index.json",
        "canonical_id_rule": "vehicle_id is unique per acquired GLB; duplicate SHA-256 is rejected unless it is the same canonical record; brand/model aliases are matched for catalog coverage only.",
        "manifest_vehicle_count": len(records),
        "index_vehicle_count": len(index.get("vehicles") or []) if isinstance(index, dict) else 0,
        "milestone_2_baseline_count": len(baseline_records),
        "counts": manifest.get("counts") or {},
        "phase2_report_counts": (phase2_report.get("counts") if isinstance(phase2_report, dict) else {}) or {},
        "previous_manifest_counts": previous_counts,
        "catalog_entries": len(catalog), "catalog_missing": len(missing),
        "project_collection_vehicles": len(collection.get("vehicles") or []) if isinstance(collection, dict) else 0,
        "project_vehicles": len(data_vehicles.get("vehicles") or []) if isinstance(data_vehicles, dict) else 0,
        "project_iran_vehicles": len(iran_vehicles.get("vehicles") or []) if isinstance(iran_vehicles, dict) else 0,
        "asset_index_present": (ROOT / "ASSET_INDEX.json").is_file(),
        "asset_index_counts": component_index_counts,
        "readme_mentions_global_vehicle_count": bool(re.search(r"(?i)global[^\n]{0,60}vehicle", readme_text)),
        "duplicate_vehicle_ids": duplicate_ids, "duplicate_sha256_values": sha_dupes,
        "readme_status_note": "The older README describes the component library; it is not the global complete-vehicle count.",
        "preserved_baseline_records": len(baseline_records),
        "preserved_previous_release_assets": ["real-vehicle-glb-v1", "global-vehicle-glb-v1", "global-vehicle-glb-v2"],
        "findings": findings,
    }


def generation_gaps(records: list[dict[str, Any]], catalog: list[dict[str, Any]],
                      missing: list[dict[str, Any]]) -> dict[str, Any]:
    acquired: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in records:
        if r.get("real_production_vehicle") is True:
            key = (base.norm_text(r.get("brand")), base.norm_text(r.get("model")))
            acquired.setdefault(key, []).append(r)
    catalog_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for e in catalog:
        key = (base.norm_text(e.get("brand")), base.norm_text(e.get("model")))
        if key[0] and key[1]:
            catalog_groups.setdefault(key, []).append(e)
    missing_by_brand: dict[str, int] = {}
    missing_pairs: list[dict[str, Any]] = []
    for m in missing:
        b = str(m.get("brand") or "unknown")
        missing_by_brand[b] = missing_by_brand.get(b, 0) + 1
        missing_pairs.append({"brand": m.get("brand"), "model": m.get("model"),
                               "year": m.get("year"), "generation": m.get("generation"),
                               "sources": m.get("sources")})
    acquired_generations: dict[str, int] = {}
    for r in records:
        gen = r.get("generation")
        if gen:
            acquired_generations[str(gen)] = acquired_generations.get(str(gen), 0) + 1
    potential_generation_gaps: list[dict[str, Any]] = []
    for key, recs in sorted(acquired.items()):
        entries = catalog_groups.get(key) or []
        catalog_years = sorted({str(e.get("year")) for e in entries if e.get("year") is not None})
        acquired_years = sorted({str(r.get("year")) for r in recs if r.get("year") is not None})
        acquired_gens = sorted({str(r.get("generation")) for r in recs if r.get("generation")})
        if len(catalog_years) >= 2 and len(acquired_years) <= 1 and len(acquired_gens) <= 1:
            potential_generation_gaps.append({
                "brand": recs[0].get("brand"), "model": recs[0].get("model"),
                "catalog_years": catalog_years, "acquired_years": acquired_years,
                "acquired_generations": acquired_gens,
                "reason": "Catalog lists multiple model years but only one GLB/identity is acquired; a facelift/generation gap may exist and needs generation evidence before claiming coverage.",
            })
        elif entries and not acquired_gens:
            potential_generation_gaps.append({
                "brand": recs[0].get("brand"), "model": recs[0].get("model"),
                "catalog_years": catalog_years, "acquired_years": acquired_years,
                "acquired_generations": [],
                "reason": "No generation metadata is recorded for the acquired GLB; catalog coverage by model is not proof of generation coverage.",
            })
    catalog_without_generation = sum(1 for e in catalog if not e.get("generation"))
    catalog_without_year = sum(1 for e in catalog if e.get("year") is None)
    multi_generation_models = [
        {"brand": key[0], "model": key[1], "generations": sorted({str(r.get("generation")) for r in recs if r.get("generation")})}
        for key, recs in acquired.items()
        if len({str(r.get("generation")) for r in recs if r.get("generation")}) >= 2
    ]
    return {
        "schema_version": "1.0", "generated_on": now_iso(),
        "missing_catalog_model_count": len(missing),
        "missing_by_brand": dict(sorted(missing_by_brand.items())),
        "missing_models": missing_pairs[:400],
        "catalog_entries_without_generation_metadata": catalog_without_generation,
        "catalog_entries_without_year": catalog_without_year,
        "acquired_generations": dict(sorted(acquired_generations.items())),
        "models_with_multiple_acquired_generations": multi_generation_models,
        "potential_generation_or_facelift_gaps": potential_generation_gaps[:300],
        "basis": "Generation gaps are inferred from catalog years and recorded generation values only. Missing generation metadata is reported as unknown, never silently assumed covered.",
    }
