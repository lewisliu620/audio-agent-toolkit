# Show HN — audio-agent-toolkit

## Title

Show HN: `aatk` — a local, JSON-contract audio processing CLI for AI agents (Python + ffmpeg)

## First post ( HN body )

Hi HN,

I built **audio-agent-toolkit (`aatk`)**, a small local audio processing core aimed at AI agents and automation pipelines. The problem I kept hitting: an agent needs to inspect, cut, join, level, or split an audio file, and the only off-the-shelf option is raw ffmpeg — filter graphs to compose, stderr prose to parse, no structured result to branch on.

**What v0.1 does** (Python ≥ 3.10 standard library, system ffmpeg on PATH, no third-party runtime package):

- `probe` — codec, sample rate, channels, duration, EBU R128 integrated LUFS, mean/max volume
- `trim` — range cut, sample-accurate re-encode by default, optional stream copy
- `concat` — join two or more files
- `normalize` — single-pass loudnorm to a target LUFS / true peak
- `extract` — pull the audio track out of a video
- `waveform` — peak-bucket JSON for visualization
- `split-silence` — detect silence gaps, export non-silent segments

Every command prints one unified JSON object (`aatk.result/1`): `ok`, `data`, `artifacts`, `warnings`, `elapsed_ms`, and a typed error on failure. The same contract is exposed over a tiny stdlib HTTP API, and there is a minimal local web UI — upload, view the waveform, drag-select, trim or normalize, download. No cloud upload, no account, no telemetry.

Honest scope notes:

- This is **not a DAW**. No multitrack editor, no real-time effects, no plugin host.
- Encoding/decoding is delegated to your system ffmpeg; `aatk` competes on interface and predictability, not on replacing the encoder.
- The Rust + Tauri desktop rewrite is documented as a plan in `docs/ARCHITECTURE.md`; none of it is shipped in v0.1.

Tests generate their own sine/silence/video samples with ffmpeg lavfi and assert duration, loudness, bucket counts, and segment splits end to end.

Repo: <https://github.com/lewisliu620/audio-agent-toolkit>

Questions I'd like input on:
- Is a stable JSON result contract the shape your agent pipelines actually consume, or would you rather see an MCP stdio bridge first?
- For loudness work, is single-pass loudnorm good enough for v0.1, or should two-pass be the default?

## Author's first comment (follow-up, posted after the launch comment)

Clarifying a couple of things after reading the first round of comments:

- **Dependencies:** the runtime path is Python stdlib only. ffmpeg/ffprobe must already be on your PATH; the tool does not bundle an encoder. `pytest` is a dev dependency only.
- **Measured timings** in the README were sampled on one cloud machine against a 2-second mono WAV; they include Python startup and subprocess spawn, and are not presented as a cross-tool benchmark.
- **Name check:** exact-slug availability on PyPI/npm/GitHub was checked 2026-12-15 and recorded in `docs/PLAN.md`; unauthenticated GitHub search was rate-limited, so similarity collisions should be re-checked before publishing.
- **Roadmap:** MCP stdio wrapper, batch manifest mode, and two-pass normalization are v0.2 candidates. The Rust/Tauri native core is a later prototype, not a current release.

If your pipeline already calls ffmpeg from a script, I'd be curious what audio step currently costs you the most parsing time.
