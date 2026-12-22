"""Tests for the OBD-II Online AI Diagnostics product architecture.

These check the source wiring and run the standard-library architecture
validator. They do not claim real hardware, real online AI or a vehicle read;
the Node integration tests in tests/obd_product cover protocol, session and
server behaviour, and real hardware validation remains a device run.
"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "OBD_DIAGNOSTICS_PREP" / "app"
CORE = APP / "core"
VALIDATOR = ROOT / "OBD_DIAGNOSTICS_PREP" / "tools" / "validate_app.py"

PRODUCT_FILES = [
    "index.html", "styles.css", "main.mjs", "theme-init.js", "ui.mjs", "server.mjs",
    "manifest.webmanifest", "sw.js", "icons/icon.svg", "vendor/qrcode.js",
    "core/pids.mjs", "core/elm327.mjs", "core/obd2.mjs", "core/uds.mjs",
    "core/transports.mjs", "core/datasets.mjs", "core/analysis.mjs",
    "core/online.mjs", "core/preferences.mjs", "core/pwa.mjs",
    "core/providers.mjs", "core/diagnostics.mjs",
    "core/report.mjs", "core/session.mjs",
]

SCREENS = ["home", "vehicle", "live", "ai", "rootcause", "visual", "repair", "commands", "recheck", "report"]


class DiagnosticsAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ui = (APP / "ui.mjs").read_text(encoding="utf-8")
        cls.server = (APP / "server.mjs").read_text(encoding="utf-8")
        cls.transports = (CORE / "transports.mjs").read_text(encoding="utf-8")
        cls.session = (CORE / "session.mjs").read_text(encoding="utf-8")
        cls.datasets = (CORE / "datasets.mjs").read_text(encoding="utf-8")
        cls.html = (APP / "index.html").read_text(encoding="utf-8")
        cls.app_text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*")) if p.is_file() and p.suffix in {".mjs", ".js", ".html", ".css"})

    def test_the_product_files_exist(self) -> None:
        for rel in PRODUCT_FILES:
            self.assertTrue((APP / rel).is_file(), f"missing product file {rel}")
        self.assertTrue((ROOT / "Dockerfile").is_file(), "the product needs the server Dockerfile")
        self.assertTrue((ROOT / "package.json").is_file())

    def test_the_app_is_a_module_shell_not_the_old_step_one_page(self) -> None:
        self.assertIn('type="module"', self.html)
        self.assertIn("./main.mjs", self.html)
        self.assertIn("./styles.css", self.html)
        self.assertNotIn("Step 1", self.app_text)
        self.assertNotIn("read-only data wiring", self.app_text)

    def test_all_ten_product_screens_exist(self) -> None:
        for screen in SCREENS:
            self.assertIn(f"id: '{screen}'", self.ui, f"missing screen {screen}")

    def test_the_fixed_vehicle_database_is_no_longer_a_dependency(self) -> None:
        for forbidden in (
            "iran_vehicle_coverage", "compatibility_evidence_matrix", "asset_intelligence_audit",
            "workstream_d", "vehicleFor(",
        ):
            self.assertNotIn(forbidden, self.app_text, f"fixed vehicle database reference remains: {forbidden}")
        self.assertIn("const DATA_PATHS", self.datasets)
        self.assertNotIn("vehicles:", self.datasets)
        self.assertNotIn("matrix:", self.datasets)
        self.assertNotIn("coverage:", self.datasets)
        self.assertIn("repoIndex:", self.datasets)

    def test_adapter_layer_has_real_transports_and_a_labelled_simulator(self) -> None:
        for token in ("WebSerialTransport", "navigator.serial", "WebBluetoothTransport", "navigator.bluetooth", "WebSocketBridgeTransport", "SimulatorTransport", "isSimulator"):
            self.assertIn(token, self.transports, f"adapter layer missing {token}")
        self.assertIn("Simulator (not a vehicle)", self.transports)
        self.assertIn("ELM327", self.transports)

    def test_obd_services_and_uds_codec_are_present(self) -> None:
        obd2 = (CORE / "obd2.mjs").read_text(encoding="utf-8")
        elm = (CORE / "elm327.mjs").read_text(encoding="utf-8")
        uds = (CORE / "uds.mjs").read_text(encoding="utf-8")
        for token in ("readSupportedPids", "readDtcMode", "readFreezeFrame", "clearDtcsWithConfirm", "identifyFromEcu"):
            self.assertIn(token, obd2)
        for token in ("parseObdResponse", "reassembleCanFrames", "NO DATA", "ATDPN", "ATRV"):
            self.assertIn(token, elm)
        for token in ("encodeIsoTp", "encodeReadDataByIdentifier", "decodeUdsResponse", "parseUdsVINResponse"):
            self.assertIn(token, uds)

    def test_session_lifecycle_clears_ephemeral_data_and_requires_consent(self) -> None:
        for token in (
            "saveCurrentSession", "removeItem", "disconnected", "Ephemeral", "consent",
            "recordConfirmation", "clearDtcs", "recheck", "analyzeOnline",
            "retrieveKnowledgeOnline", "decodeVinOnline",
        ):
            self.assertIn(token, self.session)
        self.assertIn("confirmed: false", (CORE / "analysis.mjs").read_text(encoding="utf-8"))
        self.assertIn("confirmed = false", (CORE / "analysis.mjs").read_text(encoding="utf-8"))

    def test_server_exposes_online_endpoints_and_never_bakes_a_key(self) -> None:
        for token in ("/api/health", "/api/vehicle/decode", "/api/knowledge/search", "/api/ai/analyze", "AI_KEY_MISSING", "x-ai-key", "AI_SYSTEM_PROMPT"):
            self.assertIn(token, self.server)
        for provider in ("vpic", "recalls", "wikipedia", "duckduckgo", "tavily", "brave"):
            self.assertIn(provider, self.server.lower())
        self.assertNotIn("sk-", self.server)
        self.assertIn("0.0.0.0", (ROOT / "Dockerfile").read_text(encoding="utf-8"))
        self.assertIn("server.mjs", (ROOT / "Dockerfile").read_text(encoding="utf-8"))

    def test_evidence_rules_are_visible_in_the_ui(self) -> None:
        for label in (
            "Possible cause — not confirmed",
            "Simulator — not a vehicle",
            "Visual reference only — not a fitment or wiring claim",
            "Clearing a DTC is not a repair",
            "No fixed vehicle database",
            "Not supported by this ECU",
            "Hardware validation:",
        ):
            self.assertIn(label, self.ui, f"missing evidence label {label!r}")

    def test_the_published_site_build_includes_the_app_modules(self) -> None:
        package = __import__("json").loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("build", package.get("scripts", {}))
        self.assertIn("scripts/build-site.js", package["scripts"]["build"])
        build = (ROOT / "scripts" / "build-site.js").read_text(encoding="utf-8")
        for marker in ("MAX_MB = 100", "OBD_DIAGNOSTICS_PREP/app", "OBD_DIAGNOSTICS_PREP/app/index.html", ".mjs", "process.exit(1)"):
            self.assertIn(marker, build)
        self.assertIn("dist/", (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_the_app_architecture_validator_passes(self) -> None:
        result = subprocess.run([sys.executable, str(VALIDATOR)], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
        self.assertIn("PASSED", result.stdout)

    def test_pwa_manifest_service_worker_theme_and_mobile_navigation_are_wired(self) -> None:
        manifest = __import__("json").loads((APP / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("display"), "standalone")
        self.assertTrue(manifest.get("start_url"))
        self.assertTrue(manifest.get("scope"))
        sizes = {icon.get("sizes") for icon in manifest.get("icons", []) if isinstance(icon, dict)}
        self.assertIn("192x192", sizes)
        self.assertIn("512x512", sizes)
        self.assertTrue(any("maskable" in str(icon.get("purpose", "")) for icon in manifest.get("icons", []) if isinstance(icon, dict)))
        sw = (APP / "sw.js").read_text(encoding="utf-8")
        for token in ("CACHE_VERSION", "SKIP_WAITING", "CACHE_STATUS", "offline-cache", "if (url.pathname.startsWith('/api/')) return;"):
            self.assertIn(token, sw)
        self.assertIn("manifest.webmanifest", self.html)
        self.assertIn("theme-init.js", self.html)
        self.assertIn("vendor/qrcode.js", self.html)
        self.assertIn("apple-mobile-web-app-capable", self.html)
        self.assertIn("viewport-fit=cover", self.html)
        self.assertIn("prefers-color-scheme: light", (APP / "theme-init.js").read_text(encoding="utf-8"))
        for label in ("Dashboard", "Connect Vehicle", "Live Diagnostics", "AI Diagnosis", "Fault Codes", "Vehicle Information", "Reports", "Settings"):
            self.assertIn(label, self.ui, f"missing mobile navigation label {label!r}")
        prefs = (CORE / "preferences.mjs").read_text(encoding="utf-8")
        self.assertIn("delete out.apiKey", prefs)
        self.assertIn("data-theme", prefs)
        for token in ("/api/health/providers", "CORS_ORIGINS", "Access-Control-Allow-Origin", "/ws/health", "probeAiProviders", "probeKnowledgeSources", "API_ACCESS_TOKEN", "AI_PROVIDER_PRIORITY", "AI_CIRCUIT_OPEN", "probeKeyedProviders", "x-obd-token"):
            self.assertIn(token, self.server)
        diagnostics = (CORE / "diagnostics.mjs").read_text(encoding="utf-8")
        for token in ("CONFIRMED", "STRONGLY_SUPPORTED", "POSSIBLE", "INSUFFICIENT_EVIDENCE", "confidenceScore", "severity", "plausibilityChecks", "codeCorrelation", "decisionTree"):
            self.assertIn(token, diagnostics)
        providers = (CORE / "providers.mjs").read_text(encoding="utf-8")
        for token in ("openai", "gemini", "anthropic", "groq", "openrouter", "custom", "AI_PROVIDER_PRIORITY"):
            self.assertIn(token, providers)
        self.assertIn("Testing Dashboard", self.ui)
        self.assertIn("Unsupported in this browser", (CORE / "pwa.mjs").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
