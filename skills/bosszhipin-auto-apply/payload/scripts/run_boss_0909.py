# -*- coding: utf-8 -*-
"""
0909 发车脚本：新词优先三层池。
池结构 = 0908新词产出佳者 + 30个全新0909词 + v17主池96词垫底。
MAX_APPLY=120（配额线）。DB自动去重。
负向词已含 司机/网约车/代驾/外卖/送餐/快递员（骑手/外卖/滴滴司机类不投）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0908 实跑产出佳者（AI游戏/AIGC/推理Infra/电商/广告/具身智能/兼职嵌入式等）
FILL_0908 = [
    "AI游戏", "AIGC工程师", "AI推理优化", "AI基础设施", "AI电商",
    "AI广告", "具身智能", "兼职嵌入式", "AI人力资源", "AI招聘",
    "AI训练师", "MCP开发",
]

# 0909 全新30词：AI+新垂直12 + 对齐/微调系3 + 用户赛道向(AI视频/短剧/数字人)5 + 岗位变体10
# （0908教训：单独RAG/NLP/LangChain死词不排；AI保险弃用）
NEW_0909 = [
    "AI家装", "AI物业", "AI安全", "安全运营", "AI翻译",
    "本地化", "AI医疗", "AI教育", "AI金融", "AI物流",
    "AI制造", "企业知识库",
    "大模型微调", "SFT", "RLHF",
    "AI视频", "AI短剧", "AI短视频", "数字人", "AI客服",
    "AI产品运营", "Prompt工程师", "智能体开发", "多智能体", "大模型测试",
    "兼职单片机", "兼职安卓", "兼职iOS", "AI咨询", "解决方案经理",
]

v17.KEYWORDS = FILL_0908 + NEW_0909 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
