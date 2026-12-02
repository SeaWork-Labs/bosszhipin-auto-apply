# Dump current boss tab title/url/body to confirm login state
import json, urllib.request, websocket

pages = json.load(urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=5))
boss = [p for p in pages if "zhipin.com" in p.get("url", "")
        and "socket-worker" not in p.get("url", "") and p.get("type") == "page"]
for p in boss:
    print("TAB:", p.get("title"), "|", p.get("url")[:120])
if not boss:
    raise SystemExit("no boss tab")

tab = boss[0]
ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=10)
js = """
JSON.stringify({
  t: document.title,
  u: location.href,
  body: (document.body.innerText || '').slice(0, 400)
})
"""
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                    "params": {"expression": js, "returnByValue": True}}))
resp = json.loads(ws.recv())
print(resp.get("result", {}).get("result", {}).get("value", "EVAL_FAIL"))
ws.close()
