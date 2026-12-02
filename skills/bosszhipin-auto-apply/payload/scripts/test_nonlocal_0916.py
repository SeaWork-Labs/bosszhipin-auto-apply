import sys
sys.path.insert(0, r"D:\GitHub\hermescn\skills\bosszhipin-auto-apply\scripts")
from boss_auto_apply_v17 import is_non_local

# 测试用例：正例=拦(非深圳)，负例=放行
cases = [
    # (area, po, expected, note)
    ("深圳·南山区·科技园", "AI视频创作", False, "深圳正常"),
    ("", "【西安】即梦ai后期配音员", True, "西安标记+area空 → 拦"),
    ("", "AI视频创作", False, "双空放行"),
    ("北京·朝阳区", "后端工程师", True, "北京 → 拦"),
    ("深圳·南山区", "【北京】分支岗", True, "卡片area深圳但职位名标【北京】→ 职位名优先（#0k卡片不可信）"),
    ("", "急招【双休】AI剪辑师", False, "【双休】非城市 → 放行"),
    ("", "【五险一金】AI设计师", False, "标记词 → 放行"),
    ("", "【远程】AI工程师", False, "远程 → 放行"),
    ("", "（杭州）AI产品经理", True, "杭州括号 → 拦"),
    ("", "AI产品经理（可兼职）", False, "括号非城市 → 放行"),
    ("", "【上海】AI训练师", True, "上海 → 拦"),
    ("", "深圳AI开发", False, "职位名带深圳"),
    ("", "[北京]测试工程师", True, "方括号北京 → 拦"),
    ("", "AI工程师【成都】", True, "成都后缀 → 拦"),
]
fails = 0
for area, po, exp, note in cases:
    got = is_non_local(area, po)
    mark = "PASS" if got == exp else "FAIL"
    if got != exp:
        fails += 1
    print(f"{mark}  area={area!r:28} po={po!r:26} exp={exp} got={got}  # {note}")
print(f"\n{len(cases)-fails}/{len(cases)} passed")
sys.exit(1 if fails else 0)
