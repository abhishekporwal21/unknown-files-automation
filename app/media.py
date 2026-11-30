from __future__ import annotations

import math
import subprocess
from pathlib import Path


def _duration_seconds(audio_path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        check=True, capture_output=True, text=True,
    )
    duration = float(result.stdout.strip())
    if not 8 <= duration <= 58:
        raise RuntimeError(f"Narration duration {duration:.1f}s is outside the 8-58s Shorts target.")
    return duration


def _write_srt(narration: str, duration: float, output_path: Path) -> None:
    words = narration.split()
    chunks: list[list[str]] = []
    current: list[str] = []
    for word in words:
        current.append(word)
        if len(current) >= 7:
            chunks.append(current)
            current = []
    if current:
        chunks.append(current)

    weights = [max(1, len(" ".join(chunk))) for chunk in chunks]
    total_weight = sum(weights) or 1
    elapsed = 0.0
    entries = []
    for index, (chunk, weight) in enumerate(zip(chunks, weights), start=1):
        start = elapsed
        elapsed += duration * weight / total_weight
        end = duration if index == len(chunks) else elapsed
        entries.append(
            f"{index}\n{_stamp(start)} --> {_stamp(end)}\n{' '.join(chunk)}\n"
        )
    output_path.write_text("\n".join(entries), encoding="utf-8")


def _stamp(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def render_short(image_path: Path, audio_path: Path, narration: str,
                 settings: dict, output_path: Path) -> Path:
    duration = _duration_seconds(audio_path)
    width = int(settings["channel"]["width"])
    height = int(settings["channel"]["height"])
    fps = int(settings["channel"]["fps"])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    subtitle_path = output_path.with_suffix(".srt")
    _write_srt(narration, duration, subtitle_path)

    subtitle_file = subtitle_path.resolve().as_posix().replace(":", "\\:")
    filter_graph = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='min(zoom+0.00035,1.10)':d=1:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
        f"subtitles='{subtitle_file}':"
        "force_style='FontName=Noto Sans Devanagari,FontSize=23,"
        "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
        "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=150'"
    )
    command = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", str(fps), "-i", str(image_path),
        "-i", str(audio_path),
        "-vf", filter_graph,
        "-map", "0:v:0", "-map", "1:a:0",
        "-t", f"{duration:.3f}", "-shortest",
        "-c:v", "libx264", "-preset", "medium", "-crf", "21",
        "-pix_fmt", "yuv420p", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(output_path),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("FFmpeg/FFprobe is not installed or not on PATH.") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"FFmpeg rendering failed: {exc.stderr[-2500:]}") from exc
    return output_path
