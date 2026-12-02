### 1. ⚠️ CDP断连崩溃循环 — `_connect()` 自身抛异常导致脚本崩溃 (Fixed 2026-08-09)

**最常见的崩溃原因。v17脚本连续两次因CDP断连崩溃，浪费大量投递时间。**

- **现象**: 投递中途，日志出现 `[CDP retry 1]` 后脚本直接崩溃（exit code 1），traceback 栈底是 `urllib.error.URLError: <urlopen error [WinError 10061] 由于目标计算机积极拒绝，无法连接。>`
- **根因**: `send()` 方法有3次重试，但每次重试调用的 `self._connect()` **自身也会抛异常**（当Chrome CDP端口不通时 `urllib.request.urlopen` 直接抛 `URLError`）。这个异常没有被 catch，直接传播到 `main()` 导致整个脚本崩溃。
- **触发场景**: ① 用户手动关闭Chrome窗口 ② 系统回收Chrome进程 ③ Chrome内部重启/更新导致CDP端口暂时不可用
- **修复（3层防线，2026-08-09验证）**:
  1. **新增 `_reconnect(max_wait=90)` 方法** — 带等待循环的重连：每2秒尝试一次 `_connect()`，最多等90秒（3分钟）让Chrome回来。首次等待时打印 `[CDP down, waiting for Chrome...]`。
  2. **`send()` 重试改用 `_reconnect()`** — 重连失败返回None而不是抛异常：
     ```python
     except Exception:
         print(f"    [CDP retry {attempt+1}]", end="", flush=True)
         try: self.ws.close()
         except: pass
         if not self._reconnect():
             print(" [CDP gone, aborting send]", end="", flush=True)
             return None  # ← 关键：return None，不抛异常
     ```
  3. **main循环 `apply_one_job` 包 try-catch** — 任何残余异常不崩溃脚本，打印 `💥` 错误后尝试重连继续。
- **教训**: ① 重试逻辑里调用的方法自身也可能抛异常——重试必须用独立的等待循环而非直接调用 ② 任何连接外部进程的脚本，顶层调用必须有 try-catch 兜底 ③ `send()` 返回 None 时下游方法（`eval`/`get_box`/`click_xy`）自然降级，不会崩溃——这比抛异常好得多

### 1b. Chrome进程在但CDP端口拒绝连接 (2026-08-09)
- **现象**: `Get-Process chrome` 显示有7-9个进程，但 `http://127.0.0.1:9224/json/version` 拒绝连接（WinError 10061）
- **根因**: 这些是普通Chrome实例（用户正常打开的），不是带 `--remote-debugging-port` 启动的。同一个 User Data 目录只能有一个Chrome实例开CDP调试端口——已有普通实例占用了User Data，带CDP参数的Chrome会静默加入已有实例而不开调试端口
- **解决**: 必须先 `Stop-Process -Name chrome -Force` 杀掉**所有**Chrome进程，再用 `Start-Process` 带 `--remote-debugging-port=9224` 重启
- **诊断命令**:
  ```powershell
  try { Invoke-RestMethod -Uri "http://127.0.0.1:9224/json/version" -TimeoutSec 3 } catch { "OFFLINE" }
  (Get-Process chrome -EA SilentlyContinue).Count
  # OFFLINE + processes > 0 = 需要杀全部Chrome再重启
  ```
