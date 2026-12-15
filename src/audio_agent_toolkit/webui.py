"""Minimal local Web UI on the Python standard library.

No FastAPI, no Node build step. The server exposes the same operations as the
CLI over a tiny JSON HTTP API, plus a single-page interface in `web/`.

Run: ``python -m audio_agent_toolkit serve --host 127.0.0.1 --port 8000``
"""

from __future__ import annotations

import json
import mimetypes
import tempfile
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import operations
from .contract import ToolError, build_error, build_ok, dumps

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = REPO_ROOT / "web"
WORK_DIR = Path(tempfile.mkdtemp(prefix="aatk-work-"))
REGISTRY: dict[str, Path] = {}  # download id -> artifact path

STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/app.js": "app.js",
    "/app.css": "app.css",
}


# --------------------------------------------------------------------------- #
# multipart parsing (stdlib only)
# --------------------------------------------------------------------------- #

def _parse_multipart(body: bytes, boundary: str) -> dict[str, dict[str, Any]]:
    """Return ``{name: {"filename": str|None, "data": bytes}}``."""
    delimiter = b"--" + boundary.encode()
    parts = body.split(delimiter)
    out: dict[str, dict[str, Any]] = {}
    for part in parts:
        part = part.strip(b"\r\n")
        if not part or part == b"--":
            continue
        header_block, _, content = part.partition(b"\r\n\r\n")
        headers = header_block.decode(errors="replace")
        disp = next((h for h in headers.split("\r\n")
                     if h.lower().startswith("content-disposition")), "")
        if not disp:
            continue
        name = _header_param(disp, "name")
        filename = _header_param(disp, "filename")
        if name:
            out[name] = {"filename": filename, "data": content}
    return out


def _header_param(header: str, key: str) -> str | None:
    for token in header.split(";"):
        token = token.strip()
        if token.lower().startswith(f"{key}="):
            return token.split("=", 1)[1].strip('"')
    return None


def _save_upload(part: dict[str, Any]) -> Path:
    data = part["data"]
    filename = part.get("filename") or "upload.bin"
    ext = Path(filename).suffix.lower() or ".bin"
    dest = WORK_DIR / f"{uuid.uuid4().hex}{ext}"
    dest.write_bytes(data)
    return dest


def _register_download(path: Path) -> str:
    artifact_id = uuid.uuid4().hex
    REGISTRY[artifact_id] = path
    return artifact_id


# --------------------------------------------------------------------------- #
# request handler
# --------------------------------------------------------------------------- #

class Handler(BaseHTTPRequestHandler):
    server_version = "aatk-webui/0.1"

    # -- helpers ------------------------------------------------------------ #

    def _send_json(self, result: dict[str, Any], status: int = 200) -> None:
        payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _send_static(self, rel: str) -> None:
        file_path = (WEB_DIR / rel).resolve()
        if not str(file_path).startswith(str(WEB_DIR.resolve())) or not file_path.exists():
            self.send_error(404, "Not found")
            return
        body = file_path.read_bytes()
        ctype = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _form_parts(self) -> dict[str, dict[str, Any]]:
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype:
            raise ToolError("InputError", "Expected multipart/form-data upload.")
        boundary = _header_param(ctype, "boundary")
        if not boundary:
            raise ToolError("InputError", "Multipart boundary missing.")
        return _parse_multipart(self._read_body(), boundary)

    def _artifact_response(self, result_data: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
        artifacts = result_data.pop("artifacts", [])
        enriched = list(artifacts)
        for art in enriched:
            path = Path(art["path"])
            if path.exists():
                art["download_url"] = f"/api/download/{_register_download(path)}"
        return result_data, enriched

    # -- routes ------------------------------------------------------------- #

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in STATIC_FILES:
            self._send_static(STATIC_FILES[path])
            return
        if path.startswith("/api/download/"):
            artifact_id = path.rsplit("/", 1)[-1]
            target = REGISTRY.get(artifact_id)
            if target is None or not target.exists():
                self._send_json(build_error("download", ToolError("NotFound", "Artifact not found.")), 404)
                return
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav" if target.suffix == ".wav"
                             else "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404, "Not found")

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        started = time.perf_counter()
        try:
            parts = self._form_parts()
            upload = _save_upload(parts["file"]) if "file" in parts else None
            form = {k: v["data"].decode(errors="replace").strip()
                    for k, v in parts.items() if v["filename"] is None}

            if path == "/api/probe":
                data = operations.probe(str(upload))
                result = build_ok("probe", data, started=started)
            elif path == "/api/waveform":
                buckets = int(form.get("buckets") or 120)
                data = operations.waveform(str(upload), buckets)
                result = build_ok("waveform", data, started=started)
            elif path == "/api/trim":
                start = float(form["start"])
                end = float(form.get("end") or 0) or None
                data = operations.trim(str(upload), start, end, None)
                data, artifacts = self._artifact_response(data)
                result = build_ok("trim", data, artifacts=artifacts, started=started)
            elif path == "/api/normalize":
                target = float(form.get("target_lufs") or -16.0)
                data = operations.normalize(str(upload), target)
                data, artifacts = self._artifact_response(data)
                result = build_ok("normalize", data, artifacts=artifacts, started=started)
            elif path == "/api/extract":
                data = operations.extract_audio(str(upload), None)
                data, artifacts = self._artifact_response(data)
                result = build_ok("extract", data, artifacts=artifacts, started=started)
            else:
                raise ToolError("NotFound", f"Unknown endpoint: {path}")
            self._send_json(result, 200)
        except Exception as exc:  # noqa: BLE001
            self._send_json(build_error(path.lstrip("/") or "request", exc), 400)

    def log_message(self, fmt: str, *args: Any) -> None:
        # Keep stdout clean; access logs go to stderr only.
        import sys
        sys.stderr.write("[webui] %s\n" % (fmt % args))


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"aatk Web UI: http://{host}:{port}/  (work dir: {WORK_DIR})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
