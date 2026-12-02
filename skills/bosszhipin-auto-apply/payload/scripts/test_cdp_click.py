"""
Boss直聘 CDP 坐标点击 — 单条完整测试

用 CDP Input.dispatchMouseEvent 做真实坐标点击（不是 JS .click()）。
每一步打印详细状态，最终验证消息是否真的发送。
"""
import websocket
import json
import time
import urllib.request
import urllib.parse


def get_cdp():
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
    ws = websocket.create_connection(ws_url, timeout=10)
    return ws


class CDP:
    def __init__(self):
        self.ws = get_cdp()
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
        # 打印错误信息
        if r and "result" in r and "exceptionDetails" in r["result"]:
            print(f"  [JS ERROR] {r['result']['exceptionDetails'].get('text', '')}")
        return None

    def get_box(self, selector):
        """获取元素坐标和尺寸"""
        js = f"""(function(){{
            var el = document.querySelector('{selector}');
            if (!el) return null;
            var r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) return null;
            return JSON.stringify({{x: r.x+r.left, y: r.y+r.top, w: r.width, h: r.height, cx: r.x+r.width/2, cy: r.y+r.height/2}});
        }})()"""
        # 注意 getBoundingClientRect 已经是相对 viewport 的，不需要加 left/top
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

    def click_xy(self, x, y, desc=""):
        """CDP Input.dispatchMouseEvent 坐标点击"""
        x, y = int(x), int(y)
        print(f"    [click {desc} @ ({x},{y})]", end="", flush=True)
        # mouseMoved → mousePressed → mouseReleased
        self.send("Input.dispatchMouseEvent", {
            "type": "mouseMoved", "x": x, "y": y
        })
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


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")


def main():
    print("=" * 60)
    print("CDP 坐标点击投递测试")
    print("=" * 60)

    cdp = CDP()
    title = cdp.eval("document.title")
    url = cdp.eval("window.location.href")
    log(f"页面: {title}")
    log(f"URL: {url[:60]}")

    GREETING = "您好，我对这个岗位很感兴趣。我从事Java/大数据开发多年，有扎实的实战经验，希望能有机会进一步沟通！"

    # Step 1: 导航到搜索页
    kw = "Java开发"
    enc = urllib.parse.quote(kw)
    search_url = f"https://www.zhipin.com/web/geek/jobs?query={enc}&city=101280600"
    log(f"Step 1: 导航 '{kw}'")
    cdp.eval(f"window.location.href = '{search_url}'")

    # 等卡片
    for i in range(8):
        time.sleep(3)
        count = cdp.eval("document.querySelectorAll('.job-card-box').length")
        if count and int(count) > 0:
            log(f"  卡片: {count}")
            break
    else:
        log("  ❌ 无卡片")
        return

    # Step 2: 提取第一个非猎头职位
    jobs_json = cdp.eval("""(function(){
        var cards = document.querySelectorAll('.job-card-box');
        var r = [];
        for (var i=0; i<Math.min(cards.length, 10); i++) {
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
    log(f"Step 2: {len(jobs)} 个职位")
    for j in jobs[:5]:
        log(f"  [{j['idx']}] hh={j['hh']} {j['pos'][:25]} | {j['co'][:20]}")

    target = None
    for j in jobs:
        if not j['hh'] and j['jobId']:
            target = j
            break
    if not target:
        log("❌ 无合适职位")
        return

    log(f"  目标: [{target['idx']}] {target['pos']} | {target['co']}")

    # Step 3: 点击职位卡片展开详情
    job_id = target['jobId']
    log(f"Step 3: 点击卡片 jobId={job_id[:20]}")

    # 先获取卡片链接的坐标
    card_box = cdp.get_box(f'a[href*="/job_detail/{job_id}"]')
    if card_box:
        log(f"  卡片位置: ({card_box['cx']:.0f}, {card_box['cy']:.0f})")
        cdp.click_xy(card_box['cx'], card_box['cy'], "卡片")
    else:
        log("  ❌ 卡片未找到")
        return
    time.sleep(3)

    # Step 4: 找"立即沟通"按钮
    log("Step 4: 找立即沟通按钮")

    # 先检查详情面板里的 a.btn-startchat
    btn_box = cdp.get_box('a.btn.btn-startchat')
    if not btn_box:
        btn_box = cdp.get_box('.btn-startchat')
    if not btn_box:
        btn_box = cdp.get_box('.op-btn-chat:not(.is-disabled)')

    if btn_box:
        log(f"  按钮位置: ({btn_box['cx']:.0f}, {btn_box['cy']:.0f}) size={btn_box['w']:.0f}x{btn_box['h']:.0f}")
        # 确认按钮文字
        btn_text = cdp.eval("""(function(){
            var b = document.querySelector('a.btn.btn-startchat, .btn-startchat, .op-btn-chat:not(.is-disabled)');
            return b ? b.textContent.trim() : '';
        })()""")
        log(f"  按钮文字: '{btn_text}'")

        # 点击！
        cdp.click_xy(btn_box['cx'], btn_box['cy'], f"立即沟通({btn_text})")
    else:
        log("  ❌ 找不到沟通按钮")
        # 打印页面所有按钮
        all_btns = cdp.eval("""(function(){
            var r=[];
            document.querySelectorAll('a,button').forEach(function(el){
                var t = el.textContent.trim();
                var c = el.className;
                if (t.length < 20 && t.length > 0 && el.offsetParent !== null && (t.indexOf('沟通')>=0 || t.indexOf('聊')>=0 || t.indexOf('投递')>=0 || c.indexOf('chat')>=0 || c.indexOf('start')>=0)) {
                    var rect = el.getBoundingClientRect();
                    r.push(t + ' | class=' + c.substring(0,30) + ' | @(' + Math.round(rect.x+rect.width/2) + ',' + Math.round(rect.y+rect.height/2) + ')');
                }
            });
            return r.join('\\n');
        })()""")
        if all_btns:
            log(f"  页面上的沟通相关按钮:\n{all_btns}")
        return

    # Step 5: 等弹窗
    time.sleep(4)
    log("Step 5: 检查弹窗")
    dialog = cdp.eval("""(function(){
        var d = document.querySelector('.greet-boss-dialog');
        if (!d) return '';
        var style = window.getComputedStyle(d);
        if (style.display === 'none') return '';
        return d.textContent.trim().substring(0, 200);
    })()""")
    log(f"  弹窗: '{dialog[:80]}'" if dialog else "  无弹窗")

    if dialog:
        # Step 6: 点"继续沟通"
        log("Step 6: 点继续沟通")
        sure_box = cdp.get_box('.sure-btn')
        if sure_box:
            cdp.click_xy(sure_box['cx'], sure_box['cy'], "继续沟通")
        else:
            # 文字匹配
            sure_info = cdp.eval("""(function(){
                var btns = document.querySelectorAll('button, a, div');
                for (var i=0; i<btns.length; i++) {
                    if (btns[i].textContent.trim() === '继续沟通' && btns[i].offsetParent !== null) {
                        var r = btns[i].getBoundingClientRect();
                        return JSON.stringify({cx: r.x+r.width/2, cy: r.y+r.height/2});
                    }
                }
                return '';
            })()""")
            if sure_info:
                si = json.loads(sure_info)
                cdp.click_xy(si['cx'], si['cy'], "继续沟通(text)")
            else:
                log("  ❌ 找不到继续沟通按钮")
        time.sleep(4)

    # Step 7: 检查是否到聊天页
    current = cdp.eval("window.location.href") or ""
    log(f"Step 7: URL={current[:60]}")
    if "/web/geek/chat" not in current:
        log("  ❌ 未跳转聊天页")
        # 可能弹窗"留在此页"
        stay_box = cdp.get_box('.cancel-btn') or cdp.get_box('.stay-btn')
        if stay_box:
            log("  发现有取消/留在此页按钮，可能需要换策略")
        return

    log("  ✅ 到聊天页！")

    # Step 8: 输入招呼语
    log("Step 8: 输入招呼语")
    input_box = cdp.get_box('.chat-input[contenteditable=true]')
    if not input_box:
        input_box = cdp.get_box('textarea')

    if input_box:
        log(f"  输入框: ({input_box['cx']:.0f}, {input_box['cy']:.0f})")
        cdp.click_xy(input_box['cx'], input_box['cy'], "输入框聚焦")
        time.sleep(0.5)

        # 用 Input.insertText
        cdp.send("Input.insertText", {"text": GREETING})
        log("  ✅ 输入完成")

        time.sleep(1)

        # Step 9: 发送
        log("Step 9: 点击发送")
        send_box = cdp.get_box('button.btn-send')
        if not send_box:
            # 找文本"发送"的按钮
            send_info = cdp.eval("""(function(){
                var btns = document.querySelectorAll('button');
                for (var i=0; i<btns.length; i++) {
                    if (btns[i].textContent.trim() === '发送' && btns[i].offsetParent !== null) {
                        var r = btns[i].getBoundingClientRect();
                        return JSON.stringify({cx: r.x+r.width/2, cy: r.y+r.height/2});
                    }
                }
                return '';
            })()""")
            if send_info:
                si = json.loads(send_info)
                cdp.click_xy(si['cx'], si['cy'], "发送(text)")
            else:
                log("  ❌ 找不到发送按钮")
        else:
            cdp.click_xy(send_box['cx'], send_box['cy'], "发送")

        time.sleep(2)

        # Step 10: 验证
        log("Step 10: 验证")
        msgs = cdp.eval("""(function(){
            var els = document.querySelectorAll('.message-content, .item-content, .chat-message, .msg-content, .text');
            return els.length;
        })()""")
        log(f"  消息数: {msgs}")
        log("\n✅ 测试完成！请检查Boss直聘聊天列表确认消息是否发出")
    else:
        log("  ❌ 找不到输入框")

    cdp.ws.close()


if __name__ == "__main__":
    main()
