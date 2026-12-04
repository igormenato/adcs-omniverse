#!/usr/bin/env python3
"""Capture projector stills + a short mp4 of the WebGL fallback (DISPLAY required)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

OUT = Path(os.environ.get("ADCS_MEDIA_DIR", str(ROOT / "output" / "media")))
STORE = Path("/cursor/stores/self/media/cubesat-adcs")


def run(cmd, **kw):
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=True, **kw)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True)

    run([sys.executable, str(ROOT / "fallback" / "record_demo.py"), "--out", str(ROOT / "output")])
    for name in ("telemetry_overview.png", "telemetry.json", "telemetry.csv"):
        src = ROOT / "output" / name
        if src.is_file():
            shutil.copy2(src, OUT / name)
            shutil.copy2(src, STORE / name)

    port = "8060"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    server = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "fallback" / "serve.py"),
            "--host",
            "127.0.0.1",
            "--port",
            port,
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(2.0)
        chrome = (
            shutil.which("google-chrome")
            or shutil.which("google-chrome-stable")
            or shutil.which("chromium")
        )
        if not chrome:
            print("chrome not found; keeping plots only")
            return 0
        profile = OUT / "chrome-profile"
        profile.mkdir(exist_ok=True)
        chrome_cmd = [
            chrome,
            "--no-first-run",
            "--disable-gpu-sandbox",
            f"--user-data-dir={profile}",
            "--window-size=1600,900",
            "--window-position=40,40",
            f"http://127.0.0.1:{port}/",
        ]
        proc = subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(6.0)
        display = os.environ.get("DISPLAY", ":1")
        # stills
        for tag in ("detumble", "hud", "tumble"):
            png = STORE / f"scene_{tag}.png"
            if shutil.which("import"):
                subprocess.run(["import", "-window", "root", str(png)], check=False)
            elif shutil.which("gnome-screenshot"):
                subprocess.run(["gnome-screenshot", "-f", str(png)], check=False)
            else:
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-f",
                        "x11grab",
                        "-video_size",
                        "1600x900",
                        "-i",
                        f"{display}.0+40,40",
                        "-frames:v",
                        "1",
                        str(png),
                    ],
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            if png.is_file():
                shutil.copy2(png, OUT / png.name)
                print("screenshot", png)
            time.sleep(2.5)
        mp4 = STORE / "adcs_demo.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "x11grab",
                "-video_size",
                "1600x900",
                "-framerate",
                "30",
                "-i",
                f"{display}.0+40,40",
                "-t",
                "18",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "23",
                str(mp4),
            ],
            check=False,
        )
        if mp4.is_file():
            shutil.copy2(mp4, OUT / mp4.name)
            print("video", mp4)
        proc.terminate()
    finally:
        server.terminate()
        try:
            server.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
