# Session 2026-08-09: CDP断连崩溃循环修复

## 问题

v17脚本在投递过程中连续两次因CDP WebSocket连接断开而崩溃（exit code 1）。
- 第1次崩溃：投递第19个（京东科技AI Agent）后，进入前端开发关键词时断连
- 第2次崩溃：投递第10个（旱獭信息全栈）后，进入后台工程师关键词时断连

两次崩溃traceback栈底相同：`urllib.error.URLError: <urlopen error [WinError 10061]>`

## 根因

`CDP.send()` 方法的重试逻辑（3次）中，每次重试调用 `self._connect()`。
但 `_connect()` 自身也会抛异常（Chrome CDP端口不通时 `urllib.request.urlopen` 直接抛URLError）。
这个异常没有被catch，直接传播到 `main()` 导致整个脚本崩溃。

```
send() → except → _connect() → urllib.request.urlopen() → URLError → 未catch → 崩溃
```

## 修复（3层防线）

### 1. 新增 `_reconnect(max_wait=90)` 方法
带等待循环的重连：每2秒尝试一次 `_connect()`，最多等90秒（3分钟）让Chrome回来。

### 2. `send()` 重试改用 `_reconnect()`
重连失败返回None而不是抛异常：
```python
if not self._reconnect():
    return None  # 不抛异常
```

### 3. main循环 `apply_one_job` 包 try-catch
任何残余异常不崩溃脚本，打印错误后尝试重连继续。

## Chrome进程在但CDP端口拒绝连接

另一个诊断发现：`Get-Process chrome` 显示7-9个进程在跑，但9224端口拒绝连接。
这些是普通Chrome实例（非CDP），占用了User Data目录。
同一个 User Data 目录只能有一个Chrome实例开CDP。
必须先 `Stop-Process -Name chrome -Force` 杀全部，再重启。

## 投递统计

本次共投递14份（两轮合并），涉及华为AI Agent、第三方PCG后台、京东科技AI Agent、
VeSync大数据、Somnia Lab全栈、安菲翁全栈、转转AI全栈等。
