# Hard login check (memory 08-27 standard):
#   真掉登录 = 登录页/QR元素存在 + 无头像
#   假跳转   = URL回 /web/geek/* + 头像在 (正常,可发车)
import json, sys, urllib.request, websocket

try:
    pages = json.load(urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=5))
except Exception as e:
    print(json.dumps({"verdict": "CDP_DOWN", "error": str(e)}))
    sys.exit(2)

boss = [p for p in pages if "zhipin.com" in p.get("url", "")
        and "socket-worker" not in p.get("url", "") and p.get("type") == "page"]
if not boss:
    print(json.dumps({"verdict": "NO_BOSS_TAB", "pages": [p.get("url") for p in pages][:5]}))
    sys.exit(1)

tab = boss[0]
ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=10)
js = """
(function(){
  var r = {url: location.href};
  r.on_verify = location.href.indexOf('/passport/zp/verify') !== -1;
  r.on_login_page = location.href.indexOf('/web/user/?ka') !== -1 || location.href.indexOf('/web/user/') !== -1 || location.href.indexOf('login') !== -1;
  var qr = document.querySelector('.qr-box, .qrcode, [class*="scan-code"], img[src*="qrcode"]');
  r.has_qr = !!qr;
  var avatar = document.querySelector('.user-info img, .avatar, img[class*="avatar"], .figure-box img, .user-avatar');
  r.has_avatar = !!avatar && (avatar.offsetWidth > 0 || avatar.offsetHeight > 0);
  var nameEl = document.querySelector('.user-info .name, .badge-text');
  r.name = nameEl ? nameEl.textContent.trim() : null;
  return JSON.stringify(r);
})()
"""
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                    "params": {"expression": js, "returnByValue": True}}))
resp = json.loads(ws.recv())
val = resp.get("result", {}).get("result", {}).get("value", "")
ws.close()

if not val:
    print(json.dumps({"verdict": "EVAL_FAILED", "raw": json.dumps(resp)[:400]}))
    sys.exit(1)

d = json.loads(val)
if d["on_verify"]:
    d["verdict"] = "VERIFY_PAGE"   # 安全验证, 需人工
elif d["has_avatar"] and not d["on_login_page"]:
    d["verdict"] = "LOGGED_IN"     # 假跳转/正常, 可发车
elif d["has_qr"] or d["on_login_page"]:
    d["verdict"] = "LOGGED_OUT"    # 真掉登录, 需扫码
else:
    d["verdict"] = "UNCERTAIN"     # 手动看
print(json.dumps(d, ensure_ascii=False))
sys.exit(0 if d["verdict"] == "LOGGED_IN" else 1)
