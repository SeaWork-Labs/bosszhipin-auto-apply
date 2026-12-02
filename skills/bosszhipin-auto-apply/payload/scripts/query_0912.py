# 0912 收尾复查：落库数 + 配送类泄漏检查（v7.8.0 全变体）+ 新词产出
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-12%'").fetchone()[0]
print('today 0912 applied: %d' % n)

# v7.8.0 全变体（含安全员灰名单）
BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送',
       '送酒', '跑腿', '闪送', '众包', '货运', '搬运', '装卸', '安全员']
rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-12%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('delivery/driver leak check (all variants): %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-12%' AND score <= 62 ORDER BY score LIMIT 12").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

print('--- NEW_0912 direction hits ---')
for kw in ['营销', '投放', '广告优化', '训练师', '对话设计', '指令', '面试', '测试',
           '语音', 'TTS', '翻译', '仿真', '世界模型', '安全', '推理', '算力', '培训', '课程', '多模态']:
    hits = [po for co, po in rows if kw in po]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
