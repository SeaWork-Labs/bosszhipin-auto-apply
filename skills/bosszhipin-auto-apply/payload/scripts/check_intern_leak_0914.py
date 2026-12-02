# 实习岗泄漏回查：全库扫描已投职位是否含实习/应届/校招系词
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

INTERN = ['实习', '应届', '校招', '管培生', '秋招', '春招', '可转正', '见习', 'Trainee', 'trainee',
          '23届', '24届', '25届', '26届', '27届', '毕业生']
rows = c.execute("SELECT apply_date, company, position FROM applications").fetchall()
hits = [(d, co, po) for d, co, po in rows if any(k in po for k in INTERN)]
print('internship leak scan (all history): %d found' % len(hits))
for h in hits[:20]:
    print('  LEAK:', h)
