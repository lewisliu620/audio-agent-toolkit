"""End-to-end tests for the stdlib web HTTP API against a real ephemeral server."""

from __future__ import annotations

import json
import subprocess
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from audio_agent_toolkit.webui import Handler


@pytest.fixture(scope="module")
def httpd():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def _ffmpeg(out: Path, *args: str) -> None:
    proc = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-nostats", *args, str(out)],
        capture_output=True, text=True, check=False,
    )
    assert proc.returncode == 0, proc.stderr[-600:]


def make_sine(out: Path, duration: float) -> None:
    _ffmpeg(out, "-f", "lavfi",
            "-i", f"sine=frequency=440:duration={duration}:sample_rate=44100",
            "-c:a", "pcm_s16le")


def make_video(out: Path, duration: float = 1.0) -> None:
    _ffmpeg(out,
            "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=320x240:rate=15",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}:sample_rate=44100",
            "-c:v", "libx264", "-c:a", "aac", "-shortest")


def _multipart(fields: dict[str, str], files: dict[str, tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = "----aatktestboundary"
    body = b""
    for name, value in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n"
                 f"{value}\r\n").encode()
    for name, (filename, data) in files.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; "
                 f"filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode()
        body += data + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"


def _request(httpd: ThreadingHTTPServer, method: str, path: str,
             body: bytes | None = None, ctype: str | None = None):
    req = urllib.request.Request(
        f"http://127.0.0.1:{httpd.server_address[1]}{path}",
        data=body, method=method,
        headers={"Content-Type": ctype} if ctype else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def test_static_index_and_js(httpd: ThreadingHTTPServer) -> None:
    status, html = _request(httpd, "GET", "/")
    assert status == 200
    assert b"aatk" in html
    status_js, js = _request(httpd, "GET", "/app.js")
    assert status_js == 200
    assert b"waveform" in js


def test_api_probe(httpd: ThreadingHTTPServer, tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 1.0)
    body, ctype = _multipart({}, {"file": ("sine.wav", src.read_bytes())})
    status, raw = _request(httpd, "POST", "/api/probe", body, ctype)
    assert status == 200
    result = json.loads(raw)
    assert result["ok"] is True
    assert result["data"]["audio"]["codec_name"] == "pcm_s16le"


def test_api_waveform(httpd: ThreadingHTTPServer, tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 1.0)
    body, ctype = _multipart({"buckets": "12"}, {"file": ("sine.wav", src.read_bytes())})
    status, raw = _request(httpd, "POST", "/api/waveform", body, ctype)
    result = json.loads(raw)
    assert status == 200 and result["ok"] is True
    assert result["data"]["buckets_n"] == 12
    assert all(0.0 <= p <= 1.0 for p in result["data"]["peaks"])


def test_api_trim_and_download(httpd: ThreadingHTTPServer, tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 2.0)
    body, ctype = _multipart({"start": "0.5", "end": "1.5"},
                              {"file": ("sine.wav", src.read_bytes())})
    status, raw = _request(httpd, "POST", "/api/trim", body, ctype)
    result = json.loads(raw)
    assert status == 200 and result["ok"] is True
    artifact = result["artifacts"][0]
    assert artifact["download_url"].startswith("/api/download/")

    dl_status, dl_bytes = _request(httpd, "GET", artifact["download_url"])
    assert dl_status == 200
    assert len(dl_bytes) > 1000


def test_api_normalize(httpd: ThreadingHTTPServer, tmp_path: Path) -> None:
    src = tmp_path / "sine.wav"
    make_sine(src, 1.0)
    body, ctype = _multipart({"target_lufs": "-16"},
                              {"file": ("sine.wav", src.read_bytes())})
    status, raw = _request(httpd, "POST", "/api/normalize", body, ctype)
    result = json.loads(raw)
    assert status == 200 and result["ok"] is True
    after = result["data"]["after"]["integrated_lufs"]
    assert after is not None and abs(after - (-16.0)) <= 3.0


def test_api_extract(httpd: ThreadingHTTPServer, tmp_path: Path) -> None:
    video = tmp_path / "clip.mp4"
    make_video(video, 1.0)
    body, ctype = _multipart({}, {"file": ("clip.mp4", video.read_bytes())})
    status, raw = _request(httpd, "POST", "/api/extract", body, ctype)
    result = json.loads(raw)
    assert status == 200 and result["ok"] is True
    assert result["data"]["source_has_video"] is True


def test_api_unknown_endpoint_reports_contract_error(httpd: ThreadingHTTPServer) -> None:
    body, ctype = _multipart({}, {})
    status, raw = _request(httpd, "POST", "/api/nope", body, ctype)
    assert status == 400
    result = json.loads(raw)
    assert result["ok"] is False
    assert result["error"]["type"] == "NotFound"


def test_download_unknown_artifact_404(httpd: ThreadingHTTPServer) -> None:
    status, _ = _request(httpd, "GET", "/api/download/doesnotexist")
    assert status == 404
