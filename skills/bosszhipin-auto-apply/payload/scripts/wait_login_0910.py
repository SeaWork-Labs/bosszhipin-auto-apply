# Wait for user to scan QR login: poll every 5s, exit 0 once LOGGED_IN, exit 1 on timeout.
# Reuses check_hard.py verdict logic (avatar present, not on /web/user/ login page).
# Usage: python wait_login_0910.py [minutes]   (default 5)
import json, sys, time, urllib.request, websocket

MINUTES = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0
DEADLINE = time.time() + MINUTES * 60


def check_once():
    try:
        pages = json.load(urllib.request.urlopen("http://127.0.0.1:9224/json/list", timeout=5))
    except Exception:
        return "CDP_DOWN"
    boss = [p for p in pages if "zhipin.com" in p.get("url", "")
            and "socket-worker" not in p.get("url", "") and p.get("type") == "page"]
    if not boss:
        return "NO_BOSS_TAB"
    tab = boss[0]
    try:
        ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=10)
    except Exception:
        return "WS_FAIL"
    js = """
    (function(){
      var r = {};
      r.on_login_page = location.href.indexOf('/web/user/') !== -1 || location.href.indexOf('login') !== -1;
      var avatar = document.querySelector('.user-info img, .avatar, img[class*="avatar"], .figure-box img, .user-avatar');
      r.has_avatar = !!avatar && (avatar.offsetWidth > 0 || avatar.offsetHeight > 0);
      return JSON.stringify(r);
    })()
    """
    try:
        ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                            "params": {"expression": js, "returnByValue": True}}))
        resp = json.loads(ws.recv())
        val = resp.get("result", {}).get("result", {}).get("value", "")
    finally:
        ws.close()
    if not val:
        return "EVAL_FAIL"
    d = json.loads(val)
    if d["has_avatar"] and not d["on_login_page"]:
        return "LOGGED_IN"
    return "WAITING"


n = 0
while time.time() < DEADLINE:
    n += 1
    v = check_once()
    if v == "LOGGED_IN":
        print("LOGGED_IN after %d polls (%.0fs) — user scanned" % (n, n * 5))
        sys.exit(0)
    if n % 6 == 0:
        print("[%d] %s ..." % (n, v))
    time.sleep(5)
print("TIMEOUT — user did not scan in time")
sys.exit(1)
