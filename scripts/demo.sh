#!/usr/bin/env bash
# One-click reproducible demo: generate samples, run core CLI commands, then
# boot the local web server and run an HTTP smoke test against the real API.
#
# Usage: bash scripts/demo.sh
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"
PYTHON="${PYTHON:-python3}"
PORT="${PORT:-8143}"
WORK="$(mktemp -d -t aatk-demo-XXXXXX)"
trap 'kill "${SERVER_PID:-}" 2>/dev/null || true; rm -rf "$WORK"' EXIT

echo "==> 1. Generate sample audio/video with ffmpeg lavfi"
"$PYTHON" examples/generate_examples.py

echo "==> 2. CLI: probe"
"$PYTHON" -m audio_agent_toolkit probe examples/samples/sine_2s.wav

echo "==> 3. CLI: waveform"
"$PYTHON" -m audio_agent_toolkit waveform examples/samples/sine_2s.wav --buckets 12

echo "==> 4. CLI: trim"
"$PYTHON" -m audio_agent_toolkit trim examples/samples/mixed_6s.wav \
  --start 1.0 --end 3.0 --out "$WORK/trim.wav"

echo "==> 5. CLI: normalize"
"$PYTHON" -m audio_agent_toolkit normalize examples/samples/sine_2s.wav \
  --out "$WORK/normalize.wav"

echo "==> 6. CLI: split-silence"
"$PYTHON" -m audio_agent_toolkit split-silence examples/samples/mixed_6s.wav \
  --out-dir "$WORK/splits"

echo "==> 7. Boot web UI on http://127.0.0.1:${PORT}"
"$PYTHON" -m audio_agent_toolkit serve --host 127.0.0.1 --port "$PORT" &
SERVER_PID=$!

ready=0
for _ in $(seq 1 20); do
  if curl -sf "http://127.0.0.1:${PORT}/" >/dev/null; then ready=1; break; fi
  sleep 0.5
done
if [ "$ready" -ne 1 ]; then
  echo "web server did not start" >&2
  exit 1
fi

echo "==> 8. HTTP smoke: static assets + probe API"
curl -sf "http://127.0.0.1:${PORT}/app.js" >/dev/null
curl -sf -F "file=@examples/samples/sine_2s.wav" \
  "http://127.0.0.1:${PORT}/api/probe" | "$PYTHON" -c "
import json, sys
r = json.load(sys.stdin)
assert r['ok'] is True, r
print('probe ok:', r['data']['audio']['codec_name'],
      r['data']['audio']['duration_s'], 's')
"

echo "==> demo OK"
