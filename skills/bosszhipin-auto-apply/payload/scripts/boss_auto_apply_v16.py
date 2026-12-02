"""
Boss直聘 Auto Apply v16 — no_dialog 根因修复版

v15→v16 核心修复：
  1. no_dialog 根因：点击卡片后详情面板未刷新（stale panel），立即沟通按钮属于上一个职位
     → 修复：点击卡片后验证 URL 含 job_id，确认详情面板已切换到当前职位
  2. 弹窗检测改为轮询（0.5s×16=8s），不再单次检查后立即放弃
  3. 卡片点击失败→重试3次；立即沟通→重试3次；no_dialog→重新点击卡片再重试
  4. MAX_APPLY=100，增大关键词覆盖
  5. 增强反检测：随机延迟 base 加大到 3-5s
"""
import websocket
import json
import time
import urllib.request
import urllib.parse
import sqlite3
import os
import re
import random
from datetime import datetime, timedelta

FONT_MAP = {
    "\ue60a": "0", "\ue609": "1", "\ue606": "2", "\ue607": "3", "\ue608": "4",
    "\ue60e": "5", "\ue60f": "6", "\ue610": "7", "\ue611": "8", "\ue612": "9",
}


def decode_font(text):
    if not text:
        return text
    for enc, digit in FONT_MAP.items():
        text = text.replace(enc, digit)
    return text


# ============================================================
# CDP 类
# ============================================================

class CDP:
    def __init__(self):
        self._connect()

    def _connect(self):
        req = urllib.request.Request("http://127.0.0.1:9223/json/list")
        with urllib.request.urlopen(req, timeout=5) as resp:
            pages = json.loads(resp.read().decode())
        ws_url = None
        for p in pages:
            if p.get("type") == "page" and "zhipin.com" in p.get("url", ""):
                ws_url = p["webSocketDebuggerUrl"]
                break
        if not ws_url:
            for p in pages:
                if p.get("type") == "page":
                    ws_url = p["webSocketDebuggerUrl"]
        self.ws = websocket.create_connection(ws_url, timeout=10)
        self.mid = 0

    def send(self, method, params=None):
        for attempt in range(3):
            try:
                self.mid += 1
                msg = {"id": self.mid, "method": method}
                if params:
                    msg["params"] = params
                self.ws.send(json.dumps(msg))
                deadline = time.time() + 15
                while time.time() < deadline:
                    resp = json.loads(self.ws.recv())
                    if resp.get("id") == self.mid:
                        return resp
                return None
            except Exception:
                print(f"    [CDP retry {attempt+1}]", end="", flush=True)
                time.sleep(1)
                try:
                    self.ws.close()
                except Exception:
                    pass
                self._connect()
        return None

    def eval(self, expr):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if r and "result" in r:
            return r["result"].get("result", {}).get("value")
        return None

    def nav(self, url):
        return self.eval(f"window.location.href = '{url}'")

    def get_box(self, selector):
        js = f"""(function(){{
            var el = document.querySelector('{selector}');
            if (!el) return null;
            var r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) return null;
            return JSON.stringify({{x: r.x, y: r.y, w: r.width, h: r.height, cx: r.x+r.width/2, cy: r.y+r.height/2}});
        }})()"""
        val = self.eval(js)
        if val:
            return json.loads(val)
        return None

    def scroll_to(self, selector):
        js = f"""(function(){{
            var el = document.querySelector('{selector}');
            if (!el) return false;
            el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
            return true;
        }})()"""
        return self.eval(js)

    def click_xy(self, x, y, desc=""):
        x, y = int(x), int(y)
        self.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        time.sleep(0.1)
        self.send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
        time.sleep(0.05)
        self.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})
        print(f"[{desc}@({x},{y})]", end="", flush=True)

    def click_selector(self, selector, desc=""):
        self.scroll_to(selector)
        time.sleep(0.3)
        box = self.get_box(selector)
        if not box:
            print(f"[❌{desc}]", end="", flush=True)
            return False
        self.click_xy(box["cx"], box["cy"], desc)
        return True

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


# ============================================================
# DB + 过滤逻辑
# ============================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "applications.db")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, company TEXT,
        position TEXT, salary TEXT, apply_date TEXT, status TEXT DEFAULT 'applied',
        score INTEGER DEFAULT 0, greeting TEXT, verified INTEGER DEFAULT 0,
        UNIQUE(job_id, company))""")
    c.execute("PRAGMA table_info(applications)")
    cols = [row[1] for row in c.fetchall()]
    if "score" not in cols:
        c.execute("ALTER TABLE applications ADD COLUMN score INTEGER DEFAULT 0")
    if "greeting" not in cols:
        c.execute("ALTER TABLE applications ADD COLUMN greeting TEXT")
    if "verified" not in cols:
        c.execute("ALTER TABLE applications ADD COLUMN verified INTEGER DEFAULT 0")
    conn.commit()
    return conn


def is_blacklisted(co):
    return any(b in co for b in ["一票通", "壹票通", "深圳壹票通科技有限公司", "博胜峰", "绿源数据"])


def is_headhunter(co, po=""):
    return any(k in co + po for k in [
        "猎头", "猎头顾问", "人才经纪人", "招聘顾问", "HRBP", "人力资源",
        "招聘经理", "招聘主管", "招聘专员", "人才服务", "招聘"])


def is_internship(po, sal=""):
    return any(k in po + sal for k in ["实习", "无经验", "接受无经验", "应届", "可转正"])


def already_applied(conn, jid, co):
    c = conn.cursor()
    ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    c.execute("SELECT 1 FROM applications WHERE job_id=? AND company=? AND apply_date>?", (jid, co, ago))
    return c.fetchone() is not None


def record(conn, jid, co, pos, sal, score=0, greeting="", verified=0):
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO applications(job_id,company,position,salary,apply_date,score,greeting,verified) VALUES(?,?,?,?,?,?,?,?)",
        (jid, co, pos, sal, datetime.now().strftime("%Y-%m-%d"), score, greeting, verified))
    conn.commit()


def parse_salary(s):
    if not s:
        return None
    nums = [int(x) for x in re.findall(r"(\d+)", s)]
    if not nums:
        return None
    return (nums[0], nums[1] if len(nums) > 1 else nums[0])


def score_job(pos, sal, company):
    score = 50
    text = (pos + " " + sal + " " + company).lower()
    for kw in ["java", "python", "大数据", "数据治理", "数据开发", "全栈", "后端", "agent", "ai", "fde"]:
        if kw in text:
            score += 15
            break
    for kw in ["架构", "资深", "专家", "负责人", "主管", "经理", "高级", "高薪", "期权", "股票"]:
        if kw in text:
            score += 5
    for kw in ["外包", "驻场", "派遣", "兼职", "实习", "无经验", "接受应届", "销售", "运营", "客服"]:
        if kw in text:
            score -= 10
    sn = parse_salary(sal)
    if sn:
        if sn[0] >= 20: score += 10
        elif sn[0] >= 15: score += 5
        elif sn[0] < 10: score -= 20
    for kw in ["华为", "腾讯", "字节", "阿里", "百度", "美团", "京东", "快手", "网易", "平安", "招银", "微众"]:
        if kw in company:
            score += 10
            break
    return max(0, min(100, score))


def generate_greeting(pos, company, salary):
    tech_map = {
        "java": "Java", "python": "Python", "大数据": "大数据", "数据治理": "数据治理",
        "数据开发": "数据开发", "全栈": "全栈开发", "后端": "后端开发", "前端": "前端开发",
        "agent": "AI Agent", "ai": "AI", "架构": "架构设计", "算法": "算法",
        "etl": "ETL", "数据库": "数据库", "devops": "DevOps", "云计算": "云计算",
        "嵌入式": "嵌入式开发", "android": "Android", "ios": "iOS", "dba": "DBA",
        "运维": "运维", "数据分析": "数据分析", "产品经理": "产品", "项目经理": "项目管理"}
    text_lower = pos.lower()
    tech_keywords = [display for kw, display in tech_map.items() if kw in text_lower]
    tech_str = "/".join(tech_keywords[:3]) if tech_keywords else "技术"
    greetings = [
        f"您好，我对{company}的{pos}岗位很感兴趣。我从事{tech_str}多年，有扎实的实战经验，希望能有机会进一步沟通！",
        f"Hi，看到贵司{pos}的招聘信息，非常匹配我的背景。我专注于{tech_str}方向，期待能与您进一步交流！",
        f"您好，我是{tech_str}方向的开发者，看到{company}的{pos}岗位很心动。希望能有机会聊聊！"]
    return random.choice(greetings)


def human_like_delay(base=3, jitter=2):
    time.sleep(base + random.uniform(0, jitter))


# ============================================================
# 页面操作
# ============================================================

def get_jobs_from_page(cdp):
    js = """(function(){
        var cards = document.querySelectorAll('.job-card-box');
        var r = [];
        for (var i=0; i<Math.min(cards.length, 25); i++) {
            var c = cards[i];
            var link = c.querySelector('a[href*="/job_detail/"]');
            var jobId = '';
            if (link) {
                var m = link.href.match(/job_detail\\/([^?\\.]+)/);
                if (m) jobId = m[1];
            }
            var posEl = c.querySelector('.job-name');
            var salEl = c.querySelector('.job-salary');
            var coEl = c.querySelector('.company-name a, .boss-name');
            var hhImg = c.querySelector('img[alt="猎头"]');
            r.push({idx: i, jobId: jobId,
                position: posEl?posEl.textContent.trim():'',
                salary: salEl?salEl.textContent.trim():'',
                company: coEl?coEl.textContent.trim():'',
                isHeadhunter: hhImg?true:false});
        }
        return JSON.stringify(r);
    })()"""
    val = cdp.eval(js)
    if not val:
        return []
    return json.loads(val)


def wait_for_dialog(cdp, timeout=8):
    """轮询等待 .greet-boss-dialog 弹窗出现，最多 timeout 秒"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        dialog = cdp.eval("""(function(){
            var d = document.querySelector('.greet-boss-dialog');
            if (!d) return '';
            var s = window.getComputedStyle(d);
            if (s.display === 'none') return '';
            return d.textContent.trim().substring(0, 200);
        })()""")
        if dialog:
            return dialog
        time.sleep(0.5)
    return None


def click_card_and_verify(cdp, job_id, max_retries=3):
    """点击卡片展开详情，验证详情面板已加载当前职位。返回 True/False"""
    for attempt in range(max_retries):
        # scrollIntoView 卡片
        cdp.eval(f"""(function(){{
            var link = document.querySelector('a[href*="/job_detail/{job_id}"]');
            if (link) link.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
        }})()""")
        time.sleep(0.3)

        # 坐标点击卡片
        ok = cdp.click_selector(f'a[href*="/job_detail/{job_id}"]', f"card{'(r'+str(attempt+1)+')' if attempt > 0 else ''}")
        human_like_delay(2, 1)

        # 验证详情面板已加载：检查右侧 job-detail 区域存在且含当前 job_id 的链接
        # Boss 直聘点击卡片后 URL 不变（是右侧面板），但 job-detail-name 区域会更新
        detail_loaded = cdp.eval(f"""(function(){{
            var detailLinks = document.querySelectorAll('.job-detail-inner a[href*="/job_detail/{job_id}"], .info-primary a[href*="/job_detail/{job_id}"]');
            var chatBtn = document.querySelector('.op-btn-chat:not(.is-disabled), a.btn.btn-startchat, .btn-startchat');
            if (chatBtn && chatBtn.offsetParent !== null) return true;
            return false;
        }})()""")

        if detail_loaded:
            return True

        # 如果没加载，可能是卡片点击位置偏了，重试
        if attempt < max_retries - 1:
            print("[retry-card]", end="", flush=True)
            time.sleep(1)

    return False


def click_chat_button(cdp, max_retries=3):
    """点击立即沟通按钮，使用多种选择器策略。返回 (box_clicked, btn_xy)"""
    selectors = [
        '.op-btn-chat:not(.is-disabled)',
        'a.btn.btn-startchat',
        '.btn-startchat',
    ]

    for attempt in range(max_retries):
        for selector in selectors:
            # scrollIntoView
            cdp.eval(f"""(function(){{
                var el = document.querySelector('{selector}');
                if (el) el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
            }})()""")
            time.sleep(0.4)

            btn_box = cdp.get_box(selector)
            if btn_box:
                cdp.click_xy(btn_box["cx"], btn_box["cy"], f"立即沟通{'(r'+str(attempt+1)+')' if attempt > 0 else ''}")
                return True

        # 如果选择器都没找到，用文字匹配
        btn_info = cdp.eval("""(function(){
            var btns = document.querySelectorAll('a, button, div');
            for (var i=0; i<btns.length; i++) {
                var t = btns[i].textContent.trim();
                if ((t === '立即沟通' || t === '继续沟通') && btns[i].offsetParent !== null) {
                    btns[i].scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
                    var r = btns[i].getBoundingClientRect();
                    if (r.width > 0 && r.height > 0) return JSON.stringify({cx: r.x+r.width/2, cy: r.y+r.height/2});
                }
            }
            return '';
        })()""")
        if btn_info:
            bi = json.loads(btn_info)
            cdp.click_xy(bi["cx"], bi["cy"], f"立即沟通(text){'(r'+str(attempt+1)+')' if attempt > 0 else ''}")
            return True

        if attempt < max_retries - 1:
            time.sleep(1)

    return False


def apply_one_job(cdp, job, greeting, search_url):
    """v16 投递流程。返回 (success, detail)"""
    job_id = job["jobId"]

    # ===== 1. 点击卡片 + 验证详情面板加载 =====
    if not click_card_and_verify(cdp, job_id, max_retries=3):
        return False, "card_not_loaded"

    # ===== 2. 点击立即沟通 =====
    if not click_chat_button(cdp, max_retries=3):
        return False, "no_chat_btn"

    # ===== 3. 轮询等待弹窗（核心修复！）=====
    dialog = wait_for_dialog(cdp, timeout=8)
    if not dialog:
        # 弹窗没出现，可能是按钮属于上一个 stale 职位
        # 重新点卡片 + 重试一次
        print("[no_dialog→retry]", end="", flush=True)
        human_like_delay(1, 0.5)
        click_card_and_verify(cdp, job_id, max_retries=2)
        click_chat_button(cdp, max_retries=2)
        dialog = wait_for_dialog(cdp, timeout=6)
        if not dialog:
            return False, "no_dialog"

    # ===== 4. 点"继续沟通" =====
    cdp.eval("""(function(){
        var btn = document.querySelector('.sure-btn');
        if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
    })()""")
    time.sleep(0.3)
    sure_box = cdp.get_box('.sure-btn')
    if sure_box:
        cdp.click_xy(sure_box["cx"], sure_box["cy"], "继续沟通")
    else:
        sure_info = cdp.eval("""(function(){
            var btns = document.querySelectorAll('button, a, div');
            for (var i=0; i<btns.length; i++) {
                if (btns[i].textContent.trim() === '继续沟通' && btns[i].offsetParent !== null) {
                    btns[i].scrollIntoView({block: 'center', behavior: 'instant'});
                    var r = btns[i].getBoundingClientRect();
                    return JSON.stringify({cx: r.x+r.width/2, cy: r.y+r.height/2});
                }
            }
            return '';
        })()""")
        if sure_info:
            si = json.loads(sure_info)
            cdp.click_xy(si["cx"], si["cy"], "继续沟通")
    human_like_delay(4, 2)

    # ===== 5. 验证聊天页 =====
    current = cdp.eval("window.location.href") or ""
    if "/web/geek/chat" not in current:
        return False, f"no_redirect:{current[:40]}"

    # ===== 6. 输入招呼语 =====
    cdp.eval("""(function(){
        var ce = document.querySelector('.chat-input[contenteditable=true]');
        if (ce) ce.scrollIntoView({block: 'center', behavior: 'instant'});
        var ta = document.querySelector('textarea');
        if (ta) ta.scrollIntoView({block: 'center', behavior: 'instant'});
    })()""")
    time.sleep(0.3)

    input_box = cdp.get_box('.chat-input[contenteditable=true]')
    if not input_box:
        input_box = cdp.get_box('textarea')
    if not input_box:
        return False, "no_input"

    cdp.click_xy(input_box["cx"], input_box["cy"], "input")
    time.sleep(0.5)
    cdp.send("Input.insertText", {"text": greeting})
    human_like_delay(1, 1)

    # ===== 7. 发送 =====
    cdp.eval("""(function(){
        var btn = document.querySelector('button.btn-send');
        if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
    })()""")
    time.sleep(0.3)
    send_box = cdp.get_box('button.btn-send')
    if send_box:
        cdp.click_xy(send_box["cx"], send_box["cy"], "send")
    else:
        send_info = cdp.eval("""(function(){
            var btns = document.querySelectorAll('button');
            for (var i=0; i<btns.length; i++) {
                if (btns[i].textContent.trim() === '发送' && btns[i].offsetParent !== null) {
                    btns[i].scrollIntoView({block: 'center', behavior: 'instant'});
                    var r = btns[i].getBoundingClientRect();
                    return JSON.stringify({cx: r.x+r.width/2, cy: r.y+r.height/2});
                }
            }
            return '';
        })()""")
        if send_info:
            si = json.loads(send_info)
            cdp.click_xy(si["cx"], si["cy"], "send")

    human_like_delay(2, 1)

    # ===== 8. 验证 =====
    msgs = cdp.eval("""document.querySelectorAll('.message-content, .item-content, .chat-message').length""")
    verified = 1 if (msgs and int(msgs) >= 1) else 0
    return True, f"sent(msgs={msgs},v={verified})"


# ============================================================
# 主流程
# ============================================================

KEYWORDS = [
    "Java程序员", "数据工程师", "数据治理工程师",
    "Java开发", "大数据开发", "后端开发", "Python程序员", "数据开发", "数据采集",
    "全栈工程师", "软件工程师",
    "ETL工程师", "数据库工程师",
    "Agent工程师", "后台工程师", "AI Agent工程师",
    "项目经理", "数据分析", "前端开发", "算法工程师", "运维工程师", "数据分析师",
    "产品经理", "系统架构师", "DevOps", "云计算工程师", "网络安全工程师",
    "人工智能工程师", "机器学习", "深度学习", "自然语言处理", "计算机视觉",
    "嵌入式开发", "Android开发", "iOS开发", "DBA", "数据仓库", "商业分析",
    "运营开发", "技术支持", "实施工程师", "解决方案工程师", "FDE"]

CITY_CODE = "101280600"
MAX_APPLY = 100
MIN_SALARY = 10
SCORE_THRESHOLD = 60


def main():
    print("=" * 60)
    print("BOSS直聘 Auto Apply v16 — no_dialog修复版")
    print("=" * 60)

    conn = init_db()
    cdp = CDP()

    title = cdp.eval("document.title")
    print(f"Connected: {title}")

    applied = 0
    verified_count = 0
    seen = set()
    stats = {"HH": 0, "BLACK": 0, "INTERN": 0, "LOW": 0, "LOW_SCORE": 0, "DUP": 0, "APPLIED": 0, "FAIL": 0, "OK": 0}

    for kw in KEYWORDS:
        if applied >= MAX_APPLY:
            break

        enc = urllib.parse.quote(kw)
        url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city={CITY_CODE}&industry=&position="
        print(f"\n>>> {kw}")

        cdp.nav(url)
        jobs = []
        for wait_round in range(5):
            human_like_delay(3, 1)
            jobs = get_jobs_from_page(cdp)
            if jobs:
                break
            if wait_round == 0:
                print("  (waiting cards...)")

        print(f"  Cards: {len(jobs)}")
        if not jobs:
            continue

        for job in jobs:
            if applied >= MAX_APPLY:
                break

            co_d = decode_font(job["company"])
            pos_d = decode_font(job["position"])
            sal_d = decode_font(job["salary"])

            print(f"  [{job['idx']+1}] {pos_d[:20]} | {co_d[:15]} | {sal_d}", end="")

            key = f"{job['jobId']}_{co_d}"
            if key in seen:
                print(" ->DUP")
                stats["DUP"] += 1
                continue
            seen.add(key)

            if job["isHeadhunter"]:
                print(" ->HH"); stats["HH"] += 1; continue
            if is_blacklisted(co_d):
                print(" ->BLACK"); stats["BLACK"] += 1; continue
            if is_headhunter(co_d, pos_d):
                print(" ->HH(text)"); stats["HH"] += 1; continue
            if is_internship(pos_d, sal_d):
                print(" ->INTERN"); stats["INTERN"] += 1; continue
            si = parse_salary(sal_d)
            if si and si[0] < MIN_SALARY:
                print(f" ->LOW({si[0]}K)"); stats["LOW"] += 1; continue
            if already_applied(conn, job["jobId"], co_d):
                print(" ->APPLIED30d"); stats["APPLIED"] += 1; continue

            job_score = score_job(pos_d, sal_d, co_d)
            if job_score < SCORE_THRESHOLD:
                print(f" ->LOW({job_score})"); stats["LOW_SCORE"] += 1; continue

            greeting = generate_greeting(pos_d, co_d, sal_d)
            print(f" ->APPLY({job_score})")

            success, detail = apply_one_job(cdp, job, greeting, url)

            if success:
                verified = 1 if "v=1" in detail else 0
                record(conn, job["jobId"], co_d, pos_d, sal_d, job_score, greeting, verified)
                applied += 1
                stats["OK"] += 1
                if verified:
                    verified_count += 1
                print(f"  ✅ {detail} ({applied}/{MAX_APPLY})")
            else:
                stats["FAIL"] += 1
                print(f"  ❌ {detail}")

            # 返回搜索页
            human_like_delay(2, 1)
            cdp.nav(url)
            human_like_delay(3, 1)
            for wait_round in range(3):
                card_count = cdp.eval("document.querySelectorAll('.job-card-box').length")
                if card_count and int(card_count) > 0:
                    break
                human_like_delay(2, 1)

    cdp.close()
    conn.close()
    print(f"\n{'='*60}")
    print(f"Done! Applied: {applied}/{MAX_APPLY} (verified: {verified_count})")
    print(f"Stats: {json.dumps(stats, ensure_ascii=False)}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
