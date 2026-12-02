"""快速检查当前Boss直聘页面状态"""
import websocket, json, time, urllib.request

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
    ws.send(json.dumps({'id': mid, 'method': 'Runtime.evaluate', 'params': {'expression': expr, 'returnByValue': True}}))
    deadline = time.time() + 10
    while time.time() < deadline:
        resp = json.loads(ws.recv())
        if resp.get('id') == mid:
            return resp.get('result', {}).get('result', {}).get('value')
    return None

url = eval_js('window.location.href')
print(f'URL: {url}')

# 检查弹窗
dialog = eval_js("""(function(){
    var d = document.querySelector('.greet-boss-dialog');
    if (!d) return '';
    return d.textContent.trim().substring(0, 300);
})()""")
print(f'Dialog: {dialog}')

# 检查是否有"继续沟通"按钮
sure_btn = eval_js("""(function(){
    var btns = document.querySelectorAll('.sure-btn');
    if (btns.length === 0) return '';
    var r = [];
    btns.forEach(function(b){ r.push(b.textContent.trim()); });
    return JSON.stringify(r);
})()""")
print(f'Sure buttons: {sure_btn}')

# 检查是否在聊天页
chat_input = eval_js("""(function(){
    var ce = document.querySelector('.chat-input[contenteditable=true]');
    var ta = document.querySelector('textarea');
    if (ce) return 'contenteditable found';
    if (ta) return 'textarea found';
    return 'none';
})()""")
print(f'Chat input: {chat_input}')

# body文本前200字
body = eval_js('document.body.innerText.substring(0, 300)')
print(f'Body: {body}')

ws.close()
