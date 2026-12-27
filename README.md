# ربات تلگرام مدیریت پیمان و قراردادها (تمرین ۲)

سه جدول از پروژه پایگاه داده: `contracts` (قرارداد)، `appendices` (الحاقیه)، `statements` (صورت‌وضعیت).

## ویدیوی دمو

[`docs/demo.mp4`](docs/demo.mp4) — نمایش کامل کار ربات: ورود، ثبت قرارداد، ثبت الحاقیه، ثبت صورت‌وضعیت، نمایش‌ها، مبلغ جاری، مانده مطالبات و جستجو (حدود ۴ دقیقه، HEVC، ۷.۸ مگابایت).

<video src="docs/demo.mp4" controls></video>

## امکانات
- ورود با `ADMIN_USERNAME` و `ADMIN_PASSWORD`
- ثبت قرارداد، الحاقیه و صورت‌وضعیت (تاریخ، مبلغ، شماره تکراری و ترتیب سریال در هر فاز بررسی می‌شود)
- نمایش هر سه جدول، با JOIN قرارداد در الحاقیه و صورت‌وضعیت
- مبلغ جاری قرارداد: مبلغ اولیه + جمع الحاقیه‌ها (در جدول ذخیره نمی‌شود)
- مانده مطالبات پیمانکار: جمع ناخالص منهای دریافتی صورت‌وضعیت‌ها
- جستجوی قرارداد با شماره، همراه با الحاقیه‌ها و صورت‌وضعیت‌هایش

## فایل‌ها
| فایل | کار |
|---|---|
| `app.py` | کد ربات |
| `sql/schema.sql` | ساخت سه جدول مطابق فاز ۳ |
| `sql/queries.sql` | دو کوئری محاسبه‌شده |
| `requirements.txt` | `pyTelegramBotAPI`، `psycopg2-binary`، `python-dotenv` |
| `.env.example` | نمونه متغیرهای محیطی |
| `tests/test_bot.py` | تست ربات بدون تلگرام |

## راه‌اندازی
```bash
pip install -r requirements.txt
cp .env.example .env   # بعد مقادیر را داخلش بگذارید
python app.py
```
جداول موقع اجرا ساخته می‌شوند (`CREATE TABLE IF NOT EXISTS`).

متغیرهای `.env`:
```
BOT_TOKEN=<توکن BotFather>
DB_URI=postgresql://user:pass@host:5432/dbname?sslmode=require
ADMIN_USERNAME=<نام کاربری>
ADMIN_PASSWORD=<رمز>
```

## دیتابیس
یک دیتابیس `peyman_bot` در PostgreSQL لوکال بسازید و connection string را در `DB_URI` بگذارید:

```sql
CREATE DATABASE peyman_bot;
```

```
DB_URI=postgresql://postgres:password@localhost:5432/peyman_bot
```

تست محلی:
```bash
DB_URI=postgresql://postgres:password@localhost:5432/peyman_bot python tests/test_bot.py
```

## گیت
`.env` در `.gitignore` است. فقط کد، `sql/` و `.env.example` به ریپو می‌رود.
