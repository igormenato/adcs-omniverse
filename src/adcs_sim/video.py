"""PNG sequence → mp4. Used by Isaac --record and tests (no Kit import)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def stitch_png_sequence(frame_dir: Path, out_mp4: Path, fps: int = 30) -> Path | None:
    """Encode `f0001.png`… in `frame_dir` to H.264. Returns the mp4 or None."""
    frame_dir = Path(frame_dir)
    out_mp4 = Path(out_mp4)
    frames = sorted(frame_dir.glob("f*.png"))
    if not frames:
        print(f"[adcs] nenhum frame PNG em {frame_dir}")
        return None
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print(f"[adcs] ffmpeg não encontrado; frames em {frame_dir}")
        return None
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(frame_dir / "f%04d.png")
    if not (frame_dir / "f0001.png").is_file() and frames:
        # Start index may not be 1; use glob.
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(int(fps)),
            "-pattern_type",
            "glob",
            "-i",
            str(frame_dir / "f*.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            str(out_mp4),
        ]
    else:
        cmd = [
            ffmpeg,
            "-y",
            "-framerate",
            str(int(fps)),
            "-i",
            pattern,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "20",
            str(out_mp4),
        ]
    proc = subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if proc.returncode != 0 or not out_mp4.is_file() or out_mp4.stat().st_size < 64:
        err = (proc.stderr or b"").decode("utf-8", errors="replace")[-400:]
        print(f"[adcs] ffmpeg falhou ({proc.returncode}): {err}")
        return None
    return out_mp4
