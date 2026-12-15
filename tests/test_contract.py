"""Unit tests for the unified JSON contract."""

from audio_agent_toolkit import __version__
from audio_agent_toolkit.contract import ToolError, build_error, build_ok


def test_build_ok_shape() -> None:
    result = build_ok("probe", {"answer": 42}, artifacts=[{"kind": "audio", "path": "/x.wav"}])
    assert result["schema"] == "aatk.result/1"
    assert result["ok"] is True
    assert result["command"] == "probe"
    assert result["version"] == __version__
    assert result["data"] == {"answer": 42}
    assert result["artifacts"][0]["path"] == "/x.wav"
    assert result["warnings"] == []
    assert "elapsed_ms" not in result  # omitted when no start time supplied


def test_build_ok_records_elapsed_when_started() -> None:
    import time
    result = build_ok("trim", {}, started=time.perf_counter())
    assert isinstance(result["elapsed_ms"], float)
    assert result["elapsed_ms"] >= 0


def test_build_error_preserves_typed_tool_error() -> None:
    exc = ToolError("InputError", "bad file", "check the path")
    result = build_error("probe", exc)
    assert result["ok"] is False
    assert result["error"]["type"] == "InputError"
    assert result["error"]["message"] == "bad file"
    assert result["error"]["hint"] == "check the path"


def test_build_error_unexpected_type() -> None:
    result = build_error("probe", RuntimeError("boom"))
    assert result["ok"] is False
    assert result["error"]["type"] == "UnexpectedError"
    assert result["error"]["message"] == "boom"
