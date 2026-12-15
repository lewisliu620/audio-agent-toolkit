# 30-day launch calendar

`T` = public GitHub release day (repository not created yet; dates start at T).
No growth targets are assumed in this plan; the goal is a tidy, responsive first
month and a verified v0.2 backlog.

## Week 1 — Launch

| Day | Activity | Notes |
| --- | --- | --- |
| T-1 | Final checks: `pytest` green, README links verified, LICENSE present, name check re-run | Confirm ffmpeg prerequisite works on a clean checkout |
| T-0 | Integrator creates public repo `lewisliu620/audio-agent-toolkit`, pushes v0.1 tag/commit; publish Show HN (`launch/show-hn.md`), X thread (`launch/x-thread.md`), CN post (`launch/cn-post.md`) | Confirm star/CI badges render on the live repo before posting |
| T+1 | Reply to every HN / X / CN comment; log recurring questions as issues | No paid promotion; keep replies factual, no fabricated traction |
| T+2 | Triage incoming issues: label bug / question / feature; reproduce each locally | Close duplicates with a pointer to the relevant command |
| T+3 | Submit awesome lists batch 1: #1 FFmpeg list, #3 Awesome Python (`launch/awesome-targets.md`) | One PR per list; follow each list's format rules |
| T+5 | Submit batch 2: #4 CLI apps, #5 AI agents, #6 selfhosted | Only describe shipped v0.1 scope |
| T+7 | Week-1 retro: which questions repeat most; README gaps; missing examples | Update README/docs from real feedback |

## Week 2 — Stabilize

| Day | Activity | Notes |
| --- | --- | --- |
| T+8 | Record web UI demo GIF into `docs/assets/`; link from README | 20–30 s: upload → waveform → select → trim → download |
| T+10 | Fix README typos, install instructions, platform notes (Linux/macOS/Windows) | Verify each install command actually runs |
| T+12 | Patch release if any bug confirmed; changelog entry | Keep `aatk.result/1` contract unchanged |
| T+14 | v0.2 backlog review: MCP stdio wrapper, two-pass loudnorm, batch manifest, waveform PNG | Prioritize by real issue votes, not assumptions |

## Week 3 — Deepen content

| Day | Activity | Notes |
| --- | --- | --- |
| T+15 | Write a short "how an agent calls aatk" example: shell snippet parsing the JSON contract | Add to `examples/` or docs |
| T+17 | Publish a comparison/notes post: what v0.1 deliberately does not do (no DAW) | Links to `docs/ARCHITECTURE.md` roadmap |
| T+20 | Reply to dormant awesome-list PRs; address requested changes | Keep entries honest about scope |
| T+21 | Check dependency health: ffmpeg version matrix, Python ≥ 3.10 support notes | Document any encoder-specific behavior |

## Week 4 — Iterate

| Day | Activity | Notes |
| --- | --- | --- |
| T+22 | Start v0.2 spike: chosen first item from T+14 backlog | Keep tests in the same e2e style |
| T+25 | Community cleanup: good first issues, contributing guide refinement | |
| T+27 | Re-check name availability on PyPI/npm before any package publish | Record results in `docs/PLAN.md` |
| T+30 | Month-end review: open/closed issues, most-used commands, v0.2 scope freeze | Decide v0.2 release contents; archive launch drafts |

## Standing rules for the month

- Every issue reply references the actual command and contract shape.
- Do not claim star counts, user numbers, or benchmark results that have not been measured.
- Roadmap items (Rust/Tauri) stay labeled as plan; do not describe them as shipped.
- Awesome-list submissions wait until the repo is public and the README is complete.
