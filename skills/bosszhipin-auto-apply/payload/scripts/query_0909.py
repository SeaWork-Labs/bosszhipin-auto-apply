# 0909 收尾复查：落库数 + 司机/外卖/骑手类泄漏检查
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-09%'").fetchone()[0]
print('today 0909 applied: %d' % n)

# 泄漏检查：今日所有投递的职位名里查司机/外卖/骑手类关键词
BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送']
rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-09%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('rider/delivery/driver leak check: %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

# 分数分布抽查（压线60分的灰色岗）
low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-09%' AND score <= 62 ORDER BY score LIMIT 10").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)
