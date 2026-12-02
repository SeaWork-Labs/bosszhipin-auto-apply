# Pitfall Index (auto-maintained)

This file tracks pitfalls that are too detailed for SKILL.md's inline pitfall section.
Each entry below has a full write-up in the same `references/` directory.

## Active Pitfalls (post-SKILL.md)

### pitfall_1_cdp_crash_loop.md (2026-08-09)
**CDP断连崩溃循环** — `send()` 的重试调用 `_connect()`，但 `_connect()` 自身抛异常 → 脚本崩溃。
修复 = `_reconnect()` 等待循环 + `send()` 返回None + main try-catch。
SKILL.md pitfall #1 ("CDP Connection Instability") 是旧的薄版本，已被此文件取代。

### session_20260809_cdp_crash_loop.md (2026-08-09)
本次session的完整投递日志、崩溃traceback、修复代码、投递统计（14份）。

## Note on skill_manage limitation
`skill_manage(action='patch')` 无法找到本skill（external_dirs歧义：managed profile有`bosszhipin-cdp-auto-apply`，
repo有`bosszhipin-auto-apply`）。`write_file` 可用。如需修改SKILL.md本身，用`write_file`覆盖完整文件，
或直接编辑repo路径 `D:\GitHub\hermescn\skills\bosszhipin-auto-apply\SKILL.md`。
