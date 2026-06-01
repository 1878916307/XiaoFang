"""
消防知识库智能问答系统 - FastAPI 主应用

提供 RESTful API 接口，支持：
- 智能问答
- 文档管理
- 系统监控
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger
import yaml
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.rag_pipeline import RAGPipeline


def load_config():
    """加载配置文件"""
    config_path = Path(__file__).parent / "config" / "config.yaml"
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


# 加载配置
config = load_config()

# 创建 FastAPI 应用
app = FastAPI(
    title=config['app']['name'],
    version=config['app']['version'],
    description="基于 RAG 技术的消防法律法规智能问答系统",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 全局 RAG Pipeline 实例
rag_pipeline: RAGPipeline = None


@app.on_event("startup")
async def startup_event():
    """应用启动时初始化 RAG Pipeline"""
    global rag_pipeline
    
    logger.info("🚀 正在初始化 RAG Pipeline...")
    
    try:
        rag_pipeline = RAGPipeline(config=config)
        logger.info("✅ RAG Pipeline 初始化成功")
        
        # 获取 Pipeline 状态
        status = rag_pipeline.get_pipeline_status()
        logger.info(f"📊 Pipeline 状态: {status}")
        
    except Exception as e:
        logger.error(f"❌ RAG Pipeline 初始化失败: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时清理资源"""
    logger.info("🛑 正在关闭应用...")
    # 这里可以添加资源清理逻辑


@app.get("/")
async def root():
    """根路径 - 系统信息"""
    return {
        "name": config['app']['name'],
        "version": config['app']['version'],
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "pipeline_initialized": rag_pipeline is not None
    }


@app.get("/status")
async def get_status():
    """获取系统状态"""
    if rag_pipeline is None:
        raise HTTPException(status_code=503, detail="RAG Pipeline 未初始化")
    
    return rag_pipeline.get_pipeline_status()


# 导入路由
from src.api.routes import chat, documents

# 注册路由
app.include_router(chat.router, prefix="/api/v1", tags=["问答"])
app.include_router(documents.router, prefix="/api/v1", tags=["文档管理"])


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=config['app']['host'],
        port=config['app']['port'],
        reload=config['app']['debug']
    )
