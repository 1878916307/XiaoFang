"""
向量数据库服务 - ChromaDB 集成

功能：
- 初始化 ChromaDB
- 创建和管理 Collection
- 存储和检索向量
- 相似度搜索
- 元数据过滤
"""

import os
import uuid
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from loguru import logger
import chromadb
from chromadb.config import Settings


@dataclass
class SearchResult:
    """搜索结果"""
    ids: List[str]                      # 文档ID列表
    distances: List[float]              # 距离分数列表
    documents: List[str]                # 文档内容列表
    metadatas: List[Dict]               # 元数据列表
    
    @property
    def count(self) -> int:
        return len(self.ids)


class VectorDatabase:
    """
    向量数据库服务类
    
    基于 ChromaDB 实现，支持：
    - 向量存储和索引
    - 相似度检索
    - 元数据过滤
    - 批量操作
    """
    
    def __init__(
        self,
        persist_directory: str = "./vector_store/chroma_db",
        collection_name: str = "fire_safety_docs",
        embedding_dimension: int = 1024,
        hnsw_params: Optional[Dict] = None
    ):
        """
        初始化向量数据库
        
        Args:
            persist_directory: 持久化目录
            collection_name: Collection 名称
            embedding_dimension: 向量维度
            hnsw_params: HNSW 索引参数
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.embedding_dimension = embedding_dimension
        
        # HNSW 默认参数（使用与配置文件一致的命名）
        self.hnsw_params = hnsw_params or {
            "M": 16,                    # 每个节点的连接数
            "ef_construction": 200,     # 构建时的搜索深度
            "ef_search": 100            # 搜索时的搜索深度
        }
        
        logger.info(f"初始化向量数据库")
        logger.info(f"  - 持久化目录: {persist_directory}")
        logger.info(f"  - Collection: {collection_name}")
        logger.info(f"  - 向量维度: {embedding_dimension}")
        
        # 初始化客户端
        self._init_client()
        
        # 获取或创建 Collection
        self.collection = self._get_or_create_collection()
        
    def _init_client(self):
        """初始化 ChromaDB 客户端"""
        try:
            # 确保持久化目录存在
            os.makedirs(self.persist_directory, exist_ok=True)
            
            # 创建持久化客户端
            self.client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )
            
            logger.info("ChromaDB 客户端初始化成功")
            
        except Exception as e:
            logger.error(f"ChromaDB 初始化失败: {e}")
            raise
    
    def _get_or_create_collection(self):
        """
        获取或创建 Collection
        
        Returns:
            ChromaDB Collection 对象
        """
        try:
            # 尝试获取现有 Collection
            collection = self.client.get_collection(
                name=self.collection_name,
                embedding_function=None  # 使用预计算的向量
            )
            logger.info(f"找到现有 Collection: {self.collection_name}")
            
        except Exception:
            # 创建新 Collection
            collection = self.client.create_collection(
                name=self.collection_name,
                metadata={
                    "dimension": self.embedding_dimension,
                    "hnsw:space": "cosine",                                    # 余弦相似度
                    "hnsw:construction_ef": self.hnsw_params.get("ef_construction", 200),
                    "hnsw:M": self.hnsw_params.get("M", 16),
                    "hnsw:search_ef": self.hnsw_params.get("ef_search", 100)
                },
                embedding_function=None  # 使用预计算的向量
            )
            logger.info(f"创建新 Collection: {self.collection_name}")
        
        return collection
    
    def add_documents(
        self,
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict],
        ids: Optional[List[str]] = None
    ) -> bool:
        """
        添加文档到向量数据库
        
        Args:
            embeddings: 向量列表 (n_docs, dimension)
            documents: 文档内容列表
            metadatas: 元数据列表
            ids: 文档ID列表（可选，自动生成）
            
        Returns:
            是否成功
        """
        if not embeddings:
            logger.warning("没有文档需要添加")
            return False
        
        n_docs = len(embeddings)
        
        # 生成 ID（如果未提供）
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in range(n_docs)]
        
        # 验证输入
        assert len(embeddings) == len(documents), "embeddings 和 documents 数量不一致"
        assert len(embeddings) == len(metadatas), "embeddings 和 metadatas 数量不一致"
        assert len(embeddings) == len(ids), "embeddings 和 ids 数量不一致"
        
        try:
            # ChromaDB 批量添加限制：单次最多 41666 个文档
            # 如果超过限制，需要分批添加
            MAX_BATCH_SIZE = 40000  # 留一些余量
            
            if n_docs <= MAX_BATCH_SIZE:
                # 小批量，直接添加
                self.collection.add(
                    embeddings=embeddings,
                    documents=documents,
                    metadatas=metadatas,
                    ids=ids
                )
                logger.info(f"成功添加 {n_docs} 个文档到向量数据库")
            else:
                # 大批量，分批添加
                logger.info(f"文档数量 {n_docs} 超过单次限制，分 {((n_docs - 1) // MAX_BATCH_SIZE) + 1} 批添加")
                total_added = 0
                for i in range(0, n_docs, MAX_BATCH_SIZE):
                    batch_end = min(i + MAX_BATCH_SIZE, n_docs)
                    batch_size = batch_end - i
                    
                    self.collection.add(
                        embeddings=embeddings[i:batch_end],
                        documents=documents[i:batch_end],
                        metadatas=metadatas[i:batch_end],
                        ids=ids[i:batch_end]
                    )
                    
                    total_added += batch_size
                    logger.info(f"批次 {i // MAX_BATCH_SIZE + 1}: 添加 {batch_size} 个文档 ({total_added}/{n_docs})")
                
                logger.info(f"✅ 所有批次添加完成，共 {total_added} 个文档")
            
            return True
            
        except Exception as e:
            logger.error(f"添加文档失败: {e}")
            return False
    
    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_metadata: Optional[Dict] = None
    ) -> SearchResult:
        """
        相似度搜索
        
        Args:
            query_embedding: 查询向量
            top_k: 返回结果数量
            filter_metadata: 元数据过滤条件
            
        Returns:
            搜索结果
        """
        try:
            # 确保 query_embedding 是 1 维列表
            if isinstance(query_embedding, list):
                # 如果是嵌套列表 [[...]], 取第一个元素
                if len(query_embedding) > 0 and isinstance(query_embedding[0], list):
                    query_embedding = query_embedding[0]
            
            # 构建查询参数
            query_params = {
                "query_embeddings": query_embedding,  # 直接使用 1 维列表
                "n_results": top_k,
                "include": ["distances", "documents", "metadatas"]
            }
            
            # 添加过滤条件
            if filter_metadata:
                query_params["where"] = filter_metadata
            
            # 执行查询
            results = self.collection.query(**query_params)
            
            # 解析结果
            search_result = SearchResult(
                ids=results["ids"][0],
                distances=results["distances"][0],
                documents=results["documents"][0],
                metadatas=results["metadatas"][0]
            )
            
            logger.debug(f"搜索完成，返回 {search_result.count} 个结果")
            
            return search_result
            
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            raise
    
    def delete_documents(self, ids: List[str]) -> bool:
        """
        删除文档
        
        Args:
            ids: 要删除的文档ID列表
            
        Returns:
            是否成功
        """
        try:
            self.collection.delete(ids=ids)
            logger.info(f"成功删除 {len(ids)} 个文档")
            return True
        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            return False
    
    def get_document_count(self) -> int:
        """获取文档总数"""
        try:
            return self.collection.count()
        except Exception as e:
            logger.error(f"获取文档数量失败: {e}")
            return 0
    
    def clear_collection(self) -> bool:
        """清空 Collection"""
        try:
            self.client.delete_collection(name=self.collection_name)
            self.collection = self._get_or_create_collection()
            logger.info(f"已清空 Collection: {self.collection_name}")
            return True
        except Exception as e:
            logger.error(f"清空 Collection 失败: {e}")
            return False
    
    def get_collection_info(self) -> Dict:
        """获取 Collection 信息"""
        return {
            "name": self.collection_name,
            "count": self.get_document_count(),
            "dimension": self.embedding_dimension,
            "persist_directory": self.persist_directory,
            "hnsw_params": self.hnsw_params
        }


# RAG 检索器 - 整合 Embedding 和向量数据库
class RAGRetriever:
    """
    RAG 检索器
    
    整合 Embedding 服务和向量数据库，提供完整的检索功能
    """
    
    def __init__(
        self,
        embedding_service,
        vector_db: VectorDatabase,
        top_k: int = 5
    ):
        """
        初始化 RAG 检索器
        
        Args:
            embedding_service: Embedding 服务实例
            vector_db: 向量数据库实例
            top_k: 默认返回结果数量
        """
        self.embedding_service = embedding_service
        self.vector_db = vector_db
        self.top_k = top_k
        
        logger.info("RAG 检索器初始化完成")
    
    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_metadata: Optional[Dict] = None
    ) -> SearchResult:
        """
        检索相关文档
        
        Args:
            query: 查询文本
            top_k: 返回结果数量（可选）
            filter_metadata: 元数据过滤条件
            
        Returns:
            搜索结果
        """
        top_k = top_k or self.top_k
        
        # 1. 向量化查询
        query_embedding = self.embedding_service.encode(query)
        
        # 2. 相似度搜索
        results = self.vector_db.search(
            query_embedding=query_embedding.tolist(),
            top_k=top_k,
            filter_metadata=filter_metadata
        )
        
        logger.info(f"检索完成: query='{query[:30]}...', results={results.count}")
        
        return results
    
    async def retrieve_async(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_metadata: Optional[Dict] = None
    ) -> SearchResult:
        """
        异步检索相关文档（支持批量编码）
        
        Args:
            query: 查询文本
            top_k: 返回结果数量（可选）
            filter_metadata: 元数据过滤条件
            
        Returns:
            搜索结果
        """
        top_k = top_k or self.top_k
        
        # 1. 向量化查询（使用批量编码服务或普通编码）
        if hasattr(self.embedding_service, 'encode') and callable(getattr(self.embedding_service, 'encode')):
            # 检查是否是 BatchEmbeddingService
            import asyncio
            from inspect import iscoroutinefunction
            
            if iscoroutinefunction(self.embedding_service.encode):
                # 使用异步编码（批量编码服务）
                query_embedding = await self.embedding_service.encode(query)
            else:
                # 使用同步编码
                query_embedding = self.embedding_service.encode(query)
        else:
            query_embedding = self.embedding_service.encode(query)
        
        # 2. 相似度搜索
        results = self.vector_db.search(
            query_embedding=query_embedding.tolist() if hasattr(query_embedding, 'tolist') else query_embedding,
            top_k=top_k,
            filter_metadata=filter_metadata
        )
        
        logger.info(f"检索完成: query='{query[:30]}...', results={results.count}")
        
        return results
    
    def add_documents(
        self,
        texts: List[str],
        metadatas: List[Dict],
        ids: Optional[List[str]] = None
    ) -> bool:
        """
        添加文档（自动向量化）
        
        Args:
            texts: 文本列表
            metadatas: 元数据列表
            ids: 文档ID列表（可选）
            
        Returns:
            是否成功
        """
        # 1. 批量向量化
        logger.info(f"开始向量化 {len(texts)} 个文档")
        embeddings = self.embedding_service.encode_batch(
            texts,
            callback=lambda current, total: logger.info(f"进度: {current}/{total}")
        )
        
        # 2. 添加到向量数据库
        success = self.vector_db.add_documents(
            embeddings=embeddings.tolist(),
            documents=texts,
            metadatas=metadatas,
            ids=ids
        )
        
        if success:
            logger.info(f"成功添加 {len(texts)} 个文档")
        
        return success


# 测试代码
if __name__ == "__main__":
    print("=" * 80)
    print("向量数据库服务测试")
    print("=" * 80)
    
    # 初始化向量数据库
    db = VectorDatabase(
        persist_directory="./vector_store/test_db",
        collection_name="test_collection",
        embedding_dimension=1024
    )
    
    # 测试添加文档
    print("\n【测试 1】添加文档")
    test_embeddings = [[0.1] * 1024, [0.2] * 1024, [0.3] * 1024]
    test_documents = [
        "消防法规定，任何单位和个人都有维护消防安全的义务",
        "建筑物应当符合消防技术标准和管理规定",
        "消防设施应当定期检测和维护保养"
    ]
    test_metadatas = [
        {"source": "消防法", "page": 1},
        {"source": "建筑规范", "page": 2},
        {"source": "设施管理", "page": 3}
    ]
    
    success = db.add_documents(
        embeddings=test_embeddings,
        documents=test_documents,
        metadatas=test_metadatas
    )
    print(f"添加成功: {success}")
    print(f"文档总数: {db.get_document_count()}")
    
    # 测试搜索
    print("\n【测试 2】相似度搜索")
    query_embedding = [0.15] * 1024
    results = db.search(query_embedding=query_embedding, top_k=3)
    
    print(f"返回结果数: {results.count}")
    for i, (doc, dist, meta) in enumerate(zip(results.documents, results.distances, results.metadatas)):
        print(f"  [{i}] 距离: {dist:.4f} | 来源: {meta.get('source')} | 内容: {doc[:40]}...")
    
    # 测试 Collection 信息
    print("\n【Collection 信息】")
    info = db.get_collection_info()
    for key, value in info.items():
        print(f"  {key}: {value}")
    
    # 清理测试数据
    print("\n【清理】删除测试数据库")
    import shutil
    test_dir = "./vector_store/test_db"
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)
        print(f"已删除: {test_dir}")
    
    print("\n✅ 所有测试完成！")

