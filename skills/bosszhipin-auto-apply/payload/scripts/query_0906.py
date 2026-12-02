# -*- coding: utf-8 -*-
"""0907 发车前分析：昨日(0906)哪些关键词池仍有产出，确定今日FILL池"""
import sqlite3

DB = r"D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db"
c = sqlite3.connect(DB).cursor()
rows = c.execute(
    "SELECT position, salary, score FROM applications WHERE apply_date='2026-09-06' ORDER BY id"
).fetchall()
print(f"0906 total: {len(rows)}")
for p, s, sc in rows:
    print(f"{sc:>3}  {p}  |  {s}")
