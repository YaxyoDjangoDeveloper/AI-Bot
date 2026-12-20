import asyncio
import json
from pathlib import Path


class FFmpegError(Exception):
    pass


async def _run_process(*args: str) -> tuple[int, str, str]:
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    return (
        proc.returncode or 0,
        stdout.decode("utf-8", errors="replace"),
        stderr.decode("utf-8", errors="replace"),
    )


async def extract_mp3(input_video: Path, output_mp3: Path) -> Path:
    code, _, err = await _run_process(
        "ffmpeg",
        "-y",
        "-i",
        str(input_video),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-q:a",
        "2",
        str(output_mp3),
    )
    if code != 0 or not output_mp3.exists():
        raise FFmpegError(f"Audio ajratishda xatolik: {err[-300:]}")
    return output_mp3


async def get_media_duration(input_file: Path) -> float:
    code, out, _ = await _run_process(
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        str(input_file),
    )
    if code != 0:
        return 0.0
    try:
        data = json.loads(out)
        return float(data.get("format", {}).get("duration", 0.0))
    except Exception:
        return 0.0


async def compress_video(
    input_video: Path,
    output_video: Path,
    target_mb: int = 45,
) -> Path:
    duration = await get_media_duration(input_video)
    if duration <= 0:
        duration = 60.0

    total_kbps = max(int((target_mb * 8 * 1024) / duration) - 96, 250)
    video_bitrate = f"{total_kbps}k"

    code, _, err = await _run_process(
        "ffmpeg",
        "-y",
        "-i",
        str(input_video),
        "-vf",
        "scale='min(720,iw)':-2",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-b:v",
        video_bitrate,
        "-maxrate",
        video_bitrate,
        "-bufsize",
        f"{total_kbps * 2}k",
        "-c:a",
        "aac",
        "-b:a",
        "96k",
        "-movflags",
        "+faststart",
        str(output_video),
    )
    if code != 0 or not output_video.exists():
        raise FFmpegError(f"Videoni siqishda xatolik: {err[-300:]}")
    return output_video
