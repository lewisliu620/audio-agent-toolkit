"""Audio operations exposed by the CLI and the Web UI.

Each function returns a plain dict ready for the unified JSON contract. Side
effects are limited to writing artifact files the caller asked for.
"""

from __future__ import annotations

import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from . import ff
from .contract import ToolError


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def _validate_input(path: str) -> Path:
    p = Path(path)
    if not p.exists():
        raise ToolError("InputError", f"Input file does not exist: {path}")
    if not p.is_file():
        raise ToolError("InputError", f"Not a regular file: {path}")
    return p


def _default_out(src: Path, suffix: str, ext: str, out: str | None) -> Path:
    if out:
        return Path(out)
    return src.with_name(f"{src.stem}{suffix}.{ext}")


def _audio_brief(probe: dict[str, Any]) -> dict[str, Any]:
    audio = next((s for s in probe.get("streams", []) if s.get("codec_type") == "audio"), None)
    fmt = probe.get("format", {})
    if audio is None:
        raise ToolError("InputError", "No audio stream found in the input file.")
    return {
        "format_name": fmt.get("format_name"),
        "duration_s": _to_float(fmt.get("duration")),
        "bit_rate": _to_int(fmt.get("bit_rate")),
        "codec_name": audio.get("codec_name"),
        "sample_rate": _to_int(audio.get("sample_rate")),
        "channels": audio.get("channels"),
        "channel_layout": audio.get("channel_layout"),
    }


def _to_float(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _encode_wav(cmd_in: list[str], out: Path) -> list[str]:
    """Build an ffmpeg output fragment that produces PCM WAV by default."""
    suffix = out.suffix.lower()
    if suffix == ".mp3":
        return cmd_in + ["-c:a", "libmp3lame", "-b:a", "192k", str(out)]
    if suffix in (".m4a", ".aac"):
        return cmd_in + ["-c:a", "aac", "-b:a", "192k", str(out)]
    if suffix == ".flac":
        return cmd_in + ["-c:a", "flac", str(out)]
    return cmd_in + ["-c:a", "pcm_s16le", str(out)]


# --------------------------------------------------------------------------- #
# operations
# --------------------------------------------------------------------------- #

def probe(path: str) -> dict[str, Any]:
    src = _validate_input(path)
    raw = ff.ffprobe(str(src))
    brief = _audio_brief(raw)
    ebu = ff.ebur128_loudness(str(src))
    vol = ff.volumedetect(str(src))
    return {
        "file": str(src.resolve()),
        "audio": brief,
        "loudness": {
            "integrated_lufs": ebu["integrated_lufs"],
            "lra_lufs": ebu["lra_lufs"],
            "true_peak_dbfs": ebu["true_peak_dbfs"],
            "mean_dbfs": vol["mean_dbfs"],
            "max_dbfs": vol["max_dbfs"],
        },
    }


def trim(path: str, start: float, end: float, out: str | None = None,
         stream_copy: bool = False) -> dict[str, Any]:
    src = _validate_input(path)
    duration = _audio_brief(ff.ffprobe(str(src)))["duration_s"] or 0.0
    if start < 0:
        raise ToolError("InputError", "start must be >= 0.")
    if end is not None and end <= start:
        raise ToolError("InputError", "end must be greater than start.")
    if duration and end is not None and end > duration + 1e-3:
        raise ToolError("InputError", f"end {end}s exceeds duration {duration:.3f}s.")

    target = _default_out(src, ".trim", "wav", out)
    target.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src),
           "-ss", f"{start:.3f}"]
    if end is not None:
        cmd += ["-to", f"{end:.3f}"]
    if stream_copy:
        cmd += ["-c:a", "copy", str(target)]
    else:
        cmd = _encode_wav(cmd, target)

    proc = ff.run(cmd)
    ff._fail_if_nonzero(proc, cmd)

    out_brief = _audio_brief(ff.ffprobe(str(target)))
    return {
        "source": str(src.resolve()),
        "range": {"start_s": start, "end_s": end},
        "stream_copy": stream_copy,
        "output": out_brief,
        "artifacts": [{"kind": "audio", "path": str(target.resolve()),
                       "detail": "trimmed audio"}],
    }


def concat(paths: list[str], out: str | None = None) -> dict[str, Any]:
    if len(paths) < 2:
        raise ToolError("InputError", "concat needs at least two input files.")
    sources = [_validate_input(p) for p in paths]
    target = _default_out(sources[0], ".concat", "wav", out)
    target.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats"]
    for src in sources:
        cmd += ["-i", str(src)]
    labels = "".join(f"[{i}:a]" for i in range(len(sources)))
    cmd += ["-filter_complex", f"{labels}concat=n={len(sources)}:v=0:a=1[aout]",
            "-map", "[aout]"]
    cmd = _encode_wav(cmd, target)

    proc = ff.run(cmd)
    ff._fail_if_nonzero(proc, cmd)

    out_brief = _audio_brief(ff.ffprobe(str(target)))
    return {
        "inputs": [str(s.resolve()) for s in sources],
        "output": out_brief,
        "artifacts": [{"kind": "audio", "path": str(target.resolve()),
                       "detail": "concatenated audio"}],
    }


def normalize(path: str, target_lufs: float = -16.0, true_peak_dbfs: float = -1.5,
              out: str | None = None) -> dict[str, Any]:
    src = _validate_input(path)
    before = ff.ebur128_loudness(str(src))
    target = _default_out(src, ".norm", "wav", out)
    target.parent.mkdir(parents=True, exist_ok=True)

    filt = f"loudnorm=I={target_lufs}:TP={true_peak_dbfs}:LRA=11"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src),
           "-af", filt]
    cmd = _encode_wav(cmd, target)
    proc = ff.run(cmd)
    ff._fail_if_nonzero(proc, cmd)

    after = ff.ebur128_loudness(str(target))
    out_brief = _audio_brief(ff.ffprobe(str(target)))
    return {
        "target_lufs": target_lufs,
        "true_peak_dbfs": true_peak_dbfs,
        "before": {"integrated_lufs": before["integrated_lufs"],
                   "max_dbfs": ff.volumedetect(str(src))["max_dbfs"]},
        "after": {"integrated_lufs": after["integrated_lufs"],
                  "max_dbfs": ff.volumedetect(str(target))["max_dbfs"]},
        "output": out_brief,
        "artifacts": [{"kind": "audio", "path": str(target.resolve()),
                       "detail": "loudness-normalized audio"}],
    }


def extract_audio(video: str, out: str | None = None) -> dict[str, Any]:
    src = _validate_input(video)
    probe_raw = ff.ffprobe(str(src))
    _audio_brief(probe_raw)  # raises if no audio stream
    has_video = any(s.get("codec_type") == "video" for s in probe_raw.get("streams", []))

    target = _default_out(src, ".audio", "wav", out)
    target.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src), "-vn"]
    cmd = _encode_wav(cmd, target)
    proc = ff.run(cmd)
    ff._fail_if_nonzero(proc, cmd)

    out_brief = _audio_brief(ff.ffprobe(str(target)))
    return {
        "source": str(src.resolve()),
        "source_has_video": has_video,
        "output": out_brief,
        "artifacts": [{"kind": "audio", "path": str(target.resolve()),
                       "detail": "extracted audio track"}],
    }


def waveform(path: str, buckets: int = 120, out: str | None = None) -> dict[str, Any]:
    src = _validate_input(path)
    if buckets < 2:
        raise ToolError("InputError", "buckets must be >= 2.")
    pcm, sample_rate = ff.decode_pcm_mono(str(src))
    total_samples = len(pcm) // 2
    if total_samples == 0:
        raise ToolError("InputError", "Decoded audio is empty.")

    bucket_size = max(1, total_samples // buckets)
    peaks: list[float] = []
    import array
    samples = array.array("h")
    samples.frombytes(pcm)
    for start in range(0, total_samples, bucket_size):
        chunk = samples[start:start + bucket_size]
        if not chunk:
            continue
        peaks.append(round(max(abs(s) for s in chunk) / 32768.0, 5))

    duration_s = round(total_samples / sample_rate, 4)
    data: dict[str, Any] = {
        "file": str(src.resolve()),
        "duration_s": duration_s,
        "sample_rate": sample_rate,
        "buckets_n": len(peaks),
        "peak_max": round(max(peaks) if peaks else 0.0, 5),
        "peaks": peaks,
    }

    artifact: list[dict[str, str]] = []
    if out:
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        import json
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        artifact.append({"kind": "waveform_json", "path": str(out_path.resolve()),
                         "detail": f"{len(peaks)} peak buckets"})
    data["artifacts"] = artifact
    return data


def split_silence(path: str, threshold_db: float = -40.0, min_silence_s: float = 0.5,
                  out_dir: str | None = None) -> dict[str, Any]:
    src = _validate_input(path)
    duration = _audio_brief(ff.ffprobe(str(src)))["duration_s"] or 0.0

    proc = ff.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(src),
        "-af", f"silencedetect=noise={threshold_db}dB:d={min_silence_s}",
        "-f", "null", "-",
    ])
    text = proc.stderr or ""

    silences: list[dict[str, float]] = []
    starts = [float(m) for m in re.findall(r"silence_start:\s*(-?\d+(?:\.\d+)?)", text)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*(-?\d+(?:\.\d+)?)", text)]
    for s, e in zip(starts, ends):
        silences.append({"start": round(s, 3), "end": round(e, 3),
                         "duration": round(max(0.0, e - s), 3)})

    # non-silent intervals between silence gaps
    intervals: list[tuple[float, float]] = []
    cursor = 0.0
    for gap in silences:
        if gap["start"] - cursor > 1e-3:
            intervals.append((cursor, gap["start"]))
        cursor = gap["end"]
    if duration - cursor > 1e-3:
        intervals.append((cursor, duration))

    target_dir = Path(out_dir) if out_dir else src.with_name(f"{src.stem}_splits")
    target_dir.mkdir(parents=True, exist_ok=True)

    segments: list[dict[str, Any]] = []
    for index, (a, b) in enumerate(intervals, start=1):
        seg_path = target_dir / f"seg_{index:03d}.wav"
        cmd = ["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src),
               "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-c:a", "pcm_s16le", str(seg_path)]
        seg_proc = ff.run(cmd)
        ff._fail_if_nonzero(seg_proc, cmd)
        segments.append({
            "index": index,
            "start_s": round(a, 3),
            "end_s": round(b, 3),
            "duration_s": round(b - a, 3),
            "path": str(seg_path.resolve()),
        })

    return {
        "threshold_db": threshold_db,
        "min_silence_s": min_silence_s,
        "duration_s": round(duration, 3),
        "silence_intervals": silences,
        "segments": segments,
        "artifacts": [{"kind": "segments", "path": str(target_dir.resolve()),
                       "detail": f"{len(segments)} non-silent segment(s)"}],
    }
