---
name: bosszhipin-auto-apply
version: 7.10.2
description: Use when user asks to auto-apply jobs on Boss直聘. v7.10.2 回馈统计实测上线(.user-list虚拟滚动/回馈率9.4%/高频回馈≠高意向). v7.10.1 0919归档(漫剧×9首爆/回炉冷却期>10天/推荐页假UNCERTAIN). v7.10.0 双画像投递偏好(A中老年程序员资深向/B程序员周边职业维修CNC电脑销售+15分销售豁免)+HR回馈统计(reply_stats/reply_report). v7.9.x 只投深圳+配送实习零泄漏+城市过滤.
triggers:
  - boss直聘
  - 直聘
  - 投简历
  - 找工作
  - zhipin
  - job apply
  - 投递
  - boss
  - 招聘
---

# bosszhipin-auto-apply

BOSS直聘自动投递工具 — 通过CDP控制本地Chrome实现自动化投递简历

## Architecture

- **CDP控制**: 通过Chrome DevTools Protocol (WebSocket) 控制本地Chrome浏览器
- **字体解码**: 自动解码Boss直聘自定义字体编码的薪资数字
- **SQLite持久化**: 本地数据库记录投递历史，支持30天去重
- **多关键词搜索**: 支持多个职位关键词轮流搜索

## Core Features

| Feature | Description |
|---------|-------------|
| 职位搜索 | 通过URL参数直接搜索，支持多关键词 |
| 薪资过滤 | 解析薪资范围，过滤低于最低要求的职位 |
| 黑名单过滤 | 排除指定公司 |
| 猎头过滤 | 排除猎头/HR职位 |
| 30天去重 | 同一公司+职位30天内不重复投递 |
| 投递记录 | SQLite存储所有投递记录 |
| 日报生成 | 生成每日/每周投递报告 |

## Quick Launch — 用户说"启动投递"时执行（5步，不要从零摸索）

### Step 0: 预检日期+配额（跨天必查，别拿昨天的额度误判）

```powershell
Get-Date -Format 'yyyy-MM-dd HH:mm dddd'; $env:PYTHONUTF8='1'; D:\anaconda3\python.exe "D:\GitHub\hermescn\skills\bosszhipin-auto-apply\scripts\check_today.py"
```

确认是预期日期且今日 0/120（或接近0）。已有大额记录→先问用户是否续跑。

### Step 0b: 写当日发车脚本（新词优先三层池，0905验证）

**不要直接跑 v17**——96主池连跑多天已饱和（DUP=600+）。写 `run_boss_MMDD.py`：

```python
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boss_auto_apply_v17 as v17
FILL_PREV = [/* 昨日补跑/新词池，仍有产出 */]
NEW_TODAY = [/* 全新词：按画像配比。画像A(主)：AI+垂直+资深向词(资深AI应用/AI架构/大模型专家)。画像B(副)：周边职业实岗词(电脑维修/打印机维修/CNC编程/IT运维)。贴实岗名原则——生造细分词全0。死词勿排：投放全方向、生造细分词、机器视觉/视觉算法、运营实名词 */]
v17.KEYWORDS = FILL_PREV + NEW_TODAY + v17.KEYWORDS  # 主池垫底
v17.MAX_APPLY = 120
v17.main()
```

兼职IT运维/数据采集类词 LOW 率最高，慎选。跑不满再写 fill 脚本补缺口（`MAX_APPLY=缺口数`，模板见 session_20260904.md）。

### Step 1: 验证 CDP 端口 9224

```powershell
curl -s http://127.0.0.1:9224/json/version | ConvertFrom-Json | Select Browser
```

- ✅ 返回 Chrome 版本 → CDP 在线，跳到 Step 2
- ❌ 无响应 → **先探针再重启**（0919 实跑流程）：`Get-CimInstance Win32_Process -Filter "Name='chrome.exe'"` 查主进程 CommandLine——Chrome 在跑但无 `--remote-debugging-port=9224` = 用户日常实例占位（旧实例吞 URL），直接 Start-Process 会被已有实例吞掉参数。处置：全杀 `Get-Process chrome | Stop-Process -Force` → 等 3 秒 → 再 Chrome Launch。⚠️ 并行投递在跑时禁碰 Chrome（#0s）。

**⚠️ 端口是 9224 不是 9223。** 第三方视频自动化占用 9223（只支持 HTTP），Boss 需要 WebSocket 双向通信所以用独立的 9224 + `--remote-allow-origins=*` + 用户真实 User Data 目录。9222 是旧 cua-driver 方案端口，已废弃。v17 脚本（`boss_auto_apply_v17.py`）硬编码连 9224。

### Step 2: check_hard.py 硬验登录（别用 Get-Process 窗口标题——标题在≠登录在）

**掉登录标准处置（0910 验证）**：verdict=LOGGED_OUT/UNCERTAIN 且 dump 页面标题含"注册登录"=真掉。后台挂等码：`terminal(background=true, notify_on_complete=true, command='...wait_login_0910.py 30')`——轮询最长 30 分钟，用户扫码后 exit 0 触发 notify → 立即发车。用户没扫则超时 exit 1，再挂一轮或问用户。

```powershell
$env:PYTHONUTF8='1'; D:\anaconda3\python.exe "D:\GitHub\hermescn\skills\bosszhipin-auto-apply\scripts\check_hard.py"
```

verdict 四态判定（2026-09-02 实跑验证）：
- ⚠️ **必须在搜索页上下文跑**（2026-09-09 坑）：凌晨残留 tab 停在昨日 job_detail 页时，该页无头像元素 → QR+无头像=**假报 LOGGED_OUT**。先导航回 `/web/geek/job?query=AI&city=101280600` 再验（`scripts/nav_recheck_0909.py` 可复用）。**0919 新变体：残留 tab 停在推荐页 `/web/geek/job-recommend` → 假报 UNCERTAIN（无 QR 无头像）**，同用 nav_recheck 处置。教训：UNCERTAIN/LOGGED_OUT 的第一反应该是"先看当前 tab 停在哪个页面"再下结论。
- `LOGGED_IN` → 发车。⚠️ 假跳转特征=URL回 `/web/geek/jobs`（带s）+头像在=正常态，不是掉登录，不要误杀去扫码
- `LOGGED_OUT`（QR元素+无头像）→ 真掉登录，需用户手动扫码
- `VERIFY_PAGE` → 安全验证页，需用户手动完成
- `CDP_DOWN` / `NO_BOSS_TAB` → 回 Step 1 重启 Chrome 再验

### Step 3: 后台启动 v17 脚本

```
terminal(
  background=true, notify_on_complete=true,
  command='$env:PYTHONUTF8=\'1\'; D:\\anaconda3\\python.exe "D:\\GitHub\\hermescn\\skills\\bosszhipin-auto-apply\\scripts\\boss_auto_apply_v17.py"',
  workdir='D:\\GitHub\\hermescn\\skills\\bosszhipin-auto-apply\\scripts'
)
```

**⚠️ 2026-08-20 实测：Hermes 后台终端现在是 PowerShell 而非 bash**，bash 式前缀 `PYTHONUTF8=1 python ...` 会报 `'PYTHONUTF8=1' is not recognized as a cmdlet` 直接崩。必须用 PowerShell 语法 `$env:PYTHONUTF8='1'; ...`。

**注意**: 虽然 pitfall #7 说 `background=true` 会吞反斜杠，但 2026-08-07 实测用完整 Windows 路径 `D:\anaconda3\python.exe` 直接跑**成功**。如果遇到路径被吞，fallback 用 `cmd.exe /c "..."` 包裹。

**⚠️ 必须带 `PYTHONUTF8=1`**（2026-08-18 踩坑）：脚本打印 Boss 自定义字体薪资字符（`\ue032` 私用区），在 GBK 默认编码的终端（Git Bash 直启 / cmd 默认代码页）会 `UnicodeEncodeError: 'gbk' codec can't encode character '\ue032'` 直接崩掉，连第一个关键词都跑不完。Hermes 自带 UTF-8 环境所以之前没炸。`PYTHONUTF8=1`（或 `PYTHONIOENCODING=utf-8`）解决。

### Step 4: 8秒后 poll 验证

```
process(action='poll', session_id=<Step 3返回的session_id>)
```

正常输出应包含 `Connected: BOSS直聘` + 关键词轮询 + 卡片解析。`card_not_loaded` 是 v17 已知 stale panel 问题，脚本有3次重试，不用干预。

⚠️ **异常信号 — 如果连续多个关键词返回 `Cards: 0`，立即停脚本**（见 pitfall #0m）。这几乎可以确定 Boss 重定向到了安全验证页。验证方法：

```powershell
$pages = Invoke-RestMethod -Uri "http://127.0.0.1:9224/json/list" -TimeoutSec 5
$boss = $pages | Where-Object { $_.url -like "*zhipin*" } | Select title, url
# 如果 url 含 /passport/zp/verify → 安全验证触发，需用户手动完成
# 如果 url 含 /web/geek/chat → 卡在聊天页，需手动返回搜索页
```

⚠️ **熔断分诊（pitfall #0q，2026-08-27 实战总结）**：连5次 `no_dialog` = 当日配额耗尽（实测≈120/天），收工；连5次 CDP 断连 = 9224 挂了，全杀Chrome → Chrome Launch 重启 → check_hard 重验 → 续跑（DB去重自动跳过已投）。

### Chrome Launch（仅当 Step 1 CDP 无响应时）

```powershell
$chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$userData = "C:\Users\yuewe\AppData\Local\Google\Chrome\User Data"
Start-Process -FilePath $chromePath -ArgumentList @(
    "--remote-debugging-port=9224",
    "--remote-allow-origins=*",
    "--user-data-dir=$userData",
    "--profile-directory=Default",
    "--no-first-run", "--no-default-browser-check",
    "--window-size=1600,1000",
    "https://www.zhipin.com"
)
```

**⚠️ 必须带 `--window-size=1600,1000`（2026-09-03 实跑）**：DPI缩放下默认窗口宽仅620px，"立即沟通"按钮(x≈1076)在视口外=点不中（pitfall #0i 根因）。启动级预防比脚本内scrollIntoView更稳。

启动后等5秒再验证端口。用户需扫码登录（首次）或确认已登录。

### Step 5: 收工复查（每日必做，v7.8.1 定型）

跑完不是终点，四件事一个不能少：

1. **落库验证**：`check_today.py` 确认 DB 数 = 脚本报的 applied 数
2. **泄漏 0 容忍扫描**：query_MMDD.py 扫当日全部投递的职位名，命中即查根因（评分公式哪里漏）并当场修 v17 + 回放测试（模板 `query_0912.py`，BAD 列表含配送全变体+安全员+实习词）
3. **城市泄漏扫描（v7.9.0 新增）**：当日投递里 grep 非深圳城市名（北京/上海/杭州/西安/成都…），命中即查 is_non_local 是否又失效（Boss 改版热点区：`.company-location`/详情 tag-list city 链接）
4. **压线岗抽查**：score≤62 的样本过一眼，公式性过线的销售/边缘岗记录进当日归档
5. **归档**：`references/session_MMDD.md`（当日配置/词池活死结论/过滤统计/明日建议）+ SKILL.md References 补行 + Version History + frontmatter 版本号 + memory 更新
6. **HR回馈统计（v7.10.0 新增）**：`reply_stats.py scan --write`（先 `probe` 确认聊天页选择器）→ `reply_report.py` 看报表。⚠️ 前提：无并行投递进程在跑（`Win32_Process` 查 `run_boss_*`）。回馈数据=哪些公司回复了你，反过来指导词池（回馈多的方向加码、零回馈的死词换血）

### 查看日报

```powershell
python scripts\boss_report.py
```

⚠️ **CDP Chrome可能中途关闭**（用户手动关/系统杀），重跑前必须检查 `curl http://127.0.0.1:9224/json/version`，没响应就用 Start-Process 重启Chrome。

## Chrome Font Decoding

Boss直聘使用自定义字体编码薪资数字，映射关系：
- =0, =1, =2, =3, ▵=4, =5, =6, =7, =8, =9

## Configuration

修改 `scripts/boss_auto_apply_v17.py` 中的配置（主脚本；`boss_auto_apply_cdp.py` 是 v8 旧版，仅存档参考）：

```python
# 搜索关键词（2026-07-30更新，含Agent工程师/后台工程师）
keywords = [
    # 核心三兄弟
    'Java程序员', '数据工程师', '数据治理工程师',
    # 开发类
    'Java开发', '大数据开发', '后端开发', 'Python程序员', '数据开发', '数据采集',
    # 全栈/软件
    '全栈工程师', '软件工程师',
    # 数据库
    'ETL工程师', '数据库工程师',
    # 新增：Agent/后台
    'Agent工程师', '后台工程师', 'AI Agent工程师',
    # 其他技术岗
    '项目经理', '数据分析', '前端开发', '算法工程师', '运维工程师', '数据分析师',
    '产品经理', '系统架构师', 'DevOps', '云计算工程师', '网络安全工程师',
    '人工智能工程师', '机器学习', '深度学习', '自然语言处理', '计算机视觉',
    '嵌入式开发', 'Android开发', 'iOS开发', 'DBA', '数据仓库', '商业分析',
    '运营开发', '技术支持', '实施工程师', '解决方案工程师',
    'FDE'
]

city_code = '101280600'  # 深圳城市代码（广州：101280100）
max_applies = 120         # 每日最大投递数（0903实测配额线=120满额verified，勿调高）
min_salary = 10           # 最低薪资要求（K）
blacklist = ['一票通', '壹票通', '深圳壹票通科技有限公司', '博胜峰', '绿源数据', '华为', '第三方', '匠厂', '星光彩', '千姿']  # 2026-08-09 华为/第三方、2026-08-20 匠厂、2026-09-03 星光彩家具/千姿网络跨境电商：用户要求不投
```

## Headhunter & Recruitment Filtering

猎头/HR/中介过滤（v17增强）— **三层判定**：

1. **卡片标记**：`img[alt="猎头"]` → 直接跳过
2. **文本精确匹配**：猎头/猎头顾问/猎聘/人才经纪人/招聘顾问/人才服务/人才推荐/管理咨询/企业管理咨询/职介/介绍所/rpo → 跳过
3. **公司名模糊匹配**（最容易漏的）：公司名含"咨询/顾问/人才/经纪/猎"任一 → 跳过。猎头公司常以"XX咨询/XX顾问"命名（如"XX管理咨询有限公司"）
4. **已知中介名单**（子串匹配）：中智/外企德科/万宝盛华/瑞仕格/科锐国际/任仕达/米高蒲志/瀚纳仕/罗伯特/史宾沙/光辉国际/海德思哲/上海外服/易才/才星/肯耐珂萨/南华 → 跳过

用户明确要求：猎头和猎头顾问的职位不投。每次发现新猎头变体词需追加到此列表。

⚠️ **避免误杀**：不要用"人力"做宽泛匹配（会误杀"人工智能"）。只在公司名精确包含"人力资源"时才判定。

⚠️ **详情面板二次过滤**（v17核心）：卡片名可能漏过过滤，点击卡片后用详情面板读到的真实公司名+职位名**再查一次**全部过滤函数（`is_headhunter` / `is_blacklisted` / `is_internship`），兜底拦截。详见 pitfall #0n — 任何新增主过滤都必须同步加入二次过滤。

## Internship Filtering

用户明确要求：接受无经验的岗位不投、实习岗位不投、管培生不投。**2026-08-18 更新：兼职岗位要投且优先**（见下方 Part-Time Priority）。

实习/低经验关键词过滤列表（v17增强，2026-08-18 移除兼职相关词）：
- 实习、无经验、接受无经验、应届、可转正、实习生、管培生、应届生、应届毕业生、校招、暑期、暑假、寒假、实训、学徒、23届~27届、届毕业生、应届招聘、校园招聘、实习生招聘
- ⚠️ **"兼职"、"元/天"、"元/时"、"元/月" 已于 2026-08-18 从拦截表移除**（用户要求兼职投递）。不要再加回来——见 v7.4.0 变更记录。实习岗靠"实习/应届/校招/届数"词拦截仍然有效（如"数据实习 200-260元/天"含"实习"照样拦）。

```python
INTERNSHIP_KEYWORDS = [
    "实习", "无经验", "接受无经验", "应届", "可转正",
    "实习生", "管培生", "应届生", "应届毕业生", "校招",
    "暑期", "暑假", "寒假", "实训", "学徒",
    # 2026-08-09 追加：届数标记 + 常见变体
    "23届", "24届", "25届", "26届", "27届",
    "届毕业生", "应届招聘", "校园招聘", "实习生招聘",
    # 2026-08-20 追加：秋招/春招变体（字节【27届秋招】岗 08-08 漏过）
    "秋招", "春招",
]

def is_internship(po, sal=''):
    text = po + sal
    return any(k in text for k in INTERNSHIP_KEYWORDS)
```

## City Filtering（只投深圳）— v7.9.0 (2026-09-16)

用户要求：**只投深圳，其他城市不投；远程/线上/居家岗放行**。三级防线：

1. **卡片级 `is_non_local(area, po)`**（主循环）：
   - 职位名含"深圳"→放行；含已知城市（~50城名单：北京/上海/广州/杭州/成都/西安…）且无远程词→拦
   - area 主城市段（`·`分割第一段）非深圳且非远程类→拦；空值放行（不短路）
   - ⚠️ 【双休】【五险一金】等福利标记不含城市名，不误杀；【远程】【全国】放行
2. **详情面板二次过滤**（`apply_one_job`，#0n 镜像规则）：
   - `read_detail_info` 读 city（`.job-detail-header .tag-list a[href*="/c"]` 城市链接文本，如"深圳"）
   - city 存在且 ≠"深圳" → `nonlocal_detail` 拦截（详情比卡片准）
   - 卡片 area 兜底：`is_non_local(area, real_position)` 再查一次
3. **职位名城市标记**（`is_non_local` 内置）："【西安】即梦ai后期配音员"类——area 空且详情没读到时的最后防线

**踩坑史**：0915 上线当天即失效——Boss 改版把卡片位置从 `.job-area` 迁到 `.job-card-footer .company-location`（值"深圳·南山区·科技园"），旧选择器全空 → `if not area: return False` 短路全放行，全天 CITY=0 假象。0916 探针实锤后三处修复（卡片解析 fallback + 详情city + 名单制职位名检测）。**回归测试 `test_nonlocal_0916.py` 14/14；Boss 再改版先跑探针看 `.company-location` 是否还在。**

## Application Profiles（双画像投递偏好）— v7.10.0 (2026-09-19)

用户 2026-09-19 提出投递方向双画像，与既有硬规则（配送/实习/城市）叠加生效：

### 画像 A — 中老年程序员（默认主画像）

**目标**：年龄 45+ 的资深开发者，投技术岗不因年龄劣势错过机会。

| 层 | 词 | 作用 |
|----|----|------|
| 搜索关键词层 | `资深` `高级` `专家` `架构师` `技术负责人` `技术总监` `技术专家` `研发经理` `10年以上` | 高龄友好搜索词进 NEW 层 |
| 评分正向 | `资深/高级/专家/负责人/架构` +5（已有） | 资深词命中再 +5（叠加后 +10） |
| 评分豁免 | 35/40/45 岁"以下/以内"上限词 → 不加分不扣分 | 面试年龄线（边界，非投递线） |
| 薪资 | 已有 15-20K +5 / ≥20K +10 逻辑不变 | — |

**为什么不设"中老年专属拦截词"**：Boss 岗名不带年龄，拦截词无从下手；正确做法是搜索层用高龄友好词（`资深/高级/专家/架构师`），评分层对资深词命中再 +5，让算法自然把资深岗排到前面，与既有词池完全兼容。

### 画像 B — 程序员周边职业（副画像，用户点名）

**目标**：电脑/打印机维修、电脑销售/组装、CNC 软件操作等 IT 相邻体力/技能岗——45+ 求职深圳的务实备选。

**两层实现**：

1. **搜索词层**（NEW 层，低优先级跑在主池前）：
   `电脑维修` `打印机维修` `IT运维` `电脑组装` `CNC编程` `CNC操作` `电脑销售` `技术支持` `IT技术支持` `网络维护`
2. **评分层**（v7.10.0 新增 PERIPHERAL_KEYWORDS +15）：
   - 命中 `维修/组装/装机/CNC/数控/机床/售后服务/售后工程师/IT外包/电脑/打印机` 任一 → +15
   - **销售负向豁免**：命中 `电脑销售/IT销售/软件销售/硬件销售` → 撤销 -10（50+15-10=55→拦截→撤销后 65 过线）

**边界（防垃圾岗混入画像 B）**：`电脑销售` 豁免后 65 分需再查负向表，若同时命中 `导购/店员/小时工` 等垃圾词仍 -10（55 分拦截）。分层豁免=只有"产品是IT硬件"且"无更强垃圾信号"才放行。

### 双画像叠加规则

- A 是主画像：每日 120 额度约 100 给 A（AI/数据/Agent/短剧系词池照旧），约 20 给 B（周边职业词池）
- B 词层内 DUP 累积快，跑 2-3 天就饱和 → B 层词池要常换（维修类词的行业变体：办公设备维修/IT驻场/弱电工程/网络工程）
- 每日收工统计 `peripheral` 命中数，连续 3 天 <5 → B 层词池调整或缩容

### Reply Stats（HR 回馈统计）— v7.10.0 (2026-09-19)

用户要求：统计哪些招聘单位做了回馈（回复）。

- **数据源**：Boss 聊天列表页 `/web/geek/chat`，CDP 读取会话列表（公司名+最后消息+时间）
- **匹配**：聊天列表公司名 ↔ DB applications.company（去 `深圳/市/有限` 等后缀模糊匹配）
- **DB 变更**：`status` 列升级使用——`applied` → `replied`（HR 回复过）。
  - **先拉后写**：先 `UPDATE ... WHERE status='applied'`（只升级不降级，不覆盖历史 replied）
- **脚本**：`scripts/reply_stats.py`（写入端，配合每日收工复查跑） + `scripts/reply_report.py`（只读报表端，随时可跑）
- **报表维度**：按日回馈率、按公司回馈次数、replied/applied 分布、最近 3 天回馈公司明细
- **✅ 0920 实测上线（v7.10.2）**：原候选选择器全空，按真实 DOM 重写。实测结构（2026-09-20 probe 留档）：
  - 容器：`.user-list > .user-list-content > ul[role="group"] > li[role="listitem"]`
  - **虚拟滚动**：ul 有巨大 padding-bottom（未滚到的会话不渲染），须滚动 `.user-list-content` 多轮收集（MAX_ROUNDS=20，连续3轮无新增收工）
  - 公司名 = `.name-box` 第2个 span（第1个是HR名 `.name-text`，跳过"招聘者/BOSS"标签）；最后消息 = `.last-msg-text`；时间 = `.time`；未读 = `.notice-badge`
  - **系统消息过滤 `is_system`**：您正在与Boss/已发送给Boss/撤回了一条消息/对方已同意/平台安全提示——这些既非我方招呼也非HR回馈，必须跳过（首跑曾误算回馈）
  - **模糊匹配门卫**：归一化后 `len(dn)>=2` 才参与包含匹配，否则峰江/肯德基等短名会互相包含出 DB×148 假命中
  - 探针：`probe_chat_dom_0920.py`/`probe_chat_items_0920.py`/`probe_chat_html_0920.py`（Boss 再改版先跑这三个）
- **首跑基线（0920）**：793 会话 / 168 家真实回馈 / 425 行 replied / 累计回馈率 9.4%（4524投425回）。**高频回馈≠高意向**：字节×81/Anker×16 绝大多数是模板婉拒，要简历/约面试才是真意向（博纳移动「您在哪里？」、华商数字面试邀约这类）

## Part-Time Priority（兼职优先投递）— v7.4.0 (2026-08-18)

用户要求：**兼职岗位要投，且优先于全职岗位。** 三处配套改动：

1. **过滤放行**：`兼职`/`元/天`/`元/时`/`元/月` 移出 `INTERNSHIP_KEYWORDS`（兼职薪资普遍按天/时计价，拦计薪单位=兼职岗全灭）
2. **搜索置顶**：技术向兼职关键词排在 KEYWORDS 最前（先于全职词消耗当日额度）：`兼职开发 / 兼职程序员 / IT兼职 / 远程兼职 / 周末兼职 / 兼职数据标注`
3. **评分规则**（v7.4.1 二次修正）：
   - `兼职` 从负向词(-10)改为 **条件+15：仅当职位带技术信号**（python/大数据/数据治理/数据开发/数据标注/标注/数据采集/全栈/后端/前端/agent/ai/fde/运维/测试/开发/程序/网络/架构/小程序/it/工程师/技术 任一命中）。⚠️ 首版无条件+15，导致"抖音弹幕互动/聊天打字员/超市店员/海底捞小时工"等无技术垃圾兼职 50+15=65 全部过线被投递（2026-08-18 实跑漏过约20份）。修正后无技术信号兼职=50 被拦
   - **兼职岗完全不参与K薪资评分**（"兼职"在文本中 或 计薪含元/天|元/时|元/月|周结|日结）：①"150元/天"被parse成150K→误触发高薪+10；②"7K/周结"的7K是周薪→误判低薪-20；③"急聘技术支持（兼职）9-13K"的9K→误判低薪-20。计薪信号同时扫职位名+薪资（"7k/周结"常写在职位名里）
   - **10K最低月薪门槛只卡全职**——主循环 LOW 检查对含"兼职"的岗位豁免（兼职薪资单位杂，由评分规则把关）
   - 追加垃圾兼职负向词：刷单/地推/传单/服务员/骑手/配送/主播/微商/打字员/读文/弹幕/店员/小时工/导购（每个-10）
   - ⚠️ `java` 仍是负向词(-10)（用户2026-07的调参），所以纯"兼职Java开发"=55 会被拦（但"兼职Java后端开发"有"后端"+15抵消=70 通过）。要全放开需把 java 移出负向词表

⚠️ 过滤顺序很重要：猎头过滤 → 实习过滤 → 薪资过滤 → 去重检查。实习过滤必须在薪资过滤之前执行，否则"7-10K（接受应届）"这类职位可能先被薪资过滤掉而漏掉实习标记。

## Search Keywords

完整搜索关键词列表（**以 v17 L714 的 KEYWORDS 为准**，共96词；此处只列置顶的兼职36词池，2026-08-30 扩容）：
```python
keywords = [
    # 兼职36词池（置顶，先于全职词消耗当日额度）
    '兼职开发', '兼职程序员', 'IT兼职', '远程兼职', '周末兼职', '兼职数据标注',
    '兼职Python', '兼职Java', '兼职前端', '兼职后端', '兼职测试', '兼职软件',
    '开发兼职', '程序兼职', '远程开发', '居家办公', '线上兼职', 'AI兼职',
    '兼职AI标注', '兼职爬虫', '兼职运维', '兼职小程序', '兼职讲师', '兼职技术支持',
    '兼职RPA', '兼职大模型', '兼职UI设计', '远程办公', '数据标注', '标注专员',
    'AI标注', '大模型标注', '语音标注', '文本标注', '兼职视频剪辑', '兼职助教',
    # 全职兜底池60词（数据/开发/Agent/AI/售前/测试/项目管理，详见 v17 L722-743）
]
```

⚠️ Boss直聘每个关键词约返回15-17个职位（首页上限），大量会被去重/过滤，实际每关键词新增投递仅1-3个。要达到120份/天需要80+关键词（v17 已扩到96词）。

## Database Schema

```sql
CREATE TABLE applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT,
    company TEXT,
    position TEXT,
    salary TEXT,
    apply_date TEXT,
    status TEXT DEFAULT 'applied',
    UNIQUE(job_id, company)
);
```

## Project Structure

```
bosszhipin-auto-apply/
├── SKILL.md                       # Hermes Skill definition（Quick Launch 5步）
├── README.md                      # 市场landing page文档
├── requirements.txt               # Python dependencies
├── references/                    # Session归档(17篇) + 技术参考
│   ├── session_20260728.md ... session_20260906.md
│   ├── vue_spa_click_technique.md # Vue SPA点击技术（核心坑）
│   ├── cdp_troubleshooting.md
│   └── PITFALL_INDEX.md
└── scripts/
    ├── boss_auto_apply_v17.py     # 主脚本（CDP+六层过滤+二次过滤+评分）
    ├── check_hard.py              # 登录硬验（四态verdict）
    ├── check_today.py             # 当日配额查询
    ├── boss_report.py             # 日报生成
    ├── chrome_cdp_starter.py      # 旧版启动器（已废弃，留档）
    └── run_boss_09xx.py           # 每日发车脚本模板（三层词池实例）
```

## CDP Control Flow (v17.1.0 — JS click for Vue SPA + detail-panel verify)

⚠️ **核心要点（v17.1.0 更正）**：**按钮/卡片点击必须优先用 JS `element.click()`**，CDP `Input.dispatchMouseEvent`（坐标点击）作为 fallback。Boss直聘 Vue 框架监听 `click` 事件，CDP 的 mousedown/mouseup 在原生层产生 click 但**不触发 Vue 的 `@click` 合成事件** → 详情面板不切换（stale panel）→ no_dialog（详见 pitfall #0l）。唯一仍需 CDP 坐标点击的是**输入框聚焦**（contenteditable/textarea 需要真实焦点才能 `Input.insertText`）。详见 `references/vue_spa_click_technique.md`。

1. 用 PowerShell `Start-Process` 启动chrome带 `--remote-debugging-port=9224`
2. 通过WebSocket连接CDP
3. 导航到Boss直聘搜索URL（用 `window.location.href=` 而非 `Page.navigate`）
4. 轮询等待 `.job-card-box` 渲染
5. 卡片级过滤（猎头img→猎头text→实习→薪资→去重→评分）
6. **JS `card.click()`**（`link.closest('.job-card-box').click()`）→ **验证详情面板职位名已切换**（`click_card_and_verify` + `expected_pos` 模糊匹配，重试3次）
7. **`read_detail_info()` 从详情面板读取真实公司名+职位名**（`.boss-info-attr` split `·` / `.job-detail-header .job-name`，见#0k）→ 用真实信息**二次过滤**猎头/黑名单/实习 → 用真实信息生成招呼语
8. **JS `.op-btn-chat.click()`** "立即沟通"（选择器策略，重试3次）
9. **轮询等弹窗 `.greet-boss-dialog`**（`wait_for_dialog`，0.5s×16=8s）→ 弹窗没出现→重新点卡片+重试1次
10. **JS `.sure-btn.click()`** "继续沟通" → 跳转 `/web/geek/chat`
11. **CDP坐标点击 `.chat-input`** 聚焦（输入框需真实焦点）→ `Input.insertText`（招呼语，用详情面板真实公司名）
12. **JS `button.btn-send.click()`** 发送
13. 验证 `.message-content` 数量 ≥ 1 → DB记录用真实公司名/职位名
14. `nav()` 回搜索页 + 轮询等卡片渲染，继续下一个

## Job Scoring System（岗位评分系统）— v3.0.0

基于关键词匹配+公司名+薪资范围的综合评分系统（0-100分），低于阈值(默认60)自动跳过：

| 维度 | 规则 | 分值 |
|------|------|------|
| 基础分 | 所有岗位默认 | 50 |
| 强正向词 | Java/Python/大数据/Agent/AI（只加一次） | +15 |
| 弱正向词 | 架构/资深/专家/高级/经理（每个匹配） | +5 |
| **兼职** | **职位名/薪资含"兼职"且带技术信号（v7.4.1：无条件+15会放垃圾兼职过线）** | **+15** |
| 负向词 | java/外包/驻场/派遣/实习/销售/运营/客服/刷单/地推/传单/服务员/骑手/配送/主播/微商/打字员/读文/弹幕/店员/小时工/导购/推广专员/地推专员/拉新/**司机/网约车/代驾/外卖/送餐/快递员/送酒/跑腿/闪送/众包/货运/搬运/装卸**（每个匹配-10；配送类全变体，0907+0911两轮补齐。⚠️**复发边界模式：知名公司加分×配送岗=恰好60过线**——美团"歪马送酒"50+10=60漏网案例，收工复查必扫） | -10 |
| 高薪 | ≥20K（⚠️ 元/天\\|元/时\\|元/月计薪的兼职岗**不参与**K薪资评分） | +10 |
| 中薪 | 15-20K（同上跳过） | +5 |
| 低薪 | <10K（同上跳过） | -20 |
| 知名公司 | 字节/阿里/平安/招银等（⚠️华为/第三方已移入黑名单，不投） | +10 |

灵感来源：czc-good-job(★44)规则评分 + boss-jobseeker(★15)AI评分。

## Personalized Greetings（个性化招呼语）— v3.0.0

根据职位名+公司名自动生成打招呼内容，非固定模板。3种模板随机选择，自动提取技术关键词(Java/Python/大数据/Agent等)。

灵感来源：即投/jitou(★164) AI招呼语 + boss-auto-job(★19)个性化招呼。

## Anti-Detection

- **随机延迟**：`human_like_delay(base, jitter)` 模拟人类操作间隔（v3.0.0新增）
- 使用本地Chrome（非数据中心IP），避免触发安全验证
- 通过CDP直接控制，非模拟点击
- 使用原始Chrome配置文件，保持登录状态和浏览器指纹

## Enhanced Report（增强版日报）— v3.0.0

`boss_report.py` 现支持：
- 薪资分布直方图（█ blocks）
- 评分排序（🔴<60 / 🟡60-80 / 🟢80+）
- 高频公司 TOP10
- 14天趋势图
- `--json` 参数输出JSON格式

## Pitfalls & Lessons Learned

### 0. DOM Parsing Bug — Headhunter Filter Completely Broken (Fixed in v8)
- **现象**: 原脚本只解析 `a[href*="/job_detail/"]` 的 innerText，只拿到职位标题，公司名和薪资全空
- **后果**: 猎头过滤、薪资过滤、黑名单过滤全部失效。86个猎头职位被投递才被用户发现
- **解决**: 重写为 `.job-card-box` 卡片级解析，正确提取 `.job-name`、`.job-salary`、`.boss-name`
- **猎头双重过滤**: 1) img标记 `img.job-tag-icon[alt="猎头"]` 2) 文本匹配
- **关键**: 永远不要假设 `<a>` innerText 包含所有数据，先检查实际DOM结构

### 0b. FONT_MAP Corruption During Patch
- **现象**: PowerShell编辑时FONT_MAP Unicode字符被损坏（如 `` 变成 ``）
- **后果**: 薪资解码失败，所有薪资显示为原始编码（如 `-K`）
- **解决**: 每次编辑后验证FONT_MAP字符正确；用Python pathlib而非PowerShell `-c` 编辑
- **正确映射**: `{'': '0', '': '1', '': '2', '': '3', '': '4', '': '5', '': '6', '': '7', '': '8', '': '9'}`

### 0c. external_dir Scripts Can't Be Patched via skill_manage
- **现象**: `skill_manage(action='patch', file_path='scripts/...')` returns "File not found" for skills in external_dirs (e.g. `D:\GitHub\hermescn\skills\...`)
- **原因**: skill_manage only manages files under the active profile's skills dir, not external_dirs
- **解决**: 用 Python pathlib 直接修改文件，或用 write_file 直接覆盖（write_file不受此限制）
- **关键**: PowerShell `-c` 模式处理中文字符串会丢失引号和反斜杠。**必须**写独立.py文件执行

### 0d. DB Schema Migration — Old Tables Missing score/greeting Columns (Fixed in v3.0.0)
- **现象**: `sqlite3.OperationalError: table applications has no column named score`
- **原因**: v2.x创建的DB只有7列(id/job_id/company/position/salary/apply_date/status)，v3.0.0新增了score和greeting
- **解决**: `init_db()` 自动检测并 `ALTER TABLE ADD COLUMN`：
  ```python
  c.execute("PRAGMA table_info(applications)")
  cols = [row[1] for row in c.fetchall()]
  if 'score' not in cols: c.execute("ALTER TABLE applications ADD COLUMN score INTEGER DEFAULT 0")
  if 'greeting' not in cols: c.execute("ALTER TABLE applications ADD COLUMN greeting TEXT")
  ```
- **教训**: 每次给DB加字段，都必须在 `init_db()` 里加迁移逻辑，不能只改 CREATE TABLE

### 0h. ⚠️ Greeting Cross-Fire Bug — Wrong Company Name in Greeting (Fixed in v5.0.0)

- **现象**: HR收到招呼语里公司名是错的——比如中科软的HR收到"您好，我对深圳冠隆通的Java技术开发岗位很感兴趣"
- **根因**: v11用 `a[{job['idx']}].click()` 按索引点击卡片。但每投完一个会 `nav(url)` 重新导航回搜索页，页面重新渲染后**卡片顺序变了**，旧索引指向了错误的卡片
- **修复1**: 卡片点击改为 `document.querySelector('a[href*="/job_detail/{jobId}"]')` 用jobId精确定位，与顺序无关
- **修复2**: 进聊天页后、发送前，读取聊天页当前职位名与预期比对，不匹配则 SKIP 不发送（兜底防线）
- **教训**: ① SPA页面重新导航后DOM顺序不可信，永远用唯一ID定位元素 ② 发送消息前必须验证当前上下文是否正确，不能假设点击成功=目标正确

### 0k. ⚠️ 列表卡片公司名不可信 → 招呼语张冠李戴 (Fixed v17.0.0)

**与 #0h 是不同的根因**。#0h 是"点错卡片"（索引定位问题，已用jobId修复）；#0k 是"点对了卡片，但卡片上的公司名本身就是错的"。

- **现象**: 用户反馈"有的打招呼公司名称都错了，命名是A公司，打招呼说是B公司的职位"。DB里公司名对得上，但HR端收到的招呼语里公司名是别的公司。
- **根因**: 列表页卡片选择器 `.company-name a, .boss-name` 不可靠：
  - `.boss-name` 取到的是 **HR/招聘者姓名**，不是公司名
  - 猎头发布的卡片上 `.company-name` 取到的是**猎头中介公司名**（如"科锐国际"），不是真实雇主
  - 招呼语是在**点击卡片前**用卡片上的公司名生成的 → 张冠李戴
- **修复（v17 `read_detail_info()`）**:
  1. 点击卡片后，从**详情面板**读取真实公司名+职位名（**2026-08实测正确的选择器**）：
     - 公司名：`.boss-info-attr` → `textContent.split('·')[0].trim()`（格式是"公司名 · 部门/Title"）
     - 职位名：`.job-detail-header .job-name`（或 `.job-detail-info .job-name`）
     - ⚠️ **错误选择器（实测全部无效，别再用）**：`.job-detail-inner .company-info a` / `.company-info .name a` / `.info-company .name a` / `.job-detail .company-name` — 这些在当前DOM结构中不存在。`.job-detail-body .name` 是 **Boss姓名**（如"刘先生"），不是职位名！
  2. 用真实信息**重新生成招呼语**，而非用卡片名
  3. DB记录也改用真实公司名/职位名
  4. **详情面板二次过滤**：用真实信息再查一次 `is_headhunter` / `is_internship`，兜底拦截卡片名漏过的
- **教训**: **Boss直聘列表页卡片信息不可信，尤其是猎头发布的职位**。任何面向HR/招聘者的内容（招呼语、DB记录）都必须在**详情面板**确认后再使用，不能信任卡片级解析。DOM选择器必须实测验证——我第一版写的6个选择器全部不匹配，浪费了整个调试周期。

### 0m. ⚠️ CDP本机Chrome也会触发安全验证 — Cards: 0 级联失败 (2026-08-07)

**此前认为安全验证只有 Browserbase 数据中心IP触发。2026-08-07 实战证明 CDP 本机Chrome同样会触发。**

- **现象**: v17脚本(MAX_APPLY=100)跑第一个关键词(Java程序员)时，投递第12-15张卡片连续 `stale panel` → `no_dialog` → `no_redirect`，之后**所有40+后续关键词全部 Cards: 0**
- **根因**: Boss重定向到 `https://www.zhipin.com/web/passport/zp/verify.html?callbackUrl=...`。页面显示"您的账号可能存在异常访问行为，完成验证后即可正常使用"。页面被验证页接管后，搜索页完全不渲染=Cards: 0
- **触发条件推测**: ① MAX_APPLY=100太激进(skill自己的anti_ban_rules建议≤25/天) ② 40+关键词连续搜索无停顿触发频率检测 ③ stale panel重试产生大量快速点击被风控标记
- **验证类型会变**: 07-28是图片选择网格("请选中下图中所有的"), 08-07是按钮验证("点击按钮进行验证")。检测应基于URL路径 `/passport/zp/verify` 而非页面文字
- **脚本缺陷**: ①无pre-flight检查(启动时不检查是否已在验证页) ②无mid-run检测(Cards:0时不检查URL直接跳到下个关键词) ③MAX_APPLY硬编码100与anti_ban_rules矛盾
- **诊断步骤**: 见 Quick Launch Step 4 的CDP URL检查命令
- **预防**: 关键词间隔10-30秒, 每20-30份投递暂停5-10分钟
- **2026-08-27 更正**: 本机CDP+真实User Data+v17直发下，日配额实测≈120份/天（`MAX_APPLY=120`, v17 L749）。配额耗尽的表现是**连续 no_dialog**（见 #0q 分诊表），不是安全验证，别误判成风控。
- **教训**: ① `Cards: 0` 连续出现=立即检查URL，不是"这个关键词没结果" ② 本机Chrome≠免疫验证，操作频率过高照样触发 ③ 处置见 pitfall #0q 熔断分诊表

### 0n. ⚠️ 详情面板二次过滤遗漏黑名单 — 新增过滤函数未镜像 (Fixed 2026-08-09)

- **现象**: 用户要求不投华为/第三方。`is_blacklisted()` 加了华为/第三方，卡片级过滤生效。但 `apply_one_job()` 的详情面板二次过滤**只调了 `is_headhunter` + `is_internship`，没调 `is_blacklisted`**。卡片名不含"华为"但详情面板真实公司名是"华为"的职位会漏过二次过滤被投递。
- **根因**: v17引入详情面板二次过滤时（pitfall #0k修复），只镜像了当时存在的过滤函数（猎头/实习）。后续新增 `is_blacklisted` 黑名单规则时，只改了主循环 L743，没同步到 `apply_one_job()` L549。**这是"新增过滤函数"时最容易漏的同步点**。
- **修复**: `apply_one_job()` 详情面板二次过滤补上 `is_blacklisted(real_company)` 检查，返回 `blacklisted_detail`。
- **教训**（适用所有卡片/详情双层过滤架构）: **每新增一个主过滤函数，必须同时加到详情面板二次过滤**。否则卡片名不可信时会漏。二次过滤应镜像主过滤的全部函数集，不能只查一部分。检查清单：主循环 `is_blacklisted → is_headhunter → is_internship` 对应 `apply_one_job` 里的 `is_headhunter → is_blacklisted → is_internship`，数量和函数必须一致。

### 0r. ⚠️ 拦截计数长期=0 ≠ 过滤器正常 —— 零值哨兵必须跑探针 (2026-09-15~16 实录)

- **现象**: 0915 城市过滤上线当天 CITY=0，看似"深圳词池本来就没外地岗"。实际是 Boss 改版 `.job-area` 全空 → `if not area: return False` 短路全放行，**过滤器瞎了但在正常报数**。0916 收工复查发现 ~18 条外地岗已投出才暴露，探针实锤 15/15 卡片 area 为空。
- **根因**: 过滤器的"没拦到"有两种——真没有（正常）和看不见（失效）。DB 去重后外地岗换着关键词反复出现是常态，**任何一个拦截维度连续多天计数=0 都应起疑**。
- **规则**: ① 每日收工 Step 5 看过滤统计时，CITY/INTERN/HH 任一维度连续 2 天 =0 → 先跑探针（真实搜索页 dump 卡片，验证选择器/字段非空）再下结论。② Boss 改版热点区优先查：`.company-location` / `.job-area` / `.job-card-box` / 详情 `.tag-list`。③ 零值 + 收工泄漏扫描双确认才算防线在位。
- **教训**: "计数为 0"是过滤器失效最隐蔽的表现形态——它不像报错那样醒目，只在收工扫描泄漏时才可能暴露。**收工泄漏扫描（Step 5 第2/3条）是唯一兜底，一天都不能省。**

### 0q. ⚠️ 熔断分诊 — no_dialog vs CDP挂 vs 掉登录（2026-08-27 实战总结）

长时间跑（100+份）中途异常时，先分诊再行动，别盲目重试：

| 信号 | 根因 | 处置 |
|------|------|------|
| 连续5次 `no_dialog`（弹窗不出现，页面/卡片渲染正常） | 当日沟通配额耗尽（实测≈120/天） | **收工**。重试无用，等次日配额重置 |
| 连续5次 `[CDP gone]` / `ConnectionAbortedError` | 9224 端口挂了（Chrome被杀/崩） | 全杀Chrome → Chrome Launch 重启 → check_hard.py 重验 → 续跑（DB去重会跳过已投的） |
| QR码 + 无头像 | 真掉登录 | 用户手动扫码 |
| URL回 `/web/geek/jobs` + 头像在 | 假跳转，正常态 | 不用管，继续跑 |

- **教训**: no_dialog 不再只意味着 stale panel——跑满100+后第一嫌疑是配额耗尽。分诊表救命：配额耗尽后反复重启硬试只会触发风控。

### 0l. ⚠️ 真正的 no_dialog 根因 — CDP坐标点击不触发Vue @click（Fixed v17.1.0）

**这是 pitfall #0i 的修正**。#0i 把 no_dialog 归因为"视口太窄"，但 2026-08-06 实战发现即使 `scrollIntoView` 让按钮进入视口后，**所有 job 仍然 no_dialog / stale panel**。真正根因是点击方式。

- **现象**: v17 初版用 CDP `Input.dispatchMouseEvent` 点击卡片，`read_detail_info` 全部返回 None（面板未切换），3个验证job有2个显示 stale panel（面板停在job#1）。投递阶段所有 job `no_dialog`。
- **诊断**: 用 JS `card.click()` 替代 CDP 坐标点击 → 面板**立即正确切换**到目标job。3/3 验证 MATCH。
- **根因**: Boss直聘 Vue 框架用事件委托监听 `@click`。CDP 的 `Input.dispatchMouseEvent` 在原生DOM层产生 `mousedown`/`mouseup`/`click`，但 Vue 的合成事件系统不捕获它（或冒泡路径在虚拟DOM层被拦截）。`element.click()` 直接在目标元素触发标准 click 事件，能正确冒泡到 Vue 监听器。
- **修复（v17.1.0）**: 卡片/立即沟通/继续沟通/发送**全部改用 JS `element.click()`**，CDP坐标点击仅作 fallback：
  ```python
  # 卡片：JS click 触发 Vue 事件
  cdp.eval("""(function(){
      var link = document.querySelector('a[href*="/job_detail/JOBID"]');
      var card = link.closest('.job-card-box');
      card.click();  // ← 关键：JS click，不是CDP坐标
  })()""")
  ```
- **验证**: v17.1.0 首次运行 7/7 投递成功，全部 `sent(msgs=5,v=1)`。此前 v16 CDP坐标点击 73/73 是因为...（注：v16成功率高的原因待查，可能当时DOM结构/事件绑定不同，或 v16 的点击坐标恰好命中了卡片内的链接元素触发了导航而非面板切换）
- **教训**: ① **Vue/React SPA 的按钮/卡片点击，优先用 `element.click()`** ② CDP坐标点击对 SPA 不可靠——可能对某些元素有效（如原生按钮）但对框架绑定的事件无效 ③ 详见 `references/vue_spa_click_technique.md`

### 0i. ⚠️ ROOT CAUSE — Viewport Too Narrow, Button Outside Visible Area (Fixed v15.0.0)

**这是"假投递"问题的真正根因！** 之前 pitfall #0e / session_20260802b 归因于"JS click不触发Vue/React事件"，但**真正原因是视口太窄**：

- **现象**: 点击"立即沟通"按钮后无弹窗、无跳转。CDP坐标点击 / JS click / computer_use 全部无效
- **根因**: Chrome窗口因DPI缩放只有 **620px宽**（`window.innerWidth=620`），但"立即沟通"按钮在 **x=1076**（`getBoundingClientRect().x`）。按钮在视口外！`document.elementFromPoint(1076, 248)` 返回 null
- **CDP坐标点击的原理**: `Input.dispatchMouseEvent` 的 x,y 是**相对视口**的坐标。按钮在视口外=点击落在空白处
- **修复**: 点击前先 `el.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'})` 让按钮进入可视区域
- **验证**: v15脚本 `boss_auto_apply_v15.py` 5/5 投递成功，全部 verified=1（消息数=4，确认发出）
- **教训**: ① `getBoundingClientRect().x` 可以大于 `window.innerWidth` = 元素在视口外 ② `document.elementFromPoint(cx, cy)` 返回 null = 按钮不在视口内 ③ **点击前永远用 scrollIntoView** ④ Playwright connect_over_cdp 在Boss直聘SPA上频繁 `execution context destroyed`，不如CDP websocket稳定

### 0j. ⚠️ no_dialog Root Cause — Stale Detail Panel (Fixed v16.0.0)

**v15跑42关键词只有4/52投递成功（7.6%），48个 no_dialog 失败。**

- **现象**: 点击"立即沟通"按钮后 `.greet-boss-dialog` 弹窗不出现。日志特征：`[❌card][立即沟通@(1430,248)] ❌ no_dialog`——注意 `[❌card]` 说明卡片点击失败但脚本继续执行了
- **根因**: 点击卡片后**右侧详情面板没有刷新到当前职位**（Boss SPA右侧面板是懒加载的）。立即沟通按钮的坐标 `get_box()` 返回的是**上一个职位的残留按钮**（stale panel）。点击一个属于别的职位的按钮，Boss端当然不会弹沟通弹窗
- **v15的单次弹窗检查**: `wait 3s → 单次检查 .greet-boss-dialog → 没有就 no_dialog`。3秒可能不够，而且即使等更久也不会弹（因为按钮属于别的职位）
- **v16修复（3层防线）**:
  1. **`click_card_and_verify(max_retries=3)`**: 点击卡片后验证 `.op-btn-chat:not(.is-disabled)` 存在且 `offsetParent !== null`（按钮在DOM中且可见）。不通过则重试3次
  2. **`wait_for_dialog(timeout=8)`**: 轮询弹窗 0.5s×16=8s，不再单次检查。处理弹窗延迟加载
  3. **no_dialog→retry**: 弹窗没出现→重新点卡片+重新点沟通+再等6s。处理 stale panel 边缘情况
- **教训**: ① SPA右侧面板的DOM不会自动随卡片点击刷新，必须**验证面板已更新** ② `[❌card]` 但继续执行=v15的静默失败，应该abort当前job而非继续 ③ 弹窗检测必须轮询，单次检查+固定sleep不可靠 ④ `get_box()` 返回坐标不意味着按钮属于当前职位——要结合上下文验证

### 0e. ⚠️ CRITICAL — Fake Apply Bug: Greetings Never Sent (Fixed in v4.0.0)

这是本skill历史上最严重的bug。旧版（v3及之前）数据库记录了"已投递"但**Boss端实际从未发送过自定义招呼语**。

- **现象**: 日志显示 `[typed] [nosend]` 或 `[no_input] [nosend]`，但脚本仍 `applied += 1` 并写入DB
- **根因**: 点击 `.op-btn-chat`（立即沟通）后，Boss直聘会：
  1. **自动发送默认招呼语**"您好，可以聊聊吗？"
  2. 弹出 `.greet-boss-dialog` 对话框，含"留在此页"和"继续沟通"两个按钮
  3. **必须点击 `.sure-btn`（继续沟通）才会跳转到 `/web/geek/chat` 聊天页**
- **旧脚本做了什么**: 没点"继续沟通" → 页面还在搜索页 → 把招呼语输入到了**搜索框**（429px宽，匹配了`width>200`条件）→ 找不到发送按钮 → `[nosend]` → 假投递
- **修复（v4.0.0正确流程）**:
  ```
  点 .op-btn-chat (跳过 is-disabled)
    → 等弹窗 .greet-boss-dialog (默认招呼语已自动发)
    → 点 .sure-btn "继续沟通" → 跳转 /web/geek/chat
    → 输入 .chat-input[contenteditable=true]
    → 点 button.btn-send
    → nav() 回搜索页 + 轮询等卡片
  ```
- **验证方法**: 在聊天页执行 `document.querySelectorAll('.message-content')` 检查最新消息是否包含自定义招呼语文本
- **教训**: ① 永远验证消息是否真正发送（读DOM确认），不要假设click成功=发送成功 ② 当输入框选择器可能匹配到多个元素时（搜索框vs聊天框），必须先确认当前在正确页面 ③ "继续沟通"按钮的选择器是 `.sure-btn`，不是靠文本匹配
- **2026-08-02补充（已被0i推翻）**: 之前认为"JS click不触发Vue/React事件"是根因，推荐Playwright。**这是错误诊断**。2026-08-03 session_20260803.md 已确认真正根因是**视口太窄**（DPI缩放导致按钮在视口外），与JS click vs Playwright无关。正确修复见 pitfall #0i。

### 0f. JS Regex Over-Escaping in Python Triple-Quoted CDP Strings

- **现象**: `get_jobs_from_page()` 返回空数组，但 `document.querySelectorAll('.job-card-box').length` 明明返回15
- **根因**: JS正则 `link.href.match(/job_detail\\\\/([^\\\\?\\\\.]+)/)` 在Python三引号字符串中被过度转义。Python `\\\\` → JS `\\` → 正则引擎看到 `\` 后跟 `/`，在某些上下文变成非法token
- **CDP错误**: `SyntaxError: Unexpected token '^'`（整个JS evaluate静默失败返回None）
- **修复**: 在Python三引号字符串里写JS正则，反斜杠只需**单层**: `/job_detail\/([^\?\.]+)/`
- **教训**: CDP的 `Runtime.evaluate` 返回None不一定是页面没元素——可能是**JS语法错误**。调试时务必看raw response的 `exceptionDetails`，不要只看value是否为null

### 0g. Page.navigate vs window.location.href for SPA Navigation

- **现象**: 用 `CDP.send("Page.navigate", {"url": url})` 导航后，`document.querySelectorAll('.job-card-box')` 返回0，但用独立诊断脚本（同样的WS连接）却能拿到15张卡片
- **根因**: `Page.navigate` 会创建新的执行上下文，可能丢失之前的frame绑定；且从聊天页（`/web/geek/chat`）用Page.navigate跳回搜索页时SPA路由切换有延迟
- **修复**: 改用 `cdp.eval(f"window.location.href = '{url}'")` —— 同一执行上下文内的SPA路由跳转，更可靠
- **教训**: CDP `Page.navigate` 和 `window.location.href` 不等价。对于SPA应用，优先用后者；导航后必须**轮询等待**关键DOM元素出现，不要固定sleep

### 1. CDP Connection Instability
- **现象**: WebSocket连接中途断开，报错 `ConnectionAbortedError: [WinError 10053]`
- **原因**: Chrome进程被系统杀掉或CDP端口被占用
- **解决**: 脚本中实现自动重连机制（CDP类封装，3次重试）

### 2. "nobtn" Problem — 详情页找不到投递按钮
- **现象**: 大部分职位进入详情页后找不到"立即沟通"按钮
- **实测数据**: 每个关键词约17个职位，仅第1个能找到按钮（约6%成功率），其余93%返回nobtn
- **原因**: 
  - Boss直聘SPA动态渲染，按钮延迟加载
  - 需要滚动页面才能触发按钮渲染
  - 部分职位已下线或需要特定条件
  - CDP的 history.back() 后页面可能未完全恢复列表状态
- **未解决**: 当前脚本每个关键词只能投递1-2个。改进方向:
  - 进入详情页后先 window.scrollBy(0, 300) 再找按钮
  - 增加等待时间（3到5秒）
  - 用 Page.navigate 直接打开详情页URL而非 a.click() + history.back()
  - 考虑用列表页卡片内的快捷沟通按钮（部分卡片在列表页就有）

### 3. 原始配置文件无法开启CDP
- **现象**: `chrome_cdp_starter.py` 超时60s后报 "Failed"，CDP端口9223不开放
- **原因**: `chrome_cdp_starter.py` 的 `subprocess.Popen` 启动Chrome后端口检测逻辑有问题
- **解决（v15验证通过）**: 放弃 `chrome_cdp_starter.py`，改用 PowerShell `Start-Process` 启动Chrome：
  ```powershell
  Start-Process -FilePath "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList @(
      "--remote-debugging-port=9223", "--remote-allow-origins=*",
      "--user-data-dir=C:\Users\yuewe\AppData\Local\Google\Chrome\User Data",
      "--profile-directory=Default", "--no-first-run", "--no-default-browser-check"
  )
  ```
  然后用 `Invoke-WebRequest http://127.0.0.1:9223/json/version` 确认CDP就绪

### 5. Publishing to SkillHub — Don't Ship .db Files

- **现象**: SkillHub 提交失败 "Failed to fetch" 或数据库文件被拒绝
- **原因**: 市场不接受 `.db`/SQLite 二进制文件
- **解决**:
  - `.gitignore` 中排除 `*.db`
  - `init_db()` 函数检测DB不存在时自动创建空表（无需seed文件）
  - `data/` 目录只放 `.gitkeep`
- **发布前清理脚本版本**: 删除 `boss_auto_apply_cdp_v2.py` ~ `v6.py`，只保留一个 `boss_auto_apply_cdp.py`

### 6. Font Encoding Mapping
- 确认映射：`=0, =1, =2, =3, =4, =5, =6, =7, =8, =9`
- 薪资显示为 `-K` → 解码为 `17-24K`

### 7. Background Process Eats Backslashes in Paths
- **现象**: `terminal(background=true)` 启动的后台进程报 `command not found`，Python路径变成 `C:UsersyueweAppData...`（反斜杠全消失）
- **原因**: Hermes后台进程通过bash/WSL执行，Windows反斜杠路径被当转义符吞掉
- **解决**: 不要用 `background=true` 跑Windows路径的Python脚本。改用:
  - `cmd.exe /c "C:\path\python.exe script.py"` （前台cmd包裹）
  - 或 `Start-Process -FilePath "python.exe" -ArgumentList "script.py" -NoNewWindow`
- **memory已记录**: terminal(background=true)走WSL/bash非原生Windows
- **2026-08-07 更新**: 实测 `terminal(background=true, command='D:\anaconda3\python.exe "D:\GitHub\...\boss_auto_apply_v17.py"')` 直接成功，**路径没有丢反斜杠**。可能Hermes版本更新后改善了路径处理。如果再次遇到吞反斜杠问题再用cmd.exe包裹。

## References

- `references/cdp_troubleshooting.md` — CDP连接问题排查
- `references/session_20260728.md` — Session 1: v1-v7 iterations, initial findings
- `references/session_20260729.md` — Session 2: internship filter, PowerShell encoding fixes, filter ordering
- `references/session_20260729b.md` — Session 3: keywords expansion, nobtn real data, bg process backslash bug, 60份/天 limit
- `references/session_20260730.md` — Session 4: DOM parsing fix (headhunter filter broken), keyword expansion (Agent/后台工程师), audit results
- `references/session_20260730b.md` — Session 5: v3.0.0 scoring system, personalized greetings, competitive research (6 GitHub repos), DB migration pitfall, 5-application test results
- `references/session_20260731.md` — Session 6: v4.0.0 fake-apply bug fix (the critical one), JS regex over-escaping, Page.navigate vs location.href, 65 successful applies
- `references/session_20260802.md` — Session 7: detail-page parsing strategy (search page salary is font-encoded, detail page is normal), two-step method verified with 7 successful applies
- `references/session_20260802b.md` — Session 8: the fake-25 catastrophe — JS `.click()` on SPA buttons doesn't trigger Vue/React events; Playwright `.click()` is the fix; always verify actual effect by reading chat list DOM
- `references/session_20260803.md` — Session 9: **真正的根因** — 视口太窄(DPI缩放620px，按钮在x=1076视口外)。scrollIntoView修复。v15脚本5/5验证通过。Playwright connect_over_cdp在SPA上execution context destroyed
- `references/session_20260804.md` — Session 10: **no_dialog根因** — v15的stale detail panel bug。点击卡片后右侧面板未刷新=立即沟通按钮属于上一个职位=弹窗不弹。v16修复：click_card_and_verify验证面板+wait_for_dialog轮询8s+no_dialog重试。MAX_APPLY=100。投递成功率从7.6%(4/52)提升。
- `references/session_20260903.md` — Session 11: **满额基线日** — 120/120 verified 实锤配额线；DUP=451/22% 词池饱和信号；长任务必 background+notify；check_hard 头像优先QR。
- `references/session_20260904.md` — Session 12: **补跑法验证** — 110+10=120。import v17 + monkey-patch KEYWORDS/MAX_APPLY 模板；负向词"推广专员"。
- `references/session_20260905.md` — Session 13: **新词优先发车 + 熔断误触发修复** — 三层词池（昨日fill词+30新词+主池垫底）打满119；`*_detail`二次过滤拦截误计入连败致熔断提前触发，已修为只计真实失败。
- `references/session_20260906.md` — Session 14: **三层池续跑满额日** — 0903-0906连续4天满额；产出分析：AI+垂直行业词最强、大数据栈兼职词（Flink/Spark兼职类）零产出是死词。
- `references/session_20260907.md` — Session 15: **司机类负向词 + v7.6.0 发布日** — 119/120 五连满；兼职死词结论修正（大数据栈死、移动端/通用语言活）；AI训练师一词贡献~10份；发布包 dist/v7.6.0.zip。
- `references/session_20260908.md` — Session 16: **六连满（120/120 verified）** — 新词产出：AI游戏/AIGC短剧/推理部署Infra/具身智能回暖最猛；死词：单独RAG/NLP/LangChain词（岗挂在AI Agent系词下）、前端系兼职(Go/Vue/React全DUP)、AI保险=纯销售；兼职嵌入式×3真实存在。
- `references/session_20260909.md` — Session 17: **七连满（118/120，尾段配额熔断）** — check_hard 在 job_detail 残留页假报 LOGGED_OUT（须先导航回搜索页再验，nav_recheck_0909.py）；司机/外卖/骑手类零泄漏；AI咨询=弱词（销售渗透）弃用；AI客服/企业知识库产出真实AI岗。
- `references/session_20260910.md` — Session 18: **八连满（120/120，FAIL=0）** — 隔夜掉登录标准处置（Chrome开在登录页+wait_login_0910.py后台等码，扫码后自动通知发车）；AI绘画×15爆产最强新词；裸售前词死（只有AI售前工程师活）；AI法务带纯法务岗弃用；check_hard 补 /web/user/ 登录页判定。
- `references/session_20260911.md` — Session 19: **九连满 + v7.8.0 配送变体修复** — 美团"歪马送酒"50+10知名公司=60漏网（与0907网约车司机同构：知名公司加分×配送类岗=复发边界模式）；负向词追加 送酒/跑腿/闪送/众包/货运/搬运/装卸，回放测试6/6；AI剪辑/动画×5用户赛道词产出。
- `references/session_20260912.md` — Session 20: **十连满（118/118）** — v7.8.0全变体零泄漏；AIGC营销×6/AI测试×5活词；AI仿真人剧制片=用户短剧赛道命中；死词：语音TTS系/翻译系/世界模型/指令工程师/AI面试（词义陷阱：匹配"线上面试"流程注记）。
- `references/session_20260913.md` — Session 21: **十一连满 + 短剧赛道丰收日** — 短剧×31/编导×13/编剧×8=43%产出；Agent平台实名词第三方×8/Dify×4/工作流×7全开花；新词层DUP仅41=蓝海；死词：硬科技垂直（半导体/光伏/低空/无人机/GPU/CUDA）+AI医药系+n8n。
- `references/session_20260914.md` — Session 22: **十二连满 + 实习零泄漏确认 + 防损负向词** — 用户重申实习不投：全库13条漏网全在7/28-8/8（词表补全前），8/20后26天零泄漏；美团"防损员"60漏网=美团光环×低质岗第3次同构；AI美术×15/Midjourney×7/即梦×6/可灵×5工具实名词爆产。
- `references/session_20260915.md` — Session 23: **城市过滤上线日（80/120 首次不满）** — 只投深圳上线；三层叠加导致词池耗尽；⚠️当天过滤器即失效（.job-area 改版全空），0916 才发现修复；AI美术/AI生图/ComfyUI 爆产；AI+教育内容词全死。
- `references/session_20260916.md` — Session 24: **城市过滤修复日（v7.9.0，120/120 满额恢复）** — 三处失效修复（卡片area fallback / 详情city二次过滤镜像 / 职位名城市名单兜底）；test_nonlocal 14/14；8天回炉法验证有效；AI剪辑/绘画系新词爆产。
- `references/session_20260919.md` — Session 27: **周六批次（116/120 尾段熔断，十六连满）** — 漫剧 ×9 首爆（贴实岗名原则验证）；10天回炉偏冷（AI美术/ComfyUI/AI游戏 0 产——爆产词冷却期 >10 天）；死词：机器视觉/视觉算法（HH浓度高）、亚马逊运营/TikTok运营（LOW拦）、竖屏短剧/微短剧（细分定语无独立岗）；check_hard 假 UNCERTAIN 新变体=推荐页残留。
- `references/session_20260918.md` — Session 26: **十五连满（120/120 FAIL=0，三重泄漏 0）** — 投放方向判死（实名词投放优化/媒介采购/广告优化师也 0 产）；造词法教训（生造细分词 14 个全 0，新词必须贴近已有岗名：AI视觉/视频生成/AI短视频）；跨境深化有效（Shopify×2）。
- `references/session_20260917.md` — Session 25: **城市过滤首日完整运行（119/120 尾段熔断，十四连满）** — CITY=88 真实拦截量级确认+0泄漏；"北京字节跳动"=公司主体名非岗位城市，正确放行验证按地点判定设计；AI视觉×11首爆/跨境×4/工作流×3；死词：调色/达芬奇/千川/巨量/信息流/投流（裸流量词岗挂在投放优化/媒介名下）。
- `references/vue_spa_click_technique.md` — **Vue/React SPA按钮点击技术**：CDP坐标点击(mousedown/mouseup)不触发框架@click事件→stale panel/no_dialog。必须用JS `element.click()`。含Boss直聘详情面板DOM选择器(2026-08实测)和通用规则。

## Version History

- v7.10.2 (2026-09-20) — **HR回馈统计实测上线**：① reply_stats.py 按实测 DOM 全面重写（原候选选择器全空）：`.user-list` 虚拟滚动容器（滚动 `.user-list-content` 多轮收集），公司名=`.name-box` 第2个span，未读=`.notice-badge`。② 首跑修复 2 bug：归一化空名互相包含→DB×148 假命中（len>=2 门卫）；系统消息（已发送给Boss/您正在与Boss等）误算回馈（is_system 过滤）。③ 首跑基线：793 会话/168 家真实回馈/425 行 replied/累计回馈率 9.4%。**高频回馈≠高意向**——字节×81/Anker×16 多为模板婉拒，要简历/约面试才是真线素。④ 探针脚本 ×3 留档（probe_chat_dom/items/html_0920.py）。⑤ 0920 发车脚本备妥（漫剧系 NEW 层+0908 爆产系 11 天冷却复活），session_20260919.md 补下午批次归档。

- v7.10.1 (2026-09-19) — **0919归档（周六批次，116/120 尾段熔断=十六连满）**：① 漫剧 ×9 首爆——0918"贴近实岗名"原则的正面验证；AIGC设计 ×4、TikTok ×2。② 10天回炉偏冷：AI美术/ComfyUI/AI游戏 0 产（0908 爆产词 11 天未回血）——**爆产词冷却期 >10 天**，下次回炉 14 天+。③ 死词追加：机器视觉/视觉算法（岗挂算法工程师名下+HH浓度高）、亚马逊运营/TikTok运营（运营岗薪资 LOW 拦）、竖屏短剧/微短剧（细分定语无独立岗）。④ check_hard 假 UNCERTAIN 新变体：推荐页 `/web/geek/job-recommend` 残留 tab（同 0909 job_detail 坑），nav_recheck 导航回搜索页即恢复。⑤ 归档 session_20260919.md。

- v7.10.0 (2026-09-19) — **双画像投递偏好 + HR回馈统计**：① 画像A（中老年程序员/主画像）：资深/高级/专家/架构师等高龄友好搜索词进NEW层，评分层资深词+5叠加。② 画像B（程序员周边职业/副画像，用户点名：电脑/打印机维修、电脑销售/组装、CNC软件操作）：`PERIPHERAL_KEYWORDS` +15（词表收紧为强信号名词，泛词"维修/组装"会误放汽车/家电维修——回放测试实锤后修正）；IT硬件销售豁免"销售"负向；10K薪资地板豁免（维修CNC岗普遍5-9K）。③ HR回馈统计：`reply_stats.py`（CDP读聊天列表→最后消息非我方招呼语=HR有回馈→DB status applied→replied）+ `reply_report.py`（回馈率/按日/公司TOP报表）。`test_peripheral_0919.py` 20/20（含防误放+防回归）。收工Step 5 新增第6条。④ ⚠️ 聊天页DOM选择器未经真实页面实测（0919并行投递占用Chrome），首跑前必 probe。

- v7.9.2 (2026-09-18) — **0918归档 + 投放方向判死 + 造词法教训**

- v7.9.1 (2026-09-17)

- v7.9.0 (2026-09-16) — **城市过滤三处失效修复 + 满额恢复**：① Boss改版 `.job-area` 全空（位置迁 `.company-location`），卡片解析加 fallback——0915 上线的 `is_non_local` 当天即瞎，0916 探针实锤后修复。② 详情面板二次过滤补 `is_non_local` 镜像（#0n 同构第 3 次复发）：`read_detail_info` 新增读 city（tag-list 城市链接），`apply_one_job` 加 `nonlocal_detail` 拦截。③ `is_non_local` 重写：职位名优先（已知~50城名单，含"深圳"放行；远程词放行；【双休】【五险】非城市不误杀），area 空不再短路。`test_nonlocal_0916.py` 14/14 + 端到端探针验证。④ 0915 归档补档（80/120：城市过滤+主池饱和+词池耗尽三层叠加）。⑤ 归档 session_20260916.md（120/120 FAIL=0；8天回炉法验证有效）。

- v7.8.3 (2026-09-14) — **实习零泄漏确认 + 防损负向词 + 0914归档**：① 用户重申实习岗不投：全库回查 13 条漏网全部在 7/28-8/8（届数/秋招词补全前），8/20 后 26 天零泄漏；Step 5 泄漏扫描加入实习词列表（双保险）。② 负向词追加 防损（美团"周末兼职防损员"60 漏网——**美团光环×低质兼职岗第 3 次同构**：歪马送酒→防损员；知名公司加分是垃圾兼职最危险的放大器）。③ 活词：AI美术×15、Midjourney×7、即梦×6、可灵×5（AI工具实名词策略持续验证）。④ 归档 session_20260914.md（十二连满 120/120）。

- v7.8.2 (2026-09-13) — **短剧赛道丰收日 + 0913归档**：① 词池结论：**用户短剧赛道词全面爆产**（短剧×31/编导×13/编剧×8=43%日产出）；Agent平台实名词（第三方/Dify/工作流）全开花且猎头渗透低（HH 116 vs 主池 261）、DUP 仅 41=蓝海词池。② 死词追加：硬科技垂直（半导体/光伏/低空/无人机/芯片设计/GPU/CUDA）+ AI医药系 + n8n + 内容运营泛词。③ 归档 session_20260913.md（十一连满 120/120 FAIL=0）。

- v7.8.1 (2026-09-12) — **0912归档 + 死词库扩充**：① 死词追加：语音TTS系（语音交互/TTS/语音识别/语音算法——岗挂在算法工程师下）、翻译系、世界模型/具身仿真（岗在具身智能下）、指令工程师/对话设计师（岗在AI训练师下）、AI面试（**词义陷阱**：匹配的是职位标题"线上面试"流程注记，非AI面试官岗）、AI广告优化（带广告优化销售岗）。② 活词确认：AIGC营销/AI营销×6、AI测试系×5、AI仿真（仿真人剧制片=用户短剧赛道命中）、AI算力。③ 归档 session_20260912.md（118/118 十连满，v7.8.0 全变体零泄漏）。

- v7.8.0 (2026-09-11) — **配送变体负向词 + 0911归档**：① 负向词追加 送酒/跑腿/闪送/众包/货运/搬运/装卸（美团"歪马送酒"夜班配送兼职 50+10知名公司=60 恰好过线漏网；与 v7.6.0 网约车司机同构——**知名公司加分×配送类岗=复发边界模式，用户对此类零容忍**）。`test_negative_0911.py` 回放 6/6 拦截。② 归档 session_20260911.md（九连满 120/120；AI剪辑/动画×5 用户赛道词产出）。

- v7.7.1 (2026-09-10) — **隔夜掉登录标准处置 + 0910归档**：① check_hard.py 修 `on_login_page` 补 `/web/user/` 裸路径判定（隔夜掉登录时新版登录页 QR 选择器不命中+旧路径不匹配→误报 UNCERTAIN）。② 新增等码发车模式：Chrome 开在登录页 + `wait_login_0910.py [分钟]` 后台轮询，扫码后 exit 0 触发 notify → 立即发车（0910 实战：用户 22 分钟后扫码，无缝发车）。③ 死词追加：裸售前词（售前顾问/技术售前，全 LOW）、AI法务（纯法务岗渗透）。④ 归档 session_20260910.md（120/120 FAIL=0 八连满，AI绘画×15 爆产）。

- v7.7.0 (2026-09-09) — **check_hard 上下文坑 + 0909归档**：① Step 2 新增坑注记：check_hard 必须在搜索页上下文跑，job_detail 残留页无头像元素会假报 LOGGED_OUT（nav_recheck_0909.py 先导航再验）。② Step 0b 模板注释更新为实测活/死词结论（活=AI+垂直：客服/知识库/游戏/AIGC短剧/推理部署/电商/具身智能+嵌入式移动端PHP兼职；死=单独RAG/NLP/LangChain+前端系兼职+AI保险+AI咨询）。③ 归档 session_20260909.md（118/120七连满，0泄漏）。

- v7.6.0 (2026-09-07) — **负向词司机类边界修复 + 0906归档**：① 负向词追加 司机/网约车/代驾/外卖/送餐/快递员（用户要求骑手/外卖/滴滴司机类不投；关键边界："网约车司机18-25K"高薪岗=50基础+10高薪=60恰好过线，裸关键词过滤拦不住，必须负向压回；不用裸"滴滴"避免误杀滴滴公司技术岗）。② 补档 session_20260906.md（0903-0906连续4天满额120；AI+垂直行业词产出最强；大数据栈兼职词零产出）。③ References 修复：移除不存在的 salary_parsing.md 死链。

- v7.5.2 (2026-09-05) — **新词优先发车法 + 熔断误触发修复**：① Quick Launch 新增 Step 0 预检（跨天日期+check_today 配额）与 Step 0b 发车脚本模板（三层池：昨日fill词+30新词+主池垫底；0905验证119/120）。② v17 熔断修正：`*_detail` 二次过滤拦截是过滤器正常工作，不计入连败（0905实战 3×no_dialog+2×headhunter_detail 混满5次误触发熔断）。③ 负向词追加 推广专员/地推专员/拉新（不用裸"推广"，误杀"技术推广"）。④ 归档 session_20260903/0904/0905.md。

- v7.5.1 (2026-09-03) — **0903满额基线落地**：① Chrome Launch 补 `--window-size=1600,1000`（DPI窄视口#0i的启动级预防）。② `max_applies` 文档同步 120（0903实测120/120 verified满额=配额线）。③ 新增 `references/session_20260903.md`（满额基线+DUP451/22%词池饱和信号+长任务必background+notify）。④ 补跑法：import v17 + monkey-patch KEYWORDS/MAX_APPLY 写 `run_boss_XXXX_fill.py`，DB自动去重。

- v7.5.0 (2026-09-02) — **Quick Launch 硬化 + 熔断分诊**：① Step 2 改用 `scripts/check_hard.py` 硬验登录（verdict 四态：LOGGED_IN/LOGGED_OUT/VERIFY_PAGE/CDP_DOWN），废弃 Get-Process 窗口标题法。② 新增 pitfall #0q 熔断分诊（连5次no_dialog=配额耗尽≈120收工；连5次CDP断=全杀重启续跑；QR+无头像=真掉登录；URL回/geek/jobs+头像=假跳转不用管）。③ #0m 配额更正：日配额实测≈120，MAX_APPLY=120（v17 L749）。④ Search Keywords 同步 v17 实际词池（兼职36词置顶+全职共96词）。⑤ check_hard.py 落位 scripts/。
- v7.4.1 (2026-08-18) — **兼职评分二次修正**：首版无条件+15导致约20份垃圾兼职（抖音弹幕互动/聊天打字员/读文/超市店员/海底捞小时工等）过线被投递。修正：① +15改为仅技术信号命中时生效（无技术信号兼职=50被拦）。② 兼职岗完全不参与K薪资评分（周结/日结/元天时月的计薪语义不是月薪K；"7K/周结"是周薪、"9-13K兼职"不适用全职10K线）。③ 10K最低月薪门槛对兼职豁免。④ 追加垃圾负向词（打字员/读文/弹幕/店员/小时工/导购）。17垃圾岗+12目标岗全量回测通过。
- v7.4.0 (2026-08-18) — **兼职岗位优先投递**（用户要求）：① `兼职`/`元/天`/`元/时`/`元/月` 移出实习拦截表（⚠️ 推翻了 2026-08-15 的"薪资单位信号"规则——兼职投递需求优先）。② 评分：兼职 -10 → +15；元/天|时|月计薪岗跳过K薪资评分（防"150元/天"被解析成150K误加高薪分）；追加垃圾兼职负向词（刷单/地推/传单/服务员/骑手/配送/主播/微商）。③ 技术向兼职搜索词置顶：兼职开发/兼职程序员/IT兼职/远程兼职/周末兼职/兼职数据标注。④ 同日修复 Quick Launch 启动必须带 `PYTHONUTF8=1`（GBK终端打不出Boss私用区字体字符直接崩）。
- v7.3.0 (2026-08-09) — **过滤规则更新**：① 黑名单追加华为/第三方（用户要求不投）；华为/第三方从知名公司加分项移除。② 实习关键词扩展：23届~27届、校园招聘、应届招聘等变体。③ 详情面板二次过滤补 `is_blacklisted`（pitfall #0n）。
- v7.2.1 (2026-08-09) — **端口9223→9224全局更正**：Quick Launch所有CDP检查/Chrome启动/安全验证URL检查命令的端口从9223改为9224。原因=第三方视频自动化占用9223（仅HTTP），Boss需WebSocket双向通信→独立Chrome实例用9224。v17脚本硬编码9224，但SKILL.md未同步更新。
- v7.1.1 (2026-08-06) — JS element.click() for Vue SPA + detail-panel DOM selectors corrected
- v7.1.0 (2026-08-06) — Script v17: headhunter/internship filter enhanced + greeting company name fix
