# Quick pre-flight: check Boss login status + not on verify page via CDP 9224
import json, urllib.request, websocket

pages = json.load(urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=5))
boss = [p for p in pages if "zhipin.com" in p.get("url", "") and "socket-worker" not in p.get("url", "") and p.get("type") == "page"]
if not boss:
    print("NO_BOSS_TAB")
    raise SystemExit(1)
ws = websocket.create_connection(boss[0]["webSocketDebuggerUrl"], timeout=10)
js = """
(function(){
  var r = {url: location.href, logged_in: false};
  if (document.querySelector('.user-info, .btn-login, [class*="user"] a[href*="/user"]')) r.logged_in = true;
  var cookie = document.cookie || '';
  r.has_wl = /__wc=/.test(cookie) || /bst=/.test(cookie) || /wbg=/.test(cookie) || /wt2=/.test(cookie);
  var nameEl = document.querySelector('.user-info .name, .badge-text, .label-text');
  r.name = nameEl ? nameEl.textContent.trim() : null;
  return JSON.stringify(r);
})()
"""
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": js, "returnByValue": True}}))
resp = json.loads(ws.recv())
val = resp.get("result", {}).get("result", {}).get("value", "")
print(val if val else json.dumps(resp)[:500])
ws.close()
