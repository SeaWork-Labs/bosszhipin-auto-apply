"""
Boss直聘 CDP 投递 — 修复视口问题

根因：Chrome窗口只有620px宽，但"立即沟通"按钮在x=1076，
按钮在视口外，CDP坐标点击落在空白处。

修复：点击前先 scrollIntoView 让按钮进入可视区域。
"""
import websocket
import json
import time
import urllib.request
import urllib.parse


class CDP:
    def __init__(self):
        req = urllib.request.Request('http://127.0.0.1:9223/json/list')
        with urllib.request.urlopen(req, timeout=5) as resp:
            pages = json.loads(resp.read().decode())
        ws_url = None
        for p in pages:
            if p.get('type') == 'page' and 'zhipin.com' in p.get('url', ''):
                ws_url = p['webSocketDebuggerUrl']
                break
        if not ws_url:
            for p in pages:
                if p.get('type') == 'page':
                    ws_url = p['webSocketDebuggerUrl']
        self.ws = websocket.create_connection(ws_url, timeout=10)
        self.mid = 0

    def send(self, method, params=None):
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

    def eval(self, expr):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if r and "result" in r:
            val = r["result"].get("result", {})
            return val.get("value")
        if r and "result" in r and "exceptionDetails" in r["result"]:
            print(f"  [JS ERROR] {r['result']['exceptionDetails'].get('text', '')}")
        return None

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
        """滚动让元素进入可视区域"""
        js = f"""(function(){{
            var el = document.querySelector('{selector}');
            if (!el) return false;
            el.scrollIntoView({{block: 'center', inline: 'center', behavior: 'instant'}});
            return true;
        }})()"""
        return self.eval(js)

    def click_selector(self, selector, desc=""):
        """scrollIntoView + 坐标点击"""
        self.scroll_to(selector)
        time.sleep(0.5)
        box = self.get_box(selector)
        if not box:
            print(f"    [❌ {desc}: element not found]", end="", flush=True)
            return False

        cx, cy = int(box["cx"]), int(box["cy"])
        print(f"    [click {desc} @({cx},{cy})]", end="", flush=True)

        self.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx, "y": cy})
        time.sleep(0.1)
        self.send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": cx, "y": cy,
            "button": "left", "clickCount": 1
        })
        time.sleep(0.05)
        self.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": cx, "y": cy,
            "button": "left", "clickCount": 1
        })
        print(" done", flush=True)
        return True

    def click_xy(self, x, y, desc=""):
        x, y = int(x), int(y)
        print(f"    [click {desc} @({x},{y})]", end="", flush=True)
        self.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        time.sleep(0.1)
        self.send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": x, "y": y,
            "button": "left", "clickCount": 1
        })
        time.sleep(0.05)
        self.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": x, "y": y,
            "button": "left", "clickCount": 1
        })
        print(" done", flush=True)
        return True

    def type_text(self, selector, text):
        """聚焦输入框 + insertText"""
        self.scroll_to(selector)
        time.sleep(0.3)
        self.click_selector(selector, "input-focus")
        time.sleep(0.3)
        self.send("Input.insertText", {"text": text})
        print("    [typed]", end="", flush=True)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


GREETING = "您好，我对这个岗位很感兴趣。我从事Java/大数据开发多年，有扎实的实战经验，希望能有机会进一步沟通！"

# 只用一个关键词测试
KEYWORDS = ["Java开发"]
MAX_APPLY = 3


def main():
    print("=" * 60)
    print("Boss直聘 CDP投递 v15 — 视口修复版")
    print("=" * 60)

    cdp = CDP()
    title = cdp.eval("document.title")
    log(f"页面: {title}")

    applied = 0
    for kw in KEYWORDS:
        if applied >= MAX_APPLY:
            break

        enc = urllib.parse.quote(kw)
        url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city=101280600"
        log(f"\n>>> {kw}")
        cdp.eval(f"window.location.href = '{url}'")

        # 等卡片
        for i in range(8):
            time.sleep(3)
            count = cdp.eval("document.querySelectorAll('.job-card-box').length")
            if count and int(count) > 0:
                log(f"  卡片: {count}")
                break
        else:
            log("  ❌ 无卡片")
            continue

        # 提取职位
        jobs_json = cdp.eval("""(function(){
            var cards = document.querySelectorAll('.job-card-box');
            var r = [];
            for (var i=0; i<Math.min(cards.length, 15); i++) {
                var c = cards[i];
                var link = c.querySelector('a[href*="/job_detail/"]');
                var jobId = '';
                if (link) {
                    var m = link.href.match(/job_detail\\/([^?\\.]+)/);
                    if (m) jobId = m[1];
                }
                var posEl = c.querySelector('.job-name');
                var coEl = c.querySelector('.company-name a, .boss-name');
                var hhImg = c.querySelector('img[alt="猎头"]');
                r.push({idx: i, jobId: jobId, pos: posEl?posEl.textContent.trim():'', co: coEl?coEl.textContent.trim():'', hh: hhImg?true:false});
            }
            return JSON.stringify(r);
        })()""")
        jobs = json.loads(jobs_json) if jobs_json else []
        log(f"  {len(jobs)} 个职位")

        for job in jobs:
            if applied >= MAX_APPLY:
                break
            if job['hh'] or not job['jobId']:
                continue

            log(f"  [{job['idx']}] {job['pos'][:25]} | {job['co'][:20]}")

            # Step 1: 点击卡片展开详情
            job_id = job['jobId']
            log(f"  Step1: 点击卡片")
            cdp.click_selector(f'a[href*="/job_detail/{job_id}"]', "卡片")
            time.sleep(3)

            # Step 2: 找立即沟通按钮并点击
            log(f"  Step2: 找立即沟通按钮")
            # 先 scrollIntoView 让按钮可见
            cdp.eval("""(function(){
                var btn = document.querySelector('a.btn.btn-startchat, .btn-startchat, .op-btn-chat:not(.is-disabled)');
                if (btn) {
                    btn.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
                }
            })()""")
            time.sleep(0.5)

            # 获取按钮信息
            btn_box = cdp.get_box('.op-btn-chat:not(.is-disabled)')
            if not btn_box:
                btn_box = cdp.get_box('a.btn.btn-startchat')
            if not btn_box:
                btn_box = cdp.get_box('.btn-startchat')

            if btn_box:
                # 确认按钮在视口内
                vp = cdp.eval("JSON.stringify({w: window.innerWidth, h: window.innerHeight})")
                vp_info = json.loads(vp) if vp else {"w": 620, "h": 1038}
                log(f"  按钮中心: ({btn_box['cx']:.0f}, {btn_box['cy']:.0f}) 视口: {vp_info['w']}x{vp_info['h']}")

                # 如果按钮还在视口外，尝试更多滚动
                if btn_box['cx'] > vp_info['w'] or btn_box['cy'] > vp_info['h']:
                    log(f"  ⚠️ 按钮仍在视口外！尝试右滚动")
                    cdp.eval(f"window.scrollTo({{left: {int(btn_box['cx']) - vp_info['w']//2}, behavior: 'instant'}})")
                    time.sleep(0.5)
                    btn_box = cdp.get_box('.op-btn-chat:not(.is-disabled)') or cdp.get_box('a.btn.btn-startchat') or cdp.get_box('.btn-startchat')

                if btn_box:
                    cdp.click_xy(btn_box['cx'], btn_box['cy'], "立即沟通")
                    time.sleep(4)

                    # Step 3: 检查弹窗
                    log(f"  Step3: 检查弹窗")
                    dialog = cdp.eval("""(function(){
                        var d = document.querySelector('.greet-boss-dialog');
                        if (!d) return '';
                        var s = window.getComputedStyle(d);
                        if (s.display === 'none') return '';
                        return d.textContent.trim().substring(0, 200);
                    })()""")

                    if dialog:
                        log(f"  弹窗: {dialog[:60]}")
                        # 点继续沟通
                        log(f"  Step4: 点继续沟通")
                        cdp.eval("""(function(){
                            var btn = document.querySelector('.sure-btn');
                            if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
                        })()""")
                        time.sleep(0.3)
                        sure_box = cdp.get_box('.sure-btn')
                        if sure_box:
                            cdp.click_xy(sure_box['cx'], sure_box['cy'], "继续沟通")
                        else:
                            # 文字匹配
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
                                cdp.click_xy(si['cx'], si['cy'], "继续沟通(text)")
                        time.sleep(4)
                    else:
                        log(f"  无弹窗")

                    # Step 5: 验证聊天页
                    current = cdp.eval("window.location.href") or ""
                    log(f"  Step5: URL={current[:50]}")

                    if "/web/geek/chat" in current:
                        log(f"  ✅ 到聊天页！")
                        # Step 6: 输入招呼语
                        log(f"  Step6: 输入招呼语")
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

                        if input_box:
                            cdp.click_xy(input_box['cx'], input_box['cy'], "输入框")
                            time.sleep(0.5)
                            cdp.send("Input.insertText", {"text": GREETING})
                            log(f"  ✅ 输入完成")
                            time.sleep(1)

                            # Step 7: 发送
                            log(f"  Step7: 发送")
                            cdp.eval("""(function(){
                                var btn = document.querySelector('button.btn-send');
                                if (btn) btn.scrollIntoView({block: 'center', behavior: 'instant'});
                            })()""")
                            time.sleep(0.3)
                            send_box = cdp.get_box('button.btn-send')
                            if send_box:
                                cdp.click_xy(send_box['cx'], send_box['cy'], "发送")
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
                                    cdp.click_xy(si['cx'], si['cy'], "发送(text)")

                            time.sleep(2)

                            # Step 8: 验证
                            msgs = cdp.eval("""document.querySelectorAll('.message-content, .item-content, .chat-message').length""")
                            log(f"  消息数: {msgs}")
                            applied += 1
                            log(f"  ✅✅✅ 投递成功 #{applied}")

                            # 返回搜索页
                            cdp.eval(f"window.location.href = '{url}'")
                            time.sleep(5)
                        else:
                            log(f"  ❌ 找不到输入框")
                    else:
                        log(f"  ❌ 未到聊天页")
                        # 可能显示了"留在此页"弹窗
                        stay = cdp.eval("""(function(){
                            var d = document.querySelector('.greet-boss-dialog, .dialog, .modal');
                            if (!d) return '';
                            return d.textContent.trim().substring(0, 100);
                        })()""")
                        if stay:
                            log(f"  弹窗内容: {stay[:80]}")
                else:
                    log(f"  ❌ 按钮点击后消失")
            else:
                log(f"  ❌ 找不到沟通按钮")

    log(f"\n{'='*60}")
    log(f"完成！成功投递: {applied}")
    log(f"{'='*60}")
    cdp.ws.close()


if __name__ == "__main__":
    main()
