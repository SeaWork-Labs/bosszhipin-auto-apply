# -*- coding: utf-8 -*-
"""
0908 发车脚本：新词优先三层池。
池结构 = 0907新词产出佳者 + 30个全新0908词 + v17主池96词垫底。
MAX_APPLY=120（配额线）。DB自动去重。
负向词已含 司机/网约车/代驾/外卖/送餐/快递员（骑手/外卖/滴滴司机类不投）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0907 实跑产出佳者（AI训练师~10份/MCP/AI搜索/售前交付/OCR/移动端兼职活词）
FILL_0907 = [
    "AI训练师", "MCP开发", "AI搜索", "AI售前工程师", "AI交付工程师",
    "AI OCR", "大模型应用", "具身智能", "数据可视化", "BI工程师",
    "解决方案架构师", "AI产品经理", "AIGC运营",
    "兼职PHP", "兼职Flutter", "兼职鸿蒙", "兼职Unity",
]

# 0908 全新30词：AI+未扫垂直行业12 + 新技术栈10 + 通用语言兼职8
# （0907教训：兼职大数据栈死词，通用语言/移动端活）
NEW_0908 = [
    "AI保险", "AI财税", "AI审计", "AI地产", "AI人力资源", "AI招聘",
    "AI电商", "AI广告", "AI传媒", "AI游戏", "AI芯片", "AI机器人",
    "LangChain开发", "RAG工程师", "向量数据库", "LLM应用开发",
    "AI推理优化", "模型部署", "AI基础设施", "AIGC工程师",
    "NLP工程师", "AI视觉",
    "兼职Go", "兼职Vue", "兼职React", "兼职Node", "兼职C++",
    "兼职Rust", "兼职测试开发", "兼职嵌入式",
]

v17.KEYWORDS = FILL_0907 + NEW_0908 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
