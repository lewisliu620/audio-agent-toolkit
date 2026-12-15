"""Capture real screenshots of the local web UI with Playwright + system Chromium.

Flow:
1. Generate sample audio if missing.
2. Start `aatk serve` on a temporary port.
3. Drive the real page: upload a sample, wait for probe + waveform, drag a
   selection on the canvas, trigger trim, wait for the result card.
4. Screenshot desktop (1440x900) and mobile (390x844) viewports.
5. Shut the server down.

Outputs:
- ``docs/assets/ui-desktop.png``
- ``docs/assets/ui-mobile.png``

The browser is the system Chromium at ``/usr/local/bin/chromium``. If it cannot
launch, this script raises instead of falling back to a rendered mock — the
committed screenshots must be real page captures.

Re-run: ``python3 scripts/capture_ui.py`` (or ``make capture``).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SAMPLES = ROOT / "examples" / "samples"
ASSETS = ROOT / "docs" / "assets"
CHROMIUM = "/usr/local/bin/chromium"
PORT = 8137

VIEWPORTS = {
    "ui-desktop.png": {"width": 1440, "height": 900},
    "ui-mobile.png": {"width": 390, "height": 844},
}


def ensure_samples() -> Path:
    sample = SAMPLES / "mixed_6s.wav"
    if not sample.exists():
        subprocess.run(
            [sys.executable, str(ROOT / "examples" / "generate_examples.py")],
            check=True, cwd=ROOT, capture_output=True, text=True,
        )
    return sample


def start_server() -> subprocess.Popen:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC)
    proc = subprocess.Popen(
        [sys.executable, "-m", "audio_agent_toolkit", "serve",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    base = f"http://127.0.0.1:{PORT}/"
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base, timeout=2) as resp:
                if resp.status == 200:
                    return proc
        except OSError:
            pass
        if proc.poll() is not None:
            raise RuntimeError(f"server exited early:\n{proc.stderr.read()}")
        time.sleep(0.4)
    raise RuntimeError("server did not become ready in time")


def drive_page(page, sample: Path, tag: str = "") -> None:
    page.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
    page.set_input_files("#file-input", str(sample))

    # probe table + waveform rendered after upload
    page.wait_for_selector("#meta-card:not([hidden])", timeout=15000)
    page.wait_for_selector("#wave-card:not([hidden])", timeout=15000)
    print(f"[{tag}] probe + waveform rendered")
    page.wait_for_function(
        "document.getElementById('wave') && "
        "document.getElementById('wave').getContext('2d') !== null",
        timeout=15000,
    )

    # drag a selection across the waveform canvas (scroll into view first: on
    # narrow viewports the canvas can sit below the fold and miss mouse events)
    canvas = page.locator("#wave")
    canvas.scroll_into_view_if_needed()
    box = canvas.bounding_box()
    y_mid = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] * 0.25, y_mid)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.65, y_mid, steps=8)
    page.mouse.up()

    # run trim on the selection, wait for the result card + download link
    page.click("#btn-trim")
    page.wait_for_selector("#result-card:not([hidden])", timeout=15000)
    page.wait_for_selector("#result-card a", timeout=15000)
    page.locator("#result-card").scroll_into_view_if_needed()
    print(f"[{tag}] trim result ready")


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    sample = ensure_samples()
    server = start_server()

    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                executable_path=CHROMIUM,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            try:
                for filename, viewport in VIEWPORTS.items():
                    context = browser.new_context(
                        viewport=viewport, device_scale_factor=1,
                    )
                    page = context.new_page()
                    drive_page(page, sample, filename)
                    page.screenshot(path=str(ASSETS / filename), full_page=False)
                    print(f"wrote {ASSETS / filename} ({viewport['width']}x{viewport['height']})")
                    context.close()
            finally:
                browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
