"""Headless viewport grab → PNG sequence → ffmpeg mp4 (professor class video).

omni.kit is only importable after SimulationApp; bind() is called then.
"""

from __future__ import annotations

from pathlib import Path

from adcs_sim.video import stitch_png_sequence


class ViewportRecorder:
    def __init__(self, out_mp4: Path, fps: int = 20):
        self.out_mp4 = Path(out_mp4)
        self.fps = int(fps)
        self.dir = self.out_mp4.parent / f"{self.out_mp4.stem}_frames"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.n = 0
        self._grab = None

    def bind(self) -> bool:
        """Attach to the Kit viewport. Call after SimulationApp starts."""
        try:
            from omni.kit.viewport.utility import capture_viewport_to_file, get_active_viewport

            def grab(path: Path) -> None:
                capture_viewport_to_file(get_active_viewport(), str(path))

            self._grab = grab
            print(f"[adcs] gravando viewport → {self.out_mp4}")
            return True
        except Exception as exc:
            print(f"[adcs] capture viewport indisponível ({exc})")
            self._grab = None
            return False

    def grab(self) -> Path | None:
        if self._grab is None:
            return None
        self.n += 1
        path = self.dir / f"f{self.n:04d}.png"
        try:
            self._grab(path)
        except Exception as exc:
            print(f"[adcs] grab falhou: {exc}")
            return None
        return path

    def finish(self) -> Path | None:
        n_png = len(list(self.dir.glob("f*.png")))
        print(f"[adcs] {n_png} frames em {self.dir}")
        out = stitch_png_sequence(self.dir, self.out_mp4, fps=self.fps)
        if out:
            print(f"[adcs] vídeo: {out}")
        return out
