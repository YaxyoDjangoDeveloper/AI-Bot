import asyncio
import logging
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

import yt_dlp

from app.config import settings
from app.utils.ffmpeg import FFmpegError, compress_video, extract_mp3

logger = logging.getLogger(__name__)

MEDIA_URL_PATTERN = re.compile(
    r"https?://(?:www\.|m\.)?"
    r"(?:"
    r"instagram\.com/(?:share/(?:(?:p|reel|reels|tv)/)?|(?:p|reel|reels|tv)/)[A-Za-z0-9_.-]+"
    r"|youtube\.com/watch\?[^\s]+"
    r"|youtube\.com/(?:shorts|live)/[A-Za-z0-9_-]+"
    r"|youtu\.be/[A-Za-z0-9_-]+"
    r")",
    re.IGNORECASE,
)

_DOWNLOAD_SEMAPHORE = asyncio.Semaphore(3)


class DownloadError(Exception):
    pass


@dataclass
class DownloadResult:
    work_dir: Path
    video_path: Path
    audio_path: Path | None
    title: str


def extract_supported_url(text: str | None) -> str | None:
    if not text:
        return None
    match = MEDIA_URL_PATTERN.search(text.strip())
    return match.group(0) if match else None


def _build_ydl_opts(output_template: str, max_height: int | None = None) -> dict:
    fmt = (
        f"bv*[height<={max_height}][ext=mp4]+ba[ext=m4a]/b[height<={max_height}][ext=mp4]/b[height<={max_height}]/b"
        if max_height
        else "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
    )
    opts: dict = {
        "format": fmt,
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "socket_timeout": 15,
        "retries": 2,
        "extractor_retries": 2,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        "max_filesize": settings.MAX_FILE_MB * 1024 * 1024 * 4,
    }
    cookies_path = Path(settings.COOKIES_FILE) if settings.COOKIES_FILE else Path("cookies.txt")
    if cookies_path.is_file():
        opts["cookiefile"] = str(cookies_path)
    return opts


def _map_ytdlp_error(exc: Exception) -> str:
    msg = str(exc).lower()
    if "private" in msg or "login" in msg or "cookies" in msg or "sign in" in msg or "rate-limit" in msg:
        return (
            "🔒 Bu video yopiq (private) akkauntda yoki Instagram/YouTube avtorizatsiya "
            "(cookies.txt) talab qilmoqda."
        )
    if "unavailable" in msg or "removed" in msg or "deleted" in msg or "not exist" in msg:
        return "❌ Video topilmadi yoki o'chirib yuborilgan."
    if "unsupported url" in msg or "is not a valid url" in msg:
        return "❌ Link yaroqsiz yoki qo'llab-quvvatlanmaydi."
    if "file is larger than max-filesize" in msg:
        return "⚠️ Video hajmi juda katta, yuklab bo'lmadi."
    if "timed out" in msg or "timeout" in msg:
        return "⏳ Serverdan javob kelishi cho'zilib ketdi. Keyinroq qayta urinib ko'ring."
    return "❌ Videoni yuklashda xatolik yuz berdi. Keyinroq qayta urinib ko'ring."


def _download_sync(url: str, output_template: str, max_height: int | None = None) -> tuple[Path, str]:
    opts = _build_ydl_opts(output_template, max_height=max_height)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = Path(ydl.prepare_filename(info))
        mp4_candidate = filename.with_suffix(".mp4")
        if mp4_candidate.exists():
            filename = mp4_candidate
        title = str(info.get("title") or "Video").strip()[:120]
        return filename, title


async def download_media(url: str) -> DownloadResult:
    settings.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    work_dir = settings.DOWNLOAD_DIR / uuid.uuid4().hex
    work_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(work_dir / "%(id)s.%(ext)s")
    max_bytes = settings.MAX_FILE_MB * 1024 * 1024

    async with _DOWNLOAD_SEMAPHORE:
        loop = asyncio.get_running_loop()
        try:
            video_path, title = await loop.run_in_executor(
                None,
                _download_sync,
                url,
                output_template,
                None,
            )
        except Exception as exc:
            logger.warning("yt-dlp yuklash xatosi (%s): %s", url, exc)
            cleanup_dir(work_dir)
            raise DownloadError(_map_ytdlp_error(exc)) from exc

        if not video_path.exists():
            cleanup_dir(work_dir)
            raise DownloadError("❌ Video fayli saqlanmadi.")

        audio_path: Path | None = work_dir / f"{video_path.stem}.mp3"
        try:
            await extract_mp3(video_path, audio_path)
            if audio_path.stat().st_size > max_bytes:
                audio_path = None
        except FFmpegError:
            audio_path = None

        if video_path.stat().st_size > max_bytes:
            compressed_path = work_dir / f"{video_path.stem}_compressed.mp4"
            try:
                await compress_video(
                    video_path,
                    compressed_path,
                    target_mb=max(settings.MAX_FILE_MB - 4, 10),
                )
                if compressed_path.exists() and compressed_path.stat().st_size <= max_bytes:
                    video_path.unlink(missing_ok=True)
                    video_path = compressed_path
                else:
                    low_template = str(work_dir / "low_%(id)s.%(ext)s")
                    low_path, _ = await loop.run_in_executor(
                        None,
                        _download_sync,
                        url,
                        low_template,
                        360,
                    )
                    if low_path.exists() and low_path.stat().st_size <= max_bytes:
                        video_path.unlink(missing_ok=True)
                        video_path = low_path
                    else:
                        cleanup_dir(work_dir)
                        raise DownloadError(
                            f"⚠️ Video hajmi {settings.MAX_FILE_MB} MB dan katta va siqib bo'lmadi."
                        )
            except DownloadError:
                raise
            except Exception as exc:
                logger.warning("Videoni siqish xatosi (%s): %s", url, exc)
                cleanup_dir(work_dir)
                raise DownloadError("⚠️ Videoni Telegram limitiga moslab bo'lmadi.") from exc

        return DownloadResult(
            work_dir=work_dir,
            video_path=video_path,
            audio_path=audio_path,
            title=title,
        )


def cleanup_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)
