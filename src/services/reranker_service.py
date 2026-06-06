"""
Reranker 服务 - 重排序模型

功能：
- 加载 BGE-Reranker-v2-M3 模型
- 对检索结果进行重排序
- 提高检索精度
"""

import torch
import numpy as np
from typing import List, Dict, Tuple, Optional
from loguru import logger
from transformers import AutoTokenizer, AutoModelForSequenceClassification


class RerankerService:
    """
    Reranker 服务类
    
    使用 BGE-Reranker-v2-M3 模型对检索结果进行重排序
    """
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        model_path: Optional[str] = None,
        device: Optional[str] = None,
        batch_size: int = 64,
        max_length: int = 512
    ):
        """
        初始化 Reranker 服务
        
        Args:
            model_name: 模型名称
            model_path: 本地模型路径
            device: 设备（cuda/cpu）
            batch_size: 批处理大小
            max_length: 最大序列长度
        """
        self.model_name = model_name
        self.batch_size = batch_size
        self.max_length = max_length
        
        # 自动检测设备
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
        
        logger.info(f"初始化 Reranker 服务")
        logger.info(f"  - 模型: {model_name}")
        logger.info(f"  - 本地路径: {model_path}")
        logger.info(f"  - 设备: {self.device}")
        logger.info(f"  - Batch Size: {batch_size}")
        logger.info(f"  - Max Length: {max_length}")
        
        # 加载模型
        self._load_model(model_path)
    
    def _load_model(self, model_path: Optional[str] = None):
        """
        加载 Reranker 模型
        
        Args:
            model_path: 本地模型路径
        """
        try:
            import os
            
            if model_path and os.path.exists(model_path):
                logger.info(f"从本地路径加载模型: {model_path}")
                model_source = model_path
            else:
                logger.info(f"从 HuggingFace 加载模型: {self.model_name}")
                model_source = self.model_name
            
            # 加载 Tokenizer 和模型
            self.tokenizer = AutoTokenizer.from_pretrained(model_source)
            self.model = AutoModelForSequenceClassification.from_pretrained(model_source)
            
            # 移动到指定设备
            self.model.to(self.device)
            self.model.eval()
            
            logger.info(f"Reranker 模型加载成功")
            logger.info(f"  - 设备: {self.device}")
            
        except Exception as e:
            logger.error(f"Reranker 模型加载失败: {e}")
            raise
    
    def rerank(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        """
        对文档列表进行重排序
        
        Args:
            query: 查询文本
            documents: 候选文档列表
            top_k: 返回前 K 个结果（None 表示返回全部）
            
        Returns:
            [(原始索引, 重排序分数), ...] 按分数降序排列
        """
        if not documents:
            return []
        
        logger.debug(f"开始重排序: query='{query[:30]}...', docs={len(documents)}")
        
        # 构建输入对
        pairs = [(query, doc) for doc in documents]
        
        # 批量处理
        all_scores = []
        
        for i in range(0, len(pairs), self.batch_size):
            batch_pairs = pairs[i:i + self.batch_size]
            
            # Tokenize
            inputs = self.tokenizer(
                batch_pairs,
                padding=True,
                truncation=True,
                max_length=self.max_length,  # 使用配置的 max_length
                return_tensors='pt'
            ).to(self.device)
            
            # 推理
            with torch.no_grad():
                outputs = self.model(**inputs)
                scores = outputs.logits.squeeze(-1).cpu().numpy()
            
            all_scores.extend(scores.tolist())
        
        # 构建结果列表
        results = [(idx, score) for idx, score in enumerate(all_scores)]
        
        # 按分数降序排序
        results.sort(key=lambda x: x[1], reverse=True)
        
        # 截取 top_k
        if top_k is not None:
            results = results[:top_k]
        
        logger.debug(f"重排序完成，返回 {len(results)} 个结果")
        
        return results
    
    async def rerank_async(
        self,
        query: str,
        documents: List[str],
        top_k: Optional[int] = None
    ) -> List[Tuple[int, float]]:
        """
        异步重排序（在线程池中执行，避免阻塞事件循环）
        
        Args:
            query: 查询文本
            documents: 候选文档列表
            top_k: 返回前 K 个结果（None 表示返回全部）
            
        Returns:
            [(原始索引, 重排序分数), ...] 按分数降序排列
        """
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        # 在线程池中执行同步方法，避免阻塞事件循环
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=2) as executor:
            result = await loop.run_in_executor(
                executor,
                self.rerank,
                query,
                documents,
                top_k
            )
        
        return result
    
    def rerank_with_metadata(
        self,
        query: str,
        documents: List[str],
        metadatas: List[Dict],
        distances: List[float],
        top_k: Optional[int] = None
    ) -> Dict:
        """
        重排序并返回完整结果（包含元数据）
        
        Args:
            query: 查询文本
            documents: 候选文档列表
            metadatas: 元数据列表
            distances: 原始距离分数列表
            top_k: 返回前 K 个结果
            
        Returns:
            重排序后的完整结果字典
        """
        # 执行重排序
        ranked_results = self.rerank(query, documents, top_k)
        
        # DEBUG: 打印重排序后的文档（全量）
        logger.debug(f"\n{'='*80}")
        logger.debug(f"重排序结果 (query='{query[:50]}...')")
        logger.debug(f"{'='*80}")
        for rank_idx, (original_idx, rerank_score) in enumerate(ranked_results):
            doc_content = documents[original_idx]
            logger.debug(f"  [{rank_idx+1}] Score: {rerank_score:.4f} | Original Index: {original_idx}")
            logger.debug(f"      Content:\n{doc_content}")
            if metadatas and original_idx < len(metadatas):
                source_file = metadatas[original_idx].get('source_file', 'N/A')
                logger.debug(f"      Source: {source_file}")
            logger.debug(f"      {'-'*80}")
        logger.debug(f"{'='*80}\n")
        
        # 构建返回结果
        reranked_docs = []
        reranked_metadatas = []
        reranked_scores = []
        reranked_distances = []
        
        for original_idx, rerank_score in ranked_results:
            reranked_docs.append(documents[original_idx])
            reranked_metadatas.append(metadatas[original_idx])
            reranked_scores.append(rerank_score)
            reranked_distances.append(distances[original_idx])
        
        return {
            "documents": reranked_docs,
            "metadatas": reranked_metadatas,
            "scores": reranked_scores,
            "distances": reranked_distances,
            "count": len(reranked_docs)
        }
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            "model_name": self.model_name,
            "device": self.device,
            "batch_size": self.batch_size
        }


# 测试代码
if __name__ == "__main__":
    print("=" * 80)
    print("Reranker 服务测试")
    print("=" * 80)
    
    # 初始化服务
    reranker = RerankerService(
        model_name="BAAI/bge-reranker-v2-m3",
        model_path="./model_cache/BAAI/bge-reranker-v2-m3",
        device="cuda",
        batch_size=32
    )
    
    # 测试重排序
    query = "消防法规定单位和个人有什么义务？"
    
    documents = [
        "消防法第五条规定，任何单位和个人都有维护消防安全、保护消防设施、预防火灾、报告火警的义务。",
        "建筑法规定，建筑工程应当符合国家的消防安全标准。",
        "消防法第十六条规定，机关、团体、企业、事业等单位应当履行下列消防安全职责：（一）落实消防安全责任制...",
        "道路交通安全法规定，车辆应当遵守交通规则。",
        "消防法第四十四条规定，任何人发现火灾都应当立即报警。"
    ]
    
    print(f"\n查询: {query}\n")
    print("重排序前:")
    for i, doc in enumerate(documents):
        print(f"  [{i}] {doc[:60]}...")
    
    # 执行重排序
    print("\n重排序后:")
    results = reranker.rerank(query, documents)
    
    for i, (idx, score) in enumerate(results):
        print(f"  [{i}] 分数: {score:.4f} | 原文档[{idx}] | {documents[idx][:60]}...")
    
    print("\n✅ 测试完成！")
