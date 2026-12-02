# 0919 收尾复查：落库 + 配送类泄漏 + 实习类泄漏 + 城市泄漏 + 新词产出
import sqlite3

DB = r'D:\GitHub\hermescn\skills\bosszhipin-auto-apply\data\applications.db'
c = sqlite3.connect(DB)

n = c.execute("SELECT COUNT(*) FROM applications WHERE apply_date LIKE '2026-09-19%'").fetchone()[0]
print('today 0919 applied: %d' % n)

# 配送类 16 变体 + 安全员 + 防损
BAD = ['司机', '网约车', '代驾', '外卖', '送餐', '快递员', '骑手', '配送',
       '送酒', '跑腿', '闪送', '众包', '货运', '搬运', '装卸', '安全员', '防损']
# 实习类（用户明确不投）
INTERN = ['实习', '应届', '校招', '管培生', '秋招', '春招', '可转正', '见习',
          '23届', '24届', '25届', '26届', '27届', '毕业生']
# 城市名单（非深圳城市标记，is_non_local 同源名单）
CITIES = ['北京', '上海', '广州', '杭州', '成都', '西安', '武汉', '南京', '苏州',
          '长沙', '重庆', '天津', '郑州', '青岛', '合肥', '福州', '厦门', '昆明',
          '贵阳', '南昌', '济南', '沈阳', '大连', '哈尔滨', '长春', '石家庄',
          '太原', '兰州', '乌鲁木齐', '拉萨', '西宁', '银川', '呼和浩特',
          '南宁', '海口', '佛山', '东莞', '珠海', '中山', '惠州', '汕头',
          '无锡', '宁波', '温州', '泉州', '烟台', '威海', '徐州', '常州',
          '绍兴', '嘉兴', '台州', '金华', '洛阳', '襄阳', '宜昌']

rows = c.execute("SELECT company, position FROM applications WHERE apply_date LIKE '2026-09-19%'").fetchall()

leaks = [(co, po) for co, po in rows if any(b in po for b in BAD)]
print('delivery/driver leak: %d found' % len(leaks))
for co, po in leaks:
    print('  LEAK:', co, '|', po)

ileaks = [(co, po) for co, po in rows if any(b in po for b in INTERN)]
print('internship leak: %d found' % len(ileaks))
for co, po in ileaks:
    print('  LEAK:', co, '|', po)

# 城市泄漏：投递职位名含非深圳城市名（远程岗豁免）
REMOTE = ['远程', '线上', '居家', '全国', '线上办公', '在家']
cleaks = [(co, po) for co, po in rows
          if any(ct in po for ct in CITIES) and not any(r in po for r in REMOTE)]
print('city leak: %d found' % len(cleaks))
for co, po in cleaks:
    print('  LEAK:', co, '|', po)

low_scores = c.execute("SELECT company, position, score FROM applications WHERE apply_date LIKE '2026-09-19%' AND score <= 62 ORDER BY score LIMIT 10").fetchall()
print('borderline (<=62) sample:')
for r in low_scores:
    print('  ', r)

print('--- NEW_0919 direction hits ---')
for kw in ['机器视觉', '视觉算法', '工业视觉', '亚马逊运营', 'TikTok运营', 'TikTok',
           '漫剧', '竖屏', '微短剧', '视觉设计', '电商视觉', 'AIGC设计',
           'AI美术', 'AI生图', 'ComfyUI', 'AI游戏', '数字人', '特效', 'Shopify']:
    hits = [po for co, po in rows if kw.lower() in po.lower()]
    if hits:
        print('  [%s] x%d e.g. %s' % (kw, len(hits), hits[0][:50]))
