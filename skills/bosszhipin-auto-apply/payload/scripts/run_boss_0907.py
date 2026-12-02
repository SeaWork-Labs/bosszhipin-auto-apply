# -*- coding: utf-8 -*-
"""
0907 发车脚本：新词优先三层池。
池结构 = 0906新词产出佳者 + 30个全新0907词 + v17主池96词垫底。
MAX_APPLY=120（配额线）。DB自动去重。
2026-09-07: v17负向词已追加 司机/网约车/代驾/外卖/送餐/快递员（用户要求骑手外卖滴滴司机类不投）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0906新词池（昨日实跑产出佳：AI+垂直行业/RAG/Agent开发/数据中台）
FILL_0906 = [
    "AI医疗", "AI金融", "AI教育", "AI制造", "AI零售",
    "RAG开发", "Agent开发", "Agent测试", "大模型微调", "大模型部署",
    "大模型评测", "Prompt工程师", "智能体平台", "AI解决方案",
    "数据中台", "数据资产管理", "数据合规", "主数据管理",
    "兼职Flink", "兼职Spark", "兼职Doris", "兼职ClickHouse", "兼职AIGC",
]

# 0907 全新30词：AI+未扫垂直行业 + 新技术栈 + 兼职新语言/框架
NEW_0907 = [
    "AI物流", "AI供应链", "AI法律", "AI政务", "AI能源",
    "AI安防", "AI农业", "AI文旅", "AI搜索", "AI训练师",
    "大模型应用", "MCP开发", "具身智能", "AI交付工程师", "AIGC运营",
    "AI售前工程师", "解决方案架构师", "数据可视化", "BI工程师",
    "兼职PHP", "兼职Angular", "兼职Flutter", "兼职鸿蒙", "兼职Unity",
    "兼职Docker", "兼职K8s", "兼职爬虫工程师", "兼职数据分析",
    "AI OCR", "多模态算法",
]

v17.KEYWORDS = FILL_0906 + NEW_0907 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
