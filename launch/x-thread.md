# X (Twitter) launch thread — 7 posts

Post order: 1 hook + positioning, 2 what's in v0.1, 3 JSON contract, 4 web UI,
5 honest scope, 6 tests/architecture note, 7 call for feedback.

---

**1/7**

Released v0.1 of `aatk` (audio-agent-toolkit): a local audio processing CLI built for AI agents.

Seven everyday operations — probe, trim, concat, normalize, extract, waveform, split-silence — each returning one stable JSON result instead of ffmpeg stderr prose.

Offline, stdlib Python + your system ffmpeg.

**2/7**

What the commands give you:

• probe: codec, duration, channels, LUFS, mean/max volume
• trim: sample-accurate range cut
• concat: join N files
• normalize: loudnorm to a target LUFS
• extract: audio track from video
• waveform: peak-bucket JSON
• split-silence: non-silent segments as files

**3/7**

Every command returns the same `aatk.result/1` shape:

```json
{
  "ok": true,
  "command": "probe",
  "data": { ... },
  "artifacts": [],
  "warnings": [],
  "elapsed_ms": 89.7
}
```

Failure exits 1 with a typed error object. Agents branch on `ok` — no regex over logs.

**4/7**

There's also a minimal local web UI: upload a file, inspect loudness, view the waveform, drag to select a range, trim or normalize, download.

Vanilla HTML/JS on a Python stdlib HTTP server. No build step, no account, nothing leaves your machine.

**5/7**

Scope check, because I'd rather say this up front:

aatk v0.1 is a processing toolkit, not a DAW. No multitrack timeline, no real-time effects, no plugin host.

Encoding is delegated to system ffmpeg — we compete on a clean predictable interface, not on replacing the encoder.

**6/7**

Tests generate their own sine/silence/video samples with ffmpeg lavfi, then check output duration, loudness, bucket count, and segment splits end to end.

The planned Rust + Tauri desktop rewrite is documented as architecture only — none of it is shipped in this release.

**7/7**

Looking for feedback:

1. Would your agent pipeline consume this as a CLI JSON contract first, or do you want an MCP stdio bridge day one?
2. Single-pass loudnorm vs two-pass for v0.1?

Repo: github.com/lewisliu620/audio-agent-toolkit — PRs welcome.
