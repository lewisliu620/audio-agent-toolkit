"""Generate local test audio/video samples with ffmpeg lavfi sources.

Usage::

    python examples/generate_examples.py [output_dir]

Defaults to ``examples/samples/``. No binary samples are committed; run this
script (or the test suite, which generates its own copies in tmp dirs) to
produce them.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "samples"


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed: {' '.join(cmd)}\n{proc.stderr[-800:]}")


def make_sine(out: Path, duration: float, freq: int = 440, volume: float = 0.6) -> None:
    _run([
        "ffmpeg", "-y", "-hide_banner", "-nostats",
        "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={duration}:sample_rate=44100",
        "-af", f"volume={volume}",
        "-c:a", "pcm_s16le", str(out),
    ])


def make_silence(out: Path, duration: float) -> None:
    _run([
        "ffmpeg", "-y", "-hide_banner", "-nostats",
        "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=mono:duration={duration}",
        "-c:a", "pcm_s16le", str(out),
    ])


def make_mixed_speech_like(out: Path) -> None:
    """2s tone + 2s silence + 2s tone: a stand-in for speech with pauses."""
    _run([
        "ffmpeg", "-y", "-hide_banner", "-nostats",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2:sample_rate=44100",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=660:duration=2:sample_rate=44100",
        "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
        "-map", "[a]", "-c:a", "pcm_s16le", str(out),
    ])


def make_video_with_audio(out: Path, duration: float = 2.0) -> None:
    _run([
        "ffmpeg", "-y", "-hide_banner", "-nostats",
        "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=320x240:rate=15",
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}:sample_rate=44100",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", str(out),
    ])


def main(output_dir: str | None = None) -> int:
    out_dir = Path(output_dir) if output_dir else DEFAULT_OUT
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "sine_2s": out_dir / "sine_2s.wav",
        "sine_1s_a": out_dir / "sine_1s_a.wav",
        "sine_1s_b": out_dir / "sine_1s_b.wav",
        "silence_2s": out_dir / "silence_2s.wav",
        "mixed_6s": out_dir / "mixed_6s.wav",
        "clip_2s.mp4": out_dir / "clip_2s.mp4",
    }

    make_sine(manifest["sine_2s"], 2.0, 440)
    make_sine(manifest["sine_1s_a"], 1.0, 440)
    make_sine(manifest["sine_1s_b"], 1.0, 660)
    make_silence(manifest["silence_2s"], 2.0)
    make_mixed_speech_like(manifest["mixed_6s"])
    make_video_with_audio(manifest["clip_2s.mp4"], 2.0)

    print(json.dumps({k: str(v) for k, v in manifest.items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
