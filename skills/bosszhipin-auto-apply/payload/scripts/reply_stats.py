# -*- coding: utf-8 -*-
"""
reply_stats.py — HR回馈统计（v7.10.1，0920实测DOM重写）
用法：
  probe           探针：dump 聊天页DOM选择器命中情况+样本（不写库）
  scan            扫描：读全部会话→匹配DB→打印回馈表（dry-run，不写库）
  scan --write    扫描并写库（status: applied→replied，只升级不降级）
原理：Boss聊天列表每项=HR名+公司+最后一条消息+未读徽标。最后一条不是我们的
  招呼语（3模板前缀+默认"您好，可以聊聊吗？"）→ 判定HR有回馈。
实测DOM（2026-09-20 probe_chat_html_0920.py）：
  容器 .user-list > .user-list-content > ul[role="group"] > li[role="listitem"]
  ⚠️ 虚拟滚动：ul 有巨大 padding-bottom，未滚到的会话不渲染，须滚动收集
  公司 = .name-box 第2个span；消息 = .last-msg-text；时间 = .time；
  未读 = .notice-badge 存在（HR新消息未读=热门线索单独报）
匹配：聊天公司名 ↔ applications.company（精确→去后缀模糊）。
"""
import sys, os, json, time, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sqlite3
from boss_auto_apply_v17 import CDP

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'applications.db')
CHAT_URL = 'https://www.zhipin.com/web/geek/chat'

# 我们的招呼语特征（模板前缀 + Boss默认自动招呼）
OURS = ('您好，我对', 'Hi，看到贵司', '您好，我是', '您好，可以聊聊吗')

ITEM_SELECTOR = '.user-list li[role="listitem"]'
SCROLL_CONTAINER = '.user-list-content'  # 实测滚动容器（overflow:auto）
MAX_ROUNDS = 20          # 虚拟滚动轮次上限（每轮1.2s）
STALL_STOP = 3           # 连续N轮无新增→提前收工

def normalize(name):
    """公司名归一化：去空格/常见行政后缀，留核心可比对部分"""
    if not name:
        return ''
    s = re.sub(r'\s+', '', name)
    for suf in ['有限公司', '有限责任公司', '股份有限公司', '集团', '科技', '信息',
                '深圳', '深圳市', '市', '公司', '有限']:
        s = s.replace(suf, '')
    return s

def is_ours(msg):
    return any(msg.strip().startswith(p) or p in msg[:20] for p in OURS)

# 系统消息特征（既非我方招呼也非HR回馈，统计时跳过）
SYSTEM_PAT = ('您正在与Boss', '已发送给Boss', '撤回了一条消息', '对方已同意',
              '为保障您的安全建议在平台内沟通')

def is_system(msg):
    return any(p in msg for p in SYSTEM_PAT)

EXTRACT_JS = r"""(function(){
    var els = document.querySelectorAll('%s');
    var items = [];
    for (var i=0; i<els.length; i++) {
        var el = els[i];
        var spans = el.querySelectorAll('.name-box > span');
        var company = '';
        for (var j=1; j<spans.length; j++) {  // spans[0]=HR名(.name-text)，[1]=公司
            var t = (spans[j].textContent||'').trim();
            if (t && t !== '招聘者' && t !== 'BOSS') { company = t; break; }
        }
        var msgEl = el.querySelector('.last-msg-text');
        var timeEl = el.querySelector('.time');
        var nameEl = el.querySelector('.name-text');
        items.push({
            name: nameEl ? nameEl.textContent.trim() : '',
            company: company,
            last_msg: msgEl ? msgEl.textContent.trim() : '',
            time: timeEl ? timeEl.textContent.trim() : '',
            unread: !!el.querySelector('.notice-badge')
        });
    }
    return JSON.stringify(items);
})()""" % ITEM_SELECTOR

def get_items(cdp):
    """读聊天列表（虚拟滚动收集）：返回 [{name,company,last_msg,time,unread}]"""
    items, seen = [], set()
    stall = 0
    for round_i in range(MAX_ROUNDS):
        val = cdp.eval(EXTRACT_JS)
        new_cnt = 0
        if val:
            for it in json.loads(val):
                key = (it.get('company') or '') + '|' + (it.get('last_msg') or '')[:40]
                if key not in seen and it.get('company'):
                    seen.add(key)
                    items.append(it)
                    new_cnt += 1
        if new_cnt == 0:
            stall += 1
            if stall >= STALL_STOP:
                break
        else:
            stall = 0
        # 滚动虚拟列表容器加载更多
        cdp.eval(r"""(function(){
            var c = document.querySelector('%s');
            if (c) c.scrollTop = c.scrollHeight;
        })()""" % SCROLL_CONTAINER)
        time.sleep(1.2)
    return items

def match_db(conn, company):
    """聊天公司名 → DB匹配（精确→归一化互相包含）。返回命中行数"""
    exact = conn.execute(
        "SELECT COUNT(*) FROM applications WHERE company = ?", (company,)).fetchone()[0]
    if exact:
        return exact
    n = normalize(company)
    if not n or len(n) < 2:
        return 0
    rows = conn.execute("SELECT DISTINCT company FROM applications").fetchall()
    cnt = 0
    for (db_co,) in rows:
        dn = normalize(db_co)
        if dn and len(dn) >= 2 and (n in dn or dn in n):
            cnt += conn.execute(
                "SELECT COUNT(*) FROM applications WHERE company = ?", (db_co,)).fetchone()[0]
    return cnt

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'scan'
    do_write = '--write' in sys.argv

    cdp = CDP()
    cdp.nav(CHAT_URL)
    time.sleep(6)

    if mode == 'probe':
        js = """(function(){
            var out = {url: location.href};
            out.items = document.querySelectorAll('%s').length;
            out.scroll_container = !!document.querySelector('%s');
            var els = document.querySelectorAll('%s');
            out.samples = [];
            for (var i=0; i<Math.min(3, els.length); i++) {
                var spans = els[i].querySelectorAll('.name-box > span');
                out.samples.push({
                    raw: (els[i].innerText||'').replace(/\\n+/g,' | ').slice(0,150),
                    company_guess: spans.length>1 ? spans[1].textContent : ''
                });
            }
            return JSON.stringify(out, null, 1);
        })()""" % (ITEM_SELECTOR, SCROLL_CONTAINER, ITEM_SELECTOR)
        print('[probe]', cdp.eval(js))
        return

    items = get_items(cdp)
    print('chat items: %d (虚拟滚动收集)' % len(items))

    conn = sqlite3.connect(DB)
    total = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
    replied, unmatched, unread_hot = [], [], []
    for p in items:
        if not p['company']:
            continue
        if p['unread']:
            unread_hot.append((p['company'], p['name'], p['last_msg'][:40], p['time']))
        if is_ours(p['last_msg']) or is_system(p['last_msg']):
            continue  # 最后一条是我们的话或系统消息=无回馈
        hit = match_db(conn, p['company'])
        if hit:
            replied.append((p['company'], hit, p['last_msg'][:40], p['time']))
        else:
            unmatched.append((p['company'], p['last_msg'][:40], p['time']))

    print('\n=== 🔥 未读消息（HR已回复待你看）: %d 家 ===' % len(unread_hot))
    for co, nm, msg, t in unread_hot[:20]:
        print('  🔴 %s %s | %s | %s' % (co, nm, msg, t))
    print('\n=== HR回馈（最后消息非我方招呼语 & DB命中）: %d 家 / 总投递 %d ===' % (len(replied), total))
    for co, hit, msg, t in replied:
        print('  ✔ %s (DB×%d) | %s | %s' % (co, hit, msg, t))
    print('\n=== 未匹配DB的活跃会话: %d 家（对方有新消息但不在投递库）===' % len(unmatched))
    for co, msg, t in unmatched[:15]:
        print('  ? %s | %s | %s' % (co, msg, t))

    if do_write and replied:
        n = 0
        for co, hit, _, _ in replied:
            # 精确 + 模糊命中的公司全部升级
            cur = conn.execute(
                "UPDATE applications SET status='replied' WHERE company=? AND status='applied'",
                (co,))
            n += cur.rowcount
            if not cur.rowcount:
                # 模糊命中：归一化包含的公司也升级
                for (db_co,) in conn.execute("SELECT DISTINCT company FROM applications").fetchall():
                    if normalize(db_co) and (normalize(co) in normalize(db_co) or normalize(db_co) in normalize(co)):
                        n += conn.execute(
                            "UPDATE applications SET status='replied' WHERE company=? AND status='applied'",
                            (db_co,)).rowcount
            conn.commit()
        print('\n[WRITE] applied→replied: %d 行' % n)
    elif do_write:
        print('\n[WRITE] 无可写（replied为空）')
    else:
        print('\n[dry-run] 未写库。加 --write 生效')

if __name__ == '__main__':
    main()
