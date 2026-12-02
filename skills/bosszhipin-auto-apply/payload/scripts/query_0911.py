# 0911 收尾复查：落库数 + 司机/外卖/骑手类泄漏检查 + 新词产出
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-11%'").fetchone()[0]
print('today 0911 applied: %d' % n)

BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送', '安全员']
rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-11%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('rider/delivery/driver leak check: %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-11%' AND score <= 62 ORDER BY score LIMIT 12").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

print('--- NEW_0911 direction hits ---')
for kw in ['剪辑', '特效', '动画', '配音', '写真', '数字员工', 'AI办公', 'Copilot', 'AI助手', '搜索',
           '政务', '零售', '旅游', '能源', '建筑', '农业', '智慧城市', '眼镜',
           '大模型产品', '大模型运营', '推理', '解决方案', '集成', '转型', '穿戴', 'Agent平台', '数据运营']:
    hits = [po for co, po in rows if kw in po]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
