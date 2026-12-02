# -*- coding: utf-8 -*-
"""
0906 发车脚本：新词优先三层池。
池结构 = 0905新词30词(产出佳) + 30个全新0906词 + v17主池96词垫底。
MAX_APPLY=120（配额线）。DB自动去重。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0905新词池（昨日实跑有产出，仍可继续消耗）
FILL_0905 = [
    "兼职Golang", "兼职Rust", "兼职C++", "兼职Vue", "兼职React",
    "兼职Nodejs", "兼职Go", "兼职量化开发", "兼职算法", "兼职NLP",
    "兼职机器学习", "兼职深度学习", "兼职BI", "兼职SQL", "兼职数据库",
    "兼职系统管理员", "兼职信息安全", "兼职区块链", "兼职测试工程师",
    "AI运营", "AI产品", "大模型产品", "LLM售前", "AI实施",
    "数据工程", "AI数据工程", "智能体开发", "Agent产品经理",
    "兼职prompt", "兼职LLM",
]

# 0906 全新30词：兼职+垂直行业/新兴技术栈组合，AI+传统行业改造
NEW_0906 = [
    "兼职Flink", "兼职Spark", "兼职Kafka", "兼职Doris", "兼职ClickHouse",
    "兼职数据平台", "兼职湖仓一体", "兼职Hadoop", "兼职数据湖",
    "AI医疗", "AI金融", "AI教育", "AI制造", "AI零售",
    "大模型微调", "大模型部署", "大模型评测", "Prompt工程师", "RAG开发",
    "智能体平台", "Agent开发", "Agent测试", "AI解决方案",
    "数据中台", "数据资产管理", "数据合规", "主数据管理",
    "兼职嵌入AI", "兼职AIGC",
]

v17.KEYWORDS = FILL_0905 + NEW_0906 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
