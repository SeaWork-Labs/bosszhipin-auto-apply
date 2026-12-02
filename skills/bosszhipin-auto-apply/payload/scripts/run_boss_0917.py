# -*- coding: utf-8 -*-
"""
0917 发车脚本：新词优先三层池。
0916 满额 120/120 FAIL=0，城市过滤 v7.9.0 修复后首个完整工作日。
今日词池（按 session_20260916.md 明日建议）：
  FILL = 0916 爆产（AI剪辑系/绘画系/短剧导演编剧/智能体/GEO）
       + 8天回炉高产（AI美术/AI生图/ComfyUI/AI游戏/AIGC工程师/AI训练师）
       + AI广告（0908 产，冷却9天）
  NEW  = 剪辑下游（调色/包装/混剪/达芬奇）
       + 投放运营（千川/巨量/信息流/投流）
       + 跨境电商AI（亚马逊/TikTok）
       + Stable Diffusion / AI海报 / AIGC设计 / AI Agent / 工作流
拦截（用户硬规则）：配送16变体+防损+司机系负向词（骑手/外卖/滴滴司机不投）
  + 实习/应届/校招全集（实习不投）+ 只投深圳（远程/线上放行）。
死词勿排：Runway/Sora/Viggle/数字人直播/网文/n8n/语音TTS/翻译/AI课程设计/
  AI教研/AI课件/少儿AI/Agent产品经理/AI编排/LLMOps/兼职独立词/硬科技垂直/
  AI医药/单独RAG/NLP/LangChain/前端系兼职/AI保险/AI咨询/裸售前。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import boss_auto_apply_v17 as v17

# 0916 爆产回填 + 回炉高产 + 冷却词
FILL_0917 = [
    # 0916 当日爆产
    "AI剪辑", "AI视频剪辑", "AI绘画", "AI插画", "AI修图", "AI设计",
    "短剧导演", "短剧编剧", "智能体", "Coze", "Dify", "GEO",
    # 0916 FILL 验证高产（回炉继续有效）
    "AI美术", "AI生图", "ComfyUI", "AI游戏", "AIGC工程师", "AI训练师",
    "LoRA", "即梦", "可灵", "AI编剧", "短剧编导", "海外短剧",
    "AI出海", "文生图", "AI搜索", "买量素材",
    # 常青
    "AI售前", "AI产品经理",
    # 0908 爆产、冷却9天回炉
    "AI广告",
]

# 0917 全新22词：剪辑下游6 + 投放运营5 + 跨境4 + 工具/设计/Agent7
NEW_0917 = [
    # 剪辑下游（AI剪辑×8 的下游细分）
    "调色师", "视频包装", "混剪", "剪辑师", "达芬奇调色", "后期制作",
    # 投放/运营（买量素材的下游）
    "千川投放", "巨量引擎", "信息流", "投流", "短视频运营",
    # 跨境电商AI（深圳3C/跨境实名词）
    "亚马逊", "TikTok", "跨境电商", "海外营销",
    # 工具实名词 + AI设计深化 + Agent系
    "Stable Diffusion", "AI海报", "AIGC设计", "AI视觉",
    "电商设计", "AI Agent", "工作流",
]

v17.KEYWORDS = FILL_0917 + NEW_0917 + v17.KEYWORDS  # 主池96词垫底兜底
v17.MAX_APPLY = 120

if __name__ == "__main__":
    v17.main()
