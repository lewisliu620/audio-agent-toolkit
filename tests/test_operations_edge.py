"""Edge-case tests for operations and argument validation."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from audio_agent_toolkit import operations
from audio_agent_toolkit.contract import ToolError


def _ffmpeg(out: Path, *args: str) -> None:
    proc = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-nostats", *args, str(out)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr[-600:]


def make_sine(out: Path, duration: float, freq: int = 440) -> None:
    _ffmpeg(out, "-f", "lavfi",
            "-i", f"sine=frequency={freq}:duration={duration}:sample_rate=44100",
            "-c:a", "pcm_s16le")


def test_probe_missing_file_raises_input_error(tmp_path: Path) -> None:
    missing = tmp_path / "nope.wav"
    with pytest.raises(ToolError) as exc:
        operations.probe(str(missing))
    assert exc.value.error_type == "InputError"


def test_concat_requires_at_least_two_inputs(tmp_path: Path) -> None:
    a = tmp_path / "a.wav"
    make_sine(a, 1.0)
    with pytest.raises(ToolError) as exc:
        operations.concat([str(a)])
    assert exc.value.error_type == "InputError"


def test_trim_without_end_keeps_tail(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 2.0)
    out = tmp_path / "tail.wav"
    result = operations.trim(str(src), start=0.5, end=None, out=str(out))
    assert out.exists()
    assert abs(result["output"]["duration_s"] - 1.5) <= 0.25


def test_trim_rejects_inverted_range(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 2.0)
    with pytest.raises(ToolError) as exc:
        operations.trim(str(src), start=2.0, end=1.0)
    assert exc.value.error_type == "InputError"


def test_waveform_rejects_bucket_count(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 1.0)
    with pytest.raises(ToolError):
        operations.waveform(str(src), buckets=1)


def test_normalize_reports_before_and_after(tmp_path: Path) -> None:
    src = tmp_path / "quiet.wav"
    make_sine(src, 1.0)
    out = tmp_path / "norm.wav"
    result = operations.normalize(str(src), target_lufs=-16.0, out=str(out))
    assert "integrated_lufs" in result["before"]
    assert "integrated_lufs" in result["after"]
    assert result["target_lufs"] == -16.0
