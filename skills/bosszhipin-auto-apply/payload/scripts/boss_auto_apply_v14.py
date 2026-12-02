"""
Boss直聘 Auto Apply v14 — CDP坐标点击版

核心方案（基于 session_20260802b 验证结果）：
  - 导航+读取：CDP websocket（已验证可用）
  - 点击按钮：CDP Input.dispatchMouseEvent（坐标点击，100%成功率）
  - 输入文字：CDP Input.insertText（绕过JS事件，直接插入文本）
  - 发送：坐标点击发送按钮

为什么不用 Playwright：Playwright connect_over_cdp 的 page.evaluate()
在Boss直聘SPA上频繁被导航中断（execution context destroyed）。
CDP websocket没有这个问题——同一执行上下文内的所有操作都稳定。

为什么不用 JS .click()：JS click()只触发DOM API不触发Vue/React事件。
CDP Input.dispatchMouseEvent发送真实OS级鼠标事件序列。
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
# CDP 类 — WebSocket + 坐标点击
# ============================================================

class CDP:
    def __init__(self):
        self.ws = None
        self.mid = 0
        self.connect()

    def connect(self):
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
                    break
        for attempt in range(3):
            try:
                self.ws = websocket.create_connection(ws_url, timeout=10)
                return True
            except Exception:
                time.sleep(1)
        return False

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
                print(f"    [CDP retry {attempt+1}]")
                time.sleep(1)
                try:
                    self.ws.close()
                except Exception:
                    pass
                self.connect()
        return None

    def eval(self, expr):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if r and "result" in r:
            return r["result"].get("result", {}).get("value")
        return None

    def nav(self, url):
        """用 location.href 导航（避免执行上下文切换）"""
        return self.eval(f"window.location.href = '{url}'")

    def get_box(self, selector):
        """获取元素边界框 [x, y, width, height]"""
        js = f"""(function() {{
            var el = document.querySelector('{selector}');
            if (!el) return null;
            var r = el.getBoundingClientRect();
            return JSON.stringify({{x: r.x, y: r.y, w: r.width, h: r.height}});
        }})()"""
        val = self.eval(js)
        if val:
            return json.loads(val)
        return None

    def click_at(self, selector, description=""):
        """用 Input.dispatchMouseEvent 坐标点击元素"""
        box = self.get_box(selector)
        if not box:
            print(f"    [click: element not found: {selector}]", end="")
            return False

        cx = int(box["x"] + box["w"] / 2)
        cy = int(box["y"] + box["h"] / 2)

        # 发送真实鼠标事件序列：move → press → release
        for mouse_type in ["mouseMoved", "mousePressed", "mouseReleased"]:
            self.send("Input.dispatchMouseEvent", {
                "type": mouse_type,
                "x": cx,
                "y": cy,
                "button": "left",
                "clickCount": 1,
            })
            time.sleep(0.05)

        print(f"    [click {description} @({cx},{cy})]", end="")
        return True

    def click_xy(self, x, y, description=""):
        """直接坐标点击"""
        for mouse_type in ["mouseMoved", "mousePressed", "mouseReleased"]:
            self.send("Input.dispatchMouseEvent", {
                "type": mouse_type,
                "x": int(x),
                "y": int(y),
                "button": "left",
                "clickCount": 1,
            })
            time.sleep(0.05)
        print(f"    [click {description} @({int(x)},{int(y)})]", end="")
        return True

    def focus_and_type(self, selector, text, description=""):
        """点击聚焦输入框，然后用 Input.insertText 插入文本"""
        # 先点击聚焦
        if not self.click_at(selector, f"focus {description}"):
            return False
        time.sleep(0.3)
        # 用 insertText 插入文本（绕过JS事件，直接模拟输入法输入）
        result = self.send("Input.insertText", {"text": text})
        print(f"    [typed]", end="")
        return True

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


# ============================================================
# DB + 过滤逻辑（复用 v12）
# ============================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "applications.db")


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT, company TEXT, position TEXT, salary TEXT,
        apply_date TEXT, status TEXT DEFAULT 'applied',
        score INTEGER DEFAULT 0, greeting TEXT,
        verified INTEGER DEFAULT 0,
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
        "招聘经理", "招聘主管", "招聘专员", "人才服务", "招聘",
    ])


def is_internship(po, sal=""):
    text = po + sal
    return any(k in text for k in ["实习", "无经验", "接受无经验", "应届", "可转正"])


def already_applied(conn, jid, co):
    c = conn.cursor()
    ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    c.execute(
        "SELECT 1 FROM applications WHERE job_id=? AND company=? AND apply_date>?",
        (jid, co, ago),
    )
    return c.fetchone() is not None


def record(conn, jid, co, pos, sal, score=0, greeting="", verified=0):
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO applications(job_id,company,position,salary,apply_date,score,greeting,verified) VALUES(?,?,?,?,?,?,?,?)",
        (jid, co, pos, sal, datetime.now().strftime("%Y-%m-%d"), score, greeting, verified),
    )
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
    strong = ["java", "python", "大数据", "数据治理", "数据开发", "全栈", "后端", "agent", "ai", "fde"]
    for kw in strong:
        if kw in text:
            score += 15
            break
    positive = ["架构", "资深", "专家", "负责人", "主管", "经理", "高级", "高薪", "期权", "股票"]
    for kw in positive:
        if kw in text:
            score += 5
    negative = ["外包", "驻场", "派遣", "兼职", "实习", "无经验", "接受应届", "销售", "运营", "客服"]
    for kw in negative:
        if kw in text:
            score -= 10
    sal_nums = parse_salary(sal)
    if sal_nums:
        if sal_nums[0] >= 20:
            score += 10
        elif sal_nums[0] >= 15:
            score += 5
        elif sal_nums[0] < 10:
            score -= 20
    famous = ["华为", "腾讯", "字节", "阿里", "百度", "美团", "京东", "快手", "网易", "平安", "招银", "微众"]
    for kw in famous:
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
        "运维": "运维", "数据分析": "数据分析", "产品经理": "产品", "项目经理": "项目管理",
    }
    text_lower = pos.lower()
    tech_keywords = [display for kw, display in tech_map.items() if kw in text_lower]
    tech_str = "/".join(tech_keywords[:3]) if tech_keywords else "技术"
    greetings = [
        f"您好，我对{company}的{pos}岗位很感兴趣。我从事{tech_str}多年，有扎实的实战经验，希望能有机会进一步沟通！",
        f"Hi，看到贵司{pos}的招聘信息，非常匹配我的背景。我专注于{tech_str}方向，期待能与您进一步交流！",
        f"您好，我是{tech_str}方向的开发者，看到{company}的{pos}岗位很心动。希望能有机会聊聊！",
    ]
    return random.choice(greetings)


def human_like_delay(base=3, jitter=2):
    time.sleep(base + random.uniform(0, jitter))


# ============================================================
# 页面操作
# ============================================================

def get_jobs_from_page(cdp):
    js = """
    (function() {
        var r = [];
        var cards = document.querySelectorAll('.job-card-box');
        cards.forEach(function(c, i) {
            if (i >= 25) return;
            var link = c.querySelector('a[href*="/job_detail/"]');
            var jobId = '';
            if (link) {
                var m = link.href.match(/job_detail\\/([^\\?\\.]+)/);
                if (m) jobId = m[1];
            }
            var posEl = c.querySelector('.job-name');
            var salEl = c.querySelector('.job-salary');
            var coEl = c.querySelector('.boss-name');
            var hhImg = c.querySelector('img.job-tag-icon[alt="猎头"]');
            r.push({
                idx: i,
                jobId: jobId,
                position: posEl ? posEl.textContent.trim() : '',
                salary: salEl ? salEl.textContent.trim() : '',
                company: coEl ? coEl.textContent.trim() : '',
                isHeadhunter: hhImg ? true : false
            });
        });
        return JSON.stringify(r);
    })()
    """
    val = cdp.eval(js)
    if not val:
        return []
    return json.loads(val)


def apply_one_job(cdp, job, greeting):
    """
    用 CDP 坐标点击投递一个职位。
    返回 (success, detail)
    """
    job_id = job["jobId"]

    # 1. 点击职位卡片（展开详情面板）
    #    用 jobId 精确定位链接
    card_sel = f'a[href*="/job_detail/{job_id}"]'
    clicked = cdp.click_at(card_sel, "card")
    if not clicked:
        return False, "card_not_found"
    human_like_delay(2, 1)

    # 2. 点击"立即沟通"按钮 — 先在列表页找 .op-btn-chat
    #    Boss直聘列表页卡片上可能有快捷沟通按钮
    btn_clicked = False

    # 方案A: 列表页 .op-btn-chat
    # 找当前选中卡片的沟通按钮（不是disabled的）
    btn_info = cdp.eval("""(function() {
        var btns = document.querySelectorAll('.op-btn-chat');
        for (var i=0; i<btns.length; i++) {
            if (btns[i].className.indexOf('is-disabled') < 0 && btns[i].offsetParent !== null) {
                var r = btns[i].getBoundingClientRect();
                return JSON.stringify({found: true, x: r.x, y: r.y, w: r.width, h: r.height, text: btns[i].textContent.trim()});
            }
        }
        return JSON.stringify({found: false});
    })()""")
    if btn_info:
        info = json.loads(btn_info)
        if info.get("found"):
            cdp.click_xy(info["x"] + info["w"] / 2, info["y"] + info["h"] / 2, f"chat-btn({info.get('text','')})")
            btn_clicked = True

    # 方案B: 详情面板 a.btn.btn-startchat
    if not btn_clicked:
        btn_info2 = cdp.eval("""(function() {
            var btn = document.querySelector('a.btn.btn-startchat, .btn-startchat');
            if (!btn || btn.offsetParent === null) return JSON.stringify({found: false});
            var r = btn.getBoundingClientRect();
            return JSON.stringify({found: true, x: r.x, y: r.y, w: r.width, h: r.height, text: btn.textContent.trim()});
        })()""")
        if btn_info2:
            info2 = json.loads(btn_info2)
            if info2.get("found"):
                cdp.click_xy(info2["x"] + info2["w"] / 2, info2["y"] + info2["h"] / 2, f"startchat({info2.get('text','')})")
                btn_clicked = True

    if not btn_clicked:
        return False, "no_chat_button"

    # 3. 等弹窗 .greet-boss-dialog
    human_like_delay(3, 2)
    dialog_text = cdp.eval("""(function() {
        var d = document.querySelector('.greet-boss-dialog');
        return d ? d.textContent.trim().substring(0, 200) : '';
    })()""")

    if dialog_text and ("已向" in dialog_text or "BOSS" in dialog_text or "打招呼" in dialog_text):
        # 默认招呼语已发送！点"继续沟通"进入聊天页
        # 用坐标点击 .sure-btn
        sure_info = cdp.eval("""(function() {
            var btns = document.querySelectorAll('.sure-btn');
            for (var i=0; i<btns.length; i++) {
                if (btns[i].offsetParent !== null) {
                    var r = btns[i].getBoundingClientRect();
                    return JSON.stringify({found: true, x: r.x, y: r.y, w: r.width, h: r.height});
                }
            }
            return JSON.stringify({found: false});
        })()""")
        if sure_info:
            si = json.loads(sure_info)
            if si.get("found"):
                cdp.click_xy(si["x"] + si["w"] / 2, si["y"] + si["h"] / 2, "继续沟通")
        human_like_delay(4, 2)
    else:
        # 没弹窗——可能已沟通过
        return False, "no_dialog"

    # 4. 验证：是否跳转到聊天页
    current_url = cdp.eval("window.location.href") or ""
    if "/web/geek/chat" not in current_url:
        return False, f"no_redirect:{current_url[:50]}"

    # 5. 输入招呼语 — 用坐标点击聚焦 + Input.insertText
    input_info = cdp.eval("""(function() {
        var ce = document.querySelector('.chat-input[contenteditable=true]');
        if (ce) {
            var r = ce.getBoundingClientRect();
            return JSON.stringify({type: 'ce', x: r.x, y: r.y, w: r.width, h: r.height});
        }
        var ta = document.querySelector('textarea');
        if (ta) {
            var r = ta.getBoundingClientRect();
            return JSON.stringify({type: 'ta', x: r.x, y: r.y, w: r.width, h: r.height});
        }
        return JSON.stringify({type: 'none'});
    })()""")

    typed = False
    if input_info:
        ii = json.loads(input_info)
        if ii.get("type") != "none":
            # 点击输入框聚焦
            cdp.click_xy(ii["x"] + ii["w"] / 2, ii["y"] + ii["h"] / 2, "input-focus")
            time.sleep(0.3)
            # 清空已有内容 (Ctrl+A then Delete)
            self_send_key(cdp, "Delete")
            # 插入文本
            cdp.send("Input.insertText", {"text": greeting})
            print("    [typed-greeting]", end="")
            typed = True

    if not typed:
        return False, "input_fail"

    human_like_delay(2, 1)

    # 6. 点击发送按钮
    send_info = cdp.eval("""(function() {
        var btn = document.querySelector('button.btn-send');
        if (!btn) {
            var btns = document.querySelectorAll('button');
            for (var i=0; i<btns.length; i++) {
                if (btns[i].textContent.trim() === '发送') { btn = btns[i]; break; }
            }
        }
        if (!btn || btn.offsetParent === null) return JSON.stringify({found: false});
        var r = btn.getBoundingClientRect();
        return JSON.stringify({found: true, x: r.x, y: r.y, w: r.width, h: r.height});
    })()""")
    if send_info:
        si = json.loads(send_info)
        if si.get("found"):
            cdp.click_xy(si["x"] + si["w"] / 2, si["y"] + si["h"] / 2, "发送")

    human_like_delay(2, 1)

    # 7. 验证消息发出
    msg_count = cdp.eval("""(function() {
        return document.querySelectorAll('.message-content, .item-content, .chat-message').length;
    })()""")
    verified = 1 if (msg_count and int(msg_count) >= 1) else 0

    return True, f"sent(msgs={msg_count},verified={verified})"


def self_send_key(cdp, key):
    """发送单个按键"""
    key_map = {
        "Delete": {"key": "Delete", "code": "Delete", "windowsVirtualKeyCode": 46},
        "Enter": {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13},
    }
    params = key_map.get(key, {"key": key})
    cdp.send("Input.dispatchKeyEvent", {"type": "keyDown", **params})
    cdp.send("Input.dispatchKeyEvent", {"type": "keyUp", **params})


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
    "运营开发", "技术支持", "实施工程师", "解决方案工程师", "FDE",
]

CITY_CODE = "101280600"
MAX_APPLY = 3  # 先测试3条
MIN_SALARY = 10
SCORE_THRESHOLD = 60


def main():
    print("=" * 60)
    print("BOSS直聘 Auto Apply v14 — CDP坐标点击版")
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
        # 轮询等待卡片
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

            print(f"  [{job['idx']+1}] {pos_d} | {co_d} | {sal_d}", end="")

            key = f"{job['jobId']}_{co_d}"
            if key in seen:
                print(" -> DUP")
                stats["DUP"] += 1
                continue
            seen.add(key)

            if job["isHeadhunter"]:
                print(" -> HH(img)")
                stats["HH"] += 1
                continue
            if is_blacklisted(co_d):
                print(" -> BLACK")
                stats["BLACK"] += 1
                continue
            if is_headhunter(co_d, pos_d):
                print(" -> HH(text)")
                stats["HH"] += 1
                continue
            if is_internship(pos_d, sal_d):
                print(" -> INTERN")
                stats["INTERN"] += 1
                continue
            si = parse_salary(sal_d)
            if si and si[0] < MIN_SALARY:
                print(f" -> LOW {si[0]}K")
                stats["LOW"] += 1
                continue
            if already_applied(conn, job["jobId"], co_d):
                print(" -> APPLIED(30d)")
                stats["APPLIED"] += 1
                continue

            job_score = score_job(pos_d, sal_d, co_d)
            if job_score < SCORE_THRESHOLD:
                print(f" -> LOW_SCORE({job_score})")
                stats["LOW_SCORE"] += 1
                continue

            greeting = generate_greeting(pos_d, co_d, sal_d)
            print(f" -> APPLY(score={job_score})")

            success, detail = apply_one_job(cdp, job, greeting)

            if success:
                verified = 1 if "verified=1" in detail else 0
                record(conn, job["jobId"], co_d, pos_d, sal_d, job_score, greeting, verified)
                applied += 1
                stats["OK"] += 1
                if verified:
                    verified_count += 1
                print(f"  ✅ {detail} ({applied}/{MAX_APPLY})")
                print(f"     招呼语: {greeting[:50]}...")
            else:
                stats["FAIL"] += 1
                print(f"  ❌ {detail}")

            # 返回搜索页
            human_like_delay(2, 1)
            cdp.nav(url)
            human_like_delay(4, 1)
            for wait_round in range(3):
                card_count = cdp.eval("document.querySelectorAll('.job-card-box').length")
                if card_count and int(card_count) > 0:
                    break
                human_like_delay(3, 1)

    cdp.close()
    conn.close()
    print(f"\n{'='*60}")
    print(f"Done! Applied: {applied}/{MAX_APPLY} (verified: {verified_count})")
    print(f"Stats: {json.dumps(stats, ensure_ascii=False)}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
