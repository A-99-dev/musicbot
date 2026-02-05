import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters
from yt_dlp import YoutubeDL

BOT_TOKEN = os.getenv("BOT_TOKEN")
COOKIES_FILE = os.getenv("COOKIES_FILE")

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
logger = logging.getLogger("telegram-audio-bot")

URL_RE = re.compile(r"https?://\S+")


def extract_urls(text: str) -> list[str]:
    return URL_RE.findall(text or "")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    urls = extract_urls(update.message.text)
    if not urls:
        await update.message.reply_text(
            "لینک بفرست تا آهنگ/صداش رو استخراج کنم.\n"
            "مثال: https://www.youtube.com/watch?v=..."
        )
        return

    for url in urls:
        await process_url(update, context, url)


async def process_url(update: Update, context: ContextTypes.DEFAULT_TYPE, url: str) -> None:
    if not update.message:
        return

    # Some PTB versions don't expose UPLOAD_AUDIO; VOICE is the closest.
    await update.message.chat.send_action(action=ChatAction.UPLOAD_VIDEO)
    await update.message.reply_text("در حال دانلود و ارسال ویدیو...")

    with tempfile.TemporaryDirectory(prefix="tg-media-") as tmpdir:
        outtmpl = str(Path(tmpdir) / "%(title).200s.%(ext)s")

        try:
            loop = asyncio.get_running_loop()
            info = await loop.run_in_executor(None, lambda: download_video(url, outtmpl))
        except Exception:
            logger.exception("Video download failed")
            await update.message.reply_text(
                "خطا در دانلود ویدیو. اگر لینک خصوصی است یا محدودیت دارد، ممکن است نتوانم دسترسی بگیرم."
            )
            return

        video_path = pick_latest_file(tmpdir, exts={".mp4", ".mkv", ".webm"})
        if not video_path:
            await update.message.reply_text(
                "فایل ویدیو پیدا نشد. احتمالاً منبع اجازه دانلود ندارد یا محدودیت دارد."
            )
            return

        title = info.get("title") if isinstance(info, dict) else None
        caption = f"{title}" if title else ""

        try:
            with open(video_path, "rb") as f:
                await update.message.reply_video(video=f, caption=caption, filename=Path(video_path).name)
        except Exception:
            logger.exception("Video send failed")
            await update.message.reply_text("ارسال ویدیو با خطا مواجه شد.")
            return

        await update.message.chat.send_action(action=ChatAction.UPLOAD_VOICE)
        await update.message.reply_text("در حال تلاش برای پیدا کردن موزیک کامل...")

        track_query = build_track_query(info)
        if not track_query:
            await update.message.reply_text("اطلاعات آهنگ در لینک پیدا نشد.")
            return

        try:
            audio_info = await loop.run_in_executor(None, lambda: download_audio_search(track_query, outtmpl))
        except Exception:
            logger.exception("Audio search/download failed")
            await update.message.reply_text("موزیک کامل پیدا نشد.")
            return

        audio_path = pick_latest_file(tmpdir, exts={".mp3", ".m4a", ".opus"})
        if not audio_path:
            await update.message.reply_text("موزیک کامل پیدا نشد.")
            return

        audio_title = audio_info.get("title") if isinstance(audio_info, dict) else None
        audio_caption = audio_title or track_query

        try:
            with open(audio_path, "rb") as f:
                await update.message.reply_audio(
                    audio=f,
                    caption=audio_caption,
                    filename=Path(audio_path).name,
                )
        except Exception:
            logger.exception("Audio send failed")
            await update.message.reply_text("ارسال موزیک با خطا مواجه شد.")


def download_video(url: str, outtmpl: str) -> dict:
    ydl_opts = {
        "format": "bv*+ba/b",
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "merge_output_format": "mp4",
        "prefer_ffmpeg": True,
    }
    if COOKIES_FILE:
        ydl_opts["cookiesfrombrowser"] = None
        ydl_opts["cookiefile"] = COOKIES_FILE
    with YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=True)


def download_audio_search(query: str, outtmpl: str) -> dict:
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "prefer_ffmpeg": True,
    }
    if COOKIES_FILE:
        ydl_opts["cookiefile"] = COOKIES_FILE
    with YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(f"ytsearch1:{query}", download=True)


def pick_latest_file(tmpdir: str, exts: set[str] | None = None) -> str | None:
    files = list(Path(tmpdir).glob("*"))
    if exts:
        files = [p for p in files if p.suffix.lower() in exts]
    if not files:
        return None
    return str(max(files, key=lambda p: p.stat().st_mtime))


def build_track_query(info: dict | None) -> str | None:
    if not isinstance(info, dict):
        return None
    artist = info.get("artist") or info.get("creator")
    track = info.get("track")
    title = info.get("title")

    if artist and track:
        return f"{artist} - {track} audio"
    if title:
        return f"{title} audio"
    return None


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN env var is required")

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
