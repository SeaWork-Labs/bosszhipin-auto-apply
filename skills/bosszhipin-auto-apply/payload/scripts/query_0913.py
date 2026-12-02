# 0913 收尾复查：落库数 + 配送类泄漏检查（v7.8.0 全变体）+ 新词产出
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-13%'").fetchone()[0]
print('today 0913 applied: %d' % n)

BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送',
       '送酒', '跑腿', '闪送', '众包', '货运', '搬运', '装卸', '安全员']
rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-13%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('delivery/driver leak check (all variants): %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-13%' AND score <= 62 ORDER BY score LIMIT 12").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

print('--- NEW_0913 direction hits ---')
for kw in ['短剧', '编剧', '编导', '微短剧', 'Dify', 'Coze', 'n8n', '扣子', '工作流',
           '半导体', '光伏', '智能驾驶', '低空', '无人机', '芯片设计',
           '内容运营', 'AIGC运营', '新媒体', '文案', '智算', 'GPU', 'CUDA', '医药', '制药', '医疗']:
    hits = [po for co, po in rows if kw.lower() in po.lower()]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
