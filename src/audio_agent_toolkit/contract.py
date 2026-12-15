"""Unified machine-readable JSON output contract.

Every CLI subcommand and every HTTP API handler returns a result object shaped
exactly like this, so an AI agent can parse output without scraping text:

Success::

    {
      "schema": "aatk.result/1",
      "ok": true,
      "command": "probe",
      "version": "0.1.0",
      "data": { ... },
      "artifacts": [ {"kind": "audio", "path": "/abs/path/out.wav"} ],
      "warnings": [],
      "elapsed_ms": 42
    }

Failure::

    {
      "schema": "aatk.result/1",
      "ok": false,
      "command": "probe",
      "version": "0.1.0",
      "error": {"type": "InputError", "message": "...", "hint": "..."}
    }
"""

from __future__ import annotations

import json
import time
from typing import Any

from . import __version__

SCHEMA = "aatk.result/1"


class ToolError(Exception):
    """Raised for expected, reportable failures (bad input, missing ffmpeg...)."""

    def __init__(self, error_type: str, message: str, hint: str = ""):
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.hint = hint


def build_ok(
    command: str,
    data: dict[str, Any],
    artifacts: list[dict[str, str]] | None = None,
    warnings: list[str] | None = None,
    started: float | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "ok": True,
        "command": command,
        "version": __version__,
        "data": data,
        "artifacts": artifacts or [],
        "warnings": warnings or [],
    }
    if started is not None:
        result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return result


def build_error(command: str, exc: Exception) -> dict[str, Any]:
    if isinstance(exc, ToolError):
        err: dict[str, str] = {
            "type": exc.error_type,
            "message": exc.message,
        }
        if exc.hint:
            err["hint"] = exc.hint
    else:
        err = {
            "type": "UnexpectedError",
            "message": str(exc) or exc.__class__.__name__,
        }
    return {
        "schema": SCHEMA,
        "ok": False,
        "command": command,
        "version": __version__,
        "error": err,
    }


def dumps(result: dict[str, Any]) -> str:
    return json.dumps(result, ensure_ascii=False, indent=2)
