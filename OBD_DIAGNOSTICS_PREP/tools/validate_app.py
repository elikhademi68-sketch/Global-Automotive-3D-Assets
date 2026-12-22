#!/usr/bin/env python3
"""Validate the OBD-II Online AI Diagnostics product wiring.

Standard library only. It checks the product architecture (adapter layer,
ELM327/OBD services, transports, session lifecycle, server API, UI screens,
no fixed vehicle database dependency) and that every generic reference file the
app loads exists and parses. It does not run a vehicle or adapter and cannot
prove online AI or browser hardware access.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "OBD_DIAGNOSTICS_PREP" / "app"
CORE = APP / "core"

REQUIRED_FILES = [
    APP / "index.html",
    APP / "styles.css",
    APP / "main.mjs",
    APP / "theme-init.js",
    APP / "ui.mjs",
    APP / "server.mjs",
    APP / "manifest.webmanifest",
    APP / "sw.js",
    APP / "icons" / "icon.svg",
    CORE / "pids.mjs",
    CORE / "elm327.mjs",
    CORE / "obd2.mjs",
    CORE / "uds.mjs",
    CORE / "transports.mjs",
    CORE / "datasets.mjs",
    CORE / "analysis.mjs",
    CORE / "online.mjs",
    CORE / "preferences.mjs",
    CORE / "pwa.mjs",
    CORE / "providers.mjs",
    CORE / "diagnostics.mjs",
    CORE / "report.mjs",
    CORE / "session.mjs",
    ROOT / "Dockerfile",
]

SCREEN_IDS = [
    "dashboard", "home", "connect", "live", "ai", "rootcause",
    "visual", "repair", "commands", "recheck", "report", "vehicle",
    "settings", "testing",
]

MOBILE_NAV_LABELS = [
    "Dashboard", "Connect Vehicle", "Live Diagnostics", "AI Diagnosis",
    "Fault Codes", "Vehicle Information", "Reports", "Settings",
]

REQUIRED_DATASETS = {"dtcKb", "relationships", "sources", "assets", "repoIndex"}

UI_MARKERS = [
    "Possible cause — not confirmed",
    "Simulator — not a vehicle",
    "Visual reference only — not a fitment or wiring claim",
    "Clearing a DTC is not a repair",
    "No fixed vehicle database",
    "Hardware validation:",
    "Not supported by this ECU",
    "Online AI",
    "Retrieved",
    "MOBILE_NAV",
    "Connect Vehicle",
    "Live Diagnostics",
    "AI Diagnosis",
    "Fault Codes",
    "Vehicle Information",
    "Reports",
    "Settings",
    "Testing Dashboard",
    "Unsupported in this browser",
    "SIMULATED PASS",
    "cached app shell",
    "persistent preferences",
    "automatic reconnect",
    "Google Gemini",
    "Anthropic",
    "API access token",
    "confidenceScore",
    "severity",
    "plausibilityChecks",
]

SERVER_MARKERS = [
    "/api/health", "/api/vehicle/decode", "/api/knowledge/search", "/api/ai/analyze",
    "AI_KEY_MISSING", "AI_SYSTEM_PROMPT", "x-ai-key", "nhtsa", "vpic", "recalls",
    "wikipedia", "duckduckgo", "tavily", "brave",
    "/api/health/providers", "CORS_ORIGINS", "Access-Control-Allow-Origin",
    "/ws/health", "WebSocket", "probeAiProviders", "probeKnowledgeSources",
    "API_ACCESS_TOKEN", "AI_PROVIDER_PRIORITY", "AI_CIRCUIT_OPEN",
    "probeKeyedProviders", "x-obd-token", "gemini",
]

TRANSPORT_MARKERS = [
    "WebSerialTransport", "WebBluetoothTransport", "WebSocketBridgeTransport",
    "SimulatorTransport", "navigator.serial", "navigator.bluetooth", "isSimulator",
]

SESSION_MARKERS = [
    "consent", "saveCurrentSession", "disconnect", "clearDtcs",
    "recheck", "recordConfirmation", "localAnalysis", "analyzeOnline",
    "retrieveKnowledgeOnline", "decodeVinOnline", "pollOnce",
]


def main() -> int:
    errors: list[str] = []
    checks: list[str] = []

    for path in REQUIRED_FILES:
        if not path.is_file():
            errors.append("missing product file: " + str(path.relative_to(ROOT)))
    if not errors:
        checks.append(f"all {len(REQUIRED_FILES)} product files exist")

    app_text = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*")) if p.is_file() and p.suffix in {".mjs", ".js", ".html", ".css"}
    )
    ui = (APP / "ui.mjs").read_text(encoding="utf-8") if (APP / "ui.mjs").is_file() else ""
    server = (APP / "server.mjs").read_text(encoding="utf-8") if (APP / "server.mjs").is_file() else ""
    datasets = (CORE / "datasets.mjs").read_text(encoding="utf-8") if (CORE / "datasets.mjs").is_file() else ""
    transports = (CORE / "transports.mjs").read_text(encoding="utf-8") if (CORE / "transports.mjs").is_file() else ""
    session = (CORE / "session.mjs").read_text(encoding="utf-8") if (CORE / "session.mjs").is_file() else ""

    match = re.search(r"const DATA_PATHS = \{(.*?)\};", datasets, re.S)
    pairs: dict[str, str] = {}
    if not match:
        errors.append("datasets.mjs has no DATA_PATHS block")
    else:
        pairs = dict(re.findall(r"(\w+): '([^']+)'", match.group(1)))
        missing = sorted(REQUIRED_DATASETS - set(pairs))
        if missing:
            errors.append("DATA_PATHS missing: " + ", ".join(missing))
        if "vehicles" in pairs or "matrix" in pairs or "coverage" in pairs:
            errors.append("DATA_PATHS still references a fixed vehicle/matrix/coverage database: " + ", ".join(sorted(pairs)))
        for key, rel in sorted(pairs.items()):
            if rel.startswith("/") or "://" in rel:
                errors.append(f"DATA_PATHS[{key}] is not a relative path: {rel}")
                continue
            path = (APP / rel).resolve()
            try:
                path.relative_to(ROOT.resolve())
            except ValueError:
                errors.append(f"DATA_PATHS[{key}] resolves outside the repository: {rel}")
                continue
            if not path.is_file():
                errors.append(f"DATA_PATHS[{key}] file missing: {rel}")
                continue
            try:
                json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"DATA_PATHS[{key}] invalid JSON: {exc}")
        if not any(e.startswith("DATA_PATHS") for e in errors):
            checks.append(f"all {len(pairs)} generic reference files resolve and parse as JSON")

    for sid in SCREEN_IDS:
        if f"id: '{sid}'" not in ui:
            errors.append("missing product screen id: " + sid)
    if not any(e.startswith("missing product screen id") for e in errors):
        checks.append(f"all {len(SCREEN_IDS)} product screens are declared (10 core diagnostic screens + dashboard, connect, settings, testing)")

    manifest_path = APP / "manifest.webmanifest"
    manifest = {}
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"manifest.webmanifest is invalid JSON: {exc}")
    if manifest:
        missing_manifest = [key for key in ("name", "short_name", "start_url", "scope", "display", "icons") if not manifest.get(key)]
        if missing_manifest:
            errors.append("manifest.webmanifest is missing: " + ", ".join(missing_manifest))
        icons = manifest.get("icons") if isinstance(manifest.get("icons"), list) else []
        sizes = {str(icon.get("sizes")) for icon in icons if isinstance(icon, dict)}
        purposes = {str(icon.get("purpose")) for icon in icons if isinstance(icon, dict)}
        if "192x192" not in sizes or "512x512" not in sizes:
            errors.append("manifest.webmanifest needs 192x192 and 512x512 icons for installability")
        if not any("maskable" in purpose for purpose in purposes):
            errors.append("manifest.webmanifest has no maskable icon")
        if not any("standalone" == str(manifest.get("display")) for _ in [0]):
            errors.append("manifest.webmanifest display should be standalone")
    if manifest and not any(e.startswith("manifest.webmanifest") for e in errors):
        checks.append("PWA manifest declares name, standalone start_url/scope, 192/512 and maskable icons")

    sw = (APP / "sw.js").read_text(encoding="utf-8") if (APP / "sw.js").is_file() else ""
    theme_init = (APP / "theme-init.js").read_text(encoding="utf-8") if (APP / "theme-init.js").is_file() else ""
    for marker in ("CACHE_VERSION", "SKIP_WAITING", "CACHE_STATUS", "offline-cache", "if (url.pathname.startsWith('/api/')) return;"):
        if marker not in sw:
            errors.append("service worker is missing: " + marker)
    if "prefers-color-scheme: light" not in theme_init or "g3d.obd.ai.preferences.v1" not in theme_init:
        errors.append("theme-init.js does not apply the saved/system theme")
    if not any(e.startswith("service worker") or e.startswith("theme-init") for e in errors):
        checks.append("PWA service worker caches only the app shell/reference JSON, keeps /api live-only and supports update notification + theme init")

    for marker in MOBILE_NAV_LABELS:
        if marker not in ui:
            errors.append("mobile navigation is missing label: " + marker)
    if not any(e.startswith("mobile navigation") for e in errors):
        checks.append("mobile navigation declares all 8 required destinations")

    for marker in ("data-theme", "theme", "autoReconnect", "installHintDismissed", "aiProvider", "aiModel", "aiBaseUrl", "apiBase"):
        if marker not in (CORE / "preferences.mjs").read_text(encoding="utf-8"):
            errors.append("preferences module is missing: " + marker)
    if "apiKey" in (CORE / "preferences.mjs").read_text(encoding="utf-8") and "delete out.apiKey" not in (CORE / "preferences.mjs").read_text(encoding="utf-8"):
        errors.append("preferences module may persist an API key field")
    if not any(e.startswith("preferences module") for e in errors):
        checks.append("persistent preferences cover theme, reconnect, install hint, AI provider/model/base and API base without storing a key")

    for marker in UI_MARKERS:
        if marker not in ui and marker not in app_text:
            errors.append("UI is missing required evidence label: " + marker)
    if not any(e.startswith("UI is missing") for e in errors):
        checks.append("required evidence labels are present in the UI")

    for marker in SERVER_MARKERS:
        if marker.lower() not in server.lower():
            errors.append("server is missing required capability marker: " + marker)
    if not any(e.startswith("server is missing") for e in errors):
        checks.append("server exposes health, VIN decode, online retrieval and AI endpoints with provider markers")

    for marker in TRANSPORT_MARKERS:
        if marker not in transports:
            errors.append("adapter abstraction is missing: " + marker)
    if not any(e.startswith("adapter abstraction") for e in errors):
        checks.append("Web Serial, Web Bluetooth, WebSocket bridge and labelled simulator transports are present")

    for marker in SESSION_MARKERS:
        if marker not in session:
            errors.append("session engine is missing: " + marker)
    if not any(e.startswith("session engine") for e in errors):
        checks.append("session lifecycle, consent save, clear guard, recheck and online analysis wiring are present")

    fixed_db_patterns = [
        r"iran_vehicle_coverage", r"compatibility_evidence_matrix", r"asset_intelligence_audit",
        r"workstream_d", r"vehicleFor\(", r"DATA_PATHS\s*=\s*\{[^}]*vehicles",
    ]
    for pattern in fixed_db_patterns:
        if re.search(pattern, app_text):
            errors.append("app still references a fixed vehicle database: " + pattern)
    if not any(e.startswith("app still references") for e in errors):
        checks.append("app no longer loads the fixed vehicle/matrix/coverage preparation database")

    if "Step 1" in app_text or "read-only data wiring" in app_text:
        errors.append("app still carries the old Step 1 read-only data-wiring labels")

    if re.search(r"sk-[A-Za-z0-9_-]{10,}", app_text):
        errors.append("a literal API-key-like string was found in app files")

    html = (APP / "index.html").read_text(encoding="utf-8") if (APP / "index.html").is_file() else ""
    if 'type="module"' not in html or './main.mjs' not in html or './styles.css' not in html:
        errors.append("index.html does not load the modular app shell and stylesheet")
    if "Simulator" not in ui or "not a vehicle" not in ui:
        errors.append("UI does not label the simulator as not a vehicle")

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8") if (ROOT / "Dockerfile").is_file() else ""
    if "npm run build" not in dockerfile or "OBD_DIAGNOSTICS_PREP/app/server.mjs" not in dockerfile:
        errors.append("Dockerfile does not build dist/ and start the product server")
    if "0.0.0.0" not in dockerfile and "HOST" not in dockerfile:
        errors.append("Dockerfile does not configure the server to listen on 0.0.0.0 / HOST")

    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    if "build" not in package.get("scripts", {}):
        errors.append("package.json has no build script")

    if not any(e.startswith("missing product file") for e in errors):
        checks.append("local validation did not run a real vehicle, adapter or live online provider call")

    for check in checks:
        print("OK: " + check)
    for error in errors:
        print("ERROR: " + error)
    print(f"App architecture validation {'PASSED' if not errors else 'FAILED'}: {len(checks)} checks, {len(errors)} errors")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
