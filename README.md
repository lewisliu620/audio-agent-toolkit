# audio-agent-toolkit (`aatk`)

**A local, agent-first audio processing core: seven everyday audio operations behind one stable JSON contract, plus a single-page local web UI.**

If an AI agent or script needs to *inspect, cut, join, level, extract, visualize, or split* an audio file, it should not have to scrape ffmpeg's human-readable stderr. `aatk` wraps the system ffmpeg install in a small Python standard-library core that returns one schema-checked JSON object per command — exit code, artifacts, warnings, and all.

- **Offline by default.** No account, no cloud upload, no telemetry. Files stay on your machine.
- **Minimal dependency surface.** Python ≥ 3.10 standard library only; audio encoding/decoding is delegated to your system `ffmpeg`.
- **Machine-readable everywhere.** CLI, HTTP API, and the web UI return the same `aatk.result/1` JSON shape.
- **v0.1 is a processing toolkit, not a DAW.** See [What this release is](#what-v01-is-and-is-not) and the planned desktop evolution in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

![license](https://img.shields.io/badge/license-MIT-blue)
![python](https://img.shields.io/badge/python-3.10%2B-green)
![ci](https://github.com/lewisliu620/audio-agent-toolkit/actions/workflows/ci.yml/badge.svg)
![prs](https://img.shields.io/badge/PRs-welcome-orange)
![stars](https://img.shields.io/github/stars/lewisliu620/audio-agent-toolkit?label=stars)

> Repository: [`lewisliu620/audio-agent-toolkit`](https://github.com/lewisliu620/audio-agent-toolkit).
> No star count or adoption figure is claimed in this release; the star badge reflects the live repository once it is published.

![CLI demo](docs/assets/cli-demo.png)

![Desktop web UI](docs/assets/ui-desktop.png)

---

## What v0.1 is and is not

### Implemented in this release (v0.1)

| Operation | CLI | HTTP API | Notes |
| --- | --- | --- | --- |
| `probe` | ✅ | `POST /api/probe` | Codec, sample rate, channels, duration, EBU R128 integrated LUFS, mean/max volume |
| `trim` | ✅ | `POST /api/trim` | Sample-accurate range cut; re-encode to PCM WAV by default, optional stream copy |
| `concat` | ✅ | — | Join two or more files through the ffmpeg `concat` filter |
| `normalize` | ✅ | `POST /api/normalize` | Single-pass EBU R128 loudnorm, configurable target LUFS / true peak |
| `extract` | ✅ | `POST /api/extract` | Pull the audio track out of a video file |
| `waveform` | ✅ | `POST /api/waveform` | Peak-bucket JSON (N bars, values 0–1), computed from decoded PCM |
| `split-silence` | ✅ | — | Detect silence gaps, export non-silent segments as separate files |
| Local web UI | `serve` | — | Upload → inspect → view waveform → drag-select → trim / normalize → download |

### Explicitly not implemented (planned, see Roadmap)

- Multitrack timeline editor, mixing, track automation.
- Real-time effects processing, VST/AU plugin hosting.
- Bundled audio encoder: `aatk` requires a system `ffmpeg`; it does not ship one.
- Cloud sync, accounts, collaboration.

These are recorded as future architecture in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Nothing in that document describes code that exists today.

---

## Quickstart

### Prerequisites

- Python ≥ 3.10
- `ffmpeg` and `ffprobe` on PATH (tested with ffmpeg 9.0.2)

### Install from this checkout

```bash
# from the repository root
pip install -e .
# or, without installing, put src/ on PYTHONPATH:
export PYTHONPATH="$PWD/src"
```

### Generate sample files

No binary samples are committed; create them once with ffmpeg lavfi:

```bash
python3 examples/generate_examples.py
```

### Run the CLI

```bash
# 1. Inspect a file (codec, duration, loudness)
aatk probe examples/samples/sine_2s.wav

# 2. Cut 1.0s–3.0s out of a recording
aatk trim examples/samples/mixed_6s.wav --start 1.0 --end 3.0 --out clip.wav

# 3. Join two files
aatk concat examples/samples/sine_1s_a.wav examples/samples/sine_1s_b.wav --out joined.wav

# 4. Normalize to -16 LUFS (podcast/social default), true peak -1.5 dBTP
aatk normalize examples/samples/sine_2s.wav --target-lufs -16 --out leveled.wav

# 5. Extract audio from a video
aatk extract examples/samples/clip_2s.mp4 --out audio.wav

# 6. Peak-bucket waveform as JSON
aatk waveform examples/samples/sine_2s.wav --buckets 120

# 7. Split on silence gaps
aatk split-silence examples/samples/mixed_6s.wav --threshold-db -40 --min-silence 0.5
```

### Start the local web UI

```bash
aatk serve --host 127.0.0.1 --port 8000
# open http://127.0.0.1:8000/
```

The UI uploads to a private temp directory, runs the same operations as the CLI, and serves result files back through signed download routes. No data leaves the machine.

### JSON contract

Every command prints one JSON object (`schema: "aatk.result/1"`). Success:

```json
{
  "schema": "aatk.result/1",
  "ok": true,
  "command": "probe",
  "version": "0.1.0",
  "data": {
    "audio": { "codec_name": "pcm_s16le", "sample_rate": 44100, "duration_s": 2.0 },
    "loudness": { "integrated_lufs": -26.2, "mean_dbfs": -25.5, "max_dbfs": -22.5 }
  },
  "artifacts": [],
  "warnings": [],
  "elapsed_ms": 89.7
}
```

Failure:

```json
{
  "schema": "aatk.result/1",
  "ok": false,
  "command": "probe",
  "version": "0.1.0",
  "error": { "type": "InputError", "message": "Input file does not exist: nope.wav" }
}
```

On failure the process exits `1`; on success `0`. Agents can branch on `ok` without parsing prose.

---

## Why another audio tool?

Existing tools are either powerful but hostile to programmatic use (`ffmpeg` filter graphs, stderr logs), or library-first (`pydub`) with no CLI contract, or single-purpose (`audiowaveform`). `aatk` targets the gap where an AI agent needs a **small, predictable, local** audio stage: inspect before transcribing, cut silence before editing, level loudness before publishing, visualize before choosing a cut point.

### Comparison

Stars and facts below were checked against the linked repositories on **2026-12-15**. Timing figures for `aatk` were measured on the cloud test machine (Python 3.12.11, ffmpeg 9.0.2, 2 s / 44.1 kHz mono WAV); they are wall-clock samples, not benchmarks. Other tools' performance is not measured here and is left unclaimed.

| | ffmpeg / ffprobe | SoX | pydub | bbc/audiowaveform | **aatk v0.1** |
| --- | --- | --- | --- | --- | --- |
| Primary interface | CLI / libraries | CLI | Python library | CLI | CLI + local web UI + HTTP API |
| Structured output | ffprobe JSON; filter logs are prose | Prose text | Library objects | Waveform JSON/binary | Unified `aatk.result/1` JSON for every command |
| Runs offline | Yes | Yes | Yes | Yes | Yes |
| Runtime deps | ffmpeg suite | SoX binary | ffmpeg + Python | C++ binary | Python stdlib + system ffmpeg |
| Trim / concat / level / split | Yes, via graph syntax | Limited effects | Yes, in code | No | Yes, one subcommand each |
| Waveform data | Via custom scripts | No built-in | No | Yes (purpose-built) | Yes, peak-bucket JSON |
| Bundled UI | No | No | No | No | Minimal local web UI |
| Scope | Full media toolkit | Audio effects Swiss army knife | Audio wrapper library | Waveform-only | Everyday agent audio stage; **not a DAW** |

Reference repos (star count fetched 2026-12-15):

- FFmpeg/FFmpeg — <https://github.com/FFmpeg/FFmpeg> (≈ 69.5k stars, GitHub HTML `stargazerCount`)
- jiaaro/pydub — <https://github.com/jiaaro/pydub> (≈ 9.8k stars)
- bbc/audiowaveform — <https://github.com/bbc/audiowaveform> (≈ 2.2k stars)
- SoX — <https://sourceforge.net/projects/sox/> (SourceForge project; no GitHub star count cited)

### Measured sample timings (this machine, 2026-12-15)

| Operation | Input | Wall-clock elapsed |
| --- | --- | --- |
| `probe` | 2 s mono WAV | ~90 ms (three ffprobe/ffmpeg passes) |
| `trim` | 2 s range from 6 s mix | ~84 ms |
| `normalize` | 2 s mono WAV | ~294 ms (measure + encode + re-measure) |

These include Python startup and subprocess spawn; relative comparisons between tools are not implied.

---

## Project layout

```
audio-agent-toolkit/
├── src/audio_agent_toolkit/   # CLI, operations, ffmpeg wrappers, JSON contract, web UI
├── web/                       # static single-page UI (HTML/CSS/vanilla JS)
├── scripts/                   # demo.sh, capture_ui.py, render_cli_demo.py
├── examples/generate_examples.py
├── tests/                     # contract, edge-case, e2e, and web API tests
├── docs/ARCHITECTURE.md        # planned Rust + Tauri desktop evolution
├── docs/PLAN.md                # positioning, competitors, milestones, risks
└── launch/                     # publication drafts (Show HN, X thread, CN post, ...)
```

## Development

```bash
make test        # run the pytest suite
make demo        # CLI commands + web HTTP smoke, end to end
make capture     # regenerate UI screenshots (Playwright + system Chromium)
```

Tests generate their own sine/silence/video samples in a tmp directory and assert
output files exist with expected duration, loudness, bucket count, and segment count.

## Roadmap

- **v0.2 (Python line):** MCP stdio wrapper, batch manifest mode, waveform PNG export, more codecs in `extract`, metadata tags.
- **v0.3+ (planned desktop rewrite):** Rust core (`symphonia` decode, `cpal` output, `ffmpeg-next` bindings) behind a Tauri shell. Module split, target metrics, and milestones are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). This is a plan, not shipped code.

## Contributing

Issues and pull requests welcome. Keep the dependency bar low: standard library first, system ffmpeg second. Every new command must return the `aatk.result/1` contract and carry an end-to-end test. See `docs/PLAN.md` for scope boundaries.

## License

MIT — Copyright (c) 2026 Lewis. See [LICENSE](LICENSE).

## Screenshots / demos

Committed in `docs/assets/`, generated from real local runs:

- `cli-demo.png` / `cli-demo.svg` — terminal session rendered by
  `scripts/render_cli_demo.py` from live CLI JSON output.
- `ui-desktop.png` — 1440×900 desktop capture.
- `ui-mobile.png` — 390×844 mobile capture.

![Mobile web UI](docs/assets/ui-mobile.png)

Regenerate after a UI change:

```bash
make capture    # screenshots; requires system Chromium at /usr/local/bin/chromium
python3 scripts/render_cli_demo.py   # terminal SVG + PNG
```

A short GIF walkthrough can be added later under `docs/assets/`; none is faked
in this release.
