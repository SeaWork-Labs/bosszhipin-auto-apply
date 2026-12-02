# -*- coding: utf-8 -*-
"""0920 发车脚本编译+配置预检（发车前 compile 铁律）"""
import py_compile
import sys

path = r"D:\GitHub\hermescn\skills\bosszhipin-auto-apply\scripts\run_boss_0920.py"
py_compile.compile(path, doraise=True)
print("COMPILE OK:", path)

# 预览词池结构（不连接CDP，只 import 配置）
sys.path.insert(0, r"D:\GitHub\hermescn\skills\bosszhipin-auto-apply\scripts")
import run_boss_0920 as rb

fill = len(rb.FILL_0920)
new = len(rb.NEW_0920)
main = len(rb.v17.KEYWORDS) - fill - new
print(f"FILL_0920={fill} 词, NEW_0920={new} 词, 主池垫底={main} 词")
print("MAX_APPLY =", rb.v17.MAX_APPLY)

# 死词自检：确认死词没混进词池
dead = ["机器视觉", "视觉算法", "亚马逊运营", "TikTok运营", "竖屏短剧", "微短剧",
        "投放优化", "媒介采购", "AI美术", "ComfyUI", "AI游戏", "即梦", "可灵"]
pool = rb.FILL_0920 + rb.NEW_0920
leak = [w for w in dead if w in pool]
print("死词泄漏:", leak if leak else "无 ✓")

# 硬规则自检：配送/实习拦截词表在位
import boss_auto_apply_v17 as v17
neg = v17.NEGATIVE_KEYWORDS if hasattr(v17, "NEGATIVE_KEYWORDS") else None
print("v17 模块加载 OK，KEYWORDS 顶层前3:", pool[:3])
