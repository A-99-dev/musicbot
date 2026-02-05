# Telegram Audio Bot

این ربات یک لینک (مثل YouTube/Instagram) می‌گیرد و فقط **صدا/آهنگ** را استخراج می‌کند و می‌فرستد.

## پیش‌نیاز
- Python 3.10+
- نصب بودن FFmpeg برای استخراج صدا از ویدیوها

## نصب محلی
```
pip install -r requirements.txt
```

## تنظیمات
یک متغیر محیطی بساز:
- BOT_TOKEN: توکن ربات تلگرام

نمونه:
```
BOT_TOKEN=123456:ABCDEF...
```

## اجرا
```
python bot.py
```

## Railway
1) ریپو را آپلود کن.
2) یک سرویس جدید بساز.
3) Environment Variable بساز: `BOT_TOKEN`.
4) برای نصب ffmpeg مقدار `NIXPACKS_PKGS=ffmpeg` را در Environment Variables بگذار.
5) Start Command: `python bot.py`

## PythonAnywhere
1) یک Virtualenv بساز و `pip install -r requirements.txt`.
2) یک Always-on task بساز: `python /home/<username>/telegram-audio-bot/bot.py`
3) متغیر محیطی `BOT_TOKEN` را در تنظیمات اضافه کن.
4) اگر ffmpeg نصب نیست، از Railway استفاده کن (PythonAnywhere نصب سیستم ffmpeg را محدود می‌کند).

## نکته
اگر لینکی خصوصی باشد یا محدودیت داشته باشد، ربات ممکن است نتواند دانلود کند.
