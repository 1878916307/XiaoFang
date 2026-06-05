"""
API 限流中间件

功能：
- 基于 slowapi + Redis 实现分布式限流
- 支持全局限流和每 IP 限流
- 滑动窗口算法
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from redis.cluster import RedisCluster, ClusterNode
from loguru import logger
from typing import List


def create_limiter(redis_nodes: List[str], default_limits: List[str] = None):
    """
    创建 SlowAPI 限流器
    
    Args:
        redis_nodes: Redis 节点列表 ["ip:port", ...]
        default_limits: 默认限流规则 ["100/minute", ...]
    
    Returns:
        SlowAPILimiter 实例
    """
    try:
        # 连接 Redis Cluster
        cluster_nodes = []
        for node in redis_nodes:
            host, port = node.split(":")
            cluster_nodes.append(ClusterNode(host, int(port)))
        
        redis_client = RedisCluster(
            startup_nodes=cluster_nodes,
            decode_responses=True
        )
        
        # 测试连接
        redis_client.ping()
        logger.info(f"✅ Redis Cluster 连接成功（限流后端）")
        
        # 创建限流器
        limiter = Limiter(
            key_func=get_remote_address,
            default_limits=default_limits or ["200/minute"],
            storage_uri="redis://"
        )
        
        logger.info("✅ API 限流器初始化成功")
        return limiter
        
    except Exception as e:
        logger.error(f"❌ API 限流器初始化失败: {e}")
        raise
