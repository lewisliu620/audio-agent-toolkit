"""Thin wrappers around the system ffmpeg / ffprobe binaries.

Only the standard library is used here. ffmpeg is expected on PATH (v0.1 has no
bundled encoder); operations re-encode to PCM WAV by default for sample-accurate
cuts, unless the caller explicitly asks for stream copy.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from .contract import ToolError

FFMPEG_TIMEOUT_SEC = 300


def require_ffmpeg() -> None:
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise ToolError(
                "EnvironmentError",
                f"`{tool}` was not found on PATH.",
                "Install ffmpeg (e.g. `apt install ffmpeg`) and retry.",
            )


def run(cmd: list[str], timeout: int = FFMPEG_TIMEOUT_SEC) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ToolError("EnvironmentError", str(exc), "Check ffmpeg is installed.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ToolError("TimeoutError", f"Command timed out after {timeout}s: {cmd[0]}") from exc


def _fail_if_nonzero(proc: subprocess.CompletedProcess, cmd: list[str]) -> None:
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout or "").strip().splitlines()[-12:]
        raise ToolError(
            "FFmpegError",
            f"`{cmd[0]}` exited with code {proc.returncode}.",
            "\n".join(tail),
        )


def ffprobe(path: str) -> dict[str, Any]:
    require_ffmpeg()
    proc = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", path,
    ])
    _fail_if_nonzero(proc, ["ffprobe"])
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ToolError("FFprobeError", "Could not parse ffprobe JSON output.") from exc


def _parse_float(pattern: str, text: str) -> float | None:
    match = __import__("re").search(pattern, text)
    return float(match.group(1)) if match else None


def ebur128_loudness(path: str) -> dict[str, float | None]:
    """Integrated loudness per EBU R128 (LUFS), loudness range and true peak.

    Returns None for a field when the scanner did not report it (e.g. near-silent
    input where integrated loudness is undefined).
    """
    proc = run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", path,
        "-af", "ebur128=framelog=verbose", "-f", "null", "-",
    ])
    # ebur128 writes results to stderr; do not hard-fail on a scanner warning.
    text = proc.stderr or ""
    return {
        "integrated_lufs": _parse_float(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", text),
        "lra_lufs": _parse_float(r"LRA:\s*(-?\d+(?:\.\d+)?)", text),
        "true_peak_dbfs": _parse_float(r"Peak:\s*(-?\d+(?:\.\d+)?)", text),
    }


def volumedetect(path: str) -> dict[str, float | None]:
    proc = run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", path,
        "-af", "volumedetect", "-f", "null", "-",
    ])
    text = proc.stderr or ""
    return {
        "mean_dbfs": _parse_float(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB(?:FS)?", text),
        "max_dbfs": _parse_float(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB(?:FS)?", text),
    }


def decode_pcm_mono(path: str) -> tuple[bytes, int]:
    """Decode audio to mono 16-bit PCM bytes; returns (pcm_bytes, sample_rate)."""
    require_ffmpeg()
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
         "-ac", "1", "-f", "s16le", "-acodec", "pcm_s16le", "pipe:1"],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        tail = (proc.stderr or b"").decode(errors="replace").strip().splitlines()[-12:]
        raise ToolError("FFmpegError", "PCM decode failed.", "\n".join(tail))
    probe = ffprobe(path)
    rate = _audio_stream(probe).get("sample_rate")
    sample_rate = int(rate) if rate else 44100
    return proc.stdout, sample_rate


def _audio_stream(probe: dict[str, Any]) -> dict[str, Any]:
    for stream in probe.get("streams", []):
        if stream.get("codec_type") == "audio":
            return stream
    raise ToolError("InputError", "No audio stream found in the input file.")
