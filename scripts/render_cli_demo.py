"""Render the terminal demo screenshot from real CLI runs.

Runs a fixed sequence of `aatk` commands against generated samples, captures the
real JSON output, and writes two artifacts:

- ``docs/assets/cli-demo.svg`` — vector terminal mock
- ``docs/assets/cli-demo.png``  — rasterized PNG of the same layout

No pre-recorded output is embedded; every value below comes from a live subprocess
on this machine. Re-run with ``python3 scripts/render_cli_demo.py``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SAMPLES = ROOT / "examples" / "samples"
ASSETS = ROOT / "docs" / "assets"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

# palette
BG = "#1e1f26"
TITLEBAR = "#2a2c36"
PROMPT = "#7ED321"
COMMAND = "#f5f7fa"
KEY = "#4A90E2"
STRING = "#9ece6a"
NUMBER = "#ffb86b"
PUNCT = "#8b93a7"
PLAIN = "#d6dbe5"

FONT_SIZE = 15
LINE_H = 23
PAD = 26
WINDOW_W = 980


def run_cli(*args: str) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    proc = subprocess.run(
        [sys.executable, "-m", "audio_agent_toolkit", *args],
        capture_output=True, text=True, env=env, cwd=ROOT, check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"command failed: {args}\n{proc.stderr or proc.stdout}")
    return json.loads(proc.stdout)


def ensure_samples() -> None:
    if not (SAMPLES / "sine_2s.wav").exists():
        subprocess.run(
            [sys.executable, str(ROOT / "examples" / "generate_examples.py")],
            check=True, cwd=ROOT, capture_output=True, text=True,
        )


def tokenize(line: str) -> list[tuple[str, str]]:
    """Split a JSON-ish line into colored segments."""
    import re
    segments: list[tuple[str, str]] = []
    pattern = re.compile(r'("(?:\\.|[^"\\])*")(:?)|(-?\d+(?:\.\d+)?)|([{}[\],:])')
    pos = 0
    for match in pattern.finditer(line):
        if match.start() > pos:
            segments.append((line[pos:match.start()], PLAIN))
        if match.group(1):
            segments.append((match.group(1), STRING))
            if match.group(2):
                segments.append((":", PUNCT))
        elif match.group(3):
            segments.append((match.group(3), NUMBER))
        elif match.group(4):
            segments.append((match.group(4), PUNCT))
        pos = match.end()
    if pos < len(line):
        segments.append((line[pos:], PLAIN))
    return segments or [(line, PLAIN)]


def build_blocks() -> list[dict]:
    """Run live commands and turn selected fields into display blocks."""
    blocks: list[dict] = []

    probe = run_cli("probe", "examples/samples/sine_2s.wav")
    p = probe["data"]
    blocks.append({
        "cmd": "aatk probe examples/samples/sine_2s.wav",
        "rows": [
            ("ok", True),
            ("codec", p["audio"]["codec_name"]),
            ("sample_rate", p["audio"]["sample_rate"]),
            ("duration_s", p["audio"]["duration_s"]),
            ("integrated_lufs", p["loudness"]["integrated_lufs"]),
            ("max_dbfs", p["loudness"]["max_dbfs"]),
        ],
    })

    wave = run_cli("waveform", "examples/samples/sine_2s.wav", "--buckets", "12")
    w = wave["data"]
    blocks.append({
        "cmd": "aatk waveform examples/samples/sine_2s.wav --buckets 12",
        "rows": [
            ("duration_s", w["duration_s"]),
            ("buckets_n", w["buckets_n"]),
            ("peak_max", w["peak_max"]),
            ("peaks[:6]", w["peaks"][:6]),
        ],
    })

    trim = run_cli("trim", "examples/samples/mixed_6s.wav",
                   "--start", "1.0", "--end", "3.0",
                   "--out", str(SAMPLES / "_demo_trim.wav"))
    t = trim["data"]
    blocks.append({
        "cmd": "aatk trim mixed_6s.wav --start 1.0 --end 3.0",
        "rows": [
            ("range", f'{t["range"]["start_s"]}s - {t["range"]["end_s"]}s'),
            ("output_duration_s", t["output"]["duration_s"]),
        ],
    })

    norm = run_cli("normalize", "examples/samples/sine_2s.wav",
                   "--out", str(SAMPLES / "_demo_norm.wav"))
    n = norm["data"]
    blocks.append({
        "cmd": "aatk normalize sine_2s.wav --target-lufs -16",
        "rows": [
            ("before_lufs", n["before"]["integrated_lufs"]),
            ("after_lufs", n["after"]["integrated_lufs"]),
            ("target_lufs", n["target_lufs"]),
        ],
    })

    split = run_cli("split-silence", "examples/samples/mixed_6s.wav",
                    "--out-dir", str(SAMPLES / "_demo_splits"))
    s = split["data"]
    first = s["segments"][0] if s["segments"] else {}
    blocks.append({
        "cmd": "aatk split-silence mixed_6s.wav --threshold-db -40",
        "rows": [
            ("duration_s", s["duration_s"]),
            ("silence_gaps", len(s["silence_intervals"])),
            ("segments", len(s["segments"])),
            ("first_segment", f'{first.get("start_s")}s-{first.get("end_s")}s'),
        ],
    })
    return blocks


def rows_to_lines(rows: list[tuple[str, object]]) -> list[str]:
    lines = ["{"]
    for i, (key, value) in enumerate(rows):
        comma = "," if i < len(rows) - 1 else ""
        lines.append(f'  "{key}": {json.dumps(value)}{comma}')
    lines.append("}")
    return lines


def render_png(blocks: list[dict], path: Path) -> None:
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
    line_chunks: list[list[tuple[str, str]]] = []
    for block in blocks:
        line_chunks.append([("❯ ", PROMPT), (block["cmd"], COMMAND)])
        for line in rows_to_lines(block["rows"]):
            line_chunks.append(tokenize(line))
        line_chunks.append([("", PLAIN)])

    height = PAD * 2 + 34 + len(line_chunks) * LINE_H
    img = Image.new("RGB", (WINDOW_W, height), BG)
    draw = ImageDraw.Draw(img)
    # title bar
    draw.rectangle([0, 0, WINDOW_W, 34], fill=TITLEBAR)
    for i, color in enumerate(["#FF6B6B", "#FFB86B", "#7ED321"]):
        draw.ellipse([14 + i * 22, 11, 26 + i * 22, 23], fill=color)
    draw.text((WINDOW_W // 2 - 70, 9), "aatk — local agent audio toolkit",
              fill=PLAIN, font=font)

    y = 34 + PAD
    for chunks in line_chunks:
        x = PAD
        for text, color in chunks:
            draw.text((x, y), text, fill=color, font=font)
            x += font.getlength(text)
        y += LINE_H
    img.save(path)


def render_svg(blocks: list[dict], path: Path) -> None:
    line_chunks: list[list[tuple[str, str]]] = []
    for block in blocks:
        line_chunks.append([("❯ ", PROMPT), (block["cmd"], COMMAND)])
        for line in rows_to_lines(block["rows"]):
            line_chunks.append(tokenize(line))
        line_chunks.append([("", PLAIN)])

    height = PAD * 2 + 34 + len(line_chunks) * LINE_H
    char_w = FONT_SIZE * 0.60
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WINDOW_W}" height="{height}" '
        f'viewBox="0 0 {WINDOW_W} {height}" font-family="DejaVu Sans Mono, monospace" '
        f'font-size="{FONT_SIZE}">',
        f'<rect width="{WINDOW_W}" height="{height}" fill="{BG}"/>',
        f'<rect width="{WINDOW_W}" height="34" fill="{TITLEBAR}"/>',
    ]
    for i, color in enumerate(["#FF6B6B", "#FFB86B", "#7ED321"]):
        cx = 14 + i * 22 + 6
        parts.append(f'<circle cx="{cx}" cy="17" r="6" fill="{color}"/>')
    parts.append(f'<text x="{WINDOW_W / 2 - 150}" y="22" fill="{PLAIN}">'
                 "aatk — local agent audio toolkit</text>")

    y = 34 + PAD + FONT_SIZE - 4
    for chunks in line_chunks:
        x = PAD
        for text, color in chunks:
            esc = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            parts.append(f'<text x="{x}" y="{y}" fill="{color}">{esc}</text>')
            x += len(text) * char_w
        y += LINE_H
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    ensure_samples()
    blocks = build_blocks()
    render_png(blocks, ASSETS / "cli-demo.png")
    render_svg(blocks, ASSETS / "cli-demo.svg")
    print(f"wrote {ASSETS / 'cli-demo.png'}")
    print(f"wrote {ASSETS / 'cli-demo.svg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
