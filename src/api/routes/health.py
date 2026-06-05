"""
健康检查路由

功能：
- 服务状态检查
- 依赖组件健康检查
- 用于负载均衡器健康探测
"""

from fastapi import APIRouter
from datetime import datetime
import time
from loguru import logger

router = APIRouter(tags=["Health"])

# 服务启动时间
START_TIME = time.time()


@router.get("/health")
async def health_check():
    """
    健康检查端点
    
    Returns:
        服务健康状态
    """
    from src.config.config_manager import ConfigManager
    
    config = ConfigManager.get_instance().get_all()
    
    # 基础信息
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": config.get("app", {}).get("version", "0.1.0"),
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "components": {}
    }
    
    # 检查 Redis（仅在缓存启用时检查）
    cache_enabled = config.get("cache", {}).get("enabled", False)
    if cache_enabled:
        try:
            import redis
            from redis.cluster import RedisCluster, ClusterNode
            
            redis_nodes_config = config.get("cache", {}).get("redis_cluster", {}).get("nodes", [])
            if redis_nodes_config:
                # 取第一个节点测试
                first_node = redis_nodes_config[0]
                host, port = first_node.split(":")
                
                cluster_nodes = [ClusterNode(host, int(port))]
                r = RedisCluster(startup_nodes=cluster_nodes, decode_responses=True, socket_timeout=2)
                r.ping()
                
                health_status["components"]["redis"] = {
                    "status": "healthy",
                    "type": "cluster",
                    "nodes_count": len(redis_nodes_config)
                }
            else:
                health_status["components"]["redis"] = {
                    "status": "not_configured"
                }
        except Exception as e:
            health_status["components"]["redis"] = {
                "status": "unhealthy",
                "error": str(e)
            }
            health_status["status"] = "degraded"
    else:
        health_status["components"]["redis"] = {
            "status": "disabled"
        }
    
    # 检查向量数据库
    try:
        db_type = config.get("vector_db", {}).get("type", "chromadb")
        
        if db_type == "qdrant":
            from qdrant_client import QdrantClient
            qdrant_url = config.get("vector_db", {}).get("qdrant", {}).get("url", "http://localhost:6333")
            client = QdrantClient(url=qdrant_url)
            
            # 获取集合信息
            collections = client.get_collections()
            doc_count = sum(c.points_count for c in collections.collections)
            
            health_status["components"]["vector_db"] = {
                "status": "healthy",
                "type": "qdrant",
                "url": qdrant_url,
                "doc_count": doc_count
            }
        else:
            # ChromaDB
            from src.storage.vector_db import VectorDatabase
            db_config = config.get("vector_db", {}).get("chromadb", {})
            vector_db = VectorDatabase(
                persist_directory=db_config.get("path", "./vector_store/chroma_db"),
                collection_name=db_config.get("collection_name", "fire_safety_docs")
            )
            doc_count = vector_db.get_document_count()
            
            health_status["components"]["vector_db"] = {
                "status": "healthy",
                "type": "chromadb",
                "doc_count": doc_count
            }
    except Exception as e:
        health_status["components"]["vector_db"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # 检查 LLM 服务
    try:
        vllm_enabled = config.get("vllm", {}).get("enabled", False)
        if vllm_enabled:
            model_name = config.get("vllm", {}).get("model_name", "unknown")
            health_status["components"]["llm"] = {
                "status": "healthy",
                "model": model_name,
                "engine": "vLLM"
            }
        else:
            health_status["components"]["llm"] = {
                "status": "disabled"
            }
    except Exception as e:
        health_status["components"]["llm"] = {
            "status": "unhealthy",
            "error": str(e)
        }
        health_status["status"] = "degraded"
    
    # 记录日志
    logger.info(f"Health check: status={health_status['status']}")
    
    return health_status


@router.get("/ready")
async def readiness_check():
    """
    就绪检查（K8s 用）
    
    返回服务是否准备好接收流量
    """
    return {"status": "ready"}


@router.get("/live")
async def liveness_check():
    """
    存活检查（K8s 用）
    
    返回服务是否还在运行
    """
    return {"status": "alive"}
