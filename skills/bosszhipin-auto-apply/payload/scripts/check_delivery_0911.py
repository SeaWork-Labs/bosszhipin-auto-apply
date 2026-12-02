# 查歪马送酒岗详情 + 扫描所有配送类变体漏网
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

# 歪马送酒详情
row = c.execute("SELECT company, position, salary, score, greeting FROM applications WHERE position LIKE '%歪马%' OR position LIKE '%送酒%' ORDER BY id DESC LIMIT 5").fetchall()
for r in row:
    print('DETAIL:', r[0], '|', r[1], '|', r[2], '| score=', r[3])

# 全库扫描配送变体（不只今天，看历史漏了多少）
print('--- all-history delivery-variant scan ---')
BADV = ['送酒', '跑腿', '闪送', '送花', '送菜', '送药', '代送', '同城', '货运', '搬运', '装卸', '配送员', '外卖员', '众包']
rows = c.execute("SELECT apply_date, company, position FROM applications").fetchall()
hits = [(d, co, po) for d, co, po in rows if any(b in po for b in BADV)]
print('found %d suspicious' % len(hits))
for h in hits:
    print('  ', h)
