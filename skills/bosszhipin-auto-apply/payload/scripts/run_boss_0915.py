# -*- coding: utf-8 -*-
"""
0915 发车脚本：新词优先三层池。
池结构 = 0914新词产出佳者 + 30个全新0915词 + v17主池96词垫底。
MAX_APPLY=120（配额线）。DB自动去重。
拦截（用户0915全套硬规则）：
  - 配送类16变体+防损（骑手/外卖/滴滴司机/防损员不投）
  - 实习/应届/校招系（实习岗不投）
  - 城市过滤（只投深圳；远程/线上兼职放行）← 今日新增 is_non_local
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0914 实跑产出佳者（AI美术×15/Midjourney×7/即梦×6/可灵×5/AI出海×6）
FILL_0914 = [
    "AI美术", "Midjourney", "即梦", "可灵", "AI出海",
    "海外短剧", "短剧编导", "AI编剧", "微短剧", "Coze",
    "Dify", "AI工作流",
]

# 0915 全新30词：生图工具实名词6(复制Coze/即梦策略) + AI买量投放系5
# + 短剧后期/内容包装5 + AI+教育内容4 + AI+营销深化4 + Agent深化3 + 兼职实词3
# （死词勿排：Runway/Sora/Viggle/数字人直播系/网文系/硬科技垂直/AI医药/n8n/语音TTS/翻译）
NEW_0915 = [
    # 生图工具实名词（0913 Coze/Dify、0914 即梦/可灵/Midjourney 策略延续）
    "Stable Diffusion", "ComfyUI", "LoRA", "Stable Diffusion工程师", "AI生图", "文生图",
    # AI 买量/投放系
    "AI买量", "买量素材", "AI投放", "信息流AI", "投放优化",
    # 短剧后期/内容包装
    "短剧后期", "短剧剪辑", "内容包装", "预告片", "AI混剪",
    # AI+教育内容
    "AI课程设计", "AI教研", "AI课件", "少儿AI",
    # AI+营销深化
    "AIGC设计师", "AI品牌", "AI创意", "AI社媒",
    # Agent 深化
    "Agent产品经理", "AI编排", "LLMOps",
    # 兼职实词
    "兼职AIGC", "兼职剪辑", "兼职Coze",
]

v17.KEYWORDS = FILL_0914 + NEW_0915 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
