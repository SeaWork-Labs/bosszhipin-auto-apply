# -*- coding: utf-8 -*-
"""
0904 补跑脚本：主批 110/120，词池96词耗尽(DUP=437)。
方案：import v17 + monkey-patch KEYWORDS(24个新词) + MAX_APPLY=10，补满120配额线。
DB路径基于 __file__ → 同一个 applications.db，APPLIED30d 自动去重。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 24个未用过的新词：兼职向12 + 全职AI/数据/售前向12
v17.KEYWORDS = [
    # 兼职向（用户优先兼职）
    "兼职产品经理", "兼职数据分析", "兼职测试开发", "兼职网络工程师",
    "兼职IT运维", "兼职爬虫工程师", "兼职AI训练师", "兼职大模型标注",
    "兼职技术写作", "兼职DBA", "兼职SRE", "兼职DevOps",
    # 全职向（AI/数据/售前，用户是销售总监）
    "AI售前", "AI售前工程师", "大模型售前", "LLM应用工程师",
    "数据科学家", "数据分析师中级", "ETL开发", "数据仓库工程师",
    "AI商业化", "AI落地顾问", "数据治理专家", "AI项目交付",
]

v17.MAX_APPLY = 10  # 只补缺口，110+10=120

if __name__ == "__main__":
    v17.main()
