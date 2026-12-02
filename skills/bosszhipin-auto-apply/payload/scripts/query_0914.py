# 0914 收尾复查：落库 + 配送类泄漏 + 实习类泄漏（今日新增）+ 新词产出
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-14%'").fetchone()[0]
print('today 0914 applied: %d' % n)

# 配送类 16 变体 + 安全员
BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送',
       '送酒', '跑腿', '闪送', '众包', '货运', '搬运', '装卸', '安全员']
# 实习类（用户 0914 明确重申不投）
INTERN = ['实习', '应届', '校招', '管培生', '秋招', '春招', '可转正', '见习',
          '23届', '24届', '25届', '26届', '27届', '毕业生']

rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-14%'").fetchall()
leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('delivery/driver leak: %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

ileaks = [(co, po) for co, po in rows if any(b in po for b in INTERN)]
print('internship leak: %d found' % len(ileaks))
for co, po in ileaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-14%' AND score <= 62 ORDER BY score LIMIT 10").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

print('--- NEW_0914 direction hits ---')
for kw in ['海外', '译制', '投放', '出海', '即梦', '可灵', 'Runway', 'Sora', 'Viggle', 'Midjourney',
           '数字人', '直播', '虚拟人', 'TikTok', '本地化', '网文', '剧本', '小说',
           '游戏策划', '游戏AI', '关卡', '美术']:
    hits = [po for co, po in rows if kw.lower() in po.lower()]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
