import os
import json
import logging
import re
from pathlib import Path
from typing import List, Dict, Any
from txtai.embeddings import Embeddings

logger = logging.getLogger(__name__)

class StyleIndexer:
    """基于 txtai 的本地小说风格向量库构建工具"""
    
    def __init__(self, data_dir: str = "data/reference_novels", index_dir: str = "data/style_index"):
        self.root_dir = Path(__file__).resolve().parents[2]
        self.data_dir = self.root_dir / data_dir
        self.index_dir = self.root_dir / index_dir
        
        # 确保索引目录存在
        self.index_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化 txtai 向量库
        # 使用多语种的小型高效模型：paraphrase-multilingual-MiniLM-L12-v2
        # 支持中文，速度快，适合本地运行
        self.embeddings = Embeddings({
            "path": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            "content": True  # 允许存储文档内容
        })

    def chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """将长文本切分为块，保留一定重叠以保证上下文连贯性"""
        if not text:
            return []
            
        chunks = []
        # 按段落预切分
        paragraphs = text.split('\n')
        current_chunk = ""
        
        for p in paragraphs:
            p = p.strip()
            if not p:
                continue
                
            if len(current_chunk) + len(p) < chunk_size:
                current_chunk += p + "\n"
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                # 保留上一段的结尾作为 overlap 逻辑的一部分（简单实现：直接将当前长段落作为新块开始）
                current_chunk = p + "\n"
                
        if current_chunk:
            chunks.append(current_chunk.strip())
            
        return chunks

    def build_index(self):
        """遍历 data/reference_novels 下的所有 txt，构建向量索引"""
        if not self.data_dir.exists():
            logger.error(f"Data directory {self.data_dir} does not exist.")
            return

        documents = []
        doc_id = 0
        
        logger.info("Scanning local novels for indexing...")
        
        # 遍历所有风格标签目录
        for tag_dir in self.data_dir.iterdir():
            if not tag_dir.is_dir():
                continue
                
            style_tag = tag_dir.name
            
            # 遍历该风格下的所有小说
            for txt_file in tag_dir.glob("*.txt"):
                logger.info(f"Processing {txt_file.name} (Tag: {style_tag})")
                
                with open(txt_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                # 切分文本
                chunks = self.chunk_text(content)
                for chunk in chunks:
                    if len(chunk) < 50: # 忽略太短的无意义片段
                        continue
                        
                    documents.append({
                        "id": str(doc_id),
                        "text": chunk,
                        "tags": style_tag,
                        "source": txt_file.name
                    })
                    doc_id += 1

        if not documents:
            logger.warning("No documents found to index.")
            return

        logger.info(f"Building index for {len(documents)} chunks...")
        # txtai 6.x 中推荐直接传入字典列表或者使用 (id, text, None) 的形式
        # 为了支持元数据过滤，我们需要将文本和元数据平铺
        def generate_docs():
            for doc in documents:
                yield {
                    "id": doc["id"],
                    "text": doc["text"],
                    "tags": doc["tags"],
                    "source": doc["source"]
                }
                
        self.embeddings.index(generate_docs())
        
        index_path = str(self.index_dir)
        self.embeddings.save(index_path)
        logger.info(f"Index successfully saved to {index_path}")

    def auto_route_and_search(self, concept_query: str, genre: str, limit: int = 3) -> List[Dict[str, Any]]:
        """
        两阶段自动路由检索：
        阶段1：意图嗅探。按照标签传入的顺序优先级降级检索。
        阶段2：深度检索。锁定该锚点小说，精准提取其风格片段。
        """
        # 1. 解析 genre 标签顺序（按用户输入的权重优先级）
        raw_tags = re.split(r'[/,，、|]', genre) if genre else []
        valid_tags = [t.strip() for t in raw_tags if t.strip()]
        
        if not valid_tags:
            valid_tags = [None] # 退化为无标签检索
            
        broad_results = []
        used_tag = None
        
        # 按顺序降级检索，优先匹配前面的标签
        for tag in valid_tags:
            logger.info(f"Stage 1: Auto-routing with tag '{tag}' for concept: '{concept_query[:20]}...'")
            # 这里调用 _search，但为了防止 _search 内部再次拆分，我们确保 tag 是干净的单个标签
            broad_results = self._search(concept_query, limit=20, filter_tag=tag)
            if broad_results:
                used_tag = tag
                logger.info(f"Found {len(broad_results)} results using tag '{tag}'")
                break
                
        if not broad_results:
            # 最后保底：不带任何标签去搜全文库
            logger.info("Stage 1: No results found with specific tags. Falling back to global search.")
            broad_results = self._search(concept_query, limit=20, filter_tag=None)
            used_tag = None
            
        if not broad_results:
            logger.warning("Stage 1: Global search also returned no results.")
            return []
            
        # 2. 统计并选出最佳锚点小说（根据命中次数和分数加权）
        book_scores = {}
        for res in broad_results:
            source = res["source"]
            # 简单的打分策略：基础命中加分 + 相似度得分加成
            book_scores[source] = book_scores.get(source, 0) + 1 + res["score"]
            
        # 找到得分最高的书作为“风格锚点”
        best_book = max(book_scores.items(), key=lambda x: x[1])[0]
        logger.info(f"Stage 1 Result: Auto-selected '{best_book}' as the style anchor (Score: {book_scores[best_book]:.2f})")
        
        # 3. 阶段2：锁定该书进行精准的深度检索，只返回这本书里最匹配的段落
        logger.info(f"Stage 2: Deep extracting style chunks from '{best_book}'")
        final_results = self._search(concept_query, limit=limit, filter_tag=used_tag, filter_source=best_book)
        
        return final_results

    def _search(self, query: str, limit: int = 3, filter_tag: str = None, filter_source: str = None) -> List[Dict[str, Any]]:
        """
        内部的基础检索方法，支持标签和源文件的精确过滤。
        """
        # 加载索引
        index_path = str(self.index_dir)
        if not os.path.exists(index_path):
            logger.error("Index not found. Please build index first.")
            return []
            
        self.embeddings.load(index_path)
        
        # 构建 SQL WHERE 子句
        conditions = []
        if filter_tag:
            # 兼容多个标签拼接的情况 (例如 "科幻 / 赛博朋克 / 我的自定义标签")
            # 通过正则拆分常见的分隔符
            raw_tags = re.split(r'[/,，、|]', filter_tag)
            valid_tags = [t.strip() for t in raw_tags if t.strip()]
            
            if valid_tags:
                # 构建 OR 条件，只要命中其中任意一个标签即可
                tag_conditions = " OR ".join([f"tags = '{t}'" for t in valid_tags])
                conditions.append(f"({tag_conditions})")

        if filter_source:
            # 防止书名中有单引号导致 SQL 报错
            safe_source = filter_source.replace("'", "''")
            conditions.append(f"source = '{safe_source}'")
            
        where_clause = " AND ".join(conditions)
        
        # txtai SQL 语法
        if where_clause:
            query_str = f"SELECT id, text, score, tags, source FROM txtai WHERE similar('{query}') AND {where_clause} limit {limit}"
        else:
            query_str = f"SELECT id, text, score, tags, source FROM txtai WHERE similar('{query}') limit {limit}"
            
        results = self.embeddings.search(query_str)
        
        formatted_results = []
        for res in results:
            formatted_results.append({
                "score": res.get("score", 0.0),
                "text": res.get("text", ""),
                "source": res.get("source", "Unknown"),
                "tags": res.get("tags", "Unknown")
            })
            
        return formatted_results

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    indexer = StyleIndexer()
    indexer.build_index()
    
    # 测试检索
    print("\n--- Test Search ---")
    query = "男主角在危机中突然爆发，震惊全场"
    print(f"Query: {query}")
    results = indexer.auto_route_and_search(query, genre="玄幻", limit=2)
    for i, res in enumerate(results, 1):
        print(f"\nResult {i} (Score: {res['score']:.4f}, Source: {res['source']}, Tag: {res['tags']})")
        print(f"Text: {res['text'][:200]}...")