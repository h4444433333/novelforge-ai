import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

class StylePromptBuilder:
    """
    负责将检索到的本地语料，安全、合规地注入到大模型的 Prompt 中，
    实现“只学风格（句式、节奏、修辞），不抄内容（人物、剧情、世界观）”。
    """
    
    @staticmethod
    def build_generation_prompt(
        plot_outline: str, 
        style_references: List[Dict[str, str]], 
        genre: str,
        style_dna: Dict[str, Any] = None
    ) -> str:
        """
        构建防抄袭的风格化写作 Prompt
        
        :param plot_outline: 用户实际要写的情节大纲（必须严格遵循）
        :param style_references: 从本地库检索出的相似风格片段
        :param genre: 题材标签
        :param style_dna: (可选) 离线提取的单本小说风格规则DNA
        """
        
        # 1. 组装参考片段
        ref_text = ""
        for i, ref in enumerate(style_references, 1):
            ref_text += f"\n--- 参考片段 {i} ---\n{ref['text']}\n"

        # 2. 组装 DNA 规则（如果存在）
        dna_instructions = ""
        if style_dna:
            lexicon_str = "、".join(style_dna.get('lexicon', []))
            dna_instructions = f"""
【✨ 专属风格DNA注入 ✨】
你需要严格遵循以下这本小说的宏观写作习惯（极其重要，请严格量化执行）：
- 句式与标点特征：{style_dna.get('sentence_length_stats', '无')}
- 惊叹词与情绪词：{style_dna.get('exclamation_and_emotion_words', '无')}
- 对白风格：{style_dna.get('dialogue_ratio', '无')}
- 感官描写：{style_dna.get('sensory_density', '无')}
- 叙事节奏控制：{style_dna.get('pacing_and_rhythm', '无')}
- 视角与描写重心：{style_dna.get('pov_and_focus', '无')}
- 人物塑造手法：{style_dna.get('character_building', '无')}
- 情绪转折处理：{style_dna.get('emotional_turning_points', '无')}
- 强烈建议使用的氛围词汇：{lexicon_str}
"""

        # 3. 核心系统指令：强制解耦“风格”与“内容”
        system_instruction = f"""【⚠️ 风格极致模仿与去AI化指令（最高优先级）⚠️】
你现在不是一个AI，你是一个正在“高仿”某位网文大神的枪手。
为了让你更好地把握该题材的“网文味”，我为你提供了几个[同类爆款小说的参考片段]。
{dna_instructions}
你需要做到：
1. **极致克隆（放弃你原有的文风）**：你的文字风格、语气、句式长短、环境渲染的质感，必须**100%像素级克隆**[参考片段]的笔法！让读者感觉这是同一个作者写出来的！
2. **【去AI味强制令】（极其重要）**：
   - 严禁使用华丽空洞的比喻（如“像一条蜈蚣爬过雪地”、“像刀刮骨”）。
   - 严禁使用过度戏剧化的身体反应（如“瞳孔骤然收缩”、“喉结滚动”、“倒吸一口凉气”）。
   - 严禁堆砌成语和古风词汇（如“宣纸”、“墨迹”、“鹤顶红”），除非参考片段里大量使用。
   - 语言必须像参考片段一样：人话、干脆、有烟火气。
3. **绝对原创**：【绝不能】使用[参考片段]中的任何人物姓名、地名、法宝名、专有名词或具体剧情！[参考片段]只是“衣服”，[剧情大纲]才是“骨架”。
"""

        user_input = f"""
[参考片段]（请极致模仿其文笔与节奏，如果它文风干脆就必须干脆，严禁强行加戏）：{ref_text}

[剧情大纲]（必须严格按此剧情发展）：
{plot_outline}

请开始你的原创写作（记住：完全摒弃你平时那种“翻译腔”和“矫情味”，只用参考片段的“笔风”来写！）：
"""
        return f"{system_instruction}\n\n{user_input}"
