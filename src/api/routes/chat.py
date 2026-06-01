"""
问答 API 路由

提供智能问答接口，支持：
- 单轮问答
- 流式输出（待实现）
- 批量查询（待实现）
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional, List
from loguru import logger
import time

router = APIRouter()


class QueryRequest(BaseModel):
    """问答请求模型"""
    question: str = Field(..., description="用户问题", min_length=1, max_length=2000)
    top_k: Optional[int] = Field(None, description="检索文档数量（None 则使用配置文件）", ge=1, le=20)
    use_reranker: Optional[bool] = Field(None, description="是否启用重排序（None 则使用配置文件）")
    temperature: Optional[float] = Field(None, description="采样温度（None 则使用配置文件）", ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(None, description="最大生成 token 数（None 则使用配置文件）", ge=1, le=8192)


class SourceDocument(BaseModel):
    """来源文档模型"""
    content: str = Field(..., description="文档内容")
    source: str = Field(..., description="文档来源")
    page: Optional[int] = Field(None, description="页码")
    score: float = Field(..., description="相似度分数")
    metadata: Optional[dict] = Field({}, description="元数据")


class QueryResponse(BaseModel):
    """问答响应模型"""
    answer: str = Field(..., description="生成的答案")
    sources: List[SourceDocument] = Field([], description="参考来源")
    query_time: float = Field(..., description="查询耗时（秒）")
    retrieval_time: float = Field(..., description="检索耗时（秒）")
    generation_time: float = Field(..., description="生成耗时（秒）")
    total_docs: int = Field(..., description="知识库文档总数")


@router.post("/chat", response_model=QueryResponse, summary="智能问答")
async def chat(query: QueryRequest):
    """
    智能问答接口
    
    基于 RAG 技术，从消防知识库中检索相关文档并生成答案。
    
    **功能特性**:
    - 自动检索最相关的消防法规文档
    - 基于检索结果生成准确答案
    - 提供引用来源和相似度分数
    - 记录详细的性能指标
    
    **参数说明**:
    - `question`: 用户的问题（必填）
    - `top_k`: 检索文档数量（可选，默认从配置文件读取）
    - `use_reranker`: 是否启用重排序（可选，默认从配置文件读取）
    - `temperature`: 采样温度，控制答案多样性（可选，默认从配置文件读取）
    - `max_tokens`: 最大生成 token 数（可选，默认从配置文件读取）
    
    **返回示例**:
    ```json
    {
        "answer": "根据《中华人民共和国消防法》...",
        "sources": [
            {
                "content": "...",
                "source": "消防法.pdf",
                "page": 5,
                "score": 0.92
            }
        ],
        "query_time": 2.35,
        "retrieval_time": 0.45,
        "generation_time": 1.90,
        "total_docs": 1234
    }
    ```
    """
    start_time = time.time()
    
    try:
        logger.info(f"📝 收到问答请求: {query.question[:50]}...")
        
        # 获取全局 RAG Pipeline
        from main import rag_pipeline
        
        if rag_pipeline is None:
            raise HTTPException(status_code=503, detail="RAG Pipeline 未初始化")
        
        # 从配置文件读取默认值
        config = rag_pipeline.config
        retrieval_config = config.get("retrieval", {})
        vllm_config = config.get("vllm", {})
        
        # 使用 API 传入的参数，如果为 None 则使用配置文件中的值
        top_k = query.top_k if query.top_k is not None else retrieval_config.get("top_k", 5)
        use_reranker = query.use_reranker if query.use_reranker is not None else retrieval_config.get("use_reranker", True)
        temperature = query.temperature if query.temperature is not None else vllm_config.get("temperature", 0.5)
        max_tokens = query.max_tokens if query.max_tokens is not None else vllm_config.get("max_tokens", 512)
        
        logger.info(f"配置参数: top_k={top_k}, use_reranker={use_reranker}, temperature={temperature}, max_tokens={max_tokens}")
        
        # 执行查询
        response = rag_pipeline.query(
            question=query.question,
            top_k=top_k,
            use_llm=True,  # 启用 LLM 生成答案
            use_reranker=use_reranker,  # 传递重排序参数
            temperature=temperature,  # 传递采样温度
            max_tokens=max_tokens  # 传递最大 token 数
        )
        
        total_time = time.time() - start_time
        
        # 转换来源文档格式
        sources = []
        if hasattr(response, 'sources') and response.sources:
            for src in response.sources:
                # 从 rag_pipeline 返回的格式中提取数据
                content = src.get('document', '')
                metadata = src.get('metadata', {})
                distance = src.get('distance', 0.0)
                
                # 提取文件名作为 source（尝试多个可能的字段名）
                source_file = (
                    metadata.get('source_file') or 
                    metadata.get('original_filename') or 
                    metadata.get('file_name') or 
                    'unknown'
                )
                
                sources.append(SourceDocument(
                    content=content[:500] if content else '',  # 限制长度
                    source=source_file,
                    page=metadata.get('page') if metadata else None,
                    score=max(0.0, min(1.0, 1.0 - distance)) if distance is not None else 0.0,  # 确保分数在 [0, 1] 范围
                    metadata=metadata or {}
                ))
        
        result = QueryResponse(
            answer=response.answer if hasattr(response, 'answer') else str(response),
            sources=sources,
            query_time=round(total_time, 3),
            retrieval_time=round(response.retrieval_time if hasattr(response, 'retrieval_time') else 0, 3),
            generation_time=round(response.generation_time if hasattr(response, 'generation_time') else 0, 3),
            total_docs=response.total_docs if hasattr(response, 'total_docs') else 0
        )
        
        logger.info(f"✅ 问答完成，耗时: {total_time:.3f}s (检索: {result.retrieval_time:.3f}s, 生成: {result.generation_time:.3f}s)")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ 问答失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/chat/history", summary="查询历史（待实现）")
async def get_chat_history(limit: int = 10):
    """
    获取问答历史记录
    
    TODO: 实现历史记录功能
    """
    return {
        "message": "历史记录功能开发中",
        "limit": limit
    }


@router.delete("/chat/history", summary="清空历史（待实现）")
async def clear_chat_history():
    """
    清空问答历史记录
    
    TODO: 实现历史记录清理功能
    """
    return {
        "message": "历史记录清理功能开发中"
    }
