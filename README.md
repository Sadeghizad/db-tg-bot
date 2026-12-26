# ربات تلگرام سامانه مدیریت پیمان و قراردادها (تمرین ۲)

ربات تلگرامی که سه جدول متصل از پروژه پایگاه داده را مدیریت می‌کند: **قراردادها**، **الحاقیه‌ها** و **صورت‌وضعیت‌های مالی**. داده‌ها از طریق ربات در PostgreSQL ثبت می‌شوند و ربات روی آن‌ها کوئری (شامل JOIN و مبالغ محاسبه‌شده) می‌زند.

## امکانات
- ورود با نام کاربری/رمز (مثل نمونه استاد در `ADMIN_USERNAME` / `ADMIN_PASSWORD`)
- ثبت قرارداد، الحاقیه و صورت‌وضعیت با اعتبارسنجی (تاریخ، مبلغ، کلید تکراری، سریال ترتیبی صورت‌وضعیت در هر فاز)
- نمایش قراردادها، الحاقیه‌ها، صورت‌وضعیت‌ها (با JOIN قرارداد)
- **مبلغ جاری قرارداد** = مبلغ اولیه + جمع مبالغ الحاقیه‌ها (محاسبه‌شده، ذخیره نمی‌شود)
- **مانده مطالبات پیمانکار** = جمع (ناخالص کارکرد − دریافتی) صورت‌وضعیت‌ها
- جستجوی قرارداد با شماره و نمایش همه وابستگی‌ها

## فایل‌ها
| فایل | توضیح |
|---|---|
| `app.py` | کد ربات |
| `sql/schema.sql` | ساخت جداول (`contracts`, `appendices`, `statements`) مطابق فاز ۳ |
| `requirements.txt` | `pyTelegramBotAPI`, `psycopg2-binary`, `python-dotenv` |
| `.env.example` | نمونه متغیرهای محیطی (کپی کنید به `.env`) |
| `tests/test_bot.py` | خودآزمای ربات بدون تلگرام |

## راه‌اندازی
1. نصب کتابخانه‌ها:
   ```bash
   pip install -r requirements.txt
   ```
2. کپی `.env.example` به `.env` و پر کردن مقادیر:
   ```
   BOT_TOKEN=<توکن BotFather>
   DB_URI=postgresql://user:pass@host:5432/dbname?sslmode=require
   ADMIN_USERNAME=<نام کاربری ورود>
   ADMIN_PASSWORD=<رمز ورود>
   ```
   (`ADMIN_USERNAME`/`ADMIN_PASSWORD` همان الگوی نمونه استاد است و در `.env` نگه داشته می‌شود؛ روی سرور به‌صورت Environment Variable ست کنید.)
3. اجرا:
   ```bash
   python app.py
   ```
   جداول در شروع به‌صورت خودکار ساخته می‌شوند (`CREATE TABLE IF NOT EXISTS`).

## دیتابیس
می‌توانید یک PostgreSQL رایگان روی Neon بسازید (مثل ویدیو) یا از هر PostgreSQL دیگر؛ فقط `DB_URI` را در `.env` بگذارید. تست محلی:
```bash
DB_URI=postgresql://user@localhost:5432/test_db python tests/test_bot.py
```

## پوش کردن روی گیت
`.env` در `.gitignore` است و آپلود نمی‌شود؛ فقط کد و `schema.sql` و `.env.example` به ریپو می‌رود.
