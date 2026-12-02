# Navigate the first zhipin tab to the geek job search page, then re-run hard check.
import json, sys, time, urllib.request, websocket

pages = json.load(urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=5))
boss = [p for p in pages if "zhipin.com" in p.get("url", "")
        and "socket-worker" not in p.get("url", "") and p.get("type") == "page"]
if not boss:
    print(json.dumps({"verdict": "NO_BOSS_TAB"}))
    sys.exit(1)

tab = boss[0]
ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=15)
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                    "params": {"expression": "window.location.href = 'https://www.zhipin.com/web/geek/job?query=AI&city=101280600'",
                               "returnByValue": True}}))
try:
    ws.recv()
except Exception:
    pass  # navigation destroys the execution context; recv may fail, that's fine
ws.close()
time.sleep(6)
print("navigated, re-run check_hard.py")
