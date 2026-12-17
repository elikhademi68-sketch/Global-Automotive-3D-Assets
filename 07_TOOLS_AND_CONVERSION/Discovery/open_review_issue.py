#!/usr/bin/env python3
"""Open or refresh the weekly discovery review issue.

Reads the committed source probe (06_METADATA/Acquisition/source_probe.json)
and the curated discovery coverage
(07_TOOLS_AND_CONVERSION/Discovery/discovery_coverage.json), and opens (or
updates) one issue titled "Phase 4 discovery review" in the repository so a
person can review the missing component groups and any new candidate files.

It only reports what the two committed files say: a group is listed with its
recorded status, and fastener-named SimReady prefixes are listed as candidates
that are not acquired. It never creates an asset and never changes a licence.
Uses GITHUB_TOKEN, GITHUB_REPOSITORY and the event payload's GITHUB_SERVER_URL.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROBE = ROOT / "06_METADATA" / "Acquisition" / "source_probe.json"
COVERAGE = HERE / "discovery_coverage.json"
TITLE = "Phase 4 discovery review"
FASTENER_WORDS = ("bolt", "nut", "screw", "washer", "clip", "bracket", "connector", "fasten")


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


def api(url: str, token: str, method: str = "GET", payload: dict | None = None) -> tuple[int, object]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=body, method=method)
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Accept", "application/vnd.github+json")
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            text = response.read().decode("utf-8")
            return response.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as exc:  # noqa: PERF203
        return exc.code, None
    except Exception as exc:  # noqa: BLE001
        print(f"API error for {url}: {exc}", file=sys.stderr)
        return 0, None


def build_body(probe: dict, coverage: dict) -> str:
    hf = probe.get("huggingface_simready") or {}
    prefixes = hf.get("prefixes_all") or []
    items = coverage.get("items") or []
    lines = [
        "Automated weekly discovery review. Every line below is copied from the committed",
        "`06_METADATA/Acquisition/source_probe.json` and",
        "`07_TOOLS_AND_CONVERSION/Discovery/discovery_coverage.json`.",
        "",
        f"Probe generated: {probe.get('generated_utc') or 'not recorded'}",
        "",
        "| Component group | Status | Evidence |",
        "| --- | --- | --- |",
    ]
    for item in items:
        lines.append(
            f"| {item.get('title')} (`{item.get('id')}`) | {item.get('status')} | "
            f"{str(item.get('evidence') or '').replace('|', '/')} |"
        )
    lines += ["", "## Candidate fastener-named SimReady prefixes", ""]
    fastener = [p for p in prefixes if str(p).split(":")[0].startswith(FASTENER_WORDS)]
    if fastener:
        lines += [f"- `{entry}` (prefix:count:bytes:example-id) - candidate only, not acquired" for entry in fastener]
    else:
        lines.append("- None in the current 192-prefix histogram (see the missing assets report).")
    lines += [
        "",
        "## Review checklist",
        "",
        "- Confirm each `not_searched` group has a source to check next.",
        "- For a candidate file, verify the creator and licence before adding it to the",
        "  acquisition plan; never treat a file name as proof of a licence.",
        "- Full details: `reports/phase4/MISSING_ASSETS_REPORT.md` and",
        "  `reports/phase4/LICENCE_AUDIT_REPORT.md`.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    server = os.environ.get("GITHUB_SERVER_URL") or "https://github.com"
    if not token or not repo:
        print("No GITHUB_TOKEN or GITHUB_REPOSITORY; nothing to open.", file=sys.stderr)
        return 0
    probe = load(PROBE)
    coverage = load(COVERAGE)
    if not probe and not coverage:
        print("Neither the probe nor the coverage file is readable; nothing to review.", file=sys.stderr)
        return 1
    body = build_body(probe, coverage)
    api_base = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
    existing = None
    for page in range(1, 6):
        status, issues = api(f"{api_base}/repos/{repo}/issues?state=open&per_page=100&page={page}", token)
        if status != 200 or not isinstance(issues, list) or not issues:
            break
        for issue in issues:
            if issue.get("title") == TITLE and "pull_request" not in issue:
                existing = issue
                break
        if existing:
            break
    if existing:
        status, _ = api(f"{api_base}/repos/{repo}/issues/{existing['number']}", token, "PATCH", {"body": body})
        print(f"updated issue #{existing['number']} ({'ok' if status == 200 else f'HTTP {status}'})")
        return 0 if status == 200 else 1
    status, issue = api(f"{api_base}/repos/{repo}/issues", token, "POST", {"title": TITLE, "body": body})
    if status == 201 and isinstance(issue, dict):
        print(f"opened issue #{issue.get('number')} {server}/{repo}/issues/{issue.get('number')}")
        return 0
    print(f"could not open the review issue (HTTP {status})", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
