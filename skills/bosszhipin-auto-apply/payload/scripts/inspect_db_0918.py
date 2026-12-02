# -*- coding: utf-8 -*-
# 摸底：DB 表结构 + 状态分布 + 近7天投递量（为回馈统计功能设计）
import sqlite3
DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)
print('tables:', [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")])
print('columns:', [r[1] for r in c.execute('PRAGMA table_info(applications)')])
print('total rows:', c.execute('SELECT COUNT(*) FROM applications').fetchone()[0])
print('status values:', c.execute('SELECT status, COUNT(*) FROM applications GROUP BY status').fetchall())
print('--- last 7 days ---')
for r in c.execute("SELECT apply_date, COUNT(*) FROM applications WHERE apply_date >= '2026-09-11' GROUP BY apply_date"):
    print(' ', r)
