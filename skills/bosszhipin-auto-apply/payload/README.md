# bosszhipin-auto-apply — BOSS直聘自动投递 Agent Skill

![Version](https://img.shields.io/badge/version-7.6.0-blue) ![Python](https://img.shields.io/badge/python-3.11+-green) ![License](https://img.shields.io/badge/license-MIT-lightgrey) ![Status](https://img.shields.io/badge/status-生产实跑6个月-brightgreen)

通过 CDP 控制本地 Chrome，全自动搜索 → 过滤 → 沟通 Boss直聘职位。**日投 120 份（平台配额上限），连续 4 天满额实跑验证。**

## 核心能力

| 能力 | 说明 |
|------|------|
| 多关键词搜索 | 三层词池：昨日 FILL 词 + 30 新词 + 96 主池词垫底 |
| 六层过滤 | 猎头(卡片标记+文本+公司名+中介名单) → 实习 → 黑名单 → 薪资 → 30天去重 → 评分线(60) |
| 详情面板二次过滤 | 列表卡片信息不可信，读详情面板真实公司名/职位名后再查全部过滤（防张冠李戴） |
| 个性化招呼语 | 按职位+公司生成，非固定模板 |
| 字体反爬破解 | 自动解码 Boss 自定义字体编码的薪资 |
| SQLite 持久化 | 投递记录 + verified 发送验证 + 日报 |
| 熔断分诊 | no_dialog×5=配额耗尽自动收工；CDP断=重启续跑；真掉登录=等扫码 |

## 快速开始

```powershell
# 1. 启动带调试端口的 Chrome（需已登录 Boss直聘）
Start-Process "C:\Program Files\Google\Chrome\Application\chrome.exe" -ArgumentList @(
    "--remote-debugging-port=9224","--remote-allow-origins=*",
    "--user-data-dir=C:\Users\<你>\AppData\Local\Google\Chrome\User Data",
    "--profile-directory=Default","--no-first-run","--window-size=1600,1000",
    "https://www.zhipin.com")

# 2. 硬验登录状态（四态判定）
$env:PYTHONUTF8='1'; python scripts\check_hard.py

# 3. 后台跑主脚本（默认 120 份/天）
$env:PYTHONUTF8='1'; python scripts\boss_auto_apply_v17.py

# 4. 查看日报
python scripts\boss_report.py
```

## 过滤规则速览

- **黑名单**：华为/第三方/匠厂/星光彩/千姿 等用户指定不投公司（可自行增删）
- **猎头四层判定**：卡片标记 → 文本 → 公司名模糊 → 已知中介名单
- **实习拦截**：实习/应届/校招/23-27届/秋招春招等变体
- **兼职特殊逻辑**：技术信号兼职 +15 分优先投；无技术信号的垃圾兼职（刷单/地推/骑手/配送/主播等）负向拦截
- **体力岗拦截（v7.6.0）**：司机/网约车/代驾/外卖/送餐/快递员/骑手/配送——堵"网约车司机18-25K"=50+10高薪恰好60过线的边界漏洞

## 实跑战绩

- 日配额线实测 **120/天**（0903-0906 连续四天满额 verified）
- 词池产出 TOP：AI+垂直行业（医疗/金融/教育/制造/零售）、RAG/Agent 开发、数据治理
- 30 天去重 + DUP 跳过保证不重复骚扰同一公司

## 项目结构

```
bosszhipin-auto-apply/
├── SKILL.md                    # Agent 消费的技能定义（Quick Launch 5步）
├── README.md                   # 本文件
├── requirements.txt
├── references/                 # 17 个 session 归档 + 技术参考
│   ├── session_20260728.md ... session_20260906.md
│   ├── vue_spa_click_technique.md   # Vue SPA 点击技术
│   ├── PITFALL_INDEX.md
│   └── ...
└── scripts/
    ├── boss_auto_apply_v17.py  # 主脚本（CDP + 六层过滤 + 二次过滤）
    ├── check_hard.py           # 登录硬验（四态 verdict）
    ├── check_today.py          # 当日配额查询
    ├── boss_report.py          # 日报
    └── run_boss_09xx.py        # 每日发车脚本（三层词池模板实例）
```

## 技术要点（踩坑结晶）

1. **Vue SPA 必须用 JS `element.click()`**——CDP 坐标点击不触发 `@click`，导致 stale panel/no_dialog（坑了 3 个版本才定位）
2. **DPI 缩放视口陷阱**——启动必须带 `--window-size=1600,1000`，否则按钮 x=1076 在 620px 视口外
3. **列表卡片信息不可信**——猎头卡片上的公司名是中介，必须读详情面板 `.boss-info-attr`
4. **假投递是最严重的坑**——必须验证 `.message-content` 真的发出去了才算 applied
5. **GBK 终端 + Boss 私用区字体字符 = 崩溃**——必带 `PYTHONUTF8=1`

## 免责声明

仅供个人求职自动化学习研究。请控制频率（≤120/天）、遵守平台条款，触发安全验证需人工完成。
