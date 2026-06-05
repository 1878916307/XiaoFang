"""
Qdrant 向量数据库适配器

功能：
- 替代 ChromaDB，支持分布式集群
- 自动分片和副本
- 高可用和弹性扩容
"""

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from loguru import logger


@dataclass
class SearchResult:
    """搜索结果"""
    ids: List[str]
    distances: List[float]
    documents: List[str]
    metadatas: List[Dict]
    
    @property
    def count(self) -> int:
        return len(self.ids)


class QdrantVectorDB:
    """
    Qdrant 向量数据库
    
    特性：
    - 支持分布式集群
    - 自动数据分片和复制
    - HNSW 索引，高性能检索
    - HTTP/gRPC 双协议支持
    """
    
    def __init__(
        self,
        url: str = "http://localhost:6333",
        collection_name: str = "fire_safety_docs",
        vector_size: int = 1024,
        replication_factor: int = 3,
        shard_number: int = 3
    ):
        """
        初始化 Qdrant 数据库
        
        Args:
            url: Qdrant 服务器地址
            collection_name: 集合名称
            vector_size: 向量维度
            replication_factor: 副本数量
            shard_number: 分片数量
        """
        self.url = url
        self.collection_name = collection_name
        self.vector_size = vector_size
        self.replication_factor = replication_factor
        self.shard_number = shard_number
        
        logger.info(f"初始化 Qdrant 向量数据库")
        logger.info(f"  - URL: {url}")
        logger.info(f"  - 集合: {collection_name}")
        logger.info(f"  - 向量维度: {vector_size}")
        logger.info(f"  - 副本数: {replication_factor}")
        logger.info(f"  - 分片数: {shard_number}")
        
        # 创建客户端
        self.client = QdrantClient(url=url)
        
        # 初始化集合
        self._init_collection()
    
    def _init_collection(self):
        """创建或获取集合"""
        try:
            # 检查集合是否存在
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if self.collection_name not in collection_names:
                # 创建新集合
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=self.vector_size,
                        distance=Distance.COSINE  # 余弦相似度
                    ),
                    replication_factor=self.replication_factor,
                    shard_number=self.shard_number
                )
                logger.info(f"✓ 创建新集合: {self.collection_name}")
            else:
                logger.info(f"✓ 使用现有集合: {self.collection_name}")
        
        except Exception as e:
            logger.error(f"集合初始化失败: {e}")
            raise
    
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
            import uuid
            ids = [str(uuid.uuid4()) for _ in range(n_docs)]
        
        # 验证输入
        assert len(embeddings) == len(documents), "embeddings 和 documents 数量不一致"
        assert len(embeddings) == len(metadatas), "embeddings 和 metadatas 数量不一致"
        assert len(embeddings) == len(ids), "embeddings 和 ids 数量不一致"
        
        try:
            # 构建 Points
            points = []
            for i, (emb, doc, meta, doc_id) in enumerate(zip(embeddings, documents, metadatas, ids)):
                points.append(PointStruct(
                    id=doc_id,
                    vector=emb,
                    payload={
                        "document": doc,
                        **meta
                    }
                ))
            
            # 批量上传
            self.client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True  # 等待写入完成
            )
            
            logger.info(f"✓ 成功添加 {n_docs} 个文档到 Qdrant")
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
            # 构建过滤条件
            query_filter = None
            if filter_metadata:
                conditions = []
                for key, value in filter_metadata.items():
                    conditions.append(
                        FieldCondition(
                            key=key,
                            match=MatchValue(value=value)
                        )
                    )
                query_filter = Filter(must=conditions)
            
            # 执行搜索
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_embedding,
                limit=top_k,
                query_filter=query_filter,
                with_payload=True,
                with_vectors=False
            )
            
            # 解析结果
            search_result = SearchResult(
                ids=[str(r.id) for r in results],
                distances=[r.score for r in results],  # Qdrant 返回的是相似度分数
                documents=[r.payload.get("document", "") for r in results],
                metadatas=[r.payload for r in results]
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
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=ids,
                wait=True
            )
            
            logger.info(f"✓ 成功删除 {len(ids)} 个文档")
            return True
        
        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            return False
    
    def get_document_count(self) -> int:
        """获取文档总数"""
        try:
            info = self.client.get_collection(self.collection_name)
            return info.points_count
        except Exception as e:
            logger.error(f"获取文档数量失败: {e}")
            return 0
    
    def clear_collection(self) -> bool:
        """清空集合"""
        try:
            self.client.delete_collection(self.collection_name)
            self._init_collection()  # 重新创建
            logger.info(f"✓ 集合已清空: {self.collection_name}")
            return True
        except Exception as e:
            logger.error(f"清空集合失败: {e}")
            return False
    
    def get_collection_info(self) -> Dict[str, Any]:
        """获取集合信息"""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "points_count": info.points_count,
                "vectors_count": info.vectors_count,
                "status": info.status,
                "replication_factor": self.replication_factor,
                "shard_number": self.shard_number
            }
        except Exception as e:
            logger.error(f"获取集合信息失败: {e}")
            return {}
