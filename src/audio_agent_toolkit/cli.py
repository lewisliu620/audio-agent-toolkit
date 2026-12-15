"""Command-line interface.

Every subcommand prints one unified JSON object to stdout and exits 0 on success,
1 on failure. No human-facing log lines are mixed into stdout; diagnostics go to
stderr.
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Sequence

from . import __version__, operations
from .contract import ToolError, build_error, build_ok, dumps


def _add_input(p: argparse.ArgumentParser, flag: str, help_text: str) -> None:
    p.add_argument(flag, metavar="FILE", help=help_text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aatk",
        description="agent-native local audio processing toolkit (v0.1, ffmpeg-backed)",
    )
    parser.add_argument("--version", action="version", version=f"aatk {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_probe = sub.add_parser("probe", help="inspect codec, duration and loudness")
    p_probe.add_argument("file")

    p_trim = sub.add_parser("trim", help="cut a time range out of an audio file")
    p_trim.add_argument("file")
    p_trim.add_argument("--start", type=float, required=True, help="start seconds")
    p_trim.add_argument("--end", type=float, default=None, help="end seconds (omit to keep tail)")
    p_trim.add_argument("--out", default=None)
    p_trim.add_argument("--copy", action="store_true", help="stream copy instead of re-encode")

    p_concat = sub.add_parser("concat", help="concatenate two or more audio files")
    p_concat.add_argument("files", nargs="+")
    p_concat.add_argument("--out", default=None)

    p_norm = sub.add_parser("normalize", help="EBU R128 loudness normalization")
    p_norm.add_argument("file")
    p_norm.add_argument("--target-lufs", type=float, default=-16.0)
    p_norm.add_argument("--true-peak", type=float, default=-1.5)
    p_norm.add_argument("--out", default=None)

    p_extract = sub.add_parser("extract", help="extract the audio track from a video file")
    p_extract.add_argument("file")
    p_extract.add_argument("--out", default=None)

    p_wave = sub.add_parser("waveform", help="peak-bucket waveform as JSON")
    p_wave.add_argument("file")
    p_wave.add_argument("--buckets", type=int, default=120)
    p_wave.add_argument("--out", default=None, help="write waveform JSON to this path")

    p_split = sub.add_parser("split-silence", help="split on detected silence gaps")
    p_split.add_argument("file")
    p_split.add_argument("--threshold-db", type=float, default=-40.0)
    p_split.add_argument("--min-silence", type=float, default=0.5)
    p_split.add_argument("--out-dir", default=None)

    p_serve = sub.add_parser("serve", help="start the local single-page Web UI")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    started = time.perf_counter()
    command = args.command

    try:
        if command == "probe":
            data = operations.probe(args.file)
            result = build_ok(command, data, started=started)
        elif command == "trim":
            data = operations.trim(args.file, args.start, args.end, args.out, args.copy)
            result = build_ok(command, {k: v for k, v in data.items() if k != "artifacts"},
                              artifacts=data.get("artifacts"), started=started)
        elif command == "concat":
            data = operations.concat(args.files, args.out)
            result = build_ok(command, {k: v for k, v in data.items() if k != "artifacts"},
                              artifacts=data.get("artifacts"), started=started)
        elif command == "normalize":
            data = operations.normalize(args.file, args.target_lufs, args.true_peak, args.out)
            result = build_ok(command, {k: v for k, v in data.items() if k != "artifacts"},
                              artifacts=data.get("artifacts"), started=started)
        elif command == "extract":
            data = operations.extract_audio(args.file, args.out)
            result = build_ok(command, {k: v for k, v in data.items() if k != "artifacts"},
                              artifacts=data.get("artifacts"), started=started)
        elif command == "waveform":
            data = operations.waveform(args.file, args.buckets, args.out)
            artifacts = data.pop("artifacts", [])
            result = build_ok(command, data, artifacts=artifacts, started=started)
        elif command == "split-silence":
            data = operations.split_silence(args.file, args.threshold_db,
                                             args.min_silence, args.out_dir)
            result = build_ok(command, {k: v for k, v in data.items() if k != "artifacts"},
                              artifacts=data.get("artifacts"), started=started)
        elif command == "serve":
            from . import webui
            webui.serve(host=args.host, port=args.port)
            return 0
        else:  # pragma: no cover - argparse guards this
            raise ToolError("UnknownCommand", f"Unknown command: {command}")
    except Exception as exc:  # noqa: BLE001 - reported through JSON contract
        result = build_error(command, exc)
        print(dumps(result), file=sys.stdout)
        return 1

    print(dumps(result))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
