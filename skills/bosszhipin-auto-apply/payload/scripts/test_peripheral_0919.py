# -*- coding: utf-8 -*-
# v7.10.0 回放测试：画像B（程序员周边职业）放行/拦截边界 + 老规则回归
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from boss_auto_apply_v17 import score_job, is_peripheral, parse_salary

CASES = [
    # (职位名, 薪资, 公司, 期望>=60过线?, 说明)
    ("电脑维修工程师", "6-9K", "深圳华强北电脑快修", True,  "画像B核心：电脑+15"),
    ("打印机维修技术员", "5-8K", "深圳办公设备服务公司", True,  "画像B：打印机+15"),
    ("CNC编程工程师", "7-12K", "深圳精密模具厂", True,  "画像B：CNC+15"),
    ("CNC操作员", "5-7K", "宝安五金加工厂", True,  "画像B：CNC+15"),
    ("电脑组装技术员", "5-8K", "赛格电子市场", True,  "画像B：电脑+15"),
    ("电脑销售", "6-10K", "华强北电脑城", True,  "画像B：电脑+15，销售负向豁免"),
    ("IT销售顾问", "8-12K", "深圳某科技公司", True,  "画像B：it销售在词表+15"),
    ("数控机床操作", "5-8K", "龙岗机械厂", True,  "画像B：数控+机床"),
    ("办公设备维修", "5-8K", "深圳某服务公司", True,  "画像B：办公设备+15"),
    # 误放防线：泛维修/泛组装必须仍被拦（无IT设备信号）
    ("汽车维修学徒", "4-6K", "某汽修厂", False, "防误放：汽车维修非IT"),
    ("家电维修工", "4-6K", "某家电售后", False, "防误放：家电维修非IT"),
    ("组装工（流水线）", "4-6K", "某电子厂", False, "防误放：流水线组装工"),
    # 防回归：老规则必须照旧拦截
    ("Java实习生", "3-5K", "某公司", False, "回归：实习拦截"),
    ("外卖骑手", "8-12K", "某公司", False, "回归：骑手负向"),
    ("超市销售", "4-6K", "某超市", False, "回归：纯销售无IT信号=拦截"),
    ("销售经理（房产）", "8-15K", "某地产", False, "回归：房产销售拦截"),
    ("刷单兼职", "150元/天", "某公司", False, "回归：垃圾兼职拦截"),
    ("AI产品经理", "20-30K", "某AI公司", True,  "回归：画像A正常岗"),
    ("Python后端开发", "18-25K", "某互联网", True,  "回归：画像A正常岗"),
    ("推广专员", "5-8K", "某公司", False, "回归：推广专员负向"),
]

fails = 0
for pos, sal, co, expect_pass, note in CASES:
    s = score_job(pos, sal, co)
    ok = (s >= 60) == expect_pass
    mark = "PASS" if ok else "FAIL"
    if not ok:
        fails += 1
    peri = is_peripheral(pos, co)
    print(f"[{mark}] {s:3d} {'过线' if s>=60 else '拦截'} (画像B={'Y' if peri else '-'}) | {pos} | {note}")

# 10K地板豁免测试
print("\n--- 10K地板豁免（主循环逻辑模拟）---")
for pos, sal in [("电脑维修工程师", "5-8K"), ("CNC操作员", "6-7K"), ("Java开发", "6-9K")]:
    si = parse_salary(sal)
    peri = is_peripheral(pos, "")
    exempt = ("兼职" not in pos+sal) and peri
    blocked = si and si[0] < 10 and not exempt
    print(f"  {pos} {sal}: 地板拦截={'是' if blocked else '否(豁免)'} (min={si[0]}K, 画像B={peri})")

print("\n%d/%d PASS" % (len(CASES)-fails, len(CASES)))
sys.exit(1 if fails else 0)
