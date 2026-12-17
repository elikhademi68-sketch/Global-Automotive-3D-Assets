#!/usr/bin/env python3
"""Audit every stored automotive asset for data quality.

Reads ASSET_INDEX.json, every asset's metadata.json and (for a git-tree asset) the
file on disk, and looks for:

  * duplicates        - the same SHA-256 recorded for more than one asset id;
  * classification     - an asset type that disagrees with its category, a category
                         that is not in the taxonomy, a subcategory that is not
                         in its category's subcategories, or a source URL whose
                         host is not a recorded approved source;
  * broken files       - a validation_status other than valid, a repository file
                         that is missing or does not match its recorded SHA-256,
                         a failure recorded in the latest acquisition run;
  * missing metadata   - a required field absent or empty, a CC BY asset with no
                         attribution text, an attribution flag that disagrees
                         with the licence.

The audit never edits an asset, a licence, an attribution or an asset id, and it
does not fail the build on a finding: a finding is reported, with the asset id and
the evidence, so it can be fixed in the source metadata or with a plan change.

Writes:
  data/quality/audit.json
  reports/phase5/DATA_QUALITY_AUDIT.md
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSET_INDEX = ROOT / "ASSET_INDEX.json"
CATEGORIES = ROOT / "data" / "categories" / "index.json"
COMPONENTS = ROOT / "data" / "components"
PROVENANCE = ROOT / "data" / "provenance" / "asset_index.json"
ACQ_REPORT = ROOT / "06_METADATA" / "Acquisition" / "acquisition_report.json"
PLAN = ROOT / "07_TOOLS_AND_CONVERSION" / "Acquisition" / "acquisition_plan.json"
OUT_PATH = ROOT / "data" / "quality" / "audit.json"
REPORT_PATH = ROOT / "reports" / "phase5" / "DATA_QUALITY_AUDIT.md"

REQUIRED_METADATA_KEYS = [
    "asset_id", "asset_type", "brand", "vehicle_model", "model_year",
    "vehicle_generation", "component_name", "component_category",
    "original_file_format", "converted_file_format", "source_url", "author",
    "license_type", "commercial_use_permitted", "file_size_bytes",
    "polygon_count", "texture_info", "units_and_dimensions", "accuracy_class",
    "compatibility", "download_status", "validation_status", "local_path", "sha256",
]
ALLOWED_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0",
    "Public-Domain", "External-Only-Unverified",
}
ATTRIBUTION_LICENSES = {"CC-BY-4.0", "CC-BY-SA-4.0", "Apache-2.0", "MIT"}
APPROVED_HOSTS = {
    "github.com", "raw.githubusercontent.com", "huggingface.co", "mint.gg",
    "cdn.mint.gg", "2dto3d.app", "vinish.dev", "vinish-models.pages.dev",
    "kkyqr.itch.io",
}


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def md_table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join("" if c is None else str(c) for c in row) + " |")
    return lines


def sha256_of(path: Path) -> str | None:
    try:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError:
        return None


def main() -> int:
    index = load_json(ASSET_INDEX) or {}
    assets = [a for a in (index.get("assets") or []) if isinstance(a, dict)]
    if not assets:
        print("FATAL: cannot read ASSET_INDEX.json", file=sys.stderr)
        return 1

    taxonomy = load_json(CATEGORIES) or {}
    category_names = {str(c.get("folder")) for c in taxonomy.get("categories") or []}
    subcategory_of: dict[str, set[str]] = {}
    for category in taxonomy.get("categories") or []:
        subcategory_of[str(category.get("folder"))] = {
            str(s.get("id")) for s in category.get("subcategories") or []
        }
    component_record: dict[str, dict[str, Any]] = {}
    for path in sorted(COMPONENTS.glob("*.json")):
        doc = load_json(path) or {}
        for record in doc.get("assets") or []:
            component_record[str(record.get("asset_id"))] = record
    provenance = load_json(PROVENANCE) or {}
    provenance_entries = {str(e.get("asset_id")): e for e in provenance.get("entries") or []}
    plan = load_json(PLAN) or {}
    plan_hosts = {h for h in APPROVED_HOSTS if h in json.dumps(plan)}
    acq = load_json(ACQ_REPORT) or {}
    runs = sorted((r for r in (acq.get("runs") or []) if isinstance(r, dict)),
                  key=lambda r: str(r.get("run_id") or ""))
    latest = runs[-1] if runs else {}
    failed_urls = {str(f.get("url")) for f in (latest.get("failures") or []) if isinstance(f, dict)}
    rejected_ids = {str(r.get("asset_id")) for r in (latest.get("rejections") or []) if isinstance(r, dict)}

    findings: list[dict[str, Any]] = []
    checked = {"assets": 0, "metadata": 0, "files_hashed": 0, "hashes_matched": 0}

    def finding(kind: str, asset_id: str, detail: str) -> None:
        findings.append({"kind": kind, "asset_id": asset_id, "detail": detail})

    # ---------------------------------------------------------------- duplicates
    by_hash: dict[str, list[str]] = {}
    for asset in assets:
        sha = str(asset.get("sha256") or "")
        if sha:
            by_hash.setdefault(sha, []).append(str(asset.get("asset_id")))
    duplicate_groups = {sha: ids for sha, ids in by_hash.items() if len(ids) > 1}
    for sha, ids in sorted(duplicate_groups.items()):
        for asset_id in ids:
            finding("duplicate_hash", asset_id,
                    f"sha256 {sha[:16]}… is recorded for {len(ids)} assets: {', '.join(sorted(ids))}")

    # ---------------------------------------------------------------- per asset
    for asset in sorted(assets, key=lambda a: str(a.get("asset_id") or "")):
        asset_id = str(asset.get("asset_id") or "")
        checked["assets"] += 1
        meta_path = ROOT / str(asset.get("metadata_path") or "")
        meta = load_json(meta_path)
        if not isinstance(meta, dict):
            finding("metadata_unreadable", asset_id, f"cannot read {asset.get('metadata_path')}")
            continue
        checked["metadata"] += 1

        # Required fields present and not empty.
        for key in REQUIRED_METADATA_KEYS:
            if key not in meta:
                finding("missing_field", asset_id, f"metadata.json has no '{key}'")
        for key in ("source_url", "author", "sha256", "component_name", "license_type"):
            if not str(meta.get(key) or "").strip():
                finding("empty_field", asset_id, f"metadata.json '{key}' is empty")
        if meta.get("asset_id") != asset_id:
            finding("id_mismatch", asset_id,
                    f"metadata.json asset_id is {meta.get('asset_id')!r}")
        if meta.get("sha256") != asset.get("sha256"):
            finding("sha_mismatch", asset_id, "metadata.json and ASSET_INDEX.json sha256 differ")

        # Classification.
        category = str(meta.get("component_category") or "")
        asset_type = str(meta.get("asset_type") or "")
        if category and category_names and category not in category_names:
            finding("unknown_category", asset_id, f"category {category} is not in the taxonomy")
        if asset_type == "complete_vehicle" and category != "Complete_Vehicles":
            finding("type_category_conflict", asset_id,
                    f"asset_type complete_vehicle with category {category}")
        if asset_type == "component" and category == "Complete_Vehicles":
            finding("type_category_conflict", asset_id,
                    "asset_type component with category Complete_Vehicles")
        record = component_record.get(asset_id)
        if record is None:
            if asset_type == "component" and category in category_names:
                finding("missing_component_record", asset_id,
                        f"no record in data/components/{category}.json")
        else:
            subcategory = str(record.get("subcategory") or "")
            allowed_sub = subcategory_of.get(category, set())
            if subcategory and allowed_sub and subcategory not in allowed_sub:
                finding("unknown_subcategory", asset_id,
                        f"subcategory {subcategory} is not in {category}")
            if record.get("metadata_path") != asset.get("metadata_path"):
                finding("record_mismatch", asset_id,
                        "data/components record metadata_path differs from the index")

        # Licence and attribution.
        licence = str(meta.get("license_type") or "")
        if licence not in ALLOWED_LICENSES:
            finding("licence_not_allowed", asset_id, f"licence {licence} is not an allowed licence")
        requires = meta.get("attribution_required") is True
        expects = licence in ATTRIBUTION_LICENSES
        if requires and not expects:
            finding("attribution_flag", asset_id,
                    f"attribution_required true but licence is {licence}")
        if expects and not requires:
            finding("attribution_flag", asset_id,
                    f"licence {licence} requires attribution but attribution_required is false")
        if requires:
            text = str(meta.get("attribution_text") or "")
            author = str(meta.get("author") or "")
            first_word = author.split()[0] if author.split() else ""
            if not text.strip():
                finding("missing_attribution_text", asset_id, "attribution required but no text")
            elif first_word and first_word not in text and licence not in text:
                finding("attribution_text", asset_id,
                        f"the attribution text names neither the creator ({first_word}) nor the licence")
        if meta.get("commercial_use_permitted") is not True and licence in {
                "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0",
                "Public-Domain"}:
            finding("commercial_use_flag", asset_id,
                    f"licence {licence} permits commercial use but the flag is not true")

        # Source URL.
        source_url = str(meta.get("source_url") or "")
        if source_url:
            parsed = urllib.parse.urlparse(source_url)
            if parsed.scheme != "https":
                finding("source_url_scheme", asset_id, f"source_url is not https: {source_url}")
            elif parsed.hostname not in plan_hosts and parsed.hostname not in APPROVED_HOSTS:
                finding("source_url_host", asset_id,
                        f"source_url host {parsed.hostname} is not a recorded approved source")

        # Broken file.
        if str(meta.get("validation_status") or "") != "valid":
            finding("validation_status", asset_id,
                    f"validation_status is {meta.get('validation_status')!r}")
        if asset_id in failed_urls or str(meta.get("source_url") or "") in failed_urls:
            finding("download_failed", asset_id, "a download failed in the latest acquisition run")
        if asset_id in rejected_ids:
            finding("acquisition_rejected", asset_id, "rejected in the latest acquisition run")
        if meta.get("download_status") == "downloaded" and meta.get("storage") == "repository":
            local = str(meta.get("local_path") or "")
            path = ROOT / local
            if not local or not path.is_file():
                finding("file_missing", asset_id, f"local_path {local!r} is not in this checkout")
            else:
                if path.stat().st_size != int(meta.get("file_size_bytes") or 0):
                    finding("file_size_mismatch", asset_id,
                            f"file is {path.stat().st_size} bytes, metadata says "
                            f"{meta.get('file_size_bytes')}")
                checked["files_hashed"] += 1
                digest = sha256_of(path)
                if digest != meta.get("sha256"):
                    finding("file_hash_mismatch", asset_id,
                            f"file sha256 {digest} does not match the recorded {meta.get('sha256')}")
                else:
                    checked["hashes_matched"] += 1
        elif meta.get("download_status") == "external_storage":
            if not str(meta.get("asset_url") or "").startswith("https://"):
                finding("release_url_missing", asset_id, "no https asset_url for the release asset")

        # Provenance.
        entry = provenance_entries.get(asset_id)
        if entry is None:
            finding("provenance_missing", asset_id, "no entry in data/provenance/asset_index.json")
        else:
            for key in ("source_url", "sha256", "licence_type", "metadata_path"):
                if str(entry.get(key) or "") != str(asset.get(key) or "") and key != "licence_type":
                    finding("provenance_mismatch", asset_id,
                            f"provenance {key} differs from ASSET_INDEX.json")
            if str(entry.get("licence_type") or "") != str(asset.get("license_type") or ""):
                finding("provenance_mismatch", asset_id,
                        "provenance licence_type differs from ASSET_INDEX.json")

    by_kind: dict[str, int] = {}
    for item in findings:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    by_asset: dict[str, list[dict[str, Any]]] = {}
    for item in findings:
        by_asset.setdefault(item["asset_id"], []).append(item)

    write_json(OUT_PATH, {
        "schema_version": "1.0",
        "generated_by": "07_TOOLS_AND_CONVERSION/Validation/audit_data_quality.py",
        "note": "Every finding is a defect in the stored record, reported with its asset id and "
                "its evidence. This audit never edits an asset, a licence, an attribution or an "
                "asset id, and a finding does not fail a build: it is fixed in the source "
                "metadata or with a plan change.",
        "checked": checked,
        "counts": {
            "assets": checked["assets"],
            "assets_with_a_finding": len(by_asset),
            "findings": len(findings),
            **{f"finding_{kind}": count for kind, count in sorted(by_kind.items())},
        },
        "findings": findings,
    })

    lines = [
        "# Automotive data quality audit",
        "",
        "Generated by `07_TOOLS_AND_CONVERSION/Validation/audit_data_quality.py` over every",
        "asset in `ASSET_INDEX.json`, its `metadata.json` and the file on disk.",
        "",
        "Every finding is reported with its asset id and its evidence. Nothing is hidden, and",
        "nothing is fixed here: a fix belongs in the asset's metadata or in the acquisition plan.",
        "",
    ]
    lines += md_table(["Audit measure", "Value"], [
        ["Assets audited", checked["assets"]],
        ["metadata.json read", checked["metadata"]],
        ["Repository files hashed", checked["files_hashed"]],
        ["Repository file hashes matched",
         f"{checked['hashes_matched']} of {checked['files_hashed']}"],
        ["Duplicate SHA-256 groups", len(duplicate_groups)],
        ["Assets with at least one finding", len(by_asset)],
        ["Findings in total", len(findings)],
    ])
    lines += ["", "## Findings by kind", ""]
    if by_kind:
        lines += md_table(["Finding", "Count", "Meaning"], [
            ["duplicate_hash", by_kind.get("duplicate_hash", 0),
             "the same SHA-256 is recorded for more than one asset id: two records of one file"],
            ["missing_field", by_kind.get("missing_field", 0),
             "a required field is absent from metadata.json"],
            ["empty_field", by_kind.get("empty_field", 0),
             "a required field is present but empty"],
            ["id_mismatch", by_kind.get("id_mismatch", 0),
             "the asset id in metadata.json differs from the index"],
            ["sha_mismatch", by_kind.get("sha_mismatch", 0),
             "metadata.json and ASSET_INDEX.json record different SHA-256 values"],
            ["unknown_category", by_kind.get("unknown_category", 0),
             "the category is not in the component taxonomy"],
            ["type_category_conflict", by_kind.get("type_category_conflict", 0),
             "the asset type disagrees with its category"],
            ["missing_component_record", by_kind.get("missing_component_record", 0),
             "a component has no record in its category's data file"],
            ["unknown_subcategory", by_kind.get("unknown_subcategory", 0),
             "the subcategory is not one the category lists"],
            ["record_mismatch", by_kind.get("record_mismatch", 0),
             "the derived component record points at a different metadata path"],
            ["licence_not_allowed", by_kind.get("licence_not_allowed", 0),
             "the licence is not one the repository allows"],
            ["attribution_flag", by_kind.get("attribution_flag", 0),
             "attribution_required disagrees with the licence"],
            ["missing_attribution_text", by_kind.get("missing_attribution_text", 0),
             "attribution is required but no text is recorded"],
            ["attribution_text", by_kind.get("attribution_text", 0),
             "the attribution text names neither the creator nor the licence"],
            ["commercial_use_flag", by_kind.get("commercial_use_flag", 0),
             "a commercial-use licence with commercial_use_permitted not true"],
            ["source_url_scheme", by_kind.get("source_url_scheme", 0),
             "source_url is not https"],
            ["source_url_host", by_kind.get("source_url_host", 0),
             "source_url host is not a recorded approved source"],
            ["validation_status", by_kind.get("validation_status", 0),
             "validation_status is not valid"],
            ["download_failed", by_kind.get("download_failed", 0),
             "a download failed in the latest acquisition run"],
            ["acquisition_rejected", by_kind.get("acquisition_rejected", 0),
             "rejected in the latest acquisition run"],
            ["file_missing", by_kind.get("file_missing", 0),
             "the repository file recorded in local_path is not in this checkout"],
            ["file_size_mismatch", by_kind.get("file_size_mismatch", 0),
             "the file on disk is not the size metadata.json records"],
            ["file_hash_mismatch", by_kind.get("file_hash_mismatch", 0),
             "the file on disk does not hash to the recorded SHA-256"],
            ["release_url_missing", by_kind.get("release_url_missing", 0),
             "a release-stored asset has no https asset_url"],
            ["provenance_missing", by_kind.get("provenance_missing", 0),
             "the asset has no entry in the provenance index"],
            ["provenance_mismatch", by_kind.get("provenance_mismatch", 0),
             "the provenance entry disagrees with ASSET_INDEX.json"],
        ])
    else:
        lines += ["No finding was recorded: every asset passed every check."]

    lines += ["", "## Duplicate SHA-256 groups", ""]
    if duplicate_groups:
        lines += md_table(["SHA-256", "Asset ids"], [
            [sha, ", ".join(f"`{i}`" for i in sorted(ids))]
            for sha, ids in sorted(duplicate_groups.items())
        ])
        lines += [
            "",
            "A duplicate group is two stored records of one identical file. Both records are kept",
            "because both carry their own source, licence and acquisition record; removing one is a",
            "separate decision that needs its provenance moved, so it is not taken here.",
        ]
    else:
        lines += ["No SHA-256 is recorded for more than one asset id."]

    lines += ["", "## Assets with a finding", ""]
    if by_asset:
        rows = []
        for asset_id in sorted(by_asset):
            kinds = sorted({item["kind"] for item in by_asset[asset_id]})
            rows.append([f"`{asset_id}`", ", ".join(kinds)])
        lines += md_table(["Asset", "Findings"], rows)
    else:
        lines += ["Every asset passed every check."]
    lines += [
        "",
        "## What this audit cannot verify here",
        "",
        "- A GitHub Release asset is not in a checkout, so its file size, its SHA-256 and its",
        "  geometry were not re-read: only its recorded metadata and its https asset_url were checked.",
        "- A source URL is verified by its scheme and its host against the approved sources in",
        "  `acquisition_plan.json`. Whether the page is still live is not fetched by this audit; the",
        "  weekly discovery probe is what re-checks a source.",
        "",
    ]
    write_text(REPORT_PATH, "\n".join(lines))
    print(f"data quality: {checked['assets']} assets audited, {len(findings)} finding(s) in "
          f"{len(by_asset)} asset(s), {len(duplicate_groups)} duplicate hash group(s)")
    for kind, count in sorted(by_kind.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {kind}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
