# Instagram Auto-Reply Telegram Bot (GitHub Actions)

## راه‌اندازی
1. از @BotFather یک ربات بساز و توکنش رو بگیر.
2. یک رمز طولانی و تصادفی دلخواه برای `ENCRYPTION_KEY` انتخاب کن (نیازی به ساخت کلید خاص نیست).
3. Repo → Settings → Secrets and variables → Actions:
   - `TELEGRAM_BOT_TOKEN`
   - `ENCRYPTION_KEY`
4. Settings → Actions → General → Workflow permissions → Read and write.
5. فایل‌ها رو push کن؛ تب Actions رو فعال کن. هر ۵ دقیقه اجرا میشه.

## استفاده
در تلگرام: `/add` ← توکن ← media id ← متن پاسخ. همچنین `/list` و `/remove N`.

## نکات
- فقط اکانت Business/Creator؛ توکن با دسترسی `instagram_business_manage_comments`.
- اگر توکن Facebook Page داری: `IG_API=https://graph.facebook.com/v21.0` رو در env بذار.
- دیتا رمزنگاری‌شده در `data.enc` ذخیره میشه (امنیتش به محرمانه بودن `ENCRYPTION_KEY` بستگی داره).
- تأخیر ۵–۱۰ دقیقه‌ای عادیه؛ cron گیت‌هاب تضمین دقیق نداره.
- در ریپوهای public، بعد از ۶۰ روز بی‌فعالیتی کرون غیرفعال میشه (commit دیتا کمک میکنه).
