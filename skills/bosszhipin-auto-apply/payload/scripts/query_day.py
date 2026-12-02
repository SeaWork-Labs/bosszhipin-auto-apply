# -*- coding: utf-8 -*-
"""按日期查投递分布（选次日FILL词用）。用法: python query_day.py [YYYY-MM-DD]（默认今天）"""
import sys
import sqlite3
from datetime import datetime

DB = r"D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db"
day = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
c = sqlite3.connect(DB).cursor()
rows = c.execute(
    "SELECT position, salary, score FROM applications WHERE apply_date=? ORDER BY id", (day,)
).fetchall()
print(f"{day} total: {len(rows)}")
for p, s, sc in rows:
    print(f"{sc:>3}  {p}  |  {s}")
