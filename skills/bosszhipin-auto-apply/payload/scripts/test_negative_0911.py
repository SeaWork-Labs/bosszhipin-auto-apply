# 回放验证：新负向词表能否拦住歪马送酒 + 不误伤正常岗位
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import score_job, parse_salary

cases = [
    # (position, salary, expect_pass)
    ("深圳 夜班爆单，兼职搞钱来歪马送酒", "9-23K", False),      # 0911 漏网岗
    ("兼职跑腿员日结", "150-200元/天", False),                   # 跑腿
    ("同城闪送骑手", "8-12K", False),                            # 闪送
    ("众包配送专员", "9-14K", False),                            # 众包
    ("货运司机", "10-15K", False),                               # 货运
    ("搬运工兼职", "120元/天", False),                           # 搬运
    # 不应误伤
    ("AI解决方案售前工程师（FDE方向）", "20-35K", True),
    ("数据治理工程师", "12-18K", True),
    ("AI短剧剪辑", "8-14K", True),
    ("大模型推理工程师", "25-45K", True),
    ("智能硬件研发工程师", "15-25K", True),
    ("AI动画师", "10-16K", True),
]
ok = 0
for po, sal, expect in cases:
    sc = score_job(po, sal, "")
    passed = sc >= 60
    mark = "PASS" if passed == expect else "FAIL"
    if passed == expect:
        ok += 1
    print("[%s] score=%d pass=%s expect_pass=%s | %s" % (mark, sc, passed, expect, po))
print("%d/%d correct" % (ok, len(cases)))
