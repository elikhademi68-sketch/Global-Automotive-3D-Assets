#!/usr/bin/env python3
"""Shared helpers for the AIGAMERIA automotive sound library.

Standard library is enough for discovery, hashing, MP3/WAV probing and manifest
handling.  ffmpeg/ffprobe and numpy + Pillow are used when installed for deep
probing, perceptual fingerprints, waveform and spectrogram rendering.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[2]
AUDIO_ROOT = ROOT / "OBD_AUTOMOTIVE_AUDIO"
DATA_DIR = ROOT / "data" / "audio"
MANIFEST_PATH = AUDIO_ROOT / "manifests" / "audio_manifest.json"
TAXONOMY_PATH = AUDIO_ROOT / "manifests" / "taxonomy.json"
RECORDS_DIR = AUDIO_ROOT / "manifests" / "records"
CANDIDATES_PATH = DATA_DIR / "candidates.json"
DISCOVERY_STATE_PATH = DATA_DIR / "discovery_state.json"
ACQUISITION_STATE_PATH = DATA_DIR / "acquisition_state.json"
DUPLICATES_PATH = DATA_DIR / "duplicates.json"
FINGERPRINTS_PATH = DATA_DIR / "fingerprints.json"
CONFIRMATIONS_PATH = DATA_DIR / "confirmations.json"
SOURCES_PATH = Path(__file__).resolve().parent / "audio_sources.json"

MAX_FILE_BYTES = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".wav", ".flac", ".ogg", ".oga", ".mp3"}
USER_AGENT = (
    "AIGAMERIA-OBD-Audio-Library/1.0 "
    "(+https://github.com/elikhademi68-sketch/Global-Automotive-3D-Assets)"
)
ACQUISITION_LICENSES = {
    "CC0-1.0", "CC-BY-2.0", "CC-BY-3.0", "CC-BY-4.0",
    "CC-BY-SA-2.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0",
    "PDM-1.0", "Public-Domain",
}
REQUIRED_METADATA_FIELDS = [
    "asset_id", "title", "sound_category", "component", "fault_type",
    "vehicle_make", "vehicle_model", "model_year", "engine_type",
    "operating_condition", "rpm_range", "recording_environment",
    "microphone_distance", "audio_format", "sample_rate", "bit_depth",
    "channels", "duration", "source_url", "creator", "license",
    "attribution", "sha256", "confidence_level", "validation_status",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def slugify(text: str, max_length: int = 64) -> str:
    text = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", text or "")
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return (text[:max_length].strip("-") or "recording")


def normalize_license(value: str | None, url: str | None = None) -> str | None:
    """Normalise a licence label or URL to a short SPDX-like identifier."""
    raw = " ".join(part for part in (value or "", url or "") if part).strip()
    if not raw:
        return None
    text = raw.lower()
    if "remarc" in text or "bbcrewind" in text or "bbc sound effects" in text:
        return "Licence-RemArc-BBC"
    version_match = re.search(r"(?:by|by-sa|by-nc|by-nc-sa|by-nc-nd|by-nd)[^0-9]{0,12}(\d\.\d)", text)
    version = version_match.group(1) if version_match else None
    if "zero/1.0" in text or "cc0" in text or "publicdomain/zero" in text:
        return "CC0-1.0"
    if "public domain" in text or "publicdomain/mark" in text or "pdm" in text:
        return "PDM-1.0"
    if "nc-nd" in text or "nc nd" in text or "noncommercial-noderiv" in text:
        return f"CC-BY-NC-ND-{version or '4.0'}"
    if "nc-sa" in text or "nc sa" in text or "noncommercial-sharealike" in text:
        return f"CC-BY-NC-SA-{version or '4.0'}"
    if "by-nc" in text or "noncommercial" in text or "non-commercial" in text:
        return f"CC-BY-NC-{version or '4.0'}"
    if "by-nd" in text or "noderiv" in text or "no derivatives" in text:
        return f"CC-BY-ND-{version or '4.0'}"
    if "by-sa" in text or "sharealike" in text or "share-alike" in text:
        return f"CC-BY-SA-{version or '4.0'}"
    if re.search(r"\bby\b", text) or "attribution" in text or "creativecommons.org/licenses/by/" in text:
        return f"CC-BY-{version or '4.0'}"
    if "unlicense" in text:
        return "Unlicense"
    if "mit" in text and "license" in text:
        return "MIT"
    return value.strip() if value else None


def license_is_commercial(license_id: str | None) -> bool:
    return license_id in ACQUISITION_LICENSES


def license_requires_attribution(license_id: str | None) -> bool:
    return bool(license_id and license_id.startswith(("CC-BY", "Licence-RemArc")))


def license_from_freesound(value: str | None) -> str | None:
    text = (value or "").lower()
    mapping = {
        "creative commons 0": "CC0-1.0",
        "attribution": "CC-BY-4.0",
        "attribution noncommercial": "CC-BY-NC-4.0",
        "attribution share alike": "CC-BY-SA-4.0",
    }
    for key, lic in mapping.items():
        if key in text:
            return lic
    return normalize_license(value)


def detect_audio_format(head: bytes, filename: str = "") -> str | None:
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"fLaC":
        return "flac"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:3] == b"ID3":
        return "mp3"
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0:
        return "mp3"
    suffix = Path(filename).suffix.lower().lstrip(".")
    return suffix if suffix in {"wav", "flac", "ogg", "mp3"} else None


_MP3_BITRATES_V1_L3 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
_MP3_BITRATES_V2_L3 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160]
_MP3_SR = {3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000]}


def mp3_header_info(head: bytes) -> dict[str, Any]:
    """Parse the first valid MPEG audio frame header in the first bytes."""
    for index in range(0, max(0, min(len(head) - 4, 16384))):
        if head[index] != 0xFF or (head[index + 1] & 0xE0) != 0xE0:
            continue
        b1, b2, b3 = head[index + 1], head[index + 2], head[index + 3]
        version = (b1 >> 3) & 3
        layer = (b1 >> 1) & 3
        bitrate_index = (b2 >> 4) & 15
        sample_rate_index = (b2 >> 2) & 3
        if version == 1 or layer == 0 or bitrate_index in (0, 15) or sample_rate_index == 3:
            continue
        sample_rate = _MP3_SR[version][sample_rate_index]
        bitrate = (
            _MP3_BITRATES_V1_L3[bitrate_index]
            if version == 3 and layer == 1
            else _MP3_BITRATES_V2_L3[bitrate_index]
        )
        channels = 1 if ((b3 >> 6) & 3) == 3 else 2
        return {"sample_rate": sample_rate, "channels": channels,
                "bitrate_kbps": bitrate, "bit_depth": None}
    return {"sample_rate": None, "channels": None, "bitrate_kbps": None, "bit_depth": None}


def wav_info(path: Path) -> dict[str, Any]:
    try:
        with wave.open(str(path), "rb") as handle:
            rate = handle.getframerate()
            frames = handle.getnframes()
            return {
                "audio_format": "wav",
                "sample_rate": rate,
                "channels": handle.getnchannels(),
                "bit_depth": handle.getsampwidth() * 8,
                "duration": round(frames / rate, 3) if rate else None,
                "bitrate_kbps": round(rate * handle.getnchannels() * handle.getsampwidth() * 8 / 1000) if rate else None,
            }
    except (wave.Error, OSError):
        return {}


def ffprobe_info(path: Path) -> dict[str, Any]:
    if not shutil.which("ffprobe"):
        return {}
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams",
             "-show_format", str(path)],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if result.returncode != 0:
        return {}
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}
    stream = next((s for s in payload.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = payload.get("format", {})
    if not stream:
        return {}
    info: dict[str, Any] = {
        "audio_format": str(fmt.get("format_name", "")).split(",")[0] or None,
        "sample_rate": int(stream["sample_rate"]) if stream.get("sample_rate") else None,
        "channels": stream.get("channels"),
        "bit_depth": int(stream["bits_per_sample"]) if stream.get("bits_per_sample") else None,
    }
    duration = fmt.get("duration") or stream.get("duration")
    if duration:
        try:
            info["duration"] = round(float(duration), 3)
        except ValueError:
            pass
    bitrate = fmt.get("bit_rate") or stream.get("bit_rate")
    if bitrate:
        try:
            info["bitrate_kbps"] = round(int(bitrate) / 1000)
        except ValueError:
            pass
    return info


def probe_audio(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {}
    try:
        with path.open("rb") as handle:
            head = handle.read(16384)
    except OSError:
        return info
    fmt_from_magic = detect_audio_format(head, path.name)
    if fmt_from_magic == "wav":
        info.update(wav_info(path))
    info.update({k: v for k, v in ffprobe_info(path).items() if v is not None})
    if not info.get("sample_rate") and fmt_from_magic == "mp3":
        info.update(mp3_header_info(head))
    if not info.get("audio_format"):
        info["audio_format"] = fmt_from_magic
    return info


def taxonomy_sounds() -> list[dict[str, Any]]:
    taxonomy = load_json(TAXONOMY_PATH, {}) or {}
    entries: list[dict[str, Any]] = []
    for category in taxonomy.get("categories", []):
        for sound in category.get("sounds", []):
            entry = dict(sound)
            entry["folder"] = category["folder"]
            entry["category_id"] = category["id"]
            entry["category_title"] = category.get("title", category["folder"])
            entries.append(entry)
    return entries


def taxonomy_by_id() -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in taxonomy_sounds()}


def condition_from_entry(entry: dict[str, Any]) -> str:
    if entry.get("condition"):
        return entry["condition"]
    if entry.get("kind") == "fault":
        return "Suspected_Fault"
    return "Condition_Unspecified"


def audio_folder_for(entry: dict[str, Any]) -> Path:
    return AUDIO_ROOT / entry["folder"] / entry["component"] / condition_from_entry(entry)


def classification_for_entry(entry: dict[str, Any], confirmation: dict[str, Any] | None = None) -> tuple[str, str | None, str]:
    """Return (classification, fault_type, confidence) without inventing a fault."""
    if confirmation:
        return "confirmed_fault", confirmation.get("fault_type") or entry.get("fault_type"), "medium"
    if entry.get("kind") == "fault":
        return "suspected_fault", entry.get("fault_type"), "low"
    if entry.get("kind") == "normal":
        return "normal_operation", None, "low"
    return "unknown", None, "low"


def make_asset_id(source: str, item_id: str, extra: str = "") -> str:
    prefix = {"freesound": "fs", "openverse": "ov", "internet_archive": "ia",
              "wikimedia": "wm", "github": "gh", "huggingface": "hf",
              "freesound_api": "fs"}.get(source, re.sub(r"[^a-z]", "", source.lower())[:4] or "src")
    ident = re.sub(r"[^a-zA-Z0-9]+", "_", str(item_id)).strip("_")
    if len(ident) > 48:
        ident = ident[:48]
    if extra:
        return f"aud_{prefix}_{ident}_{extra}"
    return f"aud_{prefix}_{ident}"


def record_template(**values: Any) -> dict[str, Any]:
    record = {key: None for key in REQUIRED_METADATA_FIELDS}
    record.update({
        "category_folder": None, "taxonomy_sound_id": None, "bitrate_kbps": None,
        "license_url": None, "source_name": None, "source_item_id": None,
        "landing_url": None, "label_evidence": None, "original_filename": None,
        "file_path": None, "acquired_at": None, "preview_waveform": None,
        "preview_spectrogram": None, "normalized_copy": None, "mono_copy": None,
    })
    record.update(values)
    return record


PHASE1_RECORDINGS_PATH = AUDIO_ROOT / "manifests" / "phase1_recordings.json"


def phase1_assets() -> list[dict[str, Any]]:
    payload = load_json(PHASE1_RECORDINGS_PATH, {}) or {}
    return payload.get("assets", []) if isinstance(payload, dict) else []


def manifest_assets(manifest_path: Path = MANIFEST_PATH) -> list[dict[str, Any]]:
    """Return the master manifest plus the mapped Phase 1 recordings (deduped by asset_id)."""
    manifest = load_json(manifest_path, {}) or {}
    assets = list(manifest.get("assets", []))
    seen = {asset.get("asset_id") for asset in assets}
    for asset in phase1_assets():
        if asset.get("asset_id") not in seen:
            assets.append(asset)
            seen.add(asset.get("asset_id"))
    return assets


def write_manifest(assets: list[dict[str, Any]], extra: dict[str, Any] | None = None) -> dict[str, Any]:
    merged = list(assets)
    seen = {asset.get("asset_id") for asset in merged}
    for asset in phase1_assets():
        if asset.get("asset_id") not in seen:
            merged.append(asset)
            seen.add(asset.get("asset_id"))
    assets_sorted = sorted(merged, key=lambda item: (item.get("asset_id") or ""))
    manifest = {
        "schema_version": "1.0",
        "library": "AIGAMERIA OBD Automotive Audio",
        "description": "Master manifest of acquired automotive recordings. Unknown values are null; no fault label or vehicle identity is invented.",
        "taxonomy": "OBD_AUTOMOTIVE_AUDIO/manifests/taxonomy.json",
        "asset_count": len(assets_sorted),
        "verified_hash_count": sum(1 for a in assets_sorted if a.get("validation_status") in ("hash_verified", "verified")),
        "pending_hash_count": sum(1 for a in assets_sorted if a.get("validation_status") == "pending_verification"),
        "updated_at": now_iso(),
        "assets": assets_sorted,
    }
    if extra:
        manifest.update(extra)
    save_json(MANIFEST_PATH, manifest)
    RECORDS_DIR.mkdir(parents=True, exist_ok=True)
    for asset in assets_sorted:
        save_json(RECORDS_DIR / f"{asset['asset_id']}.json", asset)
    return manifest


def rel_to_root(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def decode_mono_pcm(path: Path, rate: int = 16000, max_seconds: int = 900) -> "Any | None":
    """Decode to mono 16-bit PCM via ffmpeg (or stdlib wave for PCM WAV)."""
    try:
        import numpy as np
    except ImportError:
        return None
    raw = None
    if shutil.which("ffmpeg"):
        try:
            result = subprocess.run(
                ["ffmpeg", "-v", "error", "-i", str(path), "-t", str(max_seconds),
                 "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                capture_output=True, timeout=120, check=False,
            )
            if result.returncode == 0 and result.stdout:
                raw = result.stdout
        except (OSError, subprocess.SubprocessError):
            raw = None
    if raw is None:
        try:
            with wave.open(str(path), "rb") as handle:
                if handle.getsampwidth() != 2:
                    return None
                frames = handle.readframes(min(handle.getnframes(), rate * max_seconds))
                channels = handle.getnchannels()
                samples = np.frombuffer(frames, dtype="<i2").astype("float32")
                if channels > 1:
                    samples = samples[: len(samples) // channels * channels].reshape(-1, channels).mean(axis=1)
                if handle.getframerate() != rate:
                    # Nearest-neighbour resample is enough for a preview/fingerprint.
                    step = handle.getframerate() / rate
                    indices = np.arange(0, len(samples), step).astype(int)
                    samples = samples[indices]
                return samples / 32768.0
        except (wave.Error, OSError):
            return None
    if not raw:
        return None
    samples = np.frombuffer(raw, dtype="<i2").astype("float32")
    return samples / 32768.0


def fingerprint_from_samples(samples: Any, bands: int = 32, frames: int = 48) -> list[float] | None:
    try:
        import numpy as np
    except ImportError:
        return None
    if samples is None or len(samples) < 4096:
        return None
    n_fft = 1024
    hop = max(256, (len(samples) - n_fft) // max(frames * 4, 1))
    window = np.hanning(n_fft)
    spectra = []
    for start in range(0, max(len(samples) - n_fft, 1), hop):
        segment = samples[start:start + n_fft]
        if len(segment) < n_fft:
            break
        magnitude = np.abs(np.fft.rfft(segment * window))
        spectra.append(magnitude)
        if len(spectra) >= frames * 4:
            break
    if not spectra:
        return None
    matrix = np.log1p(np.array(spectra))
    # Fold frequency bins into logarithmically spaced bands.
    edges = np.unique(np.geomspace(1, matrix.shape[1], bands + 1).astype(int))
    edges = np.clip(edges, 1, matrix.shape[1])
    banded = np.stack([matrix[:, edges[i]:edges[i + 1]].mean(axis=1)
                       for i in range(max(1, len(edges) - 1))], axis=1)
    # Resample time to a fixed number of frames.
    positions = np.linspace(0, banded.shape[0] - 1, frames)
    resampled = np.stack([np.interp(positions, np.arange(banded.shape[0]), banded[:, col])
                          for col in range(banded.shape[1])], axis=1)
    vector = resampled.flatten().astype("float32")
    norm = float(np.linalg.norm(vector))
    if norm <= 0:
        return None
    return [round(float(v / norm), 6) for v in vector]


def fingerprint_file(path: Path) -> list[float] | None:
    return fingerprint_from_samples(decode_mono_pcm(path, rate=16000, max_seconds=300))


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))


def render_previews(path: Path, asset_id: str, out_waveform: Path, out_spectrogram: Path) -> tuple[bool, bool]:
    """Render a waveform PNG and a spectrogram PNG. Returns (waveform_ok, spectrogram_ok)."""
    try:
        import numpy as np
        from PIL import Image, ImageDraw
    except ImportError:
        return False, False
    samples = decode_mono_pcm(path, rate=16000, max_seconds=240)
    if samples is None or len(samples) == 0:
        return False, False
    width, height = 1200, 300
    image = Image.new("RGB", (width, height), (12, 16, 20))
    draw = ImageDraw.Draw(image)
    draw.line([(0, height // 2), (width, height // 2)], fill=(40, 52, 60), width=1)
    bucket = max(1, len(samples) // width)
    peaks = []
    for index in range(width):
        chunk = samples[index * bucket:(index + 1) * bucket]
        peaks.append(float(np.max(np.abs(chunk))) if len(chunk) else 0.0)
    maximum = max(peaks) or 1.0
    for index, peak in enumerate(peaks):
        amplitude = int((peak / maximum) * (height / 2 - 8))
        draw.line([(index, height // 2 - amplitude), (index, height // 2 + amplitude)],
                  fill=(64, 214, 170), width=1)
    draw.text((10, 8), f"{asset_id}  waveform  ({len(samples) / 16000:.2f} s @ 16 kHz mono analysis)", fill=(210, 220, 228))
    out_waveform.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_waveform, "PNG")

    # Spectrogram: 512-point STFT, log magnitude, simple violet→amber palette.
    n_fft, hop = 512, 512
    frames = []
    for start in range(0, max(len(samples) - n_fft, 1), hop):
        segment = samples[start:start + n_fft]
        if len(segment) < n_fft:
            break
        frames.append(np.abs(np.fft.rfft(segment * np.hanning(n_fft))))
        if len(frames) >= 900:
            break
    if not frames:
        return True, False
    matrix = 20 * np.log10(np.array(frames).T + 1e-6)
    matrix = np.clip(matrix, matrix.max() - 90, matrix.max())
    matrix = (matrix - matrix.min()) / (matrix.max() - matrix.min() + 1e-6)
    spec_height = 420
    bins = matrix.shape[0]
    # Resample columns to width and rows to spec_height.
    cols = np.linspace(0, matrix.shape[1] - 1, width)
    rows = np.linspace(0, bins - 1, spec_height)
    resampled = np.zeros((spec_height, width), dtype="float32")
    for x, col in enumerate(cols):
        column = np.interp(rows, np.arange(bins), matrix[:, int(round(col))])
        resampled[:, x] = column
    resampled = resampled[::-1]
    stops = np.array([[8, 8, 24], [40, 16, 92], [128, 28, 120], [214, 76, 86], [252, 190, 92], [255, 246, 214]], dtype="float32")
    positions = np.linspace(0, 1, len(stops))
    rgb = np.stack([np.interp(resampled, positions, stops[:, c]) for c in range(3)], axis=-1).astype("uint8")
    spec = Image.fromarray(rgb, "RGB")
    draw = ImageDraw.Draw(spec)
    draw.text((10, 8), f"{asset_id}  spectrogram  (log magnitude, 0–8 kHz)", fill=(240, 240, 240))
    out_spectrogram.parent.mkdir(parents=True, exist_ok=True)
    spec.save(out_spectrogram, "PNG")
    return True, True


def iter_audio_files() -> Iterable[Path]:
    for path in AUDIO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        if path.parent.name in {"18_WAVEFORMS", "19_SPECTROGRAMS", "17_PROCESSED_AUDIO", "manifests", "reports"}:
            continue
        yield path


def file_size_mb(byte_count: int) -> str:
    return f"{byte_count / (1024 * 1024):.2f} MB"
