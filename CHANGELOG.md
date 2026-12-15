# Changelog

All notable changes to `audio-agent-toolkit` (`aatk`) are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-15

### Added

- CLI core backed by system ffmpeg, Python standard library only at runtime:
  - `probe` — codec, sample rate, channels, duration, EBU R128 integrated LUFS, mean/max volume.
  - `trim` — range cut, re-encode to PCM WAV by default, optional stream copy.
  - `concat` — join two or more audio files.
  - `normalize` — single-pass EBU R128 loudnorm with configurable target LUFS and true peak.
  - `extract` — extract the audio track from a video file.
  - `waveform` — peak-bucket JSON (values 0–1).
  - `split-silence` — detect silence gaps and export non-silent segments.
- Unified machine-readable JSON contract (`aatk.result/1`): `ok`, `data`,
  `artifacts`, `warnings`, `elapsed_ms`, typed `error`; exit code 1 on failure.
- Local single-page web UI (stdlib `http.server` + vanilla HTML/CSS/JS):
  upload, probe, canvas waveform with drag selection, trim, normalize, extract,
  artifact download.
- Example generator (`examples/generate_examples.py`) using ffmpeg lavfi sources.
- End-to-end pytest suite covering operations, the JSON contract, edge cases,
  and the web HTTP API.
- CI workflow (`make test` on Python 3.12 with ffmpeg installed).
- Reproducible demo script (`scripts/demo.sh`) and screenshot capture
  (`scripts/capture_ui.py`), terminal demo render (`scripts/render_cli_demo.py`).

### Scope notes

- v0.1 is a processing toolkit, **not a DAW**: no multitrack editor, no
  real-time effects, no plugin host.
- Encoding/decoding is delegated to a system ffmpeg install; no encoder is bundled.
- The Rust + Tauri desktop rewrite exists only as architecture planning in
  `docs/ARCHITECTURE.md`; it is not shipped code.

### Known limitations

- Single-pass loudness normalization; two-pass mode is planned for v0.2.
- Waveform output is JSON peak buckets only; PNG waveform export is planned.
- `concat` and `split-silence` are CLI-only in the web UI.
- Validated on Linux; macOS/Windows packaging not yet verified.
