"""读Boss直聘聊天列表，确认实际投递效果"""
import websocket
import json
import time
import urllib.request

# 获取WS URL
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
            break

ws = websocket.create_connection(ws_url, timeout=10)
mid = 0


def eval_js(expr):
    global mid
    mid += 1
    ws.send(json.dumps({
        'id': mid,
        'method': 'Runtime.evaluate',
        'params': {'expression': expr, 'returnByValue': True}
    }))
    deadline = time.time() + 10
    while time.time() < deadline:
        resp = json.loads(ws.recv())
        if resp.get('id') == mid:
            return resp.get('result', {}).get('result', {}).get('value')
    return None


# 导航到聊天列表
eval_js("window.location.href='https://www.zhipin.com/web/geek/chat'")
time.sleep(6)

# 读取当前URL确认到了聊天页
current_url = eval_js("window.location.href")
print(f"Current URL: {current_url}")

# 读取聊天列表 — 尝试多种选择器
count = eval_js("""(function(){
    var selectors = [
        '.user-list-wrap li',
        '.friend-list li',
        '.chat-item',
        '.chat-friend',
        'li[data-anchor]',
        '.user-info',
        '.main-list li',
        '.chat-user-item'
    ];
    var results = {};
    selectors.forEach(function(sel){
        var els = document.querySelectorAll(sel);
        if (els.length > 0) results[sel] = els.length;
    });
    return JSON.stringify(results);
})()""")
print(f"Chat selectors found: {count}")

# 读取页面标题和内容片段
title = eval_js("document.title")
print(f"Page title: {title}")

# 读body文本前500字，看页面内容
body_text = eval_js("document.body.innerText.substring(0, 800)")
print(f"Body text preview:\n{body_text}")

ws.close()
