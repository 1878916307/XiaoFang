"""
Redis 语义缓存管理器

功能：
- 精确匹配缓存（MD5 hash）
- 语义相似缓存（向量相似度）
- TTL 管理
- 命中率统计
"""

import hashlib
import json
import time
import numpy as np
from typing import Optional, Dict, Any, List
from loguru import logger

try:
    import redis
    from redis.commands.search.field import TextField, VectorField, NumericField
    from redis.commands.search.indexDefinition import IndexDefinition, IndexType
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    logger.warning("redis 未安装，缓存功能不可用")


class RedisCacheManager:
    """
    Redis 缓存管理器
    
    支持：
    - 精确匹配缓存（O(1) 查找）
    - 语义相似缓存（向量检索）
    - 自动过期（TTL）
    """
    
    def __init__(
        self,
        redis_nodes: List[str],
        exact_match_ttl: int = 604800,  # 7天
        semantic_ttl: int = 86400,      # 24小时
        similarity_threshold: float = 0.95
    ):
        """
        初始化 Redis 缓存
        
        Args:
            redis_nodes: Redis 节点列表 ["ip:port", ...]
            exact_match_ttl: 精确匹配缓存 TTL（秒）
            semantic_ttl: 语义缓存 TTL（秒）
            similarity_threshold: 语义相似度阈值
        """
        if not REDIS_AVAILABLE:
            raise ImportError("请安装 redis: pip install redis")
        
        self.exact_match_ttl = exact_match_ttl
        self.semantic_ttl = semantic_ttl
        self.similarity_threshold = similarity_threshold
        
        # 连接 Redis Cluster
        self.redis_client = self._connect_cluster(redis_nodes)
        
        # 创建语义缓存索引
        self._create_semantic_index()
        
        # 统计信息
        self.stats = {
            "exact_hits": 0,
            "semantic_hits": 0,
            "misses": 0
        }
        
        logger.info(f"✅ Redis 缓存管理器已初始化 (nodes={len(redis_nodes)})")
    
    def _connect_cluster(self, nodes: List[str]) -> redis.Redis:
        """连接 Redis Cluster"""
        try:
            # 解析节点列表
            startup_nodes = []
            for node in nodes:
                host, port = node.split(":")
                startup_nodes.append({"host": host, "port": int(port)})
            
            # 创建集群连接
            from redis.cluster import RedisCluster, ClusterNode
            
            cluster_nodes = [
                ClusterNode(node["host"], node["port"])
                for node in startup_nodes
            ]
            
            client = RedisCluster(
                startup_nodes=cluster_nodes,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5
            )
            
            # 测试连接
            client.ping()
            logger.info(f"✅ Redis Cluster 连接成功")
            
            return client
            
        except Exception as e:
            logger.error(f"❌ Redis Cluster 连接失败: {e}")
            raise
    
    def _create_semantic_index(self):
        """创建语义缓存的向量索引"""
        try:
            from redis.commands.search.field import VectorField
            
            # 检查索引是否已存在
            try:
                self.redis_client.ft("idx:semantic_cache").info()
                logger.info("✅ 语义缓存索引已存在")
                return
            except:
                pass
            
            # 定义索引 schema
            schema = (
                TextField("question"),
                VectorField(
                    "question_vector",
                    "HNSW",
                    {
                        "TYPE": "FLOAT32",
                        "DIM": 1024,
                        "DISTANCE_METRIC": "COSINE"
                    }
                ),
                TextField("answer"),
                NumericField("timestamp"),
                NumericField("hit_count")
            )
            
            # 创建索引
            definition = IndexDefinition(
                prefix=["cache:semantic:"],
                index_type=IndexType.HASH
            )
            
            self.redis_client.ft("idx:semantic_cache").create_index(
                schema,
                definition=definition
            )
            
            logger.info("✅ 语义缓存索引创建成功")
            
        except Exception as e:
            logger.warning(f"⚠️ 语义缓存索引创建失败: {e}")
    
    def get_exact_match(self, question: str) -> Optional[str]:
        """
        精确匹配查询
        
        Args:
            question: 用户问题
            
        Returns:
            缓存的答案，或 None
        """
        try:
            key = f"cache:exact:{hashlib.md5(question.encode()).hexdigest()}"
            result = self.redis_client.get(key)
            
            if result:
                self.stats["exact_hits"] += 1
                logger.debug(f"✅ 精确匹配缓存命中")
                return result
            
            return None
            
        except Exception as e:
            logger.error(f"❌ 精确匹配查询失败: {e}")
            return None
    
    def set_exact_match(self, question: str, answer: str):
        """
        设置精确匹配缓存
        
        Args:
            question: 用户问题
            answer: 答案
        """
        try:
            key = f"cache:exact:{hashlib.md5(question.encode()).hexdigest()}"
            self.redis_client.setex(key, self.exact_match_ttl, answer)
            logger.debug(f"✅ 精确匹配缓存已设置")
            
        except Exception as e:
            logger.error(f"❌ 设置精确匹配缓存失败: {e}")
    
    def search_semantic(self, query_vector: np.ndarray, top_k: int = 1) -> Optional[Dict[str, Any]]:
        """
        语义相似搜索
        
        Args:
            query_vector: 查询向量
            top_k: 返回结果数量
            
        Returns:
            最相似的缓存结果，或 None
        """
        try:
            from redis.commands.search.query import Query
            
            # 构建 KNN 查询
            query = Query(
                f"*=>[KNN {top_k} @question_vector $vec AS score]"
            ).return_fields(
                "question", "answer", "score"
            ).sort_by("score").dialect(2)
            
            # 执行搜索
            results = self.redis_client.ft("idx:semantic_cache").search(
                query,
                query_params={"vec": query_vector.astype(np.float32).tobytes()}
            )
            
            # 解析结果
            if results.docs:
                doc = results.docs[0]
                similarity = 1 - float(doc.score)  # 转换为相似度
                
                if similarity >= self.similarity_threshold:
                    self.stats["semantic_hits"] += 1
                    logger.info(f"✅ 语义缓存命中 (相似度: {similarity:.3f})")
                    
                    return {
                        "question": doc.question,
                        "answer": doc.answer,
                        "similarity": similarity
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"❌ 语义搜索失败: {e}")
            return None
    
    def add_semantic_cache(
        self,
        question: str,
        answer: str,
        vector: np.ndarray
    ):
        """
        添加语义缓存
        
        Args:
            question: 用户问题
            answer: 答案
            vector: 问题向量
        """
        try:
            import hashlib
            
            # 生成唯一 ID
            cache_id = hashlib.md5(question.encode()).hexdigest()
            key = f"cache:semantic:{cache_id}"
            
            # 存入 Redis Hash
            self.redis_client.hset(key, mapping={
                "question": question,
                "question_vector": vector.astype(np.float32).tobytes(),
                "answer": answer,
                "timestamp": str(int(time.time())),
                "hit_count": "0"
            })
            
            # 设置 TTL
            self.redis_client.expire(key, self.semantic_ttl)
            
            logger.debug(f"✅ 语义缓存已添加")
            
        except Exception as e:
            logger.error(f"❌ 添加语义缓存失败: {e}")
    
    def get_stats(self) -> Dict[str, int]:
        """获取缓存统计信息"""
        total = sum(self.stats.values())
        hit_rate = (self.stats["exact_hits"] + self.stats["semantic_hits"]) / total if total > 0 else 0
        
        return {
            **self.stats,
            "total_queries": total,
            "hit_rate": f"{hit_rate:.2%}"
        }
    
    def clear_all(self):
        """清空所有缓存（慎用）"""
        try:
            # 删除精确匹配缓存
            keys = self.redis_client.keys("cache:exact:*")
            if keys:
                self.redis_client.delete(*keys)
            
            # 删除语义缓存
            keys = self.redis_client.keys("cache:semantic:*")
            if keys:
                self.redis_client.delete(*keys)
            
            logger.info("✅ 所有缓存已清空")
            
        except Exception as e:
            logger.error(f"❌ 清空缓存失败: {e}")
