#!/usr/bin/env python3
"""ربات تلگرام سامانه مدیریت پیمان و قراردادها — تمرین ۲.

سه جدول متصل: contracts (قرارداد)، appendices (الحاقیه)، statements (صورت‌وضعیت).
عملیات: ثبت قرارداد/الحاقیه/صورت‌وضعیت، نمایش لیست‌ها، کوئری‌های JOIN و مبالغ محاسبه‌شده.
اجرا:  python app.py        (نیاز به .env — نمونه در .env.example)
"""

import os
import re
from datetime import datetime
from functools import wraps

import psycopg2
from dotenv import load_dotenv
from telebot import TeleBot, types

load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN")
DB_URI = os.environ.get("DB_URI")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")

if not BOT_TOKEN or not DB_URI:
    raise SystemExit("BOT_TOKEN و DB_URI را در فایل .env تنظیم کنید (نمونه: .env.example)")

bot = TeleBot(BOT_TOKEN)
logged_in = set()  # chat_id کاربران واردشده

CONTRACT_TYPES = ("مشاور", "پیمانکاری", "نظارت")
DELIVERY_STATUSES = ("تحویل زمین", "حین اجرا", "تحویل موقت", "تحویل قطعی")
CONTRACT_STATUSES = ("جاری", "خاتمه‌یافته")
APPENDIX_TYPES = ("افزایش مبلغ", "کاهش مبلغ", "تمدید زمان")
PHASES = ("قبل از اجرا", "حین اجرا", "پس از اجرا")
STATEMENT_TYPES = ("کارکرد اصلی", "تعدیل نرخ")

BACK = "بازگشت به منوی اصلی"
CANCEL = "لغو"


# ---------------------------------------------------------------- دیتابیس
def db():
    return psycopg2.connect(DB_URI)


def query(sql, params=()):
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=()):
    """اجرای INSERT/UPDATE با commit؛ خطای psycopg2.Error را به بالا پرت می‌کند."""
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            count = cur.rowcount
        conn.commit()
        return count
    finally:
        conn.close()


def fmt_money(value):
    return f"{int(value):,}"


# ---------------------------------------------------------------- اعتبارسنجی
DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def parse_date(text):
    text = (text or "").translate(DIGITS).strip().replace("/", "-")
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_int(text):
    text = (text or "").translate(DIGITS).strip().replace(",", "")
    try:
        return int(text)
    except ValueError:
        return None


def next_serial(contract_no, phase):
    return query(
        "SELECT COUNT(*) FROM statements WHERE contract_no=%s AND project_phase=%s",
        (contract_no, phase),
    )[0][0] + 1


# ---------------------------------------------------------------- منوها
def login_menu():
    return types.ReplyKeyboardMarkup(resize_keyboard=True).add(
        types.KeyboardButton("ورود به سیستم")
    )


def cancel_menu():
    return types.ReplyKeyboardMarkup(resize_keyboard=True).add(types.KeyboardButton(CANCEL))


def choice_menu(options):
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    for option in options:
        kb.add(types.KeyboardButton(option))
    kb.add(types.KeyboardButton(CANCEL))
    return kb


def main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    for label in (
        "نمایش قراردادها",
        "نمایش الحاقیه‌ها",
        "نمایش صورت‌وضعیت‌ها",
        "جستجوی قرارداد",
        "مبلغ جاری قراردادها",
        "مانده مطالبات پیمانکار",
        "ثبت قرارداد",
        "ثبت الحاقیه",
        "ثبت صورت‌وضعیت",
        "خروج از سیستم",
    ):
        kb.add(types.KeyboardButton(label))
    return kb


# ---------------------------------------------------------------- ورودی مرحله‌ای
def guard(handler):
    """اگر کاربر در میانه فرم «لغو» بزند، فرم لغو می‌شود."""
    @wraps(handler)
    def wrapper(message, *args):
        if (message.text or "").strip() == CANCEL:
            return on_cancel(message)
        return handler(message, *args)

    return wrapper


def prompt(chat_id, text, handler, *args, markup=None):
    """پیام سؤال را می‌فرستد و مرحله بعدی را ثبت می‌کند."""
    msg = bot.send_message(chat_id, text, reply_markup=markup or cancel_menu())
    bot.register_next_step_handler(msg, guard(handler), *args)
    return msg


def ask_again(message, text, handler):
    return prompt(message.chat.id, text, handler)


# ---------------------------------------------------------------- احراز هویت
def login_required(func):
    @wraps(func)
    def wrapper(message, *args, **kwargs):
        if message.chat.id not in logged_in:
            bot.send_message(message.chat.id, "لطفاً ابتدا وارد سیستم شوید.", reply_markup=login_menu())
            return
        return func(message, *args, **kwargs)

    return wrapper


@bot.message_handler(commands=["start", "login"])
def start(message):
    if message.chat.id in logged_in:
        bot.send_message(message.chat.id, "منوی اصلی:", reply_markup=main_menu())
        return
    bot.send_message(
        message.chat.id,
        "به ربات مدیریت پیمان و قراردادها خوش آمدید.\nبرای ورود دکمه زیر را بزنید:",
        reply_markup=login_menu(),
    )


@bot.message_handler(func=lambda m: m.text == "ورود به سیستم")
def ask_username(message):
    prompt(message.chat.id, "نام کاربری را وارد کنید:", step_password)


def step_password(message):
    username = (message.text or "").strip()
    prompt(message.chat.id, "رمز عبور را وارد کنید:", check_password, username)


def check_password(message, username):
    password = (message.text or "").strip()
    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        logged_in.add(message.chat.id)
        bot.send_message(message.chat.id, "ورود موفق بود.", reply_markup=main_menu())
    else:
        bot.send_message(message.chat.id, "نام کاربری یا رمز عبور اشتباه است.", reply_markup=login_menu())


@bot.message_handler(func=lambda m: m.text == CANCEL)
def on_cancel(message):
    markup = main_menu() if message.chat.id in logged_in else login_menu()
    bot.send_message(message.chat.id, "لغو شد.", reply_markup=markup)


@bot.message_handler(func=lambda m: m.text == "خروج از سیستم")
@login_required
def logout(message):
    logged_in.discard(message.chat.id)
    bot.send_message(message.chat.id, "از سیستم خارج شدید.", reply_markup=login_menu())


@bot.message_handler(func=lambda m: m.text == BACK)
@login_required
def back(message):
    bot.send_message(message.chat.id, "منوی اصلی:", reply_markup=main_menu())


# ---------------------------------------------------------------- نمایش‌ها (SELECT + JOIN)
@bot.message_handler(func=lambda m: m.text == "نمایش قراردادها")
@login_required
def show_contracts(message):
    rows = query(
        """
        SELECT c.contract_no, c.subject, c.project_code, c.contract_type, c.delivery_status,
               c.status, c.initial_amount,
               COALESCE((SELECT SUM(a.change_amount) FROM appendices a WHERE a.contract_no = c.contract_no), 0) AS appendix_sum,
               (SELECT COUNT(*) FROM appendices a WHERE a.contract_no = c.contract_no) AS appendix_count,
               (SELECT COUNT(*) FROM statements s WHERE s.contract_no = c.contract_no) AS statement_count
        FROM contracts c
        ORDER BY c.contract_no
        """
    )
    if not rows:
        bot.send_message(message.chat.id, "هیچ قراردادی ثبت نشده است.")
        return
    text = "📋 قراردادها:\n\n"
    for (no, subject, pcode, ctype, delivery, status, initial, asum, acnt, scnt) in rows:
        text += (
            f"شماره: {no} | {ctype} | وضعیت: {status} | تحویل: {delivery}\n"
            f"موضوع: {subject}\nکد پروژه: {pcode}\n"
            f"مبلغ اولیه: {fmt_money(initial)} | جمع الحاقیه‌ها: {fmt_money(asum)} "
            f"({acnt} الحاقیه) | صورت‌وضعیت‌ها: {scnt}\n"
            "────────────\n"
        )
    send_long(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "نمایش الحاقیه‌ها")
@login_required
def show_appendices(message):
    rows = query(
        """
        SELECT a.appendix_no, a.contract_no, c.subject, a.appendix_type,
               a.change_amount, a.notice_letter_no, a.notice_date, a.change_reason
        FROM appendices a
        JOIN contracts c ON c.contract_no = a.contract_no
        ORDER BY a.notice_date, a.appendix_no
        """
    )
    if not rows:
        bot.send_message(message.chat.id, "هیچ الحاقیه‌ای ثبت نشده است.")
        return
    text = "📑 الحاقیه‌ها:\n\n"
    for no, cno, subject, atype, amount, letter, ndate, reason in rows:
        text += (
            f"شماره: {no} | قرارداد: {cno} ({subject})\n"
            f"نوع: {atype} | مبلغ تغییر: {fmt_money(amount)}\n"
            f"نامه ابلاغ: {letter} | تاریخ ابلاغ: {ndate}\nعلت: {reason or '-'}\n────────────\n"
        )
    send_long(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "نمایش صورت‌وضعیت‌ها")
@login_required
def show_statements(message):
    rows = query(
        """
        SELECT s.contract_no, c.subject, s.project_phase, s.serial_no, s.register_date,
               s.period, s.statement_type, s.gross_amount, s.received_amount
        FROM statements s
        JOIN contracts c ON c.contract_no = s.contract_no
        ORDER BY s.contract_no, s.project_phase, s.serial_no
        """
    )
    if not rows:
        bot.send_message(message.chat.id, "هیچ صورت‌وضعیتی ثبت نشده است.")
        return
    text = "🧾 صورت‌وضعیت‌ها:\n\n"
    for cno, subject, phase, serial, rdate, period, stype, gross, received in rows:
        text += (
            f"قرارداد: {cno} ({subject})\n"
            f"فاز: {phase} | سریال: {serial} | {stype}\n"
            f"تاریخ ثبت: {rdate} | دوره: {period}\n"
            f"ناخالص: {fmt_money(gross)} | دریافتی: {fmt_money(received)} | "
            f"باقی‌مانده: {fmt_money(gross - received)}\n────────────\n"
        )
    send_long(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "مبلغ جاری قراردادها")
@login_required
def show_current_amounts(message):
    """مبلغ جاری = مبلغ اولیه + جمع مبالغ الحاقیه‌ها (ستون محاسبه‌شده، در جدول ذخیره نمی‌شود)."""
    rows = query(
        """
        SELECT c.contract_no, c.subject, c.initial_amount,
               COALESCE(SUM(a.change_amount), 0) AS appendix_sum,
               c.initial_amount + COALESCE(SUM(a.change_amount), 0) AS current_amount
        FROM contracts c
        LEFT JOIN appendices a ON a.contract_no = c.contract_no
        GROUP BY c.contract_no
        ORDER BY c.contract_no
        """
    )
    if not rows:
        bot.send_message(message.chat.id, "هیچ قراردادی ثبت نشده است.")
        return
    text = "💰 مبلغ جاری قراردادها (مبلغ اولیه + الحاقیه‌ها):\n\n"
    for no, subject, initial, asum, current in rows:
        text += (
            f"{no} — {subject}\n"
            f"اولیه: {fmt_money(initial)} | الحاقیه‌ها: {fmt_money(asum)} | جاری: {fmt_money(current)}\n────────────\n"
        )
    send_long(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "مانده مطالبات پیمانکار")
@login_required
def show_receivables(message):
    """مانده مطالبات پرداخت‌نشده = جمع (ناخالص کارکرد − دریافتی) صورت‌وضعیت‌ها به تفکیک قرارداد."""
    rows = query(
        """
        SELECT c.contract_no, c.subject,
               COALESCE(SUM(s.gross_amount), 0) AS total_gross,
               COALESCE(SUM(s.received_amount), 0) AS total_received,
               COALESCE(SUM(s.gross_amount - s.received_amount), 0) AS outstanding
        FROM contracts c
        LEFT JOIN statements s ON s.contract_no = c.contract_no
        GROUP BY c.contract_no
        ORDER BY outstanding DESC
        """
    )
    if not rows:
        bot.send_message(message.chat.id, "هیچ قراردادی ثبت نشده است.")
        return
    text = "📊 مانده مطالبات پیمانکار:\n\n"
    for no, subject, gross, received, outstanding in rows:
        text += (
            f"{no} — {subject}\n"
            f"کارکرد: {fmt_money(gross)} | دریافتی: {fmt_money(received)} | مانده: {fmt_money(outstanding)}\n────────────\n"
        )
    send_long(message.chat.id, text)


@bot.message_handler(func=lambda m: m.text == "جستجوی قرارداد")
@login_required
def search_contract_start(message):
    prompt(message.chat.id, "شماره قرارداد را وارد کنید:", search_contract)


def search_contract(message):
    cno = (message.text or "").strip()
    rows = query(
        "SELECT contract_no, subject, project_code, contract_type, delivery_status, status, "
        "initial_amount, start_date, end_date_initial, end_date_extended FROM contracts WHERE contract_no = %s",
        (cno,),
    )
    if not rows:
        bot.send_message(message.chat.id, "قراردادی با این شماره یافت نشد.", reply_markup=main_menu())
        return
    no, subject, pcode, ctype, delivery, status, initial, start, end, extended = rows[0]
    appendices = query(
        "SELECT appendix_no, appendix_type, change_amount, notice_date FROM appendices "
        "WHERE contract_no = %s ORDER BY notice_date, appendix_no",
        (no,),
    )
    statements = query(
        "SELECT project_phase, serial_no, statement_type, gross_amount, received_amount "
        "FROM statements WHERE contract_no = %s ORDER BY project_phase, serial_no",
        (no,),
    )
    text = (
        f"🔎 قرارداد {no}\nموضوع: {subject}\nکد پروژه: {pcode} | نوع: {ctype} | وضعیت: {status}\n"
        f"تحویل: {delivery}\nمبلغ اولیه: {fmt_money(initial)} ریال\n"
        f"شروع: {start} | خاتمه اولیه: {end} | خاتمه تمدیدشده: {extended or '-'}\n\n"
    )
    text += f"— الحاقیه‌ها ({len(appendices)}):\n"
    for ano, atype, amount, ndate in appendices:
        text += f"  {ano}: {atype} | {fmt_money(amount)} | {ndate}\n"
    text += f"\n— صورت‌وضعیت‌ها ({len(statements)}):\n"
    for phase, serial, stype, gross, received in statements:
        text += f"  {phase} / سریال {serial}: {stype} | ناخالص {fmt_money(gross)} | دریافتی {fmt_money(received)}\n"
    send_long(message.chat.id, text, markup=main_menu())


def send_long(chat_id, text, limit=3800, markup=None):
    """پیام‌های بلندتر از حد تلگرام را به چند تکه می‌شکند."""
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n────────────\n", 0, limit)
        cut = cut + len("\n────────────\n") if cut != -1 else limit
        chunks.append(text[:cut])
        text = text[cut:]
    if text.strip():
        chunks.append(text)
    for i, chunk in enumerate(chunks):
        bot.send_message(chat_id, chunk, reply_markup=markup if i == len(chunks) - 1 else None)


# ---------------------------------------------------------------- ثبت قرارداد
@bot.message_handler(func=lambda m: m.text == "ثبت قرارداد")
@login_required
def add_contract_start(message):
    prompt(message.chat.id, "شماره قرارداد (یکتا):", add_contract_no)


def add_contract_no(message):
    cno = (message.text or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", cno):
        return ask_again(message, "شماره قرارداد نامعتبر است (فقط حرف/عدد/خط تیره، حداکثر ۲۰).", add_contract_no)
    if query("SELECT 1 FROM contracts WHERE contract_no = %s", (cno,)):
        return ask_again(message, "این شماره قرارداد قبلاً ثبت شده است. شماره دیگری وارد کنید:", add_contract_no)
    prompt(message.chat.id, "موضوع پیمان (شرح کار):", add_contract_subject, cno)


def add_contract_subject(message, cno):
    subject = (message.text or "").strip()
    if len(subject) < 2:
        return ask_again(message, "موضوع پیمان خیلی کوتاه است. دوباره وارد کنید:", lambda m: add_contract_subject(m, cno))
    prompt(message.chat.id, "کد پروژه:", add_contract_project, cno, subject)


def add_contract_project(message, cno, subject):
    pcode = (message.text or "").strip()
    if not pcode:
        return ask_again(message, "کد پروژه نمی‌تواند خالی باشد. دوباره وارد کنید:", lambda m: add_contract_project(m, cno, subject))
    prompt(message.chat.id, "نوع قرارداد: " + " / ".join(CONTRACT_TYPES), add_contract_type, cno, subject, pcode,
           markup=choice_menu(CONTRACT_TYPES))


def add_contract_type(message, cno, subject, pcode):
    ctype = (message.text or "").strip()
    if ctype not in CONTRACT_TYPES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(CONTRACT_TYPES), lambda m: add_contract_type(m, cno, subject, pcode))
    prompt(message.chat.id, "وضعیت تحویل پروژه:", add_contract_delivery, cno, subject, pcode, ctype,
           markup=choice_menu(DELIVERY_STATUSES))


def add_contract_delivery(message, cno, subject, pcode, ctype):
    delivery = (message.text or "").strip()
    if delivery not in DELIVERY_STATUSES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(DELIVERY_STATUSES), lambda m: add_contract_delivery(m, cno, subject, pcode, ctype))
    prompt(message.chat.id, "مبلغ اولیه پیمان (ریال، فقط عدد):", add_contract_amount, cno, subject, pcode, ctype, delivery)


def add_contract_amount(message, cno, subject, pcode, ctype, delivery):
    amount = parse_int(message.text)
    if amount is None or amount < 0:
        return ask_again(message, "مبلغ نامعتبر. فقط عدد غیرمنفی وارد کنید:", lambda m: add_contract_amount(m, cno, subject, pcode, ctype, delivery))
    prompt(message.chat.id, "تاریخ شروع پیمان (مثل 1405-01-15):", add_contract_start_date, cno, subject, pcode, ctype, delivery, amount)


def add_contract_start_date(message, cno, subject, pcode, ctype, delivery, amount):
    d = parse_date(message.text)
    if not d:
        return ask_again(message, "تاریخ نامعتبر. قالب درست: 1405-01-15 یا 1405/01/15", lambda m: add_contract_start_date(m, cno, subject, pcode, ctype, delivery, amount))
    prompt(message.chat.id, "تاریخ خاتمه اولیه (مثل 1405-12-29):", add_contract_end_date, cno, subject, pcode, ctype, delivery, amount, d)


def add_contract_end_date(message, cno, subject, pcode, ctype, delivery, amount, start):
    end = parse_date(message.text)
    if not end:
        return ask_again(message, "تاریخ نامعتبر. قالب درست: 1405-12-29", lambda m: add_contract_end_date(m, cno, subject, pcode, ctype, delivery, amount, start))
    if end < start:
        return ask_again(message, "تاریخ خاتمه نمی‌تواند قبل از تاریخ شروع باشد. دوباره وارد کنید:", lambda m: add_contract_end_date(m, cno, subject, pcode, ctype, delivery, amount, start))
    prompt(message.chat.id, "تاریخ خاتمه تمدیدشده (اختیاری؛ اگر نیست - بزنید):", add_contract_extended, cno, subject, pcode, ctype, delivery, amount, start, end)


def add_contract_extended(message, cno, subject, pcode, ctype, delivery, amount, start, end):
    raw = (message.text or "").strip()
    extended = None
    if raw not in ("-", "ندارد", "ندارد."):
        extended = parse_date(raw)
        if not extended:
            return ask_again(message, "تاریخ نامعتبر. تاریخ بزنید یا - :", lambda m: add_contract_extended(m, cno, subject, pcode, ctype, delivery, amount, start, end))
    prompt(message.chat.id, "وضعیت قرارداد:", add_contract_status, cno, subject, pcode, ctype, delivery, amount, start, end, extended,
           markup=choice_menu(CONTRACT_STATUSES))


def add_contract_status(message, cno, subject, pcode, ctype, delivery, amount, start, end, extended):
    status = (message.text or "").strip()
    if status not in CONTRACT_STATUSES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(CONTRACT_STATUSES), lambda m: add_contract_status(m, cno, subject, pcode, ctype, delivery, amount, start, end, extended))
    try:
        execute(
            """
            INSERT INTO contracts (contract_no, subject, project_code, contract_type, delivery_status,
                                   initial_amount, start_date, end_date_initial, end_date_extended, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (cno, subject, pcode, ctype, delivery, amount, start, end, extended, status),
        )
    except psycopg2.Error as e:
        bot.send_message(message.chat.id, f"خطا در ثبت قرارداد: {e.pgerror or e}", reply_markup=main_menu())
        return
    bot.send_message(
        message.chat.id,
        f"✅ قرارداد {cno} ثبت شد.\nمبلغ اولیه: {fmt_money(amount)} ریال",
        reply_markup=main_menu(),
    )


# ---------------------------------------------------------------- ثبت الحاقیه
@bot.message_handler(func=lambda m: m.text == "ثبت الحاقیه")
@login_required
def add_appendix_start(message):
    prompt(message.chat.id, "شماره قرارداد مربوطه:", add_appendix_contract)


def add_appendix_contract(message):
    cno = (message.text or "").strip()
    if not query("SELECT 1 FROM contracts WHERE contract_no = %s", (cno,)):
        return ask_again(message, "قراردادی با این شماره یافت نشد. شماره قرارداد را دوباره وارد کنید:", add_appendix_contract)
    prompt(message.chat.id, "شماره الحاقیه (یکتا):", add_appendix_no, cno)


def add_appendix_no(message, cno):
    ano = (message.text or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", ano):
        return ask_again(message, "شماره الحاقیه نامعتبر است. دوباره وارد کنید:", lambda m: add_appendix_no(m, cno))
    if query("SELECT 1 FROM appendices WHERE appendix_no = %s", (ano,)):
        return ask_again(message, "این شماره الحاقیه قبلاً ثبت شده است. شماره دیگری وارد کنید:", lambda m: add_appendix_no(m, cno))
    prompt(message.chat.id, "شماره نامه ابلاغ:", add_appendix_letter, cno, ano)


def add_appendix_letter(message, cno, ano):
    letter = (message.text or "").strip()
    if not letter:
        return ask_again(message, "شماره نامه ابلاغ نمی‌تواند خالی باشد. دوباره وارد کنید:", lambda m: add_appendix_letter(m, cno, ano))
    prompt(message.chat.id, "تاریخ ابلاغ رسمی (مثل 1405-06-10):", add_appendix_notice_date, cno, ano, letter)


def add_appendix_notice_date(message, cno, ano, letter):
    ndate = parse_date(message.text)
    if not ndate:
        return ask_again(message, "تاریخ نامعتبر. قالب درست: 1405-06-10", lambda m: add_appendix_notice_date(m, cno, ano, letter))
    prompt(message.chat.id, "نوع الحاقیه:", add_appendix_type, cno, ano, letter, ndate, markup=choice_menu(APPENDIX_TYPES))


def add_appendix_type(message, cno, ano, letter, ndate):
    atype = (message.text or "").strip()
    if atype not in APPENDIX_TYPES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(APPENDIX_TYPES), lambda m: add_appendix_type(m, cno, ano, letter, ndate))
    hint = "مبلغ تغییر پیمان (ریال؛ برای افزایش مثبت و برای کاهش با علامت منفی مثل -5000000):"
    if atype == "تمدید زمان":
        hint = "مبلغ تغییر پیمان (ریال؛ اگر تمدید بدون تغییر مبلغ است 0 بزنید):"
    prompt(message.chat.id, hint, add_appendix_amount, cno, ano, letter, ndate, atype)


def add_appendix_amount(message, cno, ano, letter, ndate, atype):
    amount = parse_int(message.text)
    if amount is None:
        return ask_again(message, "مبلغ نامعتبر. یک عدد وارد کنید (کاهش را با علامت منفی):", lambda m: add_appendix_amount(m, cno, ano, letter, ndate, atype))
    if atype == "افزایش مبلغ" and amount <= 0:
        return ask_again(message, "برای افزایش مبلغ، مبلغ باید مثبت باشد. دوباره وارد کنید:", lambda m: add_appendix_amount(m, cno, ano, letter, ndate, atype))
    if atype == "کاهش مبلغ" and amount >= 0:
        return ask_again(message, "برای کاهش مبلغ، مبلغ باید منفی باشد (مثل -5000000). دوباره وارد کنید:", lambda m: add_appendix_amount(m, cno, ano, letter, ndate, atype))
    if atype == "تمدید زمان" and amount != 0:
        return ask_again(message, "برای تمدید زمان مبلغ تغییر باید 0 باشد. دوباره وارد کنید:", lambda m: add_appendix_amount(m, cno, ano, letter, ndate, atype))
    prompt(message.chat.id, "شرح و علت تغییر پیمان:", save_appendix, cno, ano, letter, ndate, atype, amount)


def save_appendix(message, cno, ano, letter, ndate, atype, amount):
    reason = (message.text or "").strip()
    try:
        execute(
            """
            INSERT INTO appendices (appendix_no, contract_no, notice_letter_no, notice_date,
                                    appendix_type, change_amount, change_reason)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (ano, cno, letter, ndate, atype, amount, reason),
        )
    except psycopg2.Error as e:
        bot.send_message(message.chat.id, f"خطا در ثبت الحاقیه: {e.pgerror or e}", reply_markup=main_menu())
        return
    bot.send_message(
        message.chat.id,
        f"✅ الحاقیه {ano} برای قرارداد {cno} ثبت شد.\nنوع: {atype} | مبلغ تغییر: {fmt_money(amount)} ریال",
        reply_markup=main_menu(),
    )


# ---------------------------------------------------------------- ثبت صورت‌وضعیت
@bot.message_handler(func=lambda m: m.text == "ثبت صورت‌وضعیت")
@login_required
def add_statement_start(message):
    prompt(message.chat.id, "شماره قرارداد:", add_statement_contract)


def add_statement_contract(message):
    cno = (message.text or "").strip()
    if not query("SELECT 1 FROM contracts WHERE contract_no = %s", (cno,)):
        return ask_again(message, "قراردادی با این شماره یافت نشد. شماره قرارداد را دوباره وارد کنید:", add_statement_contract)
    prompt(message.chat.id, "فاز پروژه:", add_statement_phase, cno, markup=choice_menu(PHASES))


def add_statement_phase(message, cno):
    phase = (message.text or "").strip()
    if phase not in PHASES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(PHASES), lambda m: add_statement_phase(m, cno))
    prompt(message.chat.id, f"شماره سریال صورت‌وضعیت در فاز «{phase}» (سریال بعدی: {next_serial(cno, phase)}):",
           add_statement_serial, cno, phase)


def add_statement_serial(message, cno, phase):
    serial = parse_int(message.text)
    expected = next_serial(cno, phase)
    if serial is None or serial < 1:
        return ask_again(message, "سریال باید عدد صحیح مثبت باشد. دوباره وارد کنید:", lambda m: add_statement_serial(m, cno, phase))
    if serial != expected:
        return ask_again(
            message,
            f"سریال در هر فاز باید ترتیبی و یکتا باشد؛ در این فاز سریال بعدی {expected} است. دوباره وارد کنید:",
            lambda m: add_statement_serial(m, cno, phase),
        )
    prompt(message.chat.id, "تاریخ ثبت صورت‌وضعیت (مثل 1405-07-01):", add_statement_date, cno, phase, serial)


def add_statement_date(message, cno, phase, serial):
    rdate = parse_date(message.text)
    if not rdate:
        return ask_again(message, "تاریخ نامعتبر. قالب درست: 1405-07-01", lambda m: add_statement_date(m, cno, phase, serial))
    prompt(message.chat.id, "دوره کارکرد (ماه و سال؛ مثل مهر 1405):", add_statement_period, cno, phase, serial, rdate)


def add_statement_period(message, cno, phase, serial, rdate):
    period = (message.text or "").strip()
    if not period:
        return ask_again(message, "دوره کارکرد نمی‌تواند خالی باشد. دوباره وارد کنید:", lambda m: add_statement_period(m, cno, phase, serial, rdate))
    prompt(message.chat.id, "نوع صورت‌وضعیت:", add_statement_type, cno, phase, serial, rdate, period,
           markup=choice_menu(STATEMENT_TYPES))


def add_statement_type(message, cno, phase, serial, rdate, period):
    stype = (message.text or "").strip()
    if stype not in STATEMENT_TYPES:
        return ask_again(message, "گزینه نامعتبر. یکی از: " + " / ".join(STATEMENT_TYPES), lambda m: add_statement_type(m, cno, phase, serial, rdate, period))
    prompt(message.chat.id, "مبلغ کارکرد ناخالص تأییدشده این دوره (ریال):", add_statement_gross, cno, phase, serial, rdate, period, stype)


def add_statement_gross(message, cno, phase, serial, rdate, period, stype):
    gross = parse_int(message.text)
    if gross is None or gross < 0:
        return ask_again(message, "مبلغ نامعتبر. فقط عدد غیرمنفی وارد کنید:", lambda m: add_statement_gross(m, cno, phase, serial, rdate, period, stype))
    prompt(message.chat.id, "مبلغ ناخالص دریافتی (وصولی) این دوره (ریال؛ اگر هنوز دریافتی نیست 0):",
           save_statement, cno, phase, serial, rdate, period, stype, gross)


def save_statement(message, cno, phase, serial, rdate, period, stype, gross):
    received = parse_int(message.text)
    if received is None or received < 0:
        return ask_again(message, "مبلغ نامعتبر. فقط عدد غیرمنفی وارد کنید:", lambda m: save_statement(m, cno, phase, serial, rdate, period, stype, gross))
    try:
        execute(
            """
            INSERT INTO statements (contract_no, project_phase, serial_no, register_date,
                                    period, statement_type, gross_amount, received_amount)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (cno, phase, serial, rdate, period, stype, gross, received),
        )
    except psycopg2.Error as e:
        bot.send_message(message.chat.id, f"خطا در ثبت صورت‌وضعیت: {e.pgerror or e}", reply_markup=main_menu())
        return
    bot.send_message(
        message.chat.id,
        f"✅ صورت‌وضعیت {cno} / {phase} / سریال {serial} ثبت شد.\n"
        f"ناخالص: {fmt_money(gross)} | دریافتی: {fmt_money(received)} | "
        f"مانده: {fmt_money(gross - received)} ریال",
        reply_markup=main_menu(),
    )


# ---------------------------------------------------------------- راه‌اندازی
def init_db():
    """اجرای schema.sql در صورت نبود جداول (CREATE TABLE IF NOT EXISTS)."""
    sql_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sql", "schema.sql")
    with open(sql_path, encoding="utf-8") as f:
        sql = f.read()
    conn = db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
    finally:
        conn.close()
    print("جداول بررسی/ایجاد شدند.")


if __name__ == "__main__":
    init_db()
    print("ربات در حال اجراست...")
    bot.polling(non_stop=True)
