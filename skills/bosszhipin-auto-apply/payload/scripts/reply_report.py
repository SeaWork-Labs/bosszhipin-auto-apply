# -*- coding: utf-8 -*-
"""
reply_report.py — HR回馈统计报表（只读，不碰Chrome/CDP，随时可跑）
维度：总体回馈率 / 按日回馈率 / 高频回馈公司TOP / 最近replied明细
"""
import sqlite3, os

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'applications.db')
c = sqlite3.connect(DB)

total = c.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
replied = c.execute("SELECT COUNT(*) FROM applications WHERE status='replied'").fetchone()[0]
print('=== 回馈总览 ===')
print('累计投递 %d | HR回馈 %d | 回馈率 %.1f%%' % (total, replied, replied * 100.0 / max(total, 1)))

print('\n=== 按日回馈率（近10个投递日）===')
for r in c.execute("""SELECT apply_date, COUNT(*) total,
        SUM(CASE WHEN status='replied' THEN 1 ELSE 0 END) rep
        FROM applications GROUP BY apply_date ORDER BY apply_date DESC LIMIT 10"""):
    print('  %s  投%d 回%d (%.0f%%)' % (r[0], r[1], r[2], r[2] * 100.0 / max(r[1], 1)))

print('\n=== 回馈公司 TOP15（按回馈次数）===')
for r in c.execute("""SELECT company, COUNT(*) n FROM applications
        WHERE status='replied' GROUP BY company ORDER BY n DESC LIMIT 15"""):
    print('  %s ×%d' % (r[0], r[1]))

print('\n=== 最近回馈明细（近20条）===')
for r in c.execute("""SELECT apply_date, company, position FROM applications
        WHERE status='replied' ORDER BY id DESC LIMIT 20"""):
    print('  %s | %s | %s' % r)
