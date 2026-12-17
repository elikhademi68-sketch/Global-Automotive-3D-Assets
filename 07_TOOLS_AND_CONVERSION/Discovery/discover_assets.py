#!/usr/bin/env python3
"""Discover candidate 3D assets from the approved sources in sources.json.

What it does:
  * queries the KhronosGroup/glTF-Sample-Assets model list and reads each
    candidate model's README to detect its licence (only CC0 / CC BY entries are
    marked download_allowed);
  * downloads the Mint CC0 vehicles CSV and filters it by the vehicle queries
    and component keywords in sources.json;
  * builds external-only search links for the link-only sources (Sketchfab,
    TurboSquid, CGTrader, ...), never a direct download;
  * with --verify-remote, sends a HEAD request to each candidate download URL
    and records the HTTP status and content type;
  * writes out/candidates.json (never modifies the repository).

Standard library only (requests is used when installed, urllib otherwise).
Run:  python3 discover_assets.py --out out/candidates.json --verify-remote
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
USER_AGENT = "Global-Automotive-3D-Assets discovery/0.1 (+https://github.com/)"
LICENCE_PATTERNS = {
    "CC0-1.0": re.compile(r"creativecommons\.org/publicdomain/zero/1\.0", re.I),
    "CC-BY-4.0": re.compile(r"creativecommons\.org/licenses/by/4\.0", re.I),
}


def http_get(url: str, timeout: int = 30) -> tuple[int, str, bytes]:
    """Return (status, content_type, body). Raises on network failure."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, response.headers.get("Content-Type", ""), response.read()


def http_head(url: str, timeout: int = 20) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Content-Type", "") if exc.headers else ""
    except Exception as exc:  # noqa: BLE001
        return 0, f"error: {exc}"


def keyword_match(name: str, keywords: list[str]) -> list[str]:
    lowered = name.lower()
    return [kw for kw in keywords if kw.lower() in lowered]


def discover_khronos(source: dict, keywords: list[str]) -> list[dict]:
    status, _, body = http_get(source["models_api"])
    if status != 200:
        raise RuntimeError(f"Khronos models API returned HTTP {status}")
    entries = json.loads(body.decode("utf-8"))
    candidates: list[dict] = []
    for entry in entries:
        if entry.get("type") != "dir":
            continue
        name = entry.get("name", "")
        hits = keyword_match(name, keywords)
        if not hits:
            continue
        readme_url = f"{source['raw_base']}/{name}/README.md"
        glb_url = f"{source['raw_base']}/{name}/glTF-Binary/{name}.glb"
        licence = "unverified"
        evidence = ""
        try:
            r_status, _, r_body = http_get(readme_url)
            if r_status == 200:
                text = r_body.decode("utf-8", errors="replace")
                for spdx, pattern in LICENCE_PATTERNS.items():
                    if pattern.search(text):
                        licence = spdx
                        evidence = pattern.search(text).group(0)
                        break
        except Exception as exc:  # noqa: BLE001
            evidence = f"README fetch failed: {exc}"
        candidates.append({
            "source": source["name"],
            "name": name,
            "keywords_hit": hits,
            "readme_url": readme_url,
            "candidate_download_url": glb_url,
            "licence_detected": licence,
            "licence_evidence": evidence,
            "download_allowed": licence in LICENCE_PATTERNS,
        })
        time.sleep(0.2)  # be polite to the GitHub API
    return candidates


def discover_mint(source: dict, queries: list[str], keywords: list[str]) -> list[dict]:
    status, _, body = http_get(source["csv_url"])
    if status != 200:
        raise RuntimeError(f"Mint CSV returned HTTP {status}")
    reader = csv.DictReader(io.StringIO(body.decode("utf-8-sig")))
    candidates: list[dict] = []
    for row in reader:
        name = (row.get("vehicle") or "").strip()
        if not name:
            continue
        hits_vehicle = keyword_match(name, queries)
        hits_component = keyword_match(name, keywords)
        if not hits_vehicle and not hits_component:
            continue
        candidates.append({
            "source": source["name"],
            "name": name,
            "keywords_hit": hits_vehicle + hits_component,
            "candidate_download_url": (row.get("glb_url") or "").strip() or None,
            "source_page": (row.get("source_page") or "").strip() or None,
            "triangles_reported": int(row["triangles"]) if (row.get("triangles") or "").isdigit() else None,
            "glb_bytes_reported": int(row["glb_bytes"]) if (row.get("glb_bytes") or "").isdigit() else None,
            "licence_detected": source.get("license", "unverified"),
            "licence_evidence": (row.get("license_url") or "").strip() or None,
            "download_allowed": source.get("license") in LICENCE_PATTERNS,
        })
    return candidates


def build_search_links(source: dict, queries: list[str]) -> list[dict]:
    links: list[dict] = []
    for query in queries:
        quoted = urllib.parse.quote_plus(query)
        slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
        template = source.get("search_url_template") or source.get("url") or ""
        url = template.format(query=quoted, query_slug=slug)
        links.append({
            "source": source["name"],
            "query": query,
            "url": url,
            "download_allowed": False,
            "note": source.get("license_policy", "unverified"),
        })
    return links


def verify_remote(candidates: list[dict], delay: float) -> None:
    for candidate in candidates:
        url = candidate.get("candidate_download_url")
        if not url:
            candidate["remote_check"] = {"status": None, "note": "no download URL"}
            continue
        status, content_type = http_head(url)
        candidate["remote_check"] = {"status": status, "content_type": content_type}
        time.sleep(delay)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Discover 3D asset candidates from approved sources.")
    parser.add_argument("--sources", default=str(HERE / "sources.json"))
    parser.add_argument("--out", default=str(HERE / "out" / "candidates.json"))
    parser.add_argument("--verify-remote", action="store_true", help="HEAD-check each candidate download URL")
    parser.add_argument("--delay", type=float, default=0.3, help="seconds between remote checks")
    args = parser.parse_args(argv)

    sources = json.loads(Path(args.sources).read_text(encoding="utf-8"))
    queries = sources.get("vehicle_queries", [])
    keywords = sources.get("component_keywords", [])

    candidates: list[dict] = []
    link_only: list[dict] = []
    failures: list[str] = []

    for source in sources.get("sources", []):
        kind = source.get("kind")
        try:
            if kind == "github_gltf_sample_assets":
                candidates += discover_khronos(source, keywords + [q.split()[0].lower() for q in queries])
            elif kind == "mint_catalog":
                candidates += discover_mint(source, queries, keywords)
            elif kind in {"search_link_only", "link_only"}:
                link_only += build_search_links(source, queries)
        except Exception as exc:  # noqa: BLE001 - keep going, report at the end
            failures.append(f"{source.get('name')}: {exc}")

    if args.verify_remote:
        verify_remote(candidates, args.delay)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "note": "Discovery output. Candidates are NOT assets: nothing here is downloaded or added to the repository automatically.",
        "candidate_count": len(candidates),
        "link_only_count": len(link_only),
        "failures": failures,
        "candidates": candidates,
        "external_search_links": link_only,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"candidates: {len(candidates)} | link-only search links: {len(link_only)} | failures: {len(failures)}")
    print(f"wrote {out_path}")
    for failure in failures:
        print(f"  failed: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
