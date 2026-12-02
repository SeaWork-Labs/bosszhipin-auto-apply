# 0910 收尾复查：落库数 + 司机/外卖/骑手类泄漏检查
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-10%'").fetchone()[0]
print('today 0910 applied: %d' % n)

BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送']
rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-10%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('rider/delivery/driver leak check: %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-10%' AND score <= 62 ORDER BY score LIMIT 12").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

# 新词产出验证：NEW_0910 各方向的命中数（看哪些词真产出了岗位）
print('--- position keyword sample (AI hardware/industrial/content/impl) ---')
for kw in ['供应链', '跨境', '评测', '合规', '写作', '绘画', '音乐', '硬件', '安防', '座舱', '自动驾驶', '机器人', '质检', '工业', '法务', '运维', '中台', '智能体']:
    hits = [po for co, po in rows if kw in po]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
