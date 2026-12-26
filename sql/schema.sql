-- =====================================================================
-- سامانه مدیریت پیمان و قراردادها — سه جدول متصل برای تمرین ۲ (ربات تلگرام)
-- بر اساس فاز ۳ (تبدیل ER به جدول رابطه‌ای):
--   ۱) قراردادها (قرارداد)
--   ۲) الحاقیه‌های پیمان (الحاقیه پیمان)  -> چند به یک با قرارداد
--   ۳) صورت‌وضعیت‌های مالی (صورت‌وضعیت) -> موجودیت ضعیف، کلید اصلی ترکیبی
-- =====================================================================

-- ۱) قرارداد
CREATE TABLE IF NOT EXISTS contracts (
    contract_no        VARCHAR(20)  PRIMARY KEY,                          -- شماره قرارداد (PK)
    subject            TEXT         NOT NULL,                             -- موضوع پیمان (شرح کار)
    project_code       VARCHAR(30)  NOT NULL,                             -- کد پروژه
    contract_type      VARCHAR(20)  NOT NULL CHECK (contract_type IN ('مشاور', 'پیمانکاری', 'نظارت')),
    delivery_status    VARCHAR(20)  NOT NULL CHECK (delivery_status IN ('تحویل زمین', 'حین اجرا', 'تحویل موقت', 'تحویل قطعی')),
    initial_amount     NUMERIC(18, 0) NOT NULL CHECK (initial_amount >= 0), -- مبلغ اولیه پیمان (ریال)
    start_date         DATE         NOT NULL,                             -- تاریخ شروع پیمان
    end_date_initial   DATE         NOT NULL,                             -- تاریخ خاتمه اولیه
    end_date_extended  DATE,                                              -- تاریخ خاتمه تمدیدشده
    status             VARCHAR(20)  NOT NULL CHECK (status IN ('جاری', 'خاتمه‌یافته')) -- وضعیت قرارداد
);

-- ۲) الحاقیه‌های پیمان
CREATE TABLE IF NOT EXISTS appendices (
    appendix_no     VARCHAR(20)  PRIMARY KEY,                             -- شماره الحاقیه (PK)
    contract_no     VARCHAR(20)  NOT NULL REFERENCES contracts(contract_no) ON DELETE RESTRICT, -- شماره قرارداد (FK)
    notice_letter_no VARCHAR(40) NOT NULL,                                -- شماره نامه ابلاغ
    notice_date     DATE         NOT NULL,                                -- تاریخ ابلاغ رسمی
    appendix_type   VARCHAR(20)  NOT NULL CHECK (appendix_type IN ('افزایش مبلغ', 'کاهش مبلغ', 'تمدید زمان')),
    change_amount   NUMERIC(18, 0) NOT NULL DEFAULT 0,                    -- مبلغ تغییر یافته پیمان (مثبت افزایش، منفی کاهش)
    change_reason   TEXT                                                  -- شرح و علت تغییر پیمان
);

-- ۳) صورت‌وضعیت‌های مالی (موجودیت ضعیف)
CREATE TABLE IF NOT EXISTS statements (
    contract_no     VARCHAR(20)  NOT NULL REFERENCES contracts(contract_no) ON DELETE RESTRICT, -- شماره قرارداد (PK, FK)
    project_phase   VARCHAR(20)  NOT NULL CHECK (project_phase IN ('قبل از اجرا', 'حین اجرا', 'پس از اجرا')), -- فاز پروژه (PK)
    serial_no       INTEGER      NOT NULL CHECK (serial_no > 0),           -- شماره سریال صورت‌وضعیت (PK)
    register_date   DATE         NOT NULL,                                 -- تاریخ ثبت صورت‌وضعیت
    period          VARCHAR(30)  NOT NULL,                                 -- دوره کارکرد (ماه و سال)
    statement_type  VARCHAR(20)  NOT NULL CHECK (statement_type IN ('کارکرد اصلی', 'تعدیل نرخ')), -- نوع صورت‌وضعیت
    gross_amount    NUMERIC(18, 0) NOT NULL CHECK (gross_amount >= 0),     -- مبلغ کارکرد ناخالص تأییدشده این دوره
    received_amount NUMERIC(18, 0) NOT NULL DEFAULT 0 CHECK (received_amount >= 0), -- مبلغ ناخالص دریافتی (وصولی) این دوره
    PRIMARY KEY (contract_no, project_phase, serial_no)
);
