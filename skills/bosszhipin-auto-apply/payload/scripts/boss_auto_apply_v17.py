"""
Boss直聘 Auto Apply v17 — 猎头/实习过滤增强 + 公司名修正版

v16→v17 核心修复：
  1. 猎头过滤增强：公司名含"咨询/顾问/人才/经纪/猎"即判定猎头中介，跳过
     → 解决问题：猎头顾问的职位也被投递
  2. 公司名修正：点击卡片后从详情面板读取真实公司名+职位名，再生成招呼语
     → 解决问题：打招呼时说成B公司，实际是A公司的职位（张冠李戴）
     → 根因：列表卡片上 .company-name a 有时取到 boss姓名/中介名，不是真实公司名
     → 修复：新增 read_detail_info()，点击卡片后从详情面板重新读取
     → 增加详情面板二次过滤（猎头/实习），防止卡片名漏过
  3. 实习过滤增强：新增"管培生/校招/应届生/兼职/学徒"等关键词
     → 解决问题：实习生岗位也被投递

2026-08-18 更新（兼职优先）：
  - 用户要求「兼职岗位投递且优先」→ "兼职"/"元/天"/"元/时"/"元/月"移出实习拦截表
  - 评分：兼职从负向(-10)改为正向(+15)
  - 搜索：技术向兼职关键词（兼职开发/兼职程序员/IT兼职/远程兼职/周末兼职/兼职数据标注）排在全职词之前

  v16已有修复保留：
  - no_dialog 根因：stale panel → 点击卡片后验证详情面板已刷新
  - 弹窗检测改为轮询
  - 卡片点击失败重试3次
  - MAX_APPLY=100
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
        req = urllib.request.Request("http://127.0.0.1:9224/json/list")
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

    def _reconnect(self, max_wait=90):
        """Wait for Chrome CDP to come back and reconnect. Returns True on success."""
        for wait in range(max_wait):
            try:
                self._connect()
                return True
            except Exception:
                if wait == 0:
                    print(f"\n  [CDP down, waiting for Chrome...]", end="", flush=True)
                time.sleep(2)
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
                print(f"    [CDP retry {attempt+1}]", end="", flush=True)
                try:
                    self.ws.close()
                except Exception:
                    pass
                if not self._reconnect():
                    print(" [CDP gone, aborting send]", end="", flush=True)
                    return None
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
    # 用户明确要求不投：华为/腾讯/匠厂（2026-08-09/08-20追加）、星光彩家具、千姿网络跨境电商（2026-09-03追加）
    return any(b in co for b in [
        "一票通", "壹票通", "深圳壹票通科技有限公司", "博胜峰", "绿源数据",
        "华为", "腾讯", "匠厂",
        "星光彩", "千姿",
    ])


# v17: 猎头/中介公司关键词（公司名或职位名命中即跳过）
HEADHUNTER_KEYWORDS = [
    "猎头", "猎头顾问", "猎聘", "人才经纪人", "招聘顾问",
    "HRBP", "人力资源", "人力", "人才服务", "人才推荐",
    "招聘经理", "招聘主管", "招聘专员",
    "咨询", "顾问公司", "管理咨询", "企业管理咨询",
    "人才", "经纪", "介绍所", "职介",
    "中智", "外企德科", "万宝盛华", "瑞仕格", "科锐国际", "任仕达", "米高蒲志",
    "瀚纳仕", "罗伯特·沃尔特斯", "史宾沙", "光辉国际", "海德思哲",
    "猎", "rpo",
]

# v17: 实习/无经验关键词（用户要求：应届生/实习生/校招 不投）
# 2026-08-18 更新：用户要求「兼职岗位投递且优先」→ "兼职"、"元/天"、"元/时"、"元/月"
# 从拦截表移除（兼职薪资普遍按天/时计价，拦截=兼职岗全灭）。实习/应届/校招/届数仍拦截。
# ⚠️ 不要再把这些词加回来——见 SKILL.md v7.4.0 变更记录。
# 2026-08-20 追加：秋招/春招（字节【27届秋招】岗 08-08 漏过被投递，根因=拦截表漏该变体）
INTERNSHIP_KEYWORDS = [
    "实习", "无经验", "接受无经验", "应届", "可转正",
    "实习生", "管培生", "应届生", "应届毕业生", "校招",
    "暑期", "暑假", "寒假", "实训", "学徒",
    # 2026-08-09 追加：应届生届数标记 + 常见变体
    "23届", "24届", "25届", "26届", "27届",
    "届毕业生", "应届招聘", "校园招聘", "实习生招聘",
    # 2026-08-20 追加：秋招/春招变体
    "秋招", "春招",
]


def is_headhunter(co, po=""):
    text = co + po
    # 精确匹配（避免误杀含"人力"的正常词如"人工智能"）
    for k in ["猎头", "猎头顾问", "猎聘", "人才经纪人", "招聘顾问",
              "人才服务", "人才推荐", "管理咨询", "企业管理咨询",
              "职介", "介绍所", "rpo"]:
        if k in text:
            return True
    # 已知猎头/中介/外包公司名（子串匹配）
    # 2026-08-23 追加 位来无忧：卡片显示"大疆创新"，详情面板真实公司=位来无忧（代招中介，
    # 与河北途兴人力资源同一手法：借大厂名引流）
    for k in ["中智", "外企德科", "万宝盛华", "瑞仕格", "科锐国际", "任仕达",
              "米高蒲志", "瀚纳仕", "罗伯特", "史宾沙", "光辉国际", "海德思哲",
              "全耐", "上海外服", "易才", "才星", "肯耐珂萨", "南华",
              "中软国际", "软通动力", "文思海辰", "文思创新", "博彦科技",
              "神州数码", "东软", "法本", "人瑞", "德科", "位来无忧"]:
        if k in co:
            return True
    # 公司名含咨询/顾问/人才/经纪/猎，通常是猎头/中介
    if any(k in co for k in ["咨询", "顾问", "人才", "经纪", "猎"]):
        return True
    # 2026-08-23 修复：公司名含"人力资源"=中介（卡片名是"深圳某大型移动储能公司"
    # 但详情面板真实公司名是"河北途兴人力资源服务"仍被投出）。只卡公司名，
    # 不扫职位名——职位名"人力资源总监"是正经岗位（SKILL.md规则：避免误杀"人工智能"）
    if "人力资源" in co:
        return True
    return False


def is_internship(po, sal=""):
    return any(k in po + sal for k in INTERNSHIP_KEYWORDS)


def is_non_local(area, po=""):
    """城市过滤（2026-09-15 用户要求：只投深圳，其他城市不投）。
    0916 修复两处失效：
    - Boss改版后卡片 .job-area 全空（位置迁到 .company-location，解析已加fallback）；
    - 职位名显式城市标记（【西安】即梦ai后期配音员）此前无兜底。
    判定顺序（先职位名后area，area为空不再短路）：
    1. 职位名/area 含"深圳" → 放行；
    2. 职位名带已知城市标记（【西安】/（杭州）/ [北京] 等）→ 拦；
    3. area 主城市非深圳且非远程类 → 拦；
    4. 无任何城市线索 → 放行（由详情面板二次过滤兜底）。
    """
    # 常用城市名单（ Boss 职位名里出现过的显式城市标记；不含"深圳"）
    KNOWN_CITIES = (
        "北京", "上海", "广州", "杭州", "成都", "重庆", "武汉", "西安", "南京",
        "苏州", "天津", "长沙", "郑州", "厦门", "合肥", "福州", "济南", "青岛",
        "大连", "沈阳", "哈尔滨", "长春", "石家庄", "太原", "南昌", "昆明",
        "贵阳", "南宁", "兰州", "乌鲁木齐", "无锡", "宁波", "佛山", "东莞",
        "珠海", "中山", "惠州", "佛山", "海口", "三亚", "温州", "绍兴", "嘉兴",
        "常州", "南通", "徐州", "洛阳", "襄阳", "宜昌", "株洲", "绵阳",
    )
    REMOTE_KEYS = ("远程", "线上", "居家", "全国", "多城", "多地")

    if "深圳" in po:
        return False
    # 职位名显式城市标记：不管area如何，先查（area为空时这是唯一线索）
    if any(city in po for city in KNOWN_CITIES):
        # 排除"远程/线上/全国"修饰（如"【远程】全国城市"）
        if not any(k in po for k in REMOTE_KEYS):
            return True

    if not area:
        return False
    a = area.split("·")[0].strip()
    if "深圳" in a:
        return False
    if any(k in a for k in REMOTE_KEYS):
        return False
    return True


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


# ============================================================
# v7.10.0 (2026-09-19) 画像B：程序员周边职业（用户点名）
# 电脑/打印机维修、电脑销售/组装、CNC软件操作等 IT 相邻技能岗
# ============================================================
PERIPHERAL_KEYWORDS = [
    # 强信号名词（0919回放测试修正：泛词"维修/组装/售后"会误放汽车维修/家电维修/流水线组装工，
    # 收紧为具体设备/领域词——电脑维修/打印机维修靠"电脑/打印机"命中，泛维修岗自然拦截）
    "电脑", "打印机", "办公设备", "装机", "cnc", "数控", "机床",
    "it外包", "弱电", "it销售", "硬件销售", "服务器销售",
]
# IT硬件销售豁免"销售"负向（电脑销售/IT销售类：产品是IT硬件，非纯销售岗）
# ⚠️ 仅豁免负向；垃圾词（店员/导购/小时工）仍正常扣分
IT_SALES_EXEMPT = ["电脑销售", "it销售", "硬件销售", "服务器销售"]


def is_peripheral(pos, company=""):
    """画像B判定：职位名或公司名含周边职业信号（小写匹配）"""
    text = (pos + " " + company).lower()
    return any(kw in text for kw in PERIPHERAL_KEYWORDS)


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
    for kw in ["python", "大数据", "数据治理", "数据开发", "全栈", "后端", "agent", "ai", "fde"]:
        if kw in text:
            score += 15
            break
    for kw in ["架构", "资深", "专家", "负责人", "主管", "经理", "高级", "高薪", "期权", "股票"]:
        if kw in text:
            score += 5
    # 2026-08-18 兼职优先（用户要求）：兼职不再负向，改为正向加分
    # ⚠️ 2026-08-18 二次修正：加分仅在职位带技术信号时生效。
    # 首版无条件+15导致"抖音弹幕互动/聊天打字员/超市店员/海底捞小时工"等垃圾兼职
    # 全部 50+15=65 过线被投递。无技术信号的兼职=50分，低于阈值自动拦截。
    if "兼职" in text and any(kw in text for kw in [
        "python", "大数据", "数据治理", "数据开发", "数据标注", "标注", "数据采集",
        "全栈", "后端", "前端", "agent", "ai", "fde", "运维", "测试",
        "开发", "程序", "网络", "架构", "小程序", "it", "工程师", "技术",
    ]):
        score += 15
    # 2026-08-18 追加垃圾兼职负向词（刷单/地推/传单类，兼职+15也救不回来）
    # 2026-09-04 追加：推广专员（"AI漫剧推广专员"蹭AI信号80分过线）。
    # ⚠️ 不能用裸"推广"——会误杀"技术推广"这类正规技术岗（0904并行会话教训）
    # 2026-09-07 追加：司机/网约车/代驾/外卖/送餐/快递员（用户明确要求骑手外卖滴滴司机类不投；
    # 网约车司机18-25K会 50+10高薪=60 恰好过线，必须负向压回）。不用裸"滴滴"——滴滴公司技术岗仍值得投。
    # 2026-09-11 追加：送酒/跑腿/闪送/众包（美团"歪马送酒"夜班配送兼职 50+10知名公司=60过线漏网；
    # 配送类变体一次堵全：送酒=酒水配送岗，跑腿/闪送/众包=同城配送平台岗，货运/搬运/装卸=物流体力岗）
    for kw in ["java", "外包", "驻场", "派遣", "实习", "无经验", "接受应届", "销售", "运营", "客服",
               "刷单", "地推", "传单", "服务员", "骑手", "配送", "主播", "微商",
               "打字员", "读文", "弹幕", "店员", "小时工", "导购", "推广专员", "地推专员", "拉新",
               "司机", "网约车", "代驾", "外卖", "送餐", "快递员",
               "送酒", "跑腿", "闪送", "众包", "货运", "搬运", "装卸",
               # 2026-09-14 追加：防损（美团"周末兼职防损员"50+10知名公司=60过线；
               # 防损员=超市防盗巡视体力岗，与歪马送酒同构=知名光环×低质岗边界复发）
               "防损"]:
        if kw in text:
            # v7.10.0 画像B豁免：IT硬件销售（电脑销售/IT销售等）不扣销售负向
            if kw == "销售" and any(e in text for e in IT_SALES_EXEMPT):
                continue
            score -= 10
    sn = parse_salary(sal)
    # 2026-08-18: 兼职岗（含 元/天|元/时|元/月|周结|日结 计薪）不参与K薪资评分
    # （"150元/天"会parse成150K→误触发≥20K高薪+10；"7K/周结"的7K是周薪→误判<10K扣20；
    #   "急聘技术支持（兼职）9-13K"的9K→误判低薪-20。兼职的K薪资语义不明，一律不评）
    # 计薪信号同时扫职位名+薪资（"7k/周结"经常写在职位名里）
    parttime = "兼职" in text
    parttime_pay = parttime or any(u in (pos + " " + sal) for u in ("元/天", "元/时", "元/月", "周结", "日结"))
    # v7.10.0: 周边职业（画像B）薪资普遍5-9K，K薪资评分同样豁免（否则50+15-20=45全拦）
    if sn and not parttime_pay and not is_peripheral(pos, company):
        if sn[0] >= 20: score += 10
        elif sn[0] >= 15: score += 5
        elif sn[0] < 10: score -= 20
    for kw in ["字节", "阿里", "百度", "美团", "京东", "快手", "网易", "平安", "招银", "微众"]:
        if kw in company:
            score += 10
            break
    # v7.10.0 画像B加分：程序员周边职业（维修/组装/CNC/售后等）+15
    # （维修类岗 50+15=65 过线；电脑销售 50+15-10豁免后=65 过线；
    #   纯销售无IT硬件信号仍 50-10=40 被拦；垃圾词叠加仍拦截）
    if is_peripheral(pos, company):
        score += 15
    return max(0, min(100, score))


def generate_greeting(pos, company, salary):
    tech_map = {
        "python": "Python", "大数据": "大数据", "数据治理": "数据治理",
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
            // 0916修复：Boss改版后 .job-area 失效（全返回空），位置迁到 .company-location（值如"深圳·南山区·科技园"）
            var areaEl = c.querySelector('.job-area') || c.querySelector('.company-location');
            var coEl = c.querySelector('.company-name a, .boss-name');
            var hhImg = c.querySelector('img[alt="猎头"]');
            r.push({idx: i, jobId: jobId,
                position: posEl?posEl.textContent.trim():'',
                salary: salEl?salEl.textContent.trim():'',
                company: coEl?coEl.textContent.trim():'',
                area: areaEl?areaEl.textContent.trim():'',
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


def click_card_and_verify(cdp, job_id, max_retries=3, expected_pos=""):
    """点击卡片展开详情，验证详情面板已加载当前职位。返回 True/False。
    v17关键修复：用JS .click()触发卡片点击（Boss直聘Vue监听click事件，
    CDP坐标点击mousedown/mouseup无法触发面板切换）。"""
    for attempt in range(max_retries):
        # scrollIntoView 卡片
        cdp.eval(f"""(function(){{
            var link = document.querySelector('a[href*="/job_detail/{job_id}"]');
            if (link) link.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
        }})()""")
        time.sleep(0.3)

        # v17关键修复：JS .click() 触发Vue事件，而非CDP坐标点击
        click_result = cdp.eval(f"""(function(){{
            var link = document.querySelector('a[href*="/job_detail/{job_id}"]');
            if (!link) return 'no-link';
            var card = link.closest('.job-card-box');
            if (!card) {{
                link.click();
                return 'link-clicked';
            }}
            card.click();
            return 'card-clicked';
        }})()""")
        human_like_delay(2, 1)

        # 验证1：聊天按钮存在且可见
        detail_loaded = cdp.eval(f"""(function(){{
            var chatBtn = document.querySelector('.op-btn-chat:not(.is-disabled), a.btn.btn-startchat, .btn-startchat');
            if (!chatBtn || chatBtn.offsetParent === null) return false;
            return true;
        }})()""")

        if not detail_loaded:
            if attempt < max_retries - 1:
                print("[retry-card]", end="", flush=True)
                time.sleep(1)
            continue

        # 验证2（v17新增）：详情面板职位名与期望一致，防止stale panel
        if expected_pos:
            panel_check = cdp.eval(f"""(function(){{
                var posEl = document.querySelector('.job-detail-header .job-name')
                         || document.querySelector('.job-detail-info .job-name');
                if (!posEl) return 'no-pos-el';
                return posEl.textContent.trim().substring(0, 20);
            }})()""")
            # 模糊匹配：期望职位名的关键部分出现在面板职位名中
            if panel_check and panel_check != "no-pos-el":
                # 取期望职位名前8字符做匹配（处理长职位名被截断的情况）
                key = expected_pos[:8].strip()
                if key and key not in panel_check:
                    print(f"[stale:{panel_check[:10]}≠{key[:8]}]", end="", flush=True)
                    if attempt < max_retries - 1:
                        time.sleep(1.5)
                        continue
                    # 最后一次重试失败也要继续，可能面板确实加载了只是名字略不同

        return True

    return False


def read_detail_info(cdp, job_id):
    """v17新增：点击卡片后从详情面板读取真实公司名+职位名。
    Boss直聘列表卡片上的公司名有时是猎头/中介名或boss姓名，
    必须从详情面板读取真实信息才能保证打招呼公司名正确。
    返回 {'company': str, 'position': str} 或 None

    实测DOM结构（2026-08）：
    - 详情头部 .job-detail-header > .job-detail-info > .job-name = 职位名
    - 详情底部 .job-detail-body > .boss-info-attr = "公司名 · 部门/Title"
    """
    js = """(function(){
        // 职位名：详情头部
        var posEl = document.querySelector('.job-detail-header .job-name')
                 || document.querySelector('.job-detail-info .job-name')
                 || document.querySelector('.job-detail-header .name');
        var position = posEl ? posEl.textContent.trim() : '';

        // 公司名：boss-info-attr 格式 "公司名 · 部门"，取第一段
        var bossAttr = document.querySelector('.boss-info-attr');
        var company = '';
        if (bossAttr) {
            var raw = bossAttr.textContent.trim();
            // 分割 "公司名 · 部门/Title"
            var parts = raw.split('·');
            company = parts[0].trim();
        }

        // 0916新增：城市——详情 tag-list 里城市是 /c101280600/ 格式链接（101280600=深圳）
        var city = '';
        var cityLink = document.querySelector('.job-detail-header .tag-list a[href*="/c"]');
        if (cityLink) city = cityLink.textContent.trim();

        return JSON.stringify({company: company, position: position, city: city});
    })()"""
    val = cdp.eval(js)
    if not val:
        return None
    try:
        info = json.loads(val)
        if info.get("company") or info.get("position"):
            return info
    except Exception:
        pass
    return None


def click_chat_button(cdp, max_retries=3):
    """点击立即沟通按钮，使用多种选择器策略。返回 True/False。
    v17：优先用JS .click()触发Vue事件，CDP坐标点击作为fallback。"""
    selectors = [
        '.op-btn-chat:not(.is-disabled)',
        'a.btn.btn-startchat',
        '.btn-startchat',
    ]

    for attempt in range(max_retries):
        # v17策略1：JS .click() 直接触发Vue click事件（最可靠）
        for selector in selectors:
            clicked = cdp.eval(f"""(function(){{
                var el = document.querySelector('{selector}');
                if (!el || el.offsetParent === null || el.disabled) return false;
                el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
                el.click();
                return true;
            }})()""")
            if clicked:
                print(f"[立即沟通(js){'(r'+str(attempt+1)+')' if attempt > 0 else ''}]", end="", flush=True)
                return True

        # v17策略2：文字匹配 + JS click
        clicked = cdp.eval("""(function(){
            var btns = document.querySelectorAll('a, button, div');
            for (var i=0; i<btns.length; i++) {
                var t = btns[i].textContent.trim();
                if ((t === '立即沟通' || t === '继续沟通') && btns[i].offsetParent !== null && !btns[i].disabled) {
                    btns[i].scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
                    btns[i].click();
                    return true;
                }
            }
            return false;
        })()""")
        if clicked:
            print(f"[立即沟通(text-js){'(r'+str(attempt+1)+')' if attempt > 0 else ''}]", end="", flush=True)
            return True

        # 策略3（fallback）：CDP坐标点击
        for selector in selectors:
            cdp.eval(f"""(function(){{
                var el = document.querySelector('{selector}');
                if (el) el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
            }})()""")
            time.sleep(0.4)
            btn_box = cdp.get_box(selector)
            if btn_box:
                cdp.click_xy(btn_box["cx"], btn_box["cy"], f"立即沟通(xy){'(r'+str(attempt+1)+')' if attempt > 0 else ''}")
                return True

        if attempt < max_retries - 1:
            time.sleep(1)

    return False


def apply_one_job(cdp, job, card_company, card_position, card_salary, search_url):
    """v17 投递流程。返回 (success, detail, real_company, real_position)。
    v17核心修复：从详情面板读取真实公司名/职位名后再生成招呼语，避免张冠李戴。"""
    job_id = job["jobId"]

    # ===== 1. 点击卡片 + 验证详情面板加载 =====
    if not click_card_and_verify(cdp, job_id, max_retries=3, expected_pos=card_position):
        return False, "card_not_loaded", card_company, card_position

    # ===== 1.5 v17新增：从详情面板读取真实公司名+职位名 =====
    real_company = card_company
    real_position = card_position
    detail_info = read_detail_info(cdp, job_id)
    if detail_info:
        if detail_info.get("company") and len(detail_info["company"]) >= 2:
            real_company = detail_info["company"]
        if detail_info.get("position") and len(detail_info["position"]) >= 2:
            real_position = detail_info["position"]
        if real_company != card_company:
            print(f"[真实公司名: {real_company[:15]}]", end="", flush=True)
        # v17二次过滤：用真实信息再查一次猎头/黑名单/实习
        if is_headhunter(real_company, real_position):
            print(" ->HH(detail)")
            return False, "headhunter_detail", real_company, real_position
        if is_blacklisted(real_company):
            print(" ->BLACK(detail)")
            return False, "blacklisted_detail", real_company, real_position
        if is_internship(real_position, card_salary):
            print(" ->INTERN(detail)")
            return False, "internship_detail", real_company, real_position
        # 0916新增：城市二次过滤（#0n镜像规则）。卡片area+详情city双源：
        # - 卡片area含非深圳城市 且 职位名无"深圳" → 拦
        # - 详情面板city存在且非"深圳" → 拦（详情更准，实测tag-list城市即工作城市）
        detail_city = (detail_info.get("city") or "").strip()
        if detail_city and detail_city != "深圳":
            print(f" ->CITY(detail:{detail_city})")
            return False, "nonlocal_detail", real_company, real_position
        if is_non_local(job.get("area", ""), real_position):
            print(f" ->CITY(detail-card:{job.get('area','?').split('·')[0]})")
            return False, "nonlocal_detail", real_company, real_position
    else:
        print("[detail_info未读到]", end="", flush=True)

    # ===== 2. 用真实信息生成招呼语 =====
    greeting = generate_greeting(real_position, real_company, card_salary)

    # ===== 3. 点击立即沟通 =====
    if not click_chat_button(cdp, max_retries=3):
        return False, "no_chat_btn", real_company, real_position

    # ===== 3. 轮询等待弹窗（核心修复！）=====
    dialog = wait_for_dialog(cdp, timeout=8)
    if not dialog:
        # 弹窗没出现，可能是按钮属于上一个 stale 职位
        # 重新点卡片 + 重试一次
        print("[no_dialog→retry]", end="", flush=True)
        human_like_delay(1, 0.5)
        click_card_and_verify(cdp, job_id, max_retries=2, expected_pos=real_position)
        click_chat_button(cdp, max_retries=2)
        dialog = wait_for_dialog(cdp, timeout=6)
        if not dialog:
            return False, "no_dialog", real_company, real_position

    # ===== 4. 点"继续沟通"（v17: JS click优先）=====
    cdp.eval("""(function(){
        var btn = document.querySelector('.sure-btn');
        if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
    })()""")
    time.sleep(0.3)
    # v17: 先尝试JS click
    sure_clicked = cdp.eval("""(function(){
        var btn = document.querySelector('.sure-btn');
        if (btn && btn.offsetParent !== null) { btn.click(); return true; }
        var btns = document.querySelectorAll('button, a, div');
        for (var i=0; i<btns.length; i++) {
            if (btns[i].textContent.trim() === '继续沟通' && btns[i].offsetParent !== null) {
                btns[i].click(); return true;
            }
        }
        return false;
    })()""")
    if not sure_clicked:
        # fallback: CDP坐标点击
        sure_box = cdp.get_box('.sure-btn')
        if sure_box:
            cdp.click_xy(sure_box["cx"], sure_box["cy"], "继续沟通")
        else:
            print("[no-sure-btn]", end="", flush=True)
    human_like_delay(4, 2)

    # ===== 5. 验证聊天页 =====
    current = cdp.eval("window.location.href") or ""
    if "/web/geek/chat" not in current:
        return False, f"no_redirect:{current[:40]}", real_company, real_position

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
        return False, "no_input", real_company, real_position

    cdp.click_xy(input_box["cx"], input_box["cy"], "input")
    time.sleep(0.5)
    cdp.send("Input.insertText", {"text": greeting})
    human_like_delay(1, 1)

    # ===== 7. 发送（v17: JS click优先）=====
    send_clicked = cdp.eval("""(function(){
        var btn = document.querySelector('button.btn-send');
        if (btn && btn.offsetParent !== null && !btn.disabled) { btn.click(); return true; }
        var btns = document.querySelectorAll('button');
        for (var i=0; i<btns.length; i++) {
            if (btns[i].textContent.trim() === '发送' && btns[i].offsetParent !== null && !btns[i].disabled) {
                btns[i].click(); return true;
            }
        }
        return false;
    })()""")
    if not send_clicked:
        # fallback: CDP坐标点击
        cdp.eval("""(function(){
            var btn = document.querySelector('button.btn-send');
            if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
        })()""")
        time.sleep(0.3)
        send_box = cdp.get_box('button.btn-send')
        if send_box:
            cdp.click_xy(send_box["cx"], send_box["cy"], "send")
        else:
            print("[no-send-btn]", end="", flush=True)

    human_like_delay(2, 1)

    # ===== 8. 验证 =====
    msgs = cdp.eval("""document.querySelectorAll('.message-content, .item-content, .chat-message').length""")
    verified = 1 if (msgs and int(msgs) >= 1) else 0
    return True, f"sent(msgs={msgs},v={verified})", real_company, real_position


# ============================================================
# 主流程
# ============================================================

KEYWORDS = [
    # 2026-08-30 兼职优先扩容（用户要求兼职为主）：30+兼职向词置顶，投不满120才轮全职词
    "兼职开发", "兼职程序员", "IT兼职", "远程兼职", "周末兼职", "兼职数据标注",
    "兼职Python", "兼职Java", "兼职前端", "兼职后端", "兼职测试", "兼职软件",
    "开发兼职", "程序兼职", "远程开发", "居家办公", "线上兼职", "AI兼职",
    "兼职AI标注", "兼职爬虫", "兼职运维", "兼职小程序", "兼职讲师", "兼职技术支持",
    "兼职RPA", "兼职大模型", "兼职UI设计", "远程办公", "数据标注", "标注专员",
    "AI标注", "大模型标注", "语音标注", "文本标注", "兼职视频剪辑", "兼职助教",
    # 全职关键词（兼职池耗尽后兜底）
    "数据工程师", "数据治理工程师",
    "大数据开发", "后端开发", "Python程序员", "数据开发", "数据采集",
    "全栈工程师", "软件工程师",
    "ETL工程师", "数据库工程师",
    "Agent工程师", "后台工程师", "AI Agent工程师",
    "项目经理", "数据分析", "前端开发", "算法工程师", "运维工程师", "数据分析师",
    "产品经理", "系统架构师", "DevOps", "云计算工程师", "网络安全工程师",
    "人工智能工程师", "机器学习", "深度学习", "自然语言处理", "计算机视觉",
    "嵌入式开发", "Android开发", "iOS开发", "DBA", "数据仓库", "商业分析",
    "运营开发", "技术支持", "实施工程师", "解决方案工程师", "FDE",
    # 2026-08-23 追加（补跑验证有效：15词投出23份未见池枯竭，缓解APPLIED30d耗尽问题）
    "Python开发", "Python后端", "全栈开发", "后端工程师", "AI工程师", "AI应用",
    "AIGC", "Agent开发", "智能体", "大模型", "爬虫工程师", "AI交付工程师",
    "AI训练师", "AI测试", "大数据架构",
    # 2026-08-27 追加（200份/天需求：扩池到96词，含销售/售前向——用户是销售总监）
    "AI产品经理", "大模型应用", "LLM工程师", "Prompt工程师", "AI解决方案",
    "数据挖掘", "数据中台", "BI工程师", "报表开发", "数据运营",
    "解决方案专家", "售前工程师", "售前顾问", "技术售前", "客户成功",
    "IT项目经理", "交付经理", "项目经理PMP", "scrum master", "项目总监",
    "chatbot开发", "对话机器人", "RPA开发", "自动化测试", "功能测试",
    "性能测试", "测试开发", "游戏开发", "小程序开发", "uniapp开发",
    "golang开发", "golang后端", "rust开发", "c++开发", "音视频开发",
    "音视频算法", "推荐算法", "搜索算法", "NLP工程师", "语音识别",
    "数据标注主管", "标注质检", "知识图谱", "智能客服", "数字人开发"]

CITY_CODE = "101280600"
MAX_APPLY = 120  # 2026-08-29 配额日重置，全天120份（08-27实测配额≈120，熔断兜底）
MIN_SALARY = 10
SCORE_THRESHOLD = 60


def main():
    print("=" * 60)
    print("BOSS直聘 Auto Apply v17 — 猎头/实习过滤+公司名修正版")
    print("=" * 60)

    conn = init_db()
    cdp = CDP()

    title = cdp.eval("document.title")
    print(f"Connected: {title}")

    applied = 0
    verified_count = 0
    fail_streak = 0  # 连败熔断：连续5次真实失败(no_dialog/quota等)≈撞配额或风控，停跑保号
    seen = set()
    stats = {"HH": 0, "HH_DETAIL": 0, "BLACK": 0, "INTERN": 0, "INTERN_DETAIL": 0, "CITY": 0,
             "LOW": 0, "LOW_SCORE": 0, "DUP": 0, "APPLIED": 0, "FAIL": 0, "OK": 0}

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
            # pitfall 0m: Cards:0 可能是安全验证页接管，检查URL再决定
            cur = cdp.eval("location.href") or ""
            if "verify" in cur:
                print(f"  🚨 安全验证页: {cur}")
                print("  ⏸ 暂停等手动验证（最多10分钟）...")
                for _v in range(60):
                    time.sleep(10)
                    cdp.nav(url)
                    time.sleep(3)
                    jobs = get_jobs_from_page(cdp)
                    if jobs:
                        print("  ✅ 验证完成，恢复投递")
                        break
                if not jobs:
                    print("  ❌ 验证超时，终止脚本（已投部分保留在DB）")
                    break
            else:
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
            if is_non_local(job.get("area", ""), pos_d):
                print(f" ->CITY({job.get('area','?').split('·')[0]})"); stats["CITY"] += 1; continue
            if is_internship(pos_d, sal_d):
                print(" ->INTERN"); stats["INTERN"] += 1; continue
            si = parse_salary(sal_d)
            # 2026-08-18: 10K最低月薪门槛只卡全职；兼职岗薪资单位杂（元/天/时/周结），由评分规则把关
            # v7.10.0: 周边职业（画像B：维修/CNC/组装类）普遍5-9K，同样豁免10K地板（评分规则把关）
            if si and si[0] < MIN_SALARY and "兼职" not in (pos_d + sal_d) and not is_peripheral(pos_d, co_d):
                print(f" ->LOW({si[0]}K)"); stats["LOW"] += 1; continue
            if already_applied(conn, job["jobId"], co_d):
                print(" ->APPLIED30d"); stats["APPLIED"] += 1; continue

            job_score = score_job(pos_d, sal_d, co_d)
            if job_score < SCORE_THRESHOLD:
                print(f" ->LOW({job_score})"); stats["LOW_SCORE"] += 1; continue

            # v17: 不再在此处生成招呼语，改由 apply_one_job 读取详情面板真实信息后生成
            print(f" ->APPLY({job_score})")

            try:
                success, detail, real_company, real_position = apply_one_job(
                    cdp, job, co_d, pos_d, sal_d, url)
            except Exception as e:
                success, detail = False, f"exception:{type(e).__name__}"
                real_company, real_position = co_d, pos_d
                print(f"  💥 {detail}: {e}")
                # 尝试重连，不影响后续投递
                try:
                    cdp._reconnect()
                except Exception:
                    pass

            if success:
                fail_streak = 0
                verified = 1 if "v=1" in detail else 0
                # v17: 用真实公司名/职位名记录到DB
                greeting = generate_greeting(real_position, real_company, sal_d)
                record(conn, job["jobId"], real_company, real_position, sal_d,
                       job_score, greeting, verified)
                applied += 1
                stats["OK"] += 1
                # 防风控：每20份歇5分钟（pitfall 0m预防）
                if applied % 20 == 0 and applied < MAX_APPLY:
                    print(f"\n  ☕ 已投{applied}份，休息5分钟...")
                    time.sleep(300)
                if verified:
                    verified_count += 1
                print(f"  ✅ {detail} ({applied}/{MAX_APPLY})")
            else:
                # v17: 详情面板二次过滤命中不计入FAIL
                if "detail" in detail:
                    if "headhunter" in detail:
                        stats["HH_DETAIL"] += 1
                    elif "internship" in detail:
                        stats["INTERN_DETAIL"] += 1
                    else:
                        stats["FAIL"] += 1
                else:
                    stats["FAIL"] += 1
                # 连败熔断（2026-08-27）：真实失败连5次→大概率撞每日沟通配额或触发风控，继续空转只会加重风控
                # 2026-09-05 修正：二次过滤拦截(*_detail)是过滤器正常工作，不算失败、不断连败、不打印❌
                # （0905实战：3×no_dialog+2×headhunter_detail混满5次误触发熔断，提前终止于119/120）
                if "detail" not in detail:
                    fail_streak += 1
                    if fail_streak >= 5:
                        print(f"\n  🛑 连续{fail_streak}次失败，疑似配额耗尽/风控，终止（已投{applied}份保留在DB）")
                        stats["CIRCUIT_BREAK"] = 1
                        break
                print(f"  ⏭️ {detail}")

            # 返回搜索页
            human_like_delay(2, 1)
            cdp.nav(url)
            human_like_delay(3, 1)
            for wait_round in range(3):
                card_count = cdp.eval("document.querySelectorAll('.job-card-box').length")
                if card_count and int(card_count) > 0:
                    break
                human_like_delay(2, 1)

        # 关键词间隔（pitfall 0m预防：连续搜索是触发频率检测的主因）
        if stats.get("CIRCUIT_BREAK"):
            break
        if applied < MAX_APPLY:
            gap = random.uniform(10, 20)
            print(f"  ⏸ 关键词间隔{gap:.0f}s")
            time.sleep(gap)

    cdp.close()
    conn.close()
    print(f"\n{'='*60}")
    print(f"Done! Applied: {applied}/{MAX_APPLY} (verified: {verified_count})")
    print(f"Stats: {json.dumps(stats, ensure_ascii=False)}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
