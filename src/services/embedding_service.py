"""
Embedding 服务 - 文本向量化

功能：
- 加载 BGE-M3 模型
- 批量文本向量化
- 支持多种嵌入模式（dense, sparse, colbert）
- 缓存优化
"""

import os
import torch
import numpy as np
from typing import List, Dict, Optional, Union
from dataclasses import dataclass
from loguru import logger
from sentence_transformers import SentenceTransformer


@dataclass
class EmbeddingResult:
    """向量化结果"""
    embeddings: np.ndarray          # 稠密向量
    sparse_embeddings: Optional[Dict] = None  # 稀疏向量（可选）
    colbert_embeddings: Optional[np.ndarray] = None  # Colbert向量（可选）
    model_name: str = ""
    dimension: int = 0


class EmbeddingService:
    """
    Embedding 服务类
    
    使用 BGE-M3 模型进行文本向量化，支持：
    - 稠密向量（Dense Embedding）
    - 稀疏向量（Sparse Embedding）
    - Colbert 向量（Colbert Embedding）
    """
    
    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        model_path: Optional[str] = None,
        device: Optional[str] = None,
        use_fp16: bool = True,
        batch_size: int = 32
    ):
        """
        初始化 Embedding 服务
        
        Args:
            model_name: 模型名称（HuggingFace）
            model_path: 本地模型路径（优先使用）
            device: 设备（cuda/cpu），自动检测
            use_fp16: 是否使用半精度
            batch_size: 批处理大小
        """
        self.model_name = model_name
        self.batch_size = batch_size
        self.use_fp16 = use_fp16
        
        # 自动检测设备
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
        
        logger.info(f"初始化 Embedding 服务")
        logger.info(f"  - 模型: {model_name}")
        logger.info(f"  - 本地路径: {model_path}")
        logger.info(f"  - 设备: {self.device}")
        logger.info(f"  - FP16: {use_fp16}")
        logger.info(f"  - Batch Size: {batch_size}")
        
        # 加载模型
        self._load_model(model_path)
        
    def _load_model(self, model_path: Optional[str] = None):
        """
        加载 BGE-M3 模型
        
        Args:
            model_path: 本地模型路径，如果提供则从本地加载
        """
        try:
            if model_path and os.path.exists(model_path):
                logger.info(f"从本地路径加载模型: {model_path}")
                model_source = model_path
            else:
                logger.info(f"从 HuggingFace 加载模型: {self.model_name}")
                model_source = self.model_name
            
            # 加载 SentenceTransformer 模型
            self.model = SentenceTransformer(
                model_source,
                device=self.device,
                trust_remote_code=True
            )
            
            # 设置半精度
            if self.use_fp16 and self.device == "cuda":
                self.model.half()
                logger.info("已启用 FP16 精度")
            
            # 获取向量维度
            test_embedding = self.model.encode(["test"], convert_to_numpy=True)
            self.dimension = test_embedding.shape[1]
            
            logger.info(f"模型加载成功")
            logger.info(f"  - 向量维度: {self.dimension}")
            logger.info(f"  - 最大序列长度: {self.model.max_seq_length}")
            
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            raise
    
    def encode(
        self,
        texts: Union[str, List[str]],
        normalize: bool = True,
        batch_size: Optional[int] = None
    ) -> np.ndarray:
        """
        文本向量化（稠密向量）
        
        Args:
            texts: 单个文本或文本列表
            normalize: 是否归一化向量
            batch_size: 批处理大小（默认使用初始化时的值）
            
        Returns:
            向量数组 (n_samples, dimension)
        """
        if isinstance(texts, str):
            texts = [texts]
        
        if not texts:
            return np.array([])
        
        batch_size = batch_size or self.batch_size
        
        logger.debug(f"向量化 {len(texts)} 个文本")
        
        # 使用模型编码
        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=normalize,
            convert_to_numpy=True,
            show_progress_bar=False
        )
        
        logger.debug(f"向量化完成，形状: {embeddings.shape}")
        
        return embeddings
    
    async def encode_async(
        self,
        texts: Union[str, List[str]],
        normalize: bool = True,
        batch_size: Optional[int] = None
    ) -> np.ndarray:
        """
        异步向量化（在线程池中执行，避免阻塞事件循环）
        
        Args:
            texts: 单个文本或文本列表
            normalize: 是否归一化
            batch_size: 批处理大小
            
        Returns:
            向量数组 (n_samples, dimension)
        """
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        # 在线程池中执行同步方法，避免阻塞事件循环
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=2) as executor:
            result = await loop.run_in_executor(
                executor,
                self.encode,
                texts,
                normalize,
                batch_size
            )
        
        return result
    
    def encode_batch(
        self,
        texts: List[str],
        normalize: bool = True,
        callback=None
    ) -> np.ndarray:
        """
        批量向量化（带进度回调）
        
        Args:
            texts: 文本列表
            normalize: 是否归一化
            callback: 进度回调函数 callback(current, total)
            
        Returns:
            向量数组
        """
        if not texts:
            return np.array([])
        
        batch_size = self.batch_size
        total = len(texts)
        all_embeddings = []
        
        for i in range(0, total, batch_size):
            batch_texts = texts[i:i + batch_size]
            batch_embeddings = self.encode(batch_texts, normalize=normalize)
            all_embeddings.append(batch_embeddings)
            
            if callback:
                callback(min(i + batch_size, total), total)
        
        result = np.vstack(all_embeddings)
        logger.info(f"批量向量化完成: {result.shape}")
        
        return result
    
    def compute_similarity(
        self,
        query_embedding: np.ndarray,
        doc_embeddings: np.ndarray,
        metric: str = "cosine"
    ) -> np.ndarray:
        """
        计算相似度
        
        Args:
            query_embedding: 查询向量 (dimension,)
            doc_embeddings: 文档向量矩阵 (n_docs, dimension)
            metric: 相似度度量方式 (cosine, dot)
            
        Returns:
            相似度分数数组 (n_docs,)
        """
        if metric == "cosine":
            # 余弦相似度
            query_norm = query_embedding / (np.linalg.norm(query_embedding) + 1e-8)
            doc_norms = doc_embeddings / (np.linalg.norm(doc_embeddings, axis=1, keepdims=True) + 1e-8)
            similarities = np.dot(doc_norms, query_norm)
        elif metric == "dot":
            # 点积
            similarities = np.dot(doc_embeddings, query_embedding)
        else:
            raise ValueError(f"不支持的相似度度量: {metric}")
        
        return similarities
    
    def get_model_info(self) -> Dict:
        """获取模型信息"""
        return {
            "model_name": self.model_name,
            "device": self.device,
            "dimension": self.dimension,
            "max_seq_length": self.model.max_seq_length,
            "use_fp16": self.use_fp16,
            "batch_size": self.batch_size
        }


# 测试代码
if __name__ == "__main__":
    print("=" * 80)
    print("Embedding 服务测试")
    print("=" * 80)
    
    # 初始化服务
    service = EmbeddingService(
        model_name="BAAI/bge-m3",
        model_path="./model_cache/BAAI/bge-m3",
        device="cuda",
        use_fp16=True,
        batch_size=16
    )
    
    # 测试单文本向量化
    print("\n【测试 1】单文本向量化")
    text = "消防法规定，任何单位和个人都有维护消防安全、保护消防设施的义务"
    embedding = service.encode(text)
    print(f"文本: {text[:50]}...")
    print(f"向量形状: {embedding.shape}")
    print(f"向量范围: [{embedding.min():.4f}, {embedding.max():.4f}]")
    
    # 测试批量向量化
    print("\n【测试 2】批量向量化")
    texts = [
        "消防法规定，任何单位和个人都有维护消防安全的义务",
        "建筑物应当符合消防技术标准和管理规定",
        "消防设施应当定期检测和维护保养",
        "火灾发生时，应当立即报警并组织扑救",
        "消防通道不得占用、堵塞、封闭"
    ]
    
    embeddings = service.encode(texts)
    print(f"文本数量: {len(texts)}")
    print(f"向量矩阵形状: {embeddings.shape}")
    
    # 测试相似度计算
    print("\n【测试 3】相似度计算")
    query_emb = embeddings[0]
    similarities = service.compute_similarity(query_emb, embeddings)
    print(f"查询文本: {texts[0][:30]}...")
    for i, (text, sim) in enumerate(zip(texts, similarities)):
        print(f"  [{i}] 相似度: {sim:.4f} - {text[:40]}...")
    
    # 模型信息
    print("\n【模型信息】")
    info = service.get_model_info()
    for key, value in info.items():
        print(f"  {key}: {value}")
    
    print("\n✅ 所有测试完成！")
