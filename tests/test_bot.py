#!/usr/bin/env python3
"""خودآزمای ربات بدون تلگرام (نیاز به DB_URI یک پایگاه تست).

    DB_URI=postgresql://... python tests/test_bot.py

مسیر کامل ثبت قرارداد ← الحاقیه ← صورت‌وضعیت را از handlerهای واقعی ربات می‌گذراند
و کوئری‌های مبلغ جاری و مانده مطالبات را بررسی می‌کند.
"""

import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("BOT_TOKEN", "123456:TEST-token")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "admin123")
if "DB_URI" not in os.environ:
    raise SystemExit("DB_URI را به پایگاه تست بدهید (مثلاً postgresql://bot@127.0.0.1:55433/peyman_bot)")


class FakeMessage:
    _next_id = [1000]

    def __init__(self, text, chat_id=42):
        self.text = text
        FakeMessage._next_id[0] += 1
        self.message_id = FakeMessage._next_id[0]
        self.chat = type("Chat", (), {"id": chat_id})()


class FakeBot:
    def __init__(self):
        self.sent = []
        self.steps = {}

    def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text))
        return FakeMessage("", chat_id)

    def register_next_step_handler(self, msg, callback, *args):
        self.steps[msg.message_id] = (callback, args)


spec = importlib.util.spec_from_file_location("app", os.path.join(ROOT, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
app.bot = FakeBot()

# پایگاه را تمیز شروع می‌کنیم
conn = app.db()
with conn.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS statements, appendices, contracts CASCADE")
conn.commit()
conn.close()
app.init_db()


def feed(*texts):
    """هر متن را به مرحله‌ای که آخرین register_next_step_handler ثبت کرده می‌دهد."""
    for text in texts:
        assert app.bot.steps, f"مرحله‌ای ثبت نشده (قبل از {text!r})"
        msg_id = max(app.bot.steps)
        callback, args = app.bot.steps.pop(msg_id)
        callback(FakeMessage(text), *args)


def last_sent():
    return app.bot.sent[-1][1]


# ---- ورود ----
app.ask_username(FakeMessage("ورود به سیستم"))
feed("admin")
feed("admin123")
assert "منوی اصلی" in last_sent() or "ورود موفق" in last_sent()
assert 42 in app.logged_in

# ---- ثبت قرارداد ----
app.add_contract_start(FakeMessage("ثبت قرارداد"))
feed(
    "C-101", "طراحی سازه ساختمان اداری", "PRJ-1", "مشاور", "حین اجرا",
    "1000000000", "1405-01-15", "1405-12-29", "-", "جاری",
)
assert "ثبت شد" in last_sent(), last_sent()

# اعتبارسنجی: شماره تکراری رد می‌شود
app.add_contract_start(FakeMessage("ثبت قرارداد"))
feed("C-101")
assert "قبلاً ثبت" in last_sent(), last_sent()
app.bot.steps.clear()
app.on_cancel(FakeMessage("لغو"))

# ---- ثبت الحاقیه ----
app.add_appendix_start(FakeMessage("ثبت الحاقیه"))
feed("C-101", "A-1", "LTR-500", "1405-06-10", "افزایش مبلغ", "250000000", "افزایش متراژ طبقه سوم")
assert "ثبت شد" in last_sent(), last_sent()

app.add_appendix_start(FakeMessage("ثبت الحاقیه"))
feed("C-101", "A-2", "LTR-501", "1405-07-01", "کاهش مبلغ", "-50000000", "حذف بخش محوطه")
assert "ثبت شد" in last_sent(), last_sent()

# اعتبارسنجی: کاهش مبلغ با عدد مثبت رد می‌شود و دوباره پرسیده می‌شود
app.add_appendix_start(FakeMessage("ثبت الحاقیه"))
feed("C-101", "A-3", "LTR-502", "1405-07-05", "کاهش مبلغ", "100")
assert "منفی" in last_sent(), last_sent()
feed("-100", "اصلاح")
assert "ثبت شد" in last_sent(), last_sent()

# ---- ثبت صورت‌وضعیت ----
app.add_statement_start(FakeMessage("ثبت صورت‌وضعیت"))
feed("C-101", "حین اجرا", "1", "1405-07-10", "تیر 1405", "کارکرد اصلی", "300000000", "250000000")
assert "ثبت شد" in last_sent(), last_sent()

app.add_statement_start(FakeMessage("ثبت صورت‌وضعیت"))
feed("C-101", "حین اجرا", "1", "3")  # تکراری -> رد، سریال درست 2
assert "سریال بعدی 2" in last_sent(), last_sent()
feed("2", "1405-08-10", "مرداد 1405", "کارکرد اصلی", "200000000", "50000000")
assert "ثبت شد" in last_sent(), last_sent()

# ---- کوئری‌ها ----
app.show_current_amounts(FakeMessage("مبلغ جاری قراردادها"))
amounts = last_sent()
assert "1,000,000,000" in amounts and "جاری: 1,199,999,900" in amounts, amounts

app.show_receivables(FakeMessage("مانده مطالبات پیمانکار"))
recv = last_sent()
assert "مانده: 200,000,000" in recv, recv

app.show_contracts(FakeMessage("نمایش قراردادها"))
assert "3 الحاقیه" in last_sent() and "صورت‌وضعیت‌ها: 2" in last_sent()

app.show_appendices(FakeMessage("نمایش الحاقیه‌ها"))
assert "A-3" in last_sent()

app.show_statements(FakeMessage("نمایش صورت‌وضعیت‌ها"))
assert "سریال: 2" in last_sent()

# جستجو
app.search_contract_start(FakeMessage("جستجوی قرارداد"))
feed("C-101")
assert "الحاقیه‌ها (3)" in last_sent() and "صورت‌وضعیت‌ها (2)" in last_sent()

# ---- تمیزکاری ----
conn = app.db()
with conn.cursor() as cur:
    cur.execute("DROP TABLE IF EXISTS statements, appendices, contracts CASCADE")
conn.commit()
conn.close()
print("ok — همه بررسی‌ها پاس شد")
