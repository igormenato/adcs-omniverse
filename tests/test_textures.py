"""Drop-in texture discovery: sharpest Earth wins, vendored flares stay local."""

from __future__ import annotations

from pathlib import Path

from adcs_sim.textures import FLARE_FILES, find_earth_texture, find_flare_texture


def test_earth_texture_priority(tmp_path: Path):
    folder = tmp_path / "assets" / "textures"
    folder.mkdir(parents=True)
    (folder / "earth_atmos_2048.jpg").write_bytes(b"x")
    assert find_earth_texture(tmp_path) == folder / "earth_atmos_2048.jpg"
    (folder / "earth_atmos_4096.jpg").write_bytes(b"x")
    assert find_earth_texture(tmp_path) == folder / "earth_atmos_4096.jpg"
    assert find_earth_texture(tmp_path / "empty") is None


def test_flare_textures_are_vendored():
    root = Path(__file__).resolve().parents[1]
    for name in FLARE_FILES:
        assert find_flare_texture(name, root) is not None


def test_shipped_default_is_4k():
    root = Path(__file__).resolve().parents[1]
    found = find_earth_texture(root)
    assert found is not None and found.name == "earth_atmos_4096.jpg"
