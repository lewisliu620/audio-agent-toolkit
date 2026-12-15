"""End-to-end tests: samples are generated with ffmpeg lavfi in tmp dirs,
then each operation runs against real ffmpeg output.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from audio_agent_toolkit import operations

REPO_ROOT = Path(__file__).resolve().parents[1]
DURATION_TOLERANCE = 0.25  # seconds; lavfi + encoder padding


def _ffmpeg(out: Path, *args: str) -> None:
    proc = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-nostats", *args, str(out)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr[-600:]


def make_sine(out: Path, duration: float, freq: int = 440, volume: float = 0.6) -> None:
    _ffmpeg(out, "-f", "lavfi",
            "-i", f"sine=frequency={freq}:duration={duration}:sample_rate=44100",
            "-af", f"volume={volume}", "-c:a", "pcm_s16le")


def make_silence(out: Path, duration: float) -> None:
    _ffmpeg(out, "-f", "lavfi",
            "-i", f"anullsrc=r=44100:cl=mono:duration={duration}",
            "-c:a", "pcm_s16le")


def make_mixed(out: Path) -> None:
    _ffmpeg(out,
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2:sample_rate=44100",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=660:duration=2:sample_rate=44100",
            "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
            "-map", "[a]", "-c:a", "pcm_s16le")


def make_video(out: Path, duration: float = 2.0) -> None:
    _ffmpeg(out,
            "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=320x240:rate=15",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}:sample_rate=44100",
            "-c:v", "libx264", "-c:a", "aac", "-shortest")


def test_probe_reports_codec_duration_loudness(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 2.0)
    result = operations.probe(str(src))

    assert result["audio"]["codec_name"] == "pcm_s16le"
    assert result["audio"]["sample_rate"] == 44100
    assert abs(result["audio"]["duration_s"] - 2.0) <= DURATION_TOLERANCE
    assert result["loudness"]["integrated_lufs"] is not None
    assert result["loudness"]["max_dbfs"] is not None


def test_trim_cuts_requested_range(tmp_path: Path) -> None:
    src = tmp_path / "mixed.wav"
    make_mixed(src)
    out = tmp_path / "trimmed.wav"
    result = operations.trim(str(src), 1.0, 3.0, str(out))

    assert out.exists()
    assert abs(result["output"]["duration_s"] - 2.0) <= DURATION_TOLERANCE
    assert result["range"] == {"start_s": 1.0, "end_s": 3.0}


def test_concat_sums_input_durations(tmp_path: Path) -> None:
    a = tmp_path / "a.wav"
    b = tmp_path / "b.wav"
    make_sine(a, 1.0, 440)
    make_sine(b, 1.0, 660)
    out = tmp_path / "concat.wav"
    result = operations.concat([str(a), str(b)], str(out))

    assert out.exists()
    assert abs(result["output"]["duration_s"] - 2.0) <= DURATION_TOLERANCE


def test_normalize_moves_loudness_toward_target(tmp_path: Path) -> None:
    src = tmp_path / "quiet.wav"
    make_sine(src, 2.0, volume=0.2)
    out = tmp_path / "norm.wav"
    result = operations.normalize(str(src), target_lufs=-16.0, out=str(out))

    assert out.exists()
    after = result["after"]["integrated_lufs"]
    assert after is not None
    # single-pass loudnorm lands within a few LUFS of the target
    assert abs(after - (-16.0)) <= 3.0


def test_extract_audio_from_video(tmp_path: Path) -> None:
    video = tmp_path / "clip.mp4"
    make_video(video, 2.0)
    out = tmp_path / "audio.wav"
    result = operations.extract_audio(str(video), str(out))

    assert out.exists()
    assert result["source_has_video"] is True
    assert abs(result["output"]["duration_s"] - 2.0) <= DURATION_TOLERANCE


def test_waveform_buckets_are_in_range(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 2.0)
    result = operations.waveform(str(src), buckets=24)

    assert result["buckets_n"] == 24
    assert len(result["peaks"]) == 24
    assert all(0.0 <= p <= 1.0 for p in result["peaks"])
    assert result["peak_max"] > 0.0
    assert abs(result["duration_s"] - 2.0) <= DURATION_TOLERANCE


def test_split_silence_finds_two_speech_segments(tmp_path: Path) -> None:
    src = tmp_path / "mixed.wav"
    make_mixed(src)
    result = operations.split_silence(str(src), threshold_db=-40.0, min_silence_s=0.5)

    assert len(result["silence_intervals"]) >= 1
    assert len(result["segments"]) == 2
    for seg in result["segments"]:
        assert Path(seg["path"]).exists()
        assert seg["duration_s"] > 0.5


def test_cli_contract_over_subprocess(tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 1.0)
    import os
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")

    proc = subprocess.run(
        [sys.executable, "-m", "audio_agent_toolkit", "probe", str(src)],
        capture_output=True, text=True, env=env, cwd=REPO_ROOT,
    )
    assert proc.returncode == 0, proc.stderr
    body = json.loads(proc.stdout)
    assert body["schema"] == "aatk.result/1"
    assert body["ok"] is True
    assert body["command"] == "probe"
    assert body["data"]["audio"]["duration_s"] is not None


def test_cli_reports_contract_error_for_missing_file(tmp_path: Path) -> None:
    import os
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    missing = tmp_path / "nope.wav"

    proc = subprocess.run(
        [sys.executable, "-m", "audio_agent_toolkit", "probe", str(missing)],
        capture_output=True, text=True, env=env, cwd=REPO_ROOT,
    )
    assert proc.returncode == 1
    body = json.loads(proc.stdout)
    assert body["ok"] is False
    assert body["error"]["type"] == "InputError"
