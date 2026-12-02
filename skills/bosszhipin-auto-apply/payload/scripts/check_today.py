import sqlite3, datetime
c = sqlite3.connect(r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db')
today = datetime.date.today().isoformat()
n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE ?", (today + '%',)).fetchone()[0]
print('today (%s) applied: %d' % (today, n))
recent = c.execute("SELECT apply_date, company, position FROM applications ORDER BY id DESC LIMIT 5").fetchall()
for r in recent:
    print(r)
