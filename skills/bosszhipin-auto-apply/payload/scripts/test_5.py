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

# === 测试脚本：max_apply=5 ===

FONT_MAP = {'': '0', '': '1', '': '2', '': '3', '': '4', '': '5', '': '6', '': '7', '': '8', '': '9'}

def decode_font(text):
    if not text: return text
    for enc, digit in FONT_MAP.items(): text = text.replace(enc, digit)
    return text

def get_ws_url():
    req = urllib.request.Request('http://127.0.0.1:9223/json/list')
    with urllib.request.urlopen(req, timeout=5) as resp:
        pages = json.loads(resp.read().decode())
    for p in pages:
        if p.get('type') == 'page':
            return p['webSocketDebuggerUrl']
    return pages[0]['webSocketDebuggerUrl']

class CDP:
    def __init__(self, url):
        self.url = url
        self.ws = None
        self.mid = 0
        self.connect()
    
    def connect(self):
        for attempt in range(3):
            try:
                self.ws = websocket.create_connection(self.url, timeout=10)
                return True
            except:
                time.sleep(1)
        return False
    
    def send(self, method, params=None):
        for attempt in range(3):
            try:
                self.mid += 1
                msg = {"id": self.mid, "method": method}
                if params: msg["params"] = params
                self.ws.send(json.dumps(msg))
                deadline = time.time() + 10
                while time.time() < deadline:
                    resp = json.loads(self.ws.recv())
                    if resp.get("id") == self.mid:
                        return resp
                return None
            except:
                print(f"    [CDP retry {attempt+1}]")
                time.sleep(1)
                try: self.ws.close()
                except: pass
                self.connect()
        return None
    
    def eval(self, expr):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if r and "result" in r:
            return r["result"].get("result", {}).get("value")
        return None
    
    def nav(self, url):
        return self.send("Page.navigate", {"url": url})
    
    def close(self):
        try: self.ws.close()
        except: pass

def init_db():
    db_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'applications.db')
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, company TEXT,
        position TEXT, salary TEXT, apply_date TEXT, status TEXT DEFAULT 'applied',
        score INTEGER DEFAULT 0, greeting TEXT, UNIQUE(job_id, company))''')
    conn.commit()
    return conn

def is_blacklisted(co):
    return any(b in co for b in ['一票通','壹票通','深圳壹票通科技有限公司','博胜峰','绿源数据'])

def is_headhunter(co, po=''):
    return any(k in co+po for k in ['猎头','猎头顾问','人才经纪人','招聘顾问','HRBP','人力资源','招聘经理','招聘主管','招聘专员','人才服务','招聘'])

def is_internship(po, sal=''):
    text = po + sal
    return any(k in text for k in ['实习','无经验','接受无经验','应届','可转正'])

def already_applied(conn, jid, co):
    c = conn.cursor()
    ago = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    c.execute("SELECT 1 FROM applications WHERE job_id=? AND company=? AND apply_date>?",(jid,co,ago))
    return c.fetchone() is not None

def record(conn, jid, co, pos, sal, score=0, greeting=''):
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO applications(job_id,company,position,salary,apply_date,score,greeting) VALUES(?,?,?,?,?,?,?)",
              (jid,co,pos,sal,datetime.now().strftime('%Y-%m-%d'),score,greeting))
    conn.commit()

def parse_salary(s):
    if not s: return None
    nums = [int(x) for x in re.findall(r'(\d+)', s)]
    if not nums: return None
    return (nums[0], nums[1] if len(nums)>1 else nums[0])

def score_job(pos, sal, company):
    score = 50
    text = (pos + ' ' + sal + ' ' + company).lower()
    strong_positive = ['java', 'python', '大数据', '数据治理', '数据开发', '全栈', '后端', 'agent', 'ai']
    for kw in strong_positive:
        if kw in text:
            score += 15
            break
    positive = ['架构', '资深', '专家', '负责人', '主管', '经理', '高级', '高薪', '期权', '股票']
    for kw in positive:
        if kw in text:
            score += 5
    negative = ['外包', '驻场', '派遣', '兼职', '实习', '无经验', '销售', '运营', '客服']
    for kw in negative:
        if kw in text:
            score -= 10
    sal_nums = parse_salary(sal)
    if sal_nums:
        if sal_nums[0] >= 20: score += 10
        elif sal_nums[0] >= 15: score += 5
        elif sal_nums[0] < 10: score -= 20
    famous = ['华为', '腾讯', '字节', '阿里', '百度', '美团', '京东', '快手', '网易', '平安', '招银', '微众']
    for kw in famous:
        if kw in company:
            score += 10
            break
    return max(0, min(100, score))

def generate_greeting(pos, company, salary):
    tech_keywords = []
    tech_map = {
        'java': 'Java', 'python': 'Python', '大数据': '大数据', '数据治理': '数据治理',
        '数据开发': '数据开发', '全栈': '全栈开发', '后端': '后端开发', '前端': '前端开发',
        'agent': 'AI Agent', 'ai': 'AI', '架构': '架构设计', '算法': '算法',
        'etl': 'ETL', '数据库': '数据库', 'devops': 'DevOps', '云计算': '云计算',
        '嵌入式': '嵌入式开发', 'android': 'Android', 'ios': 'iOS', 'dba': 'DBA',
        '运维': '运维', '数据分析': '数据分析', '产品经理': '产品', '项目经理': '项目管理'
    }
    text_lower = pos.lower()
    for kw, display in tech_map.items():
        if kw in text_lower:
            tech_keywords.append(display)
    tech_str = '/'.join(tech_keywords[:3]) if tech_keywords else '技术'
    greetings = [
        f"您好，我对{company}的{pos}岗位很感兴趣。我从事{tech_str}多年，有扎实的实战经验，希望能有机会进一步沟通！",
        f"Hi，看到贵司{pos}的招聘信息，非常匹配我的背景。我专注于{tech_str}方向，期待能与您进一步交流！",
        f"您好，我是{tech_str}方向的开发者，看到{company}的{pos}岗位很心动。希望能有机会聊聊！",
    ]
    return random.choice(greetings)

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
            var tagEls = c.querySelectorAll('.tag-list li');
            var tags = [];
            tagEls.forEach(function(t) { tags.push(t.textContent.trim()); });
            var headhunterImg = c.querySelector('img.job-tag-icon[alt="猎头"]');
            var isHeadhunter = headhunterImg ? true : false;
            r.push({
                idx: i, jobId: jobId,
                position: posEl ? posEl.textContent.trim() : '',
                salary: salEl ? salEl.textContent.trim() : '',
                company: coEl ? coEl.textContent.trim() : '',
                tags: tags, isHeadhunter: isHeadhunter
            });
        });
        return JSON.stringify(r);
    })()
    """
    val = cdp.eval(js)
    if not val: return []
    return json.loads(val)

def human_like_delay(base=3, jitter=2):
    time.sleep(base + random.uniform(0, jitter))

def main():
    print("="*50)
    print("BOSS直聘 Auto Apply - v10 TEST (5条)")
    print("="*50)
    
    conn = init_db()
    ws_url = get_ws_url()
    cdp = CDP(ws_url)
    
    title = cdp.eval("document.title")
    print(f"Connected: {title}")
    
    # 测试用少量关键词
    keywords = ['Agent工程师', '后台工程师', 'AI Agent工程师', 'Java开发', '大数据开发']
    applied = 0
    max_apply = 5
    seen = set()
    score_threshold = 60
    
    stats = {'HEADHUNTER': 0, 'BLACK': 0, 'INTERN': 0, 'LOW': 0, 'LOW_SCORE': 0, 'DUP': 0, 'APPLIED': 0, 'nobtn': 0, 'ok': 0}
    
    for kw in keywords:
        if applied >= max_apply: break
        
        enc = urllib.parse.quote(kw)
        url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city=101280600&industry=&position="
        print(f"\n>>> {kw}")
        
        cdp.nav(url)
        human_like_delay(4, 2)
        
        jobs = get_jobs_from_page(cdp)
        print(f"Cards: {len(jobs)}")
        if not jobs: continue
        
        for job in jobs:
            if applied >= max_apply: break
            
            co_d = decode_font(job['company'])
            pos_d = decode_font(job['position'])
            sal_d = decode_font(job['salary'])
            
            print(f"  [{job['idx']+1}] {pos_d} | {co_d} | {sal_d}", end='')
            
            key = f"{job['jobId']}_{co_d}"
            if key in seen:
                print(" -> DUP"); stats['DUP'] += 1; continue
            seen.add(key)
            
            if job['isHeadhunter']:
                print(" -> HEADHUNTER(img)"); stats['HEADHUNTER'] += 1; continue
            if is_blacklisted(co_d):
                print(" -> BLACK"); stats['BLACK'] += 1; continue
            if is_headhunter(co_d, pos_d):
                print(" -> HEADHUNTER(text)"); stats['HEADHUNTER'] += 1; continue
            if is_internship(pos_d, sal_d):
                print(" -> INTERN"); stats['INTERN'] += 1; continue
            si = parse_salary(sal_d)
            if si and si[0] < 10:
                print(f" -> LOW {si[0]}K"); stats['LOW'] += 1; continue
            if already_applied(conn, job['jobId'], co_d):
                print(" -> APPLIED"); stats['APPLIED'] += 1; continue
            
            job_score = score_job(pos_d, sal_d, co_d)
            if job_score < score_threshold:
                print(f" -> LOW SCORE({job_score})"); stats['LOW_SCORE'] += 1; continue
            
            greeting = generate_greeting(pos_d, co_d, sal_d)
            
            cdp.eval(f"(function(){{var a=document.querySelectorAll('a[href*=\"/job_detail/\"]');if(a.length>{job['idx']}){{a[{job['idx']}].click();return'ok';}}return'nf';}})()")
            human_like_delay(3, 2)
            
            result = cdp.eval("(function() { var b = document.querySelectorAll('a,button,div[class*=\"btn\"]'); for (var i=0;i<b.length;i++){var t=b[i].textContent.trim(); if(t==='立即沟通'||t==='投递简历'||t==='发送简历'){b[i].click();return 'ok:'+t;}} return 'nobtn'; })()")
            print(f" -> {result} (score={job_score})", end='')
            
            if result and result.startswith('ok:'):
                record(conn, job['jobId'], co_d, pos_d, sal_d, job_score, greeting)
                applied += 1
                stats['ok'] += 1
                print(f" ✓ ({applied}/{max_apply})")
                print(f"    招呼语: {greeting}")
            else:
                stats['nobtn'] += 1
                print()
            
            cdp.eval("window.history.back()")
            human_like_delay(2, 1)
    
    cdp.close()
    conn.close()
    
    print(f"\n{'='*50}")
    print(f"测试完成! 投递: {applied}/{max_apply}")
    print(f"过滤统计: {stats}")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
