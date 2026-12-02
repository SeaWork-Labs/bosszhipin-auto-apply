"""检查视口和按钮实际坐标"""
import websocket, json, time, urllib.request

req = urllib.request.Request('http://127.0.0.1:9223/json/list')
with urllib.request.urlopen(req, timeout=5) as resp:
    pages = json.loads(resp.read().decode())
ws_url = None
for p in pages:
    if p.get('type') == 'page' and 'zhipin.com' in p.get('url', ''):
        ws_url = p['webSocketDebuggerUrl']
        break
ws = websocket.create_connection(ws_url, timeout=10)
mid = 0

def eval_js(expr):
    global mid
    mid += 1
    ws.send(json.dumps({'id': mid, 'method': 'Runtime.evaluate', 'params': {'expression': expr, 'returnByValue': True}}))
    deadline = time.time() + 10
    while time.time() < deadline:
        resp = json.loads(ws.recv())
        if resp.get('id') == mid:
            return resp.get('result', {}).get('result', {}).get('value')
    return None

# 视口信息
info = eval_js("""JSON.stringify({
    innerWidth: window.innerWidth,
    innerHeight: window.innerHeight,
    devicePixelRatio: window.devicePixelRatio,
    scrollX: window.scrollX,
    scrollY: window.scrollY
})""")
print(f"Viewport: {info}")

# 立即沟通按钮详情
btn = eval_js("""(function(){
    var selectors = ['a.btn.btn-startchat', '.btn-startchat', '.op-btn-chat:not(.is-disabled)'];
    for (var i=0; i<selectors.length; i++) {
        var el = document.querySelector(selectors[i]);
        if (el) {
            var r = el.getBoundingClientRect();
            var style = window.getComputedStyle(el);
            return JSON.stringify({
                selector: selectors[i],
                text: el.textContent.trim(),
                rect: {x: r.x, y: r.y, w: r.width, h: r.height, cx: r.x+r.width/2, cy: r.y+r.height/2},
                display: style.display,
                visibility: style.visibility,
                pointerEvents: style.pointerEvents,
                disabled: el.disabled || false,
                className: el.className.substring(0, 60),
                href: el.href || '',
                inViewport: r.x >= 0 && r.y >= 0 && r.x+r.width <= window.innerWidth && r.y+r.height <= window.innerHeight
            });
        }
    }
    return 'NOT FOUND';
})()""")
print(f"Button: {btn}")

# 检查按钮是否被遮挡
overlay = eval_js("""(function(){
    // 找按钮中心点
    var btn = document.querySelector('a.btn.btn-startchat, .btn-startchat, .op-btn-chat:not(.is-disabled)');
    if (!btn) return 'no btn';
    var r = btn.getBoundingClientRect();
    var cx = r.x + r.width/2;
    var cy = r.y + r.height/2;
    // 检查这个坐标上的最顶层元素
    var topEl = document.elementFromPoint(cx, cy);
    if (!topEl) return 'no element at point';
    return JSON.stringify({
        topElTag: topEl.tagName,
        topElClass: topEl.className.substring(0, 60),
        topElText: topEl.textContent.trim().substring(0, 30),
        isSameNode: topEl === btn || btn.contains(topEl) || topEl.contains(btn)
    });
})()""")
print(f"Overlay check: {overlay}")

ws.close()
