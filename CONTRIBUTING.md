# Contributing to audio-agent-toolkit (`aatk`)

Thanks for looking. This project keeps a deliberately small dependency surface:
Python standard library at runtime, system ffmpeg for codecs, pytest for tests.

## Development setup

```bash
# Prerequisites: Python >= 3.10, ffmpeg + ffprobe on PATH
pip install -e .
make test
```

Useful scripts:

```bash
make samples   # generate ffmpeg lavfi sample files into examples/samples/
make demo      # run scripts/demo.sh: CLI commands + web HTTP smoke
make capture   # regenerate web UI screenshots with Playwright + system Chromium
```

## What to work on

Good first areas: additional format output options, better error messages,
more test vectors, docs, or the v0.2 backlog listed in `docs/PLAN.md`
(MCP stdio wrapper, two-pass loudness, batch manifest, waveform PNG).

## Rules

1. **Keep the contract.** Every new command or HTTP endpoint returns the
   `aatk.result/1` JSON shape (`ok`, `data`, `artifacts`, `warnings`,
   `elapsed_ms`, typed `error`). Do not print human prose to stdout.
2. **Tests first for behavior changes.** Add or update an end-to-end test under
   `tests/`; assert output files exist and duration/loudness/segment expectations.
3. **Dependency bar.** Prefer the standard library. If a third-party package is
   truly needed, justify it in the PR and declare it in `pyproject.toml`.
4. **Stay in scope.** v0.1 is a local processing toolkit. Multitrack editing,
   real-time effects, and plugin hosting are explicit non-goals; see
   `docs/ARCHITECTURE.md`. Planed future work must be labeled as planned, not
   described as shipped.
5. **No fabricated claims.** Do not add star counts, user numbers, or benchmark
   figures that have not been measured on your machine; mark estimates as such.

## Pull request checklist

- `make test` passes locally.
- New behavior has a test; new CLI flag/endpoint is documented in the README.
- Commit messages explain the why; reference an issue if one exists.
- Keep changes focused; separate refactors from feature work.

## Reporting issues

Use the bug report template for crashes and wrong output, including the command,
the file (or a generated sample), ffmpeg version, and OS. Feature requests go
through the feature request template with the use case and the expected JSON result.
