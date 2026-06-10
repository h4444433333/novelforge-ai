import os
import sys
import json
import logging
from pathlib import Path
from tqdm import tqdm

# 将项目根目录加入 sys.path
root_dir = Path(__file__).resolve().parents[1]
sys.path.append(str(root_dir))

from src.rag.extractor.style_extractor import StyleExtractor
from src.llm import DashScopeLLM

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def backfill_dnas():
    """
    遍历本地的 reference_novels 目录，
    为每一本已经下载的小说提取 Style DNA，并保存到 data/style_dnas/ 目录。
    """
    ref_dir = root_dir / "data" / "reference_novels"
    dna_dir = root_dir / "data" / "style_dnas"
    dna_dir.mkdir(parents=True, exist_ok=True)
    
    if not ref_dir.exists():
        logger.error(f"Reference directory not found: {ref_dir}")
        return

    # 初始化真正的 LLM 客户端和提取器
    llm = DashScopeLLM()
    extractor = StyleExtractor(llm_client=llm)

    # 找出所有小说文件
    novel_files = []
    for category_dir in ref_dir.iterdir():
        if not category_dir.is_dir():
            continue
        for book_file in category_dir.glob("*.txt"):
            novel_files.append(book_file)

    logger.info(f"Found {len(novel_files)} novels. Starting backfill...")

    for book_file in tqdm(novel_files, desc="Extracting DNAs"):
        # 从文件名解析小说名和作者名 (假设格式: 书名_作者.txt)
        file_stem = book_file.stem
        if "_" in file_stem:
            parts = file_stem.split("_", 1)
            novel_name = parts[0]
            author_name = parts[1]
        else:
            novel_name = file_stem
            author_name = "Unknown Author"

        # 检查是否已经存在 DNA，避免重复提取
        dna_path = dna_dir / f"{file_stem}_DNA.json"
        if dna_path.exists():
            logger.info(f"DNA already exists for {file_stem}, skipping.")
            continue

        # 提取 DNA
        logger.info(f"\nProcessing: {novel_name} by {author_name}")
        sample_text = extractor.sample_text_for_extraction(str(book_file))
        if not sample_text:
            logger.warning(f"Could not sample text from {book_file.name}, skipping.")
            continue
            
        dna_result = extractor.extract_style_dna(sample_text, novel_name, author_name)

        # 保存为 JSON
        with open(dna_path, 'w', encoding='utf-8') as f:
            json.dump(dna_result, f, ensure_ascii=False, indent=2)
        logger.info(f"Successfully saved DNA for {novel_name}.")

if __name__ == "__main__":
    backfill_dnas()
