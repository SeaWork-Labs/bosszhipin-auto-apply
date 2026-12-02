# CDP连接问题排查

## 常见错误及解决方案

### 1. `ConnectionAbortedError: [WinError 10053]`
**现象**: WebSocket连接中途断开
**原因**: Chrome进程被系统杀掉或CDP端口被占用
**解决**: 脚本中实现自动重连机制（CDP类封装，3次重试）

### 2. `urllib.error.URLError: [WinError 10061]`
**现象**: 无法连接到CDP端口
**原因**: Chrome未启动或端口未开放
**解决**: 
- 检查Chrome是否运行：`Get-Process chrome`
- 检查端口：`Test-NetConnection -ComputerName 127.0.0.1 -Port 9223`
- 重启Chrome CDP：`python scripts/chrome_cdp_starter.py`

### 3. `HTTP Error 403` (rate limit)
**现象**: GitHub API 搜索被限流
**原因**: GitHub API 未认证用户每小时60次请求限制
**解决**: 等待1小时或使用认证token

### 4. 详情页找不到投递按钮 (`nobtn`)
**现象**: 进入详情页后找不到"立即沟通"按钮
**实测数据**: 约10-20%的职位能找到按钮
**可能原因**:
- Boss直聘SPA动态渲染，按钮延迟加载
- 需要滚动页面才能触发按钮渲染
- 部分职位已下线或需要特定条件
- CDP的 `history.back()` 后页面可能未完全恢复

**改进方向**:
- 进入详情页后先 `window.scrollBy(0, 300)` 再找按钮
- 增加等待时间（3-5秒）
- 用 `Page.navigate` 直接打开详情页URL而非 `a.click()` + `history.back()`

### 5. Chrome配置文件问题
**现象**: 用 `--user-data-dir` 指向原始Chrome配置文件时，CDP端口不开放
**原因**: 原始配置文件可能被其他Chrome进程占用
**解决**: 
- 关闭所有Chrome进程后重启
- 或使用全新配置文件启动Chrome

## CDP控制流程

```
1. 关闭现有Chrome进程 (taskkill /F /IM chrome.exe)
2. 启动Chrome带 --remote-debugging-port=9223
3. 通过WebSocket连接CDP (ws://127.0.0.1:9223/json/list)
4. 导航到Boss直聘搜索URL
5. 解析页面职位列表 (JavaScript DOM查询)
6. 过滤（猎头/黑名单/实习/薪资/评分/去重）
7. 点击职位进入详情页
8. 点击"立即沟通"按钮投递
9. 返回列表继续下一个
```

## 反检测策略

- **随机延迟**: `human_like_delay(base, jitter)` 模拟人类操作间隔
- **使用本地Chrome**: 非数据中心IP，避免触发安全验证
- **CDP直接控制**: 非模拟点击，通过Chrome DevTools Protocol
- **指纹伪装**: 使用原始Chrome配置文件（非全新配置），保持登录状态和浏览器指纹
