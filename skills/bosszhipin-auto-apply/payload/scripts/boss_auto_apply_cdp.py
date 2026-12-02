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

FONT_MAP = {'\ue60a': '0', '\ue609': '1', '\ue606': '2', '\ue607': '3', '\ue608': '4', '\ue60e': '5', '\ue60f': '6', '\ue610': '7', '\ue611': '8', '\ue612': '9'}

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
                try:
                    self.ws.close()
                except:
                    pass
                self.connect()
        return None
    
    def eval(self, expr):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if r and "result" in r:
            return r["result"].get("result", {}).get("value")
        return None
    
    def nav(self, url):
        # 用 location.href 代替 Page.navigate，避免执行上下文切换问题
        return self.eval(f"window.location.href = '{url}'")
    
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
    c.execute("PRAGMA table_info(applications)")
    cols = [row[1] for row in c.fetchall()]
    if 'score' not in cols:
        c.execute("ALTER TABLE applications ADD COLUMN score INTEGER DEFAULT 0")
    if 'greeting' not in cols:
        c.execute("ALTER TABLE applications ADD COLUMN greeting TEXT")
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
    strong_positive = ['java', 'python', '大数据', '数据治理', '数据开发', '全栈', '后端', 'agent', 'ai', 'fde']
    for kw in strong_positive:
        if kw in text:
            score += 15
            break
    positive = ['架构', '资深', '专家', '负责人', '主管', '经理', '高级', '高薪', '期权', '股票']
    for kw in positive:
        if kw in text:
            score += 5
    negative = ['外包', '驻场', '派遣', '兼职', '实习', '无经验', '接受应届', '销售', '运营', '客服']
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
                var m = link.href.match(/job_detail\/([^\?\.]+)/);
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
                idx: i,
                jobId: jobId,
                position: posEl ? posEl.textContent.trim() : '',
                salary: salEl ? salEl.textContent.trim() : '',
                company: coEl ? coEl.textContent.trim() : '',
                tags: tags,
                isHeadhunter: isHeadhunter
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
    print("BOSS直聘 Auto Apply - v12 (修复串号)")
    print("="*50)
    
    conn = init_db()
    ws_url = get_ws_url()
    cdp = CDP(ws_url)
    
    title = cdp.eval("document.title")
    print(f"Connected: {title}")
    
    keywords = [
        'Java程序员', '数据工程师', '数据治理工程师',
        'Java开发', '大数据开发', '后端开发', 'Python程序员', '数据开发', '数据采集',
        '全栈工程师', '软件工程师',
        'ETL工程师', '数据库工程师',
        'Agent工程师', '后台工程师', 'AI Agent工程师',
        '项目经理', '数据分析', '前端开发', '算法工程师', '运维工程师', '数据分析师',
        '产品经理', '系统架构师', 'DevOps', '云计算工程师', '网络安全工程师',
        '人工智能工程师', '机器学习', '深度学习', '自然语言处理', '计算机视觉',
        '嵌入式开发', 'Android开发', 'iOS开发', 'DBA', '数据仓库', '商业分析',
        '运营开发', '技术支持', '实施工程师', '解决方案工程师',
        'FDE'
    ]
    
    applied = 0
    max_apply = 100
    seen = set()
    score_threshold = 60
    
    for city_code in ['101280600']:
        for kw in keywords:
            if applied >= max_apply: break
            
            enc = urllib.parse.quote(kw)
            url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city={city_code}&industry=&position="
            print(f"\n>>> {kw}")
            
            cdp.nav(url)
            # 轮询等待职位卡片渲染
            jobs = []
            for wait_round in range(5):
                human_like_delay(3, 1)
                jobs = get_jobs_from_page(cdp)
                if jobs:
                    break
                if wait_round == 0:
                    print(f"  (waiting cards...)")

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
                    print(" -> DUP"); continue
                seen.add(key)
                
                if job['isHeadhunter']:
                    print(" -> HEADHUNTER(img)"); continue
                if is_blacklisted(co_d):
                    print(" -> BLACK"); continue
                if is_headhunter(co_d, pos_d):
                    print(" -> HEADHUNTER(text)"); continue
                if is_internship(pos_d, sal_d):
                    print(" -> INTERN"); continue
                si = parse_salary(sal_d)
                if si and si[0] < 10:
                    print(f" -> LOW {si[0]}K"); continue
                if already_applied(conn, job['jobId'], co_d):
                    print(" -> APPLIED"); continue
                
                job_score = score_job(pos_d, sal_d, co_d)
                if job_score < score_threshold:
                    print(f" -> LOW SCORE({job_score})"); continue
                
                greeting = generate_greeting(pos_d, co_d, sal_d)
                
                # === 修复后的投递流程 (v12: jobId定位防串号) ===
                # 1. 点击职位卡片，用jobId精确定位（不用索引，避免重新导航后卡片顺序变化）
                click_card = cdp.eval(f"""(function(){{var a=document.querySelector('a[href*="/job_detail/{job['jobId']}"]');if(a){{a.click();return'ok';}}return'nf';}})()""")
                if click_card != 'ok':
                    print(f" [card_not_found]", end='')
                human_like_delay(3, 2)
                
                # 2. 点击"立即沟通"按钮（跳过is-disabled的）
                click_result = cdp.eval("""(function() {
                    var btns = document.querySelectorAll('.op-btn-chat');
                    for (var i=0; i<btns.length; i++) {
                        if (btns[i].className.indexOf('is-disabled') < 0) {
                            btns[i].click();
                            return 'ok';
                        }
                    }
                    return 'disabled';
                })()""")
                print(f" -> {click_result}(score={job_score})", end='')
                
                if click_result == 'ok':
                    # 3. 等待弹窗（默认招呼语已发送）
                    human_like_delay(3, 2)
                    
                    # 4. 检查弹窗是否出现
                    dialog_text = cdp.eval("""(function() {
                        var d = document.querySelector('.greet-boss-dialog');
                        if (!d) return '';
                        return d.textContent.substring(0, 200);
                    })()""")
                    
                    if dialog_text and ('已向' in dialog_text or 'BOSS' in dialog_text):
                        # 默认招呼语已发送！点击"继续沟通"进入聊天页
                        cdp.eval("""(function() {
                            var btns = document.querySelectorAll('.sure-btn');
                            for (var i=0; i<btns.length; i++) {
                                var t = btns[i].textContent.trim();
                                if (t === '继续沟通') {
                                    btns[i].click();
                                    return 'ok';
                                }
                            }
                            return 'no_continue';
                        })()""")
                        human_like_delay(4, 2)
                        
                        # 4.5 (v12新增) 验证聊天页职位匹配——防止串号
                        chat_job = cdp.eval("""(function() {
                            var el = document.querySelector('.job-title') || document.querySelector('.chat-job-name') || document.querySelector('.job-name');
                            return el ? el.textContent.trim().substring(0, 50) : '';
                        })()""")
                        if chat_job and pos_d:
                            # 检查职位名前4字是否匹配
                            pos_prefix = pos_d[:4] if len(pos_d) >= 4 else pos_d
                            chat_prefix = chat_job[:4] if len(chat_job) >= 4 else chat_job
                            if pos_prefix not in chat_job and chat_prefix not in pos_d:
                                print(f" [MISMATCH:expect={pos_d[:8]} got={chat_job[:8]}]", end='')
                                print(f" SKIP", end='')
                                cdp.nav(url)
                                human_like_delay(4, 1)
                                continue
                        
                        # 5. 在聊天页输入自定义招呼语
                        greeting_js = greeting.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "")
                        type_result = cdp.eval(f"""(function() {{
                            var ce = document.querySelector('.chat-input[contenteditable=true]');
                            if (ce) {{
                                ce.focus();
                                ce.textContent = '{greeting_js}';
                                ce.dispatchEvent(new Event('input', {{bubbles: true}}));
                                ce.dispatchEvent(new Event('change', {{bubbles: true}}));
                                return 'typed_ce';
                            }}
                            var ta = document.querySelector('textarea.input');
                            if (ta) {{
                                var setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
                                setter.call(ta, '{greeting_js}');
                                ta.dispatchEvent(new Event('input', {{bubbles: true}}));
                                return 'typed_ta';
                            }}
                            return 'no_input';
                        }})()""")
                        print(f" [{type_result}]", end='')
                        
                        human_like_delay(2, 1)
                        
                        # 6. 点击发送按钮
                        send_result = cdp.eval("""(function() {
                            var btn = document.querySelector('button.btn-send');
                            if (btn) {
                                btn.classList.remove('disabled');
                                btn.click();
                                return 'sent';
                            }
                            var btns = document.querySelectorAll('button');
                            for (var i=0; i<btns.length; i++) {
                                if (btns[i].textContent.trim() === '发送') {
                                    btns[i].classList.remove('disabled');
                                    btns[i].click();
                                    return 'sent_fb';
                                }
                            }
                            return 'nosend';
                        })()""")
                        print(f" [{send_result}]", end='')
                        
                        record(conn, job['jobId'], co_d, pos_d, sal_d, job_score, greeting)
                        applied += 1
                        print(f" OK({applied}/{max_apply})")
                        
                        # 7. 返回搜索页（重新导航并等待渲染）
                        human_like_delay(2, 1)
                        cdp.nav(url)
                        human_like_delay(4, 1)
                        for wait_round in range(3):
                            test_cards = cdp.eval("document.querySelectorAll('.job-card-box').length")
                            if test_cards and int(test_cards) > 0:
                                break
                            human_like_delay(3, 1)
                    else:
                        # 没弹窗——可能已沟通过或其他情况
                        print(f" [no_dialog]", end='')
                        # 仍然记录（可能已经沟通过）
                        record(conn, job['jobId'], co_d, pos_d, sal_d, job_score, greeting)
                        applied += 1
                        print(f" ~({applied}/{max_apply})")
                        cdp.nav(url)
                        human_like_delay(4, 1)
                        for wait_round in range(3):
                            test_cards = cdp.eval("document.querySelectorAll('.job-card-box').length")
                            if test_cards and int(test_cards) > 0:
                                break
                            human_like_delay(3, 1)
                elif click_result == 'disabled':
                    print(" DISABLED")
                else:
                    print()
    
    cdp.close()
    conn.close()
    print(f"\n{'='*50}\nDone! Applied: {applied}/{max_apply}\n{'='*50}")

if __name__ == "__main__":
    main()
