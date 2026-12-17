#!/usr/bin/env python3
"""Schema version registry and migrations for the platform's data documents (Phase 5.2).

Every data document carries ``schema_version``.  This module names the current
version of every document kind and upgrades an older document with a registered
migration when its version is behind.  A document that is newer than this code
knows about, or a version with no registered migration path, raises
``MigrationError`` rather than being accepted silently.

The one real migration here is the Phase 5.2 mechanical validation document:
version 1.0 held two booleans per assembly (``structural`` and ``visual``); version
1.1 holds the four separate validation states with their vocabulary, rules and
counts.  The migration is a pure function of its input, so it is tested with a
fixture and is idempotent on an already-migrated document.
"""
from __future__ import annotations

import copy
from typing import Any, Callable

# The current version of every document kind the platform writes or reads.
DOCUMENT_VERSIONS: dict[str, str] = {
    "asset_index": "1.0",
    "component": "1.0",
    "compatibility": "1.0",
    "compatibility_engine": "1.0",
    "entity_graph": "1.0",
    "graph_edges": "1.0",
    "exploded_index": "1.0",
    "exploded_hierarchies": "1.0",
    "exploded_coverage": "1.0",
    "exploded_vehicle_coverage": "1.0",
    "exploded_assemblies": "1.0",
    "hierarchy": "1.0",
    "iran_vehicles": "1.0",
    "iran_vehicle": "1.0",
    "manufacturer": "1.0",
    "manufacturers_index": "1.0",
    "vehicles_index": "1.0",
    "vehicle": "1.0",
    "categories": "1.0",
    "provenance_sources": "1.0",
    "provenance_asset_index": "1.0",
    "quality_audit": "1.0",
    "quality_audit_phase5_2": "1.0",
    "mechanical_validation": "1.1",
    "oem_cross_reference": "1.0",
    "oem_identification": "1.0",
    "oem_index": "1.0",
    "systems": "1.0",
    "release_inventory": "1.0",
    "release_downloads": "1.0",
    "incompatibility_evidence": "1.0",
}

MECHANICAL_STATES = ["STRUCTURALLY_VALID", "VISUALLY_EXPLODED", "SEMANTICALLY_CLASSIFIED", "MECHANICALLY_VERIFIED"]


class MigrationError(Exception):
    """A document cannot be migrated to the current version."""


def _version_tuple(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in str(version).split("."))
    except ValueError as exc:
        raise MigrationError(f"unreadable schema_version {version!r}") from exc


def _mechanical_validation_1_0_to_1_1(doc: dict[str, Any]) -> dict[str, Any]:
    """Upgrade a mechanical validation v1.0 document to v1.1.

    v1.0 stored two booleans per assembly: ``structural`` and ``visual``. v1.1
    stores the four separate states. The two booleans map to the two states they
    named; SEMANTICALLY_CLASSIFIED and MECHANICALLY_VERIFIED are false because
    v1.0 recorded no evidence for them.
    """
    assemblies_out: dict[str, Any] = {}
    state_counts = {name: 0 for name in MECHANICAL_STATES}
    for asset_id, record in sorted((doc.get("assemblies") or {}).items()):
        record = record if isinstance(record, dict) else {}
        states = {
            "STRUCTURALLY_VALID": bool(record.get("structural")),
            "VISUALLY_EXPLODED": bool(record.get("visual")),
            "SEMANTICALLY_CLASSIFIED": False,
            "MECHANICALLY_VERIFIED": False,
        }
        for name, value in states.items():
            if value:
                state_counts[name] += 1
        upgraded = dict(record)
        upgraded.pop("structural", None)
        upgraded.pop("visual", None)
        upgraded["states"] = states
        assemblies_out[str(asset_id)] = upgraded
    out = dict(doc)
    out["schema_version"] = "1.1"
    out["states"] = {
        "STRUCTURALLY_VALID": "The record's own structure holds.",
        "VISUALLY_EXPLODED": "An exploded layout exists (a visualisation).",
        "SEMANTICALLY_CLASSIFIED": "At least one component name matched the system keyword table.",
        "MECHANICALLY_VERIFIED": "The record claims a mechanical relationship and its parent edges carry evidence.",
    }
    out["states_are_not_interchangeable"] = (
        "The four states are separate facts; only MECHANICALLY_VERIFIED is a mechanical claim."
    )
    out["assemblies"] = assemblies_out
    out["counts"] = {"assemblies_validated": len(assemblies_out), "states": state_counts}
    out["migrated_from"] = "1.0"
    return out


# (kind, from_version, to_version) -> migration
MIGRATIONS: dict[tuple[str, str, str], Callable[[dict[str, Any]], dict[str, Any]]] = {
    ("mechanical_validation", "1.0", "1.1"): _mechanical_validation_1_0_to_1_1,
}


def migration_path(kind: str, from_version: str, to_version: str) -> list[tuple[str, str, str]]:
    """The ordered migrations from one version of a document kind to another."""
    if kind not in DOCUMENT_VERSIONS:
        raise MigrationError(f"unknown document kind {kind!r}")
    if from_version == to_version:
        return []
    start, target = _version_tuple(from_version), _version_tuple(to_version)
    if start > target:
        raise MigrationError(f"{kind}: {from_version} is newer than {to_version}")
    steps: list[tuple[str, str, str]] = []
    current = from_version
    guard = 0
    while current != to_version:
        guard += 1
        if guard > 20:
            raise MigrationError(f"{kind}: no migration path from {from_version} to {to_version}")
        candidates = sorted(key for key in MIGRATIONS if key[0] == kind and key[1] == current)
        if not candidates:
            raise MigrationError(f"{kind}: no migration registered from {current} to {to_version}")
        next_key = candidates[0]
        steps.append(next_key)
        current = next_key[2]
        if _version_tuple(current) > target:
            raise MigrationError(f"{kind}: migration overshoots {to_version} (reached {current})")
    return steps


def migrate(kind: str, doc: dict[str, Any], target_version: str | None = None) -> dict[str, Any]:
    """Return the document upgraded to the target (default: the current) version.

    The input document is not modified. A document already at the target version is
    returned unchanged, so the function is idempotent.
    """
    if not isinstance(doc, dict):
        raise MigrationError(f"{kind}: document is not an object")
    if kind not in DOCUMENT_VERSIONS:
        raise MigrationError(f"unknown document kind {kind!r}")
    version = str(doc.get("schema_version") or "")
    target = target_version or DOCUMENT_VERSIONS[kind]
    if not version:
        raise MigrationError(f"{kind}: document has no schema_version")
    if _version_tuple(version) > _version_tuple(target):
        raise MigrationError(f"{kind}: document is version {version}, newer than the known {target}")
    result = doc
    for step in migration_path(kind, version, target):
        result = MIGRATIONS[step](result)
        if result.get("schema_version") != step[2]:
            raise MigrationError(f"{kind}: migration {step} did not set version {step[2]}")
    # A document already at the target version is returned as an equal copy, never as
    # the caller's own object, so a caller can never mutate the source document.
    return result if result is not doc else copy.deepcopy(doc)


def check_document(kind: str, doc: dict[str, Any]) -> list[str]:
    """Problems found in a committed document's version (empty when it is current)."""
    problems: list[str] = []
    if kind not in DOCUMENT_VERSIONS:
        return [f"unknown document kind {kind!r}"]
    if not isinstance(doc, dict):
        return [f"{kind}: document is not an object"]
    version = str(doc.get("schema_version") or "")
    if not version:
        return [f"{kind}: no schema_version"]
    current = DOCUMENT_VERSIONS[kind]
    if version != current:
        problems.append(f"{kind}: schema_version {version} is not the current {current} (run schema_migrations.migrate)")
    return problems
