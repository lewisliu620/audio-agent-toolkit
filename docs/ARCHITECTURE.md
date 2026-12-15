# Architecture — current v0.1 and planned Rust/Tauri evolution

> **Status notice.** This document has two clearly separated parts.
> **Part A** describes the code that exists in v0.1 (Python 3.12 + system ffmpeg).
> **Part B** is a forward-looking architecture for a future native desktop rewrite
> (Rust + Tauri). None of the Rust crates, modules, or metrics in Part B are
> implemented in this release. Do not treat Part B as a description of shipped code.

---

## Part A — Current v0.1 (implemented)

```
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│  CLI (argparse)│  │ HTTP API (stdlib)│  │ web/ static UI │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                 │
       └─────────────────┼─────────────────┘
                         ▼
              operations.py (7 commands)
                         │
             ┌───────────┴───────────┐
             ▼                       ▼
         ff.py                 contract.py
   (ffmpeg/ffprobe subprocess)  (aatk.result/1 JSON)
             │
             ▼
       system ffmpeg 9.x (external, on PATH)
```

- **Runtime:** Python ≥ 3.10, standard library only in the runtime path.
- **External tool:** `ffmpeg`/`ffprobe` on PATH; no bundled encoder.
- **Storage:** artifacts are written next to the input or to a server temp dir; no database.
- **Contract:** every command/endpoint returns the same `aatk.result/1` JSON object.
- **Boundaries:** no multitrack timeline, no real-time effects, no plugin host.

### Module responsibilities (as built)

| Module | Responsibility |
| --- | --- |
| `contract.py` | Success/error result builders, schema versioning, JSON serialization |
| `ff.py` | Subprocess spawn, ffprobe parsing, EBU R128 / volumedetect extraction, raw PCM decode |
| `operations.py` | One function per command; artifact paths; validation and defaults |
| `cli.py` | argparse subcommands; exit codes; JSON on stdout |
| `webui.py` | `http.server` routes, minimal multipart parser, temp work dir, download registry |
| `web/` | Vanilla HTML/CSS/JS; canvas waveform; no build step |

---

## Part B — Planned native rewrite (not implemented)

### B.1 Why a rewrite

The v0.1 Python shell is thin, but each operation spawns ffmpeg processes, and
packaging a standalone desktop app means shipping a Python runtime plus an external
ffmpeg. A native core aims for: single-binary distribution, lower per-operation
overhead, direct PCM access for waveform/analysis, and a desktop shell that can
preview audio locally.

This is an engineering direction, not a commitment to a date. The environment used
for v0.1 has no Rust toolchain, so no Rust code was compiled or verified here.

### B.2 Target crate layout (proposed)

```
aatk/
├── crates/
│   ├── aatk-core/          # domain model, result contract (shared with v0.1 JSON)
│   ├── aatk-decode/        # container/codec demux and PCM decoding
│   ├── aatk-analyze/       # loudness, peaks, silence detection, waveform buckets
│   ├── aatk-process/       # trim, concat, gain/level, resample
│   ├── aatk-export/        # encode to WAV/MP3/AAC/FLAC; container muxing
│   ├── aatk-bridge/        # CLI, JSON-RPC/MCP stdio, HTTP — same contract as v0.1
│   └── aatk-ui/            # Tauri command layer between core and frontend
└── frontend/               # lightweight web UI inside the Tauri shell
```

### B.3 Proposed technology choices (to be validated in a spike)

| Concern | Candidate | Role | Open question |
| --- | --- | --- | --- |
| Decoding / demux | `symphonia` | Pure-Rust decoder for common codecs | Format coverage vs ffmpeg; fall back to ffmpeg-next where symphonia gaps exist |
| Container & broad codec support | `ffmpeg-next` | Bindings to a system or bundled ffmpeg | Whether to link ffmpeg dynamically or bundle a minimal build |
| Audio playback / monitoring | `cpal` | Local output device, preview playback | Device enumeration and latency behavior per OS |
| Desktop shell | Tauri | Native window, IPC to the frontend | Frontend stack: keep vanilla JS or move to a lightweight framework |
| CLI / agent bridge | `clap` + existing JSON contract | Parity with v0.1 subcommands | Keep `aatk.result/1` schema unchanged across the rewrite |

### B.4 Module split and data flow (proposed)

```
file ──► aatk-decode ──► SignalFrame stream ──► aatk-analyze ──► measurements
                                                  │
file ──► aatk-decode ──► aatk-process ──► aatk-export ──► artifact file
                                                  ▲
                            aatk-bridge (CLI / MCP / HTTP) feeds parameters
                            aatk-ui mirrors the same commands over Tauri IPC
```

- **Decode** hands raw PCM frames to downstream modules; no file round-trip for analysis.
- **Analyze** is side-effect free: loudness, peak buckets, silence intervals.
- **Process** applies range cuts, concatenation, and loudness correction on frames.
- **Export** is the only module that touches encoders/containers.
- **Bridge** preserves the v0.1 JSON contract so agents written against the Python
  release work against the native one without changes.

### B.5 Target metrics (goals, not measured)

These are planning targets for the spike, **not benchmarked results**. v0.1 measured
figures live in the README comparison table; do not mix the two.

| Metric | Target direction | Notes |
| --- | --- | --- |
| Distribution | One native binary per OS, no required external ffmpeg install | Final codec scope TBD after the symphonia/ffmpeg-next spike |
| Per-operation overhead | Lower than repeated Python + subprocess spawn | Compare against v0.1 sample timings in the README on the same machine |
| Analysis parity | Waveform buckets, LUFS, silence intervals match v0.1 within tolerance | Test vectors reused from the v0.1 pytest suite |
| Offline | No network calls in core processing | Same guarantee as v0.1 |
| Contract parity | `aatk.result/1` JSON shape unchanged | Agents should not notice the backend swap |

### B.6 Migration milestones (proposed)

1. **Decoder/analyzer spike:** decode WAV/MP3, produce peak buckets and LUFS; diff against v0.1 outputs on the same test vectors.
2. **Processor + exporter:** trim, concat, normalize parity; artifact files verified by duration and loudness.
3. **Bridge parity:** native CLI accepts the same flags; optional MCP stdio layer.
4. **Tauri shell:** file picker, waveform view, selection, trim/normalize, preview playback, export.
5. **Compatibility:** Python v0.1 remains supported; documented upgrade path for scripts.

### B.7 Non-goals for the native line

- Multitrack timeline editor, mixing console, track automation.
- Real-time effect racks, VST/AU plugin hosting.
- Cloud rendering, account sync, collaboration.

If a future release pursues any of these, it will be called out explicitly and separated from the core processing scope.

---

## Appendix — Contract continuity

The `aatk.result/1` schema (`ok`, `command`, `data`, `artifacts`, `warnings`,
`elapsed_ms`, typed `error`) is the stable seam between the Python v0.1 core and the
planned Rust core. Both bridges should serialize the same shape; backend internals
may change freely behind it.
