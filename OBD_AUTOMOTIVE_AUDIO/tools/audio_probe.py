#!/usr/bin/env python3
"""Pure-stdlib audio file probe for the OBD Automotive Audio dataset.

Reads the real bytes of a recording and reports what the file itself says:
container/codec, duration, sample rate, channel count and bitrate.  Nothing is
taken from a file name: a value the parser cannot read stays None.

Supported containers (standard library only):
  * WAV  (RIFF/WAVE, PCM fmt chunk)
  * MP3  (ID3v2 tag, MPEG audio frame header, Xing/Info VBR header)
  * FLAC (STREAMINFO metadata block: exact sample rate, channels, samples)
  * OGG  (Vorbis identification header plus the last page granule position)
  * M4A/MP4 is recognised but its duration/sample rate stay None (no parser).

Usage:
    python3 audio_probe.py FILE [FILE ...]
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

# MPEG audio bitrate table (kbit/s) for Layer III, index by version/bitrate id.
MP3_BITRATES_V1_L3 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
MP3_BITRATES_V2_L3 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]
MP3_RATES = {
    3: [44100, 48000, 32000],   # MPEG 1
    2: [22050, 24000, 16000],   # MPEG 2
    0: [11025, 12000, 8000],    # MPEG 2.5
}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".flac", ".ogg", ".oga", ".m4a", ".mp4", ".aac", ".opus"}


def sniff(head: bytes) -> str:
    """Identify the container from its first bytes (never from the extension)."""
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"fLaC":
        return "flac"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    if head[4:8] == b"ftyp":
        return "m4a"
    return "unknown"


def _id3v2_size(data: bytes) -> int:
    if data[:3] != b"ID3" or len(data) < 10:
        return 0
    flags = data[5]
    size = ((data[6] & 0x7F) << 21) | ((data[7] & 0x7F) << 14) | ((data[8] & 0x7F) << 7) | (data[9] & 0x7F)
    footer = 10 if (flags & 0x10) else 0
    return 10 + size + footer


def _mp3_frame(data: bytes, offset: int) -> dict[str, Any] | None:
    if offset + 4 > len(data):
        return None
    b0, b1, b2, b3 = data[offset], data[offset + 1], data[offset + 2], data[offset + 3]
    if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
        return None
    version = (b1 >> 3) & 0x03
    layer = (b1 >> 1) & 0x03
    bitrate_id = (b2 >> 4) & 0x0F
    rate_id = (b2 >> 2) & 0x03
    padding = (b2 >> 1) & 0x01
    channel_mode = (b3 >> 6) & 0x03
    if version not in MP3_RATES or rate_id == 3 or bitrate_id in (0, 15) or layer != 1:
        return None
    table = MP3_BITRATES_V1_L3 if version == 3 else MP3_BITRATES_V2_L3
    bitrate = table[bitrate_id]
    if not bitrate:
        return None
    rate = MP3_RATES[version][rate_id]
    frame_len = (144 if version == 3 else 72) * bitrate * 1000 // rate + padding
    return {
        "version": {3: "1", 2: "2", 0: "2.5"}[version],
        "bitrate_kbps": bitrate,
        "sample_rate_hz": rate,
        "channels": 1 if channel_mode == 3 else 2,
        "frame_len": frame_len,
    }


def parse_mp3(data: bytes) -> dict[str, Any]:
    start = _id3v2_size(data)
    offset = start
    frame = None
    # Scan a bounded window for the first valid frame (covers short junk/padding).
    limit = min(len(data) - 4, start + 65536)
    while offset <= limit:
        frame = _mp3_frame(data, offset)
        if frame:
            break
        offset += 1
    if not frame:
        return {"error": "no MPEG audio frame found"}
    result: dict[str, Any] = {
        "codec": "MP3",
        "mp3_version": frame["version"],
        "sample_rate_hz": frame["sample_rate_hz"],
        "channels": frame["channels"],
        "bitrate_kbps": frame["bitrate_kbps"],
        "duration_s": None,
        "id3v2_bytes": start,
    }
    # Xing/Info VBR header inside the first frame gives the real frame count.
    tag = data[offset:offset + frame["frame_len"] + 64]
    for mark in (b"Xing", b"Info"):
        pos = tag.find(mark)
        if pos >= 0 and pos + 12 <= len(tag):
            flags = struct.unpack_from(">I", tag, pos + 4)[0]
            cursor = pos + 8
            if flags & 0x01 and cursor + 4 <= len(tag):
                frames = struct.unpack_from(">I", tag, cursor)[0]
                if frames > 0:
                    samples_per_frame = 1152 if frame["version"] == "1" else 576
                    result["duration_s"] = round(frames * samples_per_frame / frame["sample_rate_hz"], 3)
                    result["duration_source"] = "xing_header"
            if flags & 0x02 and cursor + 4 <= len(tag):
                result["vbr_bytes"] = struct.unpack_from(">I", tag, cursor)[0]
            break
    if result["duration_s"] is None:
        audio_bytes = max(0, len(data) - start)
        result["duration_s"] = round(audio_bytes * 8 / (frame["bitrate_kbps"] * 1000), 3)
        result["duration_source"] = "file_size_over_first_frame_bitrate"
    return result


def parse_wav(data: bytes) -> dict[str, Any]:
    offset = 12
    fmt = None
    data_size = None
    while offset + 8 <= len(data):
        chunk_id = data[offset:offset + 4]
        chunk_size = struct.unpack_from("<I", data, offset + 4)[0]
        body = offset + 8
        if chunk_id == b"fmt " and body + 16 <= len(data):
            audio_format, channels, rate, byte_rate, _align, bits = struct.unpack_from("<HHIIHH", data, body)
            fmt = {"audio_format": audio_format, "channels": channels, "sample_rate_hz": rate,
                   "byte_rate": byte_rate, "bits_per_sample": bits}
        elif chunk_id == b"data":
            data_size = min(chunk_size, len(data) - body)
            break
        offset = body + chunk_size + (chunk_size & 1)
    if not fmt:
        return {"error": "WAV fmt chunk not found"}
    result = {"codec": "PCM" if fmt["audio_format"] == 1 else f"WAV format {fmt['audio_format']}",
              "channels": fmt["channels"], "sample_rate_hz": fmt["sample_rate_hz"],
              "bits_per_sample": fmt["bits_per_sample"], "duration_s": None,
              "bitrate_kbps": round(fmt["byte_rate"] * 8 / 1000, 1) if fmt["byte_rate"] else None}
    if data_size is not None and fmt["byte_rate"]:
        result["duration_s"] = round(data_size / fmt["byte_rate"], 3)
        result["duration_source"] = "data_chunk_size"
    return result


def parse_flac(data: bytes) -> dict[str, Any]:
    offset = 4
    while offset + 4 <= len(data):
        header = data[offset]
        block_type = header & 0x7F
        last = bool(header & 0x80)
        length = int.from_bytes(data[offset + 1:offset + 4], "big")
        body = offset + 4
        if block_type == 0 and body + 34 <= len(data):
            packed = int.from_bytes(data[body + 10:body + 18], "big")
            rate = (packed >> 44) & 0xFFFFF
            channels = ((packed >> 41) & 0x7) + 1
            bits = ((packed >> 36) & 0x1F) + 1
            samples = packed & 0xFFFFFFFFF
            return {"codec": "FLAC", "channels": channels, "sample_rate_hz": rate,
                    "bits_per_sample": bits,
                    "duration_s": round(samples / rate, 3) if rate and samples else None,
                    "duration_source": "streaminfo_total_samples" if rate else None}
        offset = body + length
        if last:
            break
    return {"error": "FLAC STREAMINFO not found"}


def parse_ogg(data: bytes) -> dict[str, Any]:
    for magic, codec in ((b"\x01vorbis", "Vorbis"), (b"OpusHead", "Opus")):
        pos = data.find(magic, 0, min(len(data), 131072))
        if pos >= 0 and codec == "Vorbis" and pos + 16 <= len(data):
            channels = data[pos + 11]
            rate = struct.unpack_from("<I", data, pos + 12)[0]
            result: dict[str, Any] = {"codec": "OGG Vorbis", "channels": channels,
                                      "sample_rate_hz": rate, "duration_s": None}
            tail_start = max(0, len(data) - 65536)
            last = data.rfind(b"OggS", tail_start)
            if last >= 0 and last + 14 <= len(data):
                granule = struct.unpack_from("<q", data, last + 6)[0]
                if granule > 0 and rate:
                    result["duration_s"] = round(granule / rate, 3)
                    result["duration_source"] = "last_page_granule"
            return result
        if pos >= 0 and codec == "Opus":
            channels = data[pos + 9] if pos + 10 <= len(data) else None
            return {"codec": "OGG Opus", "channels": channels, "sample_rate_hz": 48000, "duration_s": None}
    return {"error": "OGG codec header not found"}


def probe_file(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    container = sniff(data[:16])
    parsed: dict[str, Any] = {}
    if container == "wav":
        parsed = parse_wav(data)
    elif container == "mp3":
        parsed = parse_mp3(data)
    elif container == "flac":
        parsed = parse_flac(data)
    elif container == "ogg":
        parsed = parse_ogg(data)
    elif container == "m4a":
        parsed = {"codec": "M4A/MP4", "duration_s": None, "sample_rate_hz": None, "channels": None,
                  "note": "M4A container recognised; duration and sample rate are not parsed by the stdlib probe"}
    else:
        parsed = {"error": "unrecognised container"}
    out: dict[str, Any] = {
        "file": path.name,
        "bytes": len(data),
        "sha256": digest,
        "container": container,
        "valid": "error" not in parsed and len(data) > 0,
        "codec": parsed.get("codec"),
        "duration_s": parsed.get("duration_s"),
        "sample_rate_hz": parsed.get("sample_rate_hz"),
        "channels": parsed.get("channels"),
        "bitrate_kbps": parsed.get("bitrate_kbps"),
        "duration_source": parsed.get("duration_source"),
    }
    if "error" in parsed:
        out["errors"] = [parsed["error"]]
    if "note" in parsed:
        out["note"] = parsed["note"]
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    results = [probe_file(Path(arg)) for arg in argv]
    print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    return 0 if all(r["valid"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
