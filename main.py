"""
消防知识库智能问答系统 - FastAPI 主应用

提供 RESTful API 接口，支持：
- 智能问答
- 文档管理
- 系统监控
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from contextlib import asynccontextmanager
from loguru import logger
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.rag_pipeline import RAGPipeline
from src.config.config_manager import ConfigManager

# 初始化限流器
from slowapi import Limiter
from src.api.middleware.rate_limiter import create_limiter


# 加载配置（使用单例）
config_manager = ConfigManager.get_instance()
config = config_manager.get_all()

# 初始化限流器
rate_limit_config = config.get("api", {}).get("rate_limit", {})
if rate_limit_config.get("enabled", False):
    try:
        redis_nodes = config.get("cache", {}).get("redis_cluster", {}).get("nodes", [])
        if redis_nodes:
            # 全局限流规则
            global_limit = rate_limit_config.get("global", {})
            default_limits = [f"{global_limit.get('requests_per_minute', 100)}/minute"]
            
            limiter = create_limiter(redis_nodes, default_limits)
            logger.info(f"✅ API 限流已启用 (全局: {default_limits[0]})")
        else:
            limiter = None
            logger.warning("⚠ Redis 未配置，API 限流禁用")
    except Exception as e:
        limiter = None
        logger.warning(f"⚠ API 限流初始化失败: {e}")
else:
    limiter = None
    logger.info("⚠ API 限流未启用")

# 全局 RAG Pipeline 实例
rag_pipeline: RAGPipeline = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global rag_pipeline
    
    # 启动时初始化
    logger.info("🚀 正在初始化 RAG Pipeline...")
    
    try:
        rag_pipeline = RAGPipeline(config=config)
        logger.info("✅ RAG Pipeline 初始化成功")
        
        # 启动批量编码服务（如果启用）
        await rag_pipeline.start()
        
        # 获取 Pipeline 状态
        status = rag_pipeline.get_pipeline_status()
        logger.info(f"📊 Pipeline 状态: {status}")
        
        # LLM 预热：触发 torch.compile 编译（避免首次请求慢）
        if rag_pipeline.llm_service:
            logger.info("🔥 正在预热 LLM 引擎（触发编译优化）...")
            try:
                # 发送一个简单问题触发编译
                warmup_response = await rag_pipeline.query_async(
                    question="你好",
                    top_k=1,
                    use_llm=True,
                    use_reranker=False
                )
                logger.info(f"✅ LLM 预热完成（耗时: {warmup_response.response_time:.2f}s）")
            except Exception as e:
                logger.warning(f"⚠ LLM 预热失败（不影响使用）: {e}")
        
    except Exception as e:
        logger.error(f"❌ RAG Pipeline 初始化失败: {e}")
        raise
    
    yield  # 应用运行期间
    
    # 关闭时清理资源
    logger.info("🛑 正在关闭应用...")
    
    try:
        # 0. 停止批量编码服务
        if rag_pipeline:
            await rag_pipeline.stop()
            logger.info("✅ 批量编码服务已停止")
        
        import torch
        
        # 1. 关闭 LLM 服务（vLLM 引擎）
        if rag_pipeline and hasattr(rag_pipeline, 'llm_service') and rag_pipeline.llm_service:
            rag_pipeline.llm_service.close()
            logger.info("✅ LLM 服务已关闭")
        
        # 2. 清理 Embedding 模型
        if rag_pipeline and hasattr(rag_pipeline, 'embedding_service'):
            if hasattr(rag_pipeline.embedding_service, 'model'):
                del rag_pipeline.embedding_service.model
            if hasattr(rag_pipeline.embedding_service, 'tokenizer'):
                del rag_pipeline.embedding_service.tokenizer
            logger.info("✅ Embedding 模型已释放")
        
        # 3. 清理 Reranker 模型
        if rag_pipeline and hasattr(rag_pipeline, 'reranker_service') and rag_pipeline.reranker_service:
            if hasattr(rag_pipeline.reranker_service, 'model'):
                del rag_pipeline.reranker_service.model
            if hasattr(rag_pipeline.reranker_service, 'tokenizer'):
                del rag_pipeline.reranker_service.tokenizer
            logger.info("✅ Reranker 模型已释放")
        
        # 4. 清理向量数据库引用
        if rag_pipeline and hasattr(rag_pipeline, 'vector_db'):
            if hasattr(rag_pipeline.vector_db, 'client'):
                del rag_pipeline.vector_db.client
            if hasattr(rag_pipeline.vector_db, 'collection'):
                del rag_pipeline.vector_db.collection
            logger.info("✅ 向量数据库连接已关闭")
        
        # 5. 清理 retriever
        if rag_pipeline and hasattr(rag_pipeline, 'retriever'):
            del rag_pipeline.retriever
            logger.info("✅ Retriever 已释放")
        
        # 6. 清理全局引用
        rag_pipeline = None
        
        # 7. 强制垃圾回收
        import gc
        gc.collect()
        
        # 8. 清空 CUDA 缓存
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            logger.info(f"✅ CUDA 缓存已清空，当前显存使用: {torch.cuda.memory_allocated() / 1024**2:.2f} MB")
        
        logger.info("✅ 所有资源清理完成")
        
    except Exception as e:
        logger.error(f"❌ 资源清理过程中出错: {e}", exc_info=True)


# 创建 FastAPI 应用
app = FastAPI(
    title=config['app']['name'],
    version=config['app']['version'],
    description="基于 RAG 技术的消防法律法规智能问答系统",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan  # 使用新的 lifespan 方式
)

# 添加限流中间件
if limiter:
    app.state.limiter = limiter
    from slowapi import _rate_limit_exceeded_handler
    app.add_exception_handler(429, _rate_limit_exceeded_handler)
    logger.info("✅ 限流中间件已注册")

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    """根路径 - 系统信息"""
    return {
        "name": config['app']['name'],
        "version": config['app']['version'],
        "status": "running"
    }


@app.get("/status")
async def get_status():
    """获取系统状态"""
    if rag_pipeline is None:
        raise HTTPException(status_code=503, detail="RAG Pipeline 未初始化")
    
    return rag_pipeline.get_pipeline_status()


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# 导入路由
from src.api.routes import chat, documents, health

# 设置限流器（避免循环导入）
if limiter:
    chat.limiter = limiter

# 注册路由
app.include_router(chat.router, prefix="/api/v1", tags=["问答"])
app.include_router(documents.router, prefix="/api/v1", tags=["文档管理"])
app.include_router(health.router, tags=["健康检查"])


if __name__ == "__main__":
    import uvicorn
    
    # 多worker模式需要 if __name__ == "__main__" 保护
    uvicorn.run(
        "main:app",
        host=config['app']['host'],
        port=config['app']['port'],
        reload=config['app']['debug'],
        workers=1  # 单worker模式（多worker会导致模型重复加载，显存爆炸）
    )
