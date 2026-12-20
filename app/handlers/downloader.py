from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.types import FSInputFile, Message

from app.keyboards.reply import BTN_DOWNLOAD, main_menu_kb
from app.services.downloader import (
    DownloadError,
    cleanup_dir,
    download_media,
    extract_supported_url,
)

router = Router(name="downloader")


@router.message(F.text == BTN_DOWNLOAD)
async def btn_download(message: Message) -> None:
    await message.answer(
        "📥 Instagram (post, reels) yoki YouTube (video, shorts) linkini yuboring:",
        reply_markup=main_menu_kb(),
    )


@router.message(StateFilter(None), F.text.func(lambda text: extract_supported_url(text) is not None))
async def handle_media_link(message: Message) -> None:
    url = extract_supported_url(message.text)
    if not url:
        return

    status_msg = await message.answer("⏳ Yuklanmoqda...")
    result = None
    try:
        result = await download_media(url)
        await message.answer_video(
            video=FSInputFile(result.video_path),
            caption=f"🎬 {result.title}",
        )
        if result.audio_path and result.audio_path.exists():
            await message.answer_audio(
                audio=FSInputFile(result.audio_path),
                title=result.title,
            )
    except DownloadError as exc:
        await message.answer(str(exc))
    except Exception:
        await message.answer("❌ Videoni yuborishda xatolik yuz berdi.")
    finally:
        try:
            await status_msg.delete()
        except Exception:
            pass
        if result is not None:
            cleanup_dir(result.work_dir)
