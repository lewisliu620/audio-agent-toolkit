# PLAN — audio-agent-toolkit (`aatk`)

> Internal planning document. Facts cited below were checked on **2026-12-15** from the listed public sources. Star counts come from GitHub page HTML `stargazerCount` (unauthenticated API was rate-limited during this check); they are approximate and should be re-confirmed at publication time.

## 1. Positioning

A local, agent-first audio processing toolkit for AI coding agents, podcast/video automation pipelines, and solo creators who script their media workflow. The core promise: **one stable JSON contract around seven everyday audio operations**, with the heavy lifting delegated to an existing system ffmpeg.

Not a DAW, not a cloud media service, not a general agent framework.

## 2. Target users

1. **AI agent / automation builders** who need a predictable subprocess step: inspect loudness, strip silence, cut a range, level a file, pull audio from video — without writing ffmpeg filter graphs per pipeline.
2. **Solo creators / small teams** batch-processing spoken-word audio (podcast episodes, course clips, short-form voiceovers) on their own machine.
3. **Open-source maintainers** who want a thin, testable wrapper layer they can extend instead of parsing ffmpeg stderr.

## 3. Competitor analysis

| Project | Link | Size / signal (2026-12-15) | Strengths | Gap `aatk` targets |
| --- | --- | --- | --- | --- |
| FFmpeg / ffprobe | <https://github.com/FFmpeg/FFmpeg> | ≈ 69.5k stars (HTML `stargazerCount`) | Every codec/filter imaginable, battle-tested | Graph syntax is hostile to agents; filter output is prose on stderr; no opinionated operation set |
| pydub | <https://github.com/jiaaro/pydub> | ≈ 9.8k stars | Friendly Python API over ffmpeg | Library only — no CLI, no unified JSON result, no UI |
| bbc/audiowaveform | <https://github.com/bbc/audiowaveform> | ≈ 2.2k stars | Fast waveform extraction, C++ | Waveform-only; no trim/level/silence-split workflow |
| SoX | <https://sourceforge.net/projects/sox/> | SourceForge project; GitHub star count not available | Classic audio Swiss-army-knife CLI | Text-only output; no structured contract; maintenance fragmented (see SoX/sox_ng discussion on the sox-users mailing list) |
| yt-dlp | <https://github.com/yt-dlp/yt-dlp> | ≈ 215.6k stars | Adjacent media CLI category proves demand for scriptable media tools | Downloader, not an audio processing stage |

Differentiation: **operation-level commands + schema'd JSON result + local web UI**, kept deliberately narrow. Encoding quality remains ffmpeg's; `aatk` competes on interface and predictability, not on replacing the encoder.

## 4. Name check

Check date: **2026-12-15**. Methods: PyPI JSON API (`/pypi/<name>/json`), npm registry (`/<name>`), GitHub slug page (`github.com/<name>`). 404 = not taken at that slug; 200 = present.

| Candidate | PyPI | npm | GitHub slug | Verdict |
| --- | --- | --- | --- | --- |
| `audio-agent-toolkit` (directory + dist name) | 404 | 404 | 404 | Free at check time |
| `audio-agent-cli` (secondary CLI/dist candidate) | 404 | 404 | 404 | Free at check time |
| `aaatk` | 404 | 404 | 200 | GitHub slug taken — reject |
| `audkit` | 404 | 200 | — | npm taken — reject |
| `wavekit` | 200 | 200 | — | Taken — reject |
| `audio-agent` | 404 | 404 | 404 | Reserved alternative |
| `audiocli` | 200 | 404 | — | PyPI taken — reject |
| `audiopipe` | — | — | 200 | GitHub taken — reject |
| `audiotk` | 404 | 404 | 200 | GitHub taken — reject |

Caveats: exact-slug checks only; unauthenticated GitHub search was rate-limited, so name similarity and package-description collisions were not exhaustively searched. Re-run these checks before publishing to PyPI/npm/GitHub. Directory name stays fixed as `audio-agent-toolkit` per the project brief.

Final decision (2026-12-15): repository slug is `lewisliu620/audio-agent-toolkit`; no high-conflict same-purpose project was found. Distribution/dist name remains `audio-agent-toolkit`, CLI command `aatk`.

## 5. MVP boundary

### In scope (v0.1, shipped)

- `probe`, `trim`, `concat`, `normalize`, `extract`, `waveform`, `split-silence`.
- Unified `aatk.result/1` JSON contract; non-zero exit + error JSON on failure.
- Python stdlib core; system ffmpeg as the only external tool.
- Single-page local web UI: upload, probe, waveform, drag-select trim, normalize, download.
- Example generator (lavfi sine/silence/video) and pytest end-to-end suite.

### Out of scope (explicit)

- Multitrack editor, timeline, mixing, automation.
- Real-time effects, VST/AU plugin host.
- Bundled encoder/decoder; cloud processing; accounts; telemetry.
- Audio transcription, music generation, voice cloning.

## 6. Technical architecture (v0.1)

```
CLI (argparse)  ──┐
HTTP API (stdlib) ├──► operations.py ──► ff.py (ffmpeg/ffprobe subprocess) ──► system ffmpeg
Web UI (static)  ──┘            └──► contract.py (result/error JSON schema)
```

- `contract.py` — result/error builders, schema version `aatk.result/1`.
- `ff.py` — subprocess wrappers, ffprobe JSON, EBU R128 + volumedetect parsing, raw PCM decode.
- `operations.py` — one function per command; returns plain dict + artifact list.
- `webui.py` — `http.server` handler, minimal multipart parser, temp work dir, download registry.
- `web/` — vanilla HTML/CSS/JS, canvas waveform, no build step.

Dependency rule: no third-party Python package in the v0.1 runtime path. Tests use pytest only.

## 7. Milestones

| Phase | Target | Exit criteria |
| --- | --- | --- |
| Week 1 — v0.1 core (this release) | Seven CLI commands, JSON contract, web UI, e2e tests green | `pytest` passes; every command verified against generated samples |
| Week 2 — agent integration | MCP stdio wrapper; batch manifest (JSON list of jobs → results) | An agent can call every operation over MCP without the CLI |
| Week 3 — packaging & docs | PyPI release, README screenshots/GIF, CLI man-style docs | `pip install audio-agent-toolkit` works on a clean machine |
| Week 4 — Rust spike | Decoder/analyzer prototype in Rust (`symphonia`) benchmarked against Python/ffmpeg path | Decode + waveform peak comparison matches within tolerance |
| Month 2 — desktop prototype | Tauri shell around the Rust core; import, waveform, trim, normalize | Local desktop build on Linux; architecture in `ARCHITECTURE.md` validated |

## 8. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| User has no ffmpeg installed | Commands fail at runtime | `require_ffmpeg` raises a typed `EnvironmentError` with an install hint; README lists the prerequisite |
| Single-pass loudnorm misses target LUFS on dynamic material | Leveling inaccuracy | v0.1 reports before/after measured LUFS; two-pass loudnorm scheduled for v0.2 |
| Scope creep toward a DAW | Unmaintainable, unfocused release | Boundary list in §5 and README; roadmap keeps editor features out of the Python line |
| Name collision after publication | Republish friction | Re-run §4 checks on release day; keep the secondary `audio-agent-cli` candidate |
| ffmpeg filter/stderr format changes | Parsing breaks | Parsers are isolated in `ff.py`; tests cover probe/normalize/silence output shapes |
| No Rust toolchain in the build environment | Desktop rewrite blocked | Rust/Tauri work is documented as plan only; v0.1 ships Python and does not attempt cargo builds |

## 9. Open questions for the maintainer

- Publish name: keep `audio-agent-toolkit` or shorten to `audio-agent-cli` on PyPI?
- v0.2 priority: MCP wrapper first, or two-pass loudness first?
- Windows/macOS packaging: pip wheel only, or standalone binaries later?
