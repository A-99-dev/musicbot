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
    await update.message.chat.send_action(action=ChatAction.UPLOAD_VOICE)
    await update.message.reply_text("در حال دانلود و استخراج صدا...")

    with tempfile.TemporaryDirectory(prefix="tg-audio-") as tmpdir:
        outtmpl = str(Path(tmpdir) / "%(title).200s.%(ext)s")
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

        try:
            loop = asyncio.get_running_loop()
            info = await loop.run_in_executor(None, lambda: download_audio(ydl_opts, url))
        except Exception as exc:
            logger.exception("Download failed")
            await update.message.reply_text(
                "خطا در دانلود. اگر لینک خصوصی است یا محدودیت دارد، ممکن است نتوانم دسترسی بگیرم."
            )
            return

        audio_path = pick_latest_file(tmpdir)
        if not audio_path:
            await update.message.reply_text(
                "فایل صوتی پیدا نشد. احتمالاً ffmpeg نصب نیست یا منبع اجازه استخراج صدا نمی‌دهد."
            )
            return

        title = info.get("title") if isinstance(info, dict) else None
        caption = f"{title}" if title else ""

        try:
            with open(audio_path, "rb") as f:
                await update.message.reply_audio(audio=f, caption=caption, filename=Path(audio_path).name)
        except Exception:
            logger.exception("Send failed")
            await update.message.reply_text("ارسال فایل با خطا مواجه شد.")


def download_audio(ydl_opts: dict, url: str) -> dict:
    with YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=True)


def pick_latest_file(tmpdir: str) -> str | None:
    files = list(Path(tmpdir).glob("*"))
    if not files:
        return None
    return str(max(files, key=lambda p: p.stat().st_mtime))


def main() -> None:
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN env var is required")

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
