"""Class HUD copy + Mais toggle + professor video stitcher (no Isaac)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from PIL import Image

from adcs_sim.commands import apply_input, handle_key
from adcs_sim.constants import DemoConfig
from adcs_sim.hud_copy import KEYS_HELP_CLASS, KEYS_HELP_MORE, keys_help_line
from adcs_sim.simulation import AdcsSimulation
from adcs_sim.video import stitch_png_sequence
from isaac.run_adcs_demo import parse_args


def _sim() -> AdcsSimulation:
    return AdcsSimulation(DemoConfig(sensor_noise=False, scripted_tumble_s=None, seed=1))


def test_class_keys_hide_extras():
    class_keys = " ".join(k for k, _ in KEYS_HELP_CLASS)
    more_keys = " ".join(k for k, _ in KEYS_HELP_MORE)
    assert "D S A" in class_keys
    assert "1–3" in class_keys
    assert "M" in class_keys
    assert "1–6" not in class_keys
    assert "H R N" not in class_keys
    assert "[" not in class_keys
    assert "1–6" in more_keys
    assert "H R N A" in more_keys
    assert "1–3" in keys_help_line()
    assert "1–6" in keys_help_line(more=True)


def test_mais_command_is_ui_only():
    sim = _sim()
    t0 = sim.t
    mode = sim.mode
    r = handle_key(sim, "m", True)
    assert r.note == "mais"
    assert r.camera is None
    assert sim.mode is mode
    assert abs(sim.t - t0) < 1e-12
    r2 = apply_input(sim, {"type": "mais"})
    assert r2.note == "mais"
    assert sim.mode is mode


def test_class_keys_still_drive_sim():
    sim = _sim()
    handle_key(sim, "s", True)
    assert sim.mode.value == "SUN_POINT"
    handle_key(sim, "a", True)
    assert sim.mode_source.value == "auto"
    handle_key(sim, "1", True)
    assert sim.user.active()
    handle_key(sim, "1", False)
    handle_key(sim, "t", True)
    handle_key(sim, "escape", True)
    assert sim.t < 1e-9
    # extras still work with the panel closed
    handle_key(sim, "n", True)
    assert sim.mode.value == "NADIR"


def test_web_marks_class_vs_mais():
    html = (ROOT / "fallback" / "web" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "fallback" / "web" / "style.css").read_text(encoding="utf-8")
    overlay = (ROOT / "isaac" / "overlay.py").read_text(encoding="utf-8")
    demo = (ROOT / "isaac" / "run_adcs_demo.py").read_text(encoding="utf-8")
    assert 'id="maisBtn"' in html
    assert 'class="row modes more"' in html or "class='row modes more'" in html
    assert 'id="pulse"' in html
    assert "hud-more" in css
    assert "CollapsableFrame" in overlay
    assert "--record" in demo
    assert "--livestream" in demo


def test_record_cli_flags():
    a = parse_args(["--record"])
    assert a.record == "output/adcs_class.mp4"
    b = parse_args(["--record", "aula.mp4", "--duration", "120"])
    assert b.record == "aula.mp4"
    assert b.duration == 120.0
    c = parse_args(["--livestream", "--public-ip", "203.0.113.9"])
    assert c.livestream is True
    assert c.public_ip == "203.0.113.9"


def test_stitch_png_sequence(tmp_path: Path | None = None):
    if shutil.which("ffmpeg") is None:
        print("skip stitch: ffmpeg not on PATH")
        return
    out_dir = Path(tmp_path) if tmp_path is not None else ROOT / "output" / "_hud_class_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 4):
        Image.new("RGB", (64, 48), (i * 40, 20, 80)).save(out_dir / f"f{i:04d}.png")
    mp4 = out_dir.parent / "hud_class_stitch.mp4"
    got = stitch_png_sequence(out_dir, mp4, fps=4)
    assert got is not None
    assert got.is_file()
    assert got.stat().st_size > 64


if __name__ == "__main__":
    test_class_keys_hide_extras()
    print("ok class keys")
    test_mais_command_is_ui_only()
    print("ok mais")
    test_class_keys_still_drive_sim()
    print("ok class keys drive")
    test_web_marks_class_vs_mais()
    print("ok web marks")
    test_record_cli_flags()
    print("ok record cli")
    test_stitch_png_sequence()
    print("ok stitch")
    print("ALL PASS")
