#!/usr/bin/env python3
"""Live fallback visualizer: numpy 6DOF + FSW (Basilisk or PD) + Three.js HUD."""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from adcs_sim.commands import apply_input
from adcs_sim.constants import DemoConfig
from adcs_sim.hud_copy import keys_help_line
from adcs_sim.mesh import mesh_info
from adcs_sim.simulation import AdcsSimulation
from adcs_sim.telemetry import dump_json
from adcs_sim.textures import find_earth_texture

WEB = Path(__file__).resolve().parent / "web"
ASSETS = ROOT / "assets"


class SimServer:
    def __init__(self, scripted: bool):
        cfg = DemoConfig(
            duration_s=1e9,
            scripted_tumble_s=48.0 if scripted else None,
        )
        self.sim = AdcsSimulation(cfg)
        self.lock = threading.Lock()
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self) -> None:
        target = self.sim.dt
        while self.running:
            t0 = time.perf_counter()
            with self.lock:
                self.sim.step()
            dt = time.perf_counter() - t0
            if dt < target:
                time.sleep(target - dt)

    def start(self) -> None:
        self.thread.start()

    def snapshot(self) -> dict:
        from dataclasses import asdict

        with self.lock:
            fr = self.sim.snapshot()
            payload = asdict(fr)
            payload["engine_label"] = self.sim.engine_label
            payload["held"] = self.sim.user.held.tolist()
        return payload

    def handle_input(self, data: dict) -> None:
        with self.lock:
            apply_input(self.sim, data)


class Handler(SimpleHTTPRequestHandler):
    sim: SimServer

    def __init__(self, *args, sim: SimServer, **kwargs):
        self.sim = sim
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, format: str, *args, **kwargs) -> None:
        if self.path.startswith("/api/"):
            return
        super().log_message(format, *args)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path.startswith("/api/mesh"):
            info = mesh_info(ROOT)
            payload = {"url": None, "suffix": None, "name": None}
            if info is not None:
                payload = {
                    "url": info.url,
                    "suffix": info.suffix,
                    "name": info.path.name,
                    "web_ok": info.web_ok,
                }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/state"):
            body = json.dumps(self.sim.snapshot()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/assets/"):
            rel = self.path[len("/assets/") :].split("?")[0]
            if rel == "textures/earth.jpg":
                # Stable URL: serves the sharpest Earth texture available.
                found = find_earth_texture(ROOT)
                if found is None:
                    self.send_error(404)
                    return
                fp = found.resolve()
            else:
                fp = (ASSETS / rel).resolve()
            if ASSETS.resolve() not in fp.parents and fp != ASSETS.resolve():
                self.send_error(404)
                return
            if not fp.is_file():
                self.send_error(404)
                return
            data = fp.read_bytes()
            suffix = fp.suffix.lower()
            ctype = (
                "image/jpeg"
                if suffix in {".jpg", ".jpeg"}
                else "image/png"
                if suffix == ".png"
                else "application/octet-stream"
            )
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

    def do_POST(self) -> None:
        if not self.path.startswith("/api/input"):
            self.send_error(404)
            return
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) if n else b"{}"
        try:
            data = json.loads(raw.decode() or "{}")
        except json.JSONDecodeError:
            data = {}
        self.sim.handle_input(data)
        body = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8060)
    p.add_argument("--no-scripted-tumble", action="store_true")
    args = p.parse_args()

    sim = SimServer(scripted=not args.no_scripted_tumble)
    sim.start()
    print(f"[adcs] FSW: {sim.sim.engine_label}")
    print(f"[adcs] Abrir http://{args.host}:{args.port}/")
    print(f"[adcs] {keys_help_line()}")
    httpd = ThreadingHTTPServer((args.host, args.port), partial(Handler, sim=sim))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[adcs] stop")
    finally:
        sim.running = False
        httpd.server_close()
        try:
            dump_json(
                [sim.sim.snapshot()],
                ROOT / "output" / "last_frame.json",
                {"engine": sim.sim.engine_name},
            )
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
