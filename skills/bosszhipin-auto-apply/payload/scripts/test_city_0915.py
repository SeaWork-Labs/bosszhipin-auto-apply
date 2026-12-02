# 回放验证：城市过滤逻辑（深圳放行/异地拦截/远程放行/空值放行）
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import is_non_local

cases = [
    # (area, position, expect_block)
    ("深圳·南山区", "AI Agent工程师", False),          # 深圳本地
    ("深圳", "数据治理工程师", False),                   # 裸深圳
    ("北京·朝阳区", "AI训练师", True),                   # 北京 → 拦
    ("上海·浦东新区", "短剧编导", True),                  # 上海 → 拦
    ("陕西·西安", "AIGC漫剧创作", True),                 # 陕西（昨天实际漏网案例）→ 拦
    ("合肥", "Azure数据工程师", True),                    # 合肥（昨天实际漏网案例）→ 拦
    ("远程", "兼职Python开发", False),                   # 远程 → 放行（兼职目标）
    ("线上", "AI标注", False),                           # 线上 → 放行
    ("", "AI工程师", False),                             # 空值 → 放行（兜底）
    ("北京·海淀区", "AI工程师（深圳/北京双基地）", False),  # 职位名带深圳 → 放行
    ("杭州·西湖区", "AI架构师", True),                    # 杭州 → 拦
]
ok = 0
for area, po, expect in cases:
    blocked = is_non_local(area, po)
    mark = "PASS" if blocked == expect else "FAIL"
    if blocked == expect:
        ok += 1
    print("[%s] area=%r po=%r blocked=%s expect=%s" % (mark, area, po[:24], blocked, expect))
print("%d/%d correct" % (ok, len(cases)))
