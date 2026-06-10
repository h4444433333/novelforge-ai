import json
import logging
from typing import Dict, List, Any
import random
import os
from src.llm import DashScopeLLM

logger = logging.getLogger(__name__)

class StyleExtractor:
    """
    离线风格提炼器：从长篇小说中提取出高度结构化的 Author Style DNA。
    支持初次提取，以及增量迭代合并。
    """
    
    def __init__(self, llm_client=None):
        self.llm = llm_client or DashScopeLLM()

    def sample_text_for_extraction(self, file_path: str, num_chunks: int = 5, chunk_size: int = 2000) -> str:
        """
        采样策略：为了避免耗时过长，我们不需要让大模型阅读1000章。
        我们采用“首、中、尾随机采样法”，抽出极具代表性的几万字进行分析即可。
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            if len(content) < chunk_size * num_chunks:
                return content
                
            # 简单演示：随机抽取几个段落拼接作为分析样本
            # 在实际工程中，可以更智能地抽取包含大量对话的段落、或者纯景物描写的段落
            total_length = len(content)
            samples = []
            for _ in range(num_chunks):
                start = random.randint(0, total_length - chunk_size)
                samples.append(content[start:start+chunk_size])
                
            return "\n\n[片段分隔]...\n\n".join(samples)
        except Exception as e:
            logger.error(f"Error sampling text: {e}")
            return ""

    def extract_style_dna(self, sampled_text: str, novel_name: str, author_name: str) -> Dict[str, Any]:
        """
        调用大模型，对采样的文本进行深度的风格DNA提取。
        注意：颗粒度必须精确到【单本小说】，因为同一个作者在不同小说里的文风和专有词汇往往差异巨大。
        """
        prompt = f"""你是一个顶级的网文主编与语言学统计专家。
请仔细阅读【{author_name}】所著的小说《{novel_name}》的以下片段，并提取出这本小说极其详细的、**高度可量化**的“风格DNA”。你的分析必须足够深入且具体，包含句式统计、词汇特征等，能够直接作为AI代写的硬性指标指导规则。

你必须严格按照以下JSON格式输出（不要输出markdown标记，只输出纯JSON内容）：
{{
    "novel_name": "{novel_name}",
    "author_name": "{author_name}",
    "sentence_length_stats": "量化描述句长与标点特征（例如：平均句长12字，短句占比70%，大量使用破折号和省略号，经常使用倒装句或反问句）",
    "dialogue_ratio": "量化描述对白占比与风格（例如：对白占30%，人物说话喜欢带方言/语气词，或是习惯用内心独白代替开口）",
    "exclamation_and_emotion_words": "量化描述惊叹词与情绪词密度（例如：惊叹号出现频率极高（每段平均2个），频繁使用‘嘶’、‘卧槽’、‘恐怖如斯’等词汇）",
    "sensory_density": "详细描述感官描写特征（例如：极度偏好视觉畸变，常用鲜艳刺眼的颜色词，或是偏好描写气味）",
    "pacing_and_rhythm": "详细描述叙事节奏控制（例如：喜欢用‘然而’、‘不过’做段落转折，每三段必有一个小高潮，或者喜欢平铺直叙做长铺垫）",
    "pov_and_focus": "详细描述视角与描写重心（例如：第三人称限制视角，极少描写配角心理，重心全在主角的微表情和动作上）",
    "character_building": "详细描述人物塑造手法（例如：喜欢通过旁人的震惊反应来烘托主角，或者喜欢给配角安排标志性小动作）",
    "emotional_turning_points": "详细描述情绪转折的处理方式（例如：在高潮前必定先写一段极其压抑的受辱情节，爆发时喜欢连用排比句）",
    "lexicon": ["特有词汇1", "特有词汇2", "口头禅", "高频形容词", "标志性动词"]
}}

以下是供你分析的文本片段：
{sampled_text}
"""
        logger.info(f"Extracting style DNA for novel '{novel_name}' by {author_name}...")
        
        try:
            response = self.llm.generate(prompt=prompt, temperature=0.3)
            # 简单清洗，防止大模型返回带有 ```json ``` 的 markdown 块
            cleaned_response = response.strip()
            if cleaned_response.startswith("```json"):
                cleaned_response = cleaned_response[7:]
            elif cleaned_response.startswith("```"):
                cleaned_response = cleaned_response[3:]
            if cleaned_response.endswith("```"):
                cleaned_response = cleaned_response[:-3]
            
            dna_data = json.loads(cleaned_response.strip())
            return dna_data
        except Exception as e:
            logger.error(f"Failed to extract DNA using LLM: {e}")
            # 失败时的降级兜底数据
            return {
                "novel_name": novel_name,
                "author_name": author_name,
                "sentence_length_stats": "未知，提取失败",
                "dialogue_ratio": "未知",
                "exclamation_and_emotion_words": "未知",
                "sensory_density": "未知",
                "pacing_and_rhythm": "未知",
                "pov_and_focus": "未知",
                "character_building": "未知",
                "emotional_turning_points": "未知",
                "lexicon": []
            }

    def merge_style_dna(self, old_dna: Dict[str, Any], new_dna: Dict[str, Any]) -> Dict[str, Any]:
        """
        动态迭代合并机制：
        当库里加入了该作者的新书（或者新的章节），我们提取出 new_dna，
        然后让大模型将 old_dna 和 new_dna 进行“融合提纯”。
        """
        prompt = f"""你是一个文学数据整理专家。
现在有一个作者的旧风格画像(Old DNA)，以及基于他最新作品提取出的新风格画像(New DNA)。
请你将两者融合，去除矛盾项，保留共性，并扩充特有词汇库。

Old DNA: {json.dumps(old_dna, ensure_ascii=False)}
New DNA: {json.dumps(new_dna, ensure_ascii=False)}

请返回融合后的、结构相同的JSON格式。
"""
        # 模拟大模型合并
        # return json.loads(self.llm.generate(prompt))
        
        # 简单模拟合并逻辑：合并词汇表
        merged_lexicon = list(set(old_dna.get("lexicon", []) + new_dna.get("lexicon", [])))
        merged_dna = old_dna.copy()
        merged_dna["lexicon"] = merged_lexicon
        return merged_dna

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    extractor = StyleExtractor()
    
    # 模拟流程
    sample = extractor.sample_text_for_extraction("data/reference_novels/科幻/某某小说.txt")
    dna = extractor.extract_style_dna(sample, novel_name="诡秘之主", author_name="爱潜水的乌贼")
    print("\n=== Extracted Novel DNA ===")
    print(json.dumps(dna, indent=2, ensure_ascii=False))
