#!/usr/bin/env python3
"""رمز ادمین را تصادفی می‌سازد و داخل .env می‌نویسد. هیچ چیز چاپ نمی‌کند."""
import secrets
import string
from pathlib import Path

ENV = Path(__file__).resolve().parent.parent / ".env"
alphabet = string.ascii_letters + string.digits
password = "".join(secrets.choice(alphabet) for _ in range(32))

lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
out = []
found = False
for line in lines:
    if line.startswith("ADMIN_PASSWORD="):
        out.append("ADMIN_PASSWORD=" + password)
        found = True
    else:
        out.append(line)
if not found:
    out.append("ADMIN_PASSWORD=" + password)
ENV.write_text("\n".join(out) + "\n", encoding="utf-8")
