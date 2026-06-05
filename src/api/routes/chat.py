"""
问答 API 路由

提供智能问答接口，支持：
- 单轮问答
- 流式输出（待实现）
- 批量查询（待实现）
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Request
from pydantic import BaseModel, Field
from typing import Optional, List
from loguru import logger
import time

router = APIRouter()

# 限流器（延迟初始化，避免循环导入）
limiter = None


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


class BatchQueryRequest(BaseModel):
    """批量问答请求模型"""
    questions: List[str] = Field(..., description="问题列表", min_length=1, max_length=50)
    top_k: Optional[int] = Field(None, description="检索文档数量（None 则使用配置文件）", ge=1, le=20)
    use_reranker: Optional[bool] = Field(None, description="是否启用重排序（None 则使用配置文件）")
    temperature: Optional[float] = Field(None, description="采样温度（None 则使用配置文件）", ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(None, description="最大生成 token 数（None 则使用配置文件）", ge=1, le=8192)


class BatchQueryResponse(BaseModel):
    """批量问答响应模型"""
    results: List[QueryResponse] = Field(..., description="问答结果列表")
    total_time: float = Field(..., description="总耗时（秒）")
    success_count: int = Field(..., description="成功处理的问题数量")
    failed_count: int = Field(..., description="失败的问题数量")


@router.post("/chat", response_model=QueryResponse, summary="智能问答")
# @limiter.limit("30/minute")  # 每 IP 每分钟 30 次请求（限流禁用时注释）
async def chat(request: Request, query: QueryRequest):
    """
    智能问答接口（支持并发）
    
    基于 RAG 技术，从消防知识库中检索相关文档并生成答案。
    使用线程池执行，支持多用户并发请求，vLLM 自动 batching。
    
    **功能特性**:
    - 自动检索最相关的消防法规文档
    - 基于检索结果生成准确答案
    - 提供引用来源和相似度分数
    - 记录详细的性能指标
    - 支持高并发请求（vLLM 自动 batching）
    - API 限流保护
    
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
        top_k = query.top_k if query.top_k is not None else retrieval_config.get("top_k", 3)
        use_reranker = query.use_reranker if query.use_reranker is not None else retrieval_config.get("use_reranker", True)
        temperature = query.temperature if query.temperature is not None else vllm_config.get("temperature", 0.7)
        max_tokens = query.max_tokens if query.max_tokens is not None else vllm_config.get("max_tokens", 512)
        
        logger.info(f"配置参数: top_k={top_k}, use_reranker={use_reranker}, temperature={temperature}, max_tokens={max_tokens}")
        
        # 使用异步查询（支持真正的并发batching）
        response = await rag_pipeline.query_async(
            question=query.question,
            top_k=top_k,
            use_llm=True,
            use_reranker=use_reranker,
            temperature=temperature,
            max_tokens=max_tokens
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
        
        # 记录 Prometheus metrics
        try:
            from src.api.middleware.prometheus_metrics import MetricsMiddleware
            
            # 确定缓存命中状态
            cache_hit = "miss"
            if hasattr(response, 'metadata') and response.metadata:
                cache_hit = response.metadata.get('cache_hit', 'miss')
            
            MetricsMiddleware.record_request(
                method="POST",
                endpoint="/api/v1/chat",
                status=200,
                duration=total_time
            )
            
            MetricsMiddleware.record_rag_query(
                cache_hit=cache_hit,
                duration=total_time,
                retrieval_time=result.retrieval_time,
                generation_time=result.generation_time,
                doc_count=len(result.sources)
            )
        except Exception as e:
            logger.warning(f"⚠ 记录 metrics 失败: {e}")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ 问答失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")

# 没有配置监控
@router.post("/batch-chat", response_model=BatchQueryResponse, summary="批量智能问答")
async def batch_chat(batch_query: BatchQueryRequest):
    """
    批量智能问答接口
    
    一次性提交多个问题，vLLM 会自动 batching 处理，提高吞吐量。
    
    **功能特性**:
    - 支持一次提交最多 50 个问题
    - vLLM 自动 batching，提高 GPU 利用率
    - 并发执行，总耗时远低于逐个请求
    - 返回每个问题的独立结果
    
    **参数说明**:
    - `questions`: 问题列表（必填，1-50个）
    - `top_k`: 检索文档数量（可选，默认从配置文件读取）
    - `use_reranker`: 是否启用重排序（可选，默认从配置文件读取）
    - `temperature`: 采样温度（可选，默认从配置文件读取）
    - `max_tokens`: 最大生成 token 数（可选，默认从配置文件读取）
    
    **返回示例**:
    ```json
    {
        "results": [
            {
                "answer": "...",
                "sources": [...],
                "query_time": 2.35,
                ...
            },
            ...
        ],
        "total_time": 15.67,
        "success_count": 10,
        "failed_count": 0
    }
    ```
    """
    start_time = time.time()
    
    try:
        logger.info(f"📝 收到批量问答请求: {len(batch_query.questions)} 个问题")
        
        # 获取全局 RAG Pipeline
        from main import rag_pipeline
        
        if rag_pipeline is None:
            raise HTTPException(status_code=503, detail="RAG Pipeline 未初始化")
        
        # 从配置文件读取默认值
        config = rag_pipeline.config
        retrieval_config = config.get("retrieval", {})
        vllm_config = config.get("vllm", {})
        
        # 使用 API 传入的参数，如果为 None 则使用配置文件中的值
        top_k = batch_query.top_k if batch_query.top_k is not None else retrieval_config.get("top_k", 5)
        use_reranker = batch_query.use_reranker if batch_query.use_reranker is not None else retrieval_config.get("use_reranker", True)
        temperature = batch_query.temperature if batch_query.temperature is not None else vllm_config.get("temperature", 0.5)
        max_tokens = batch_query.max_tokens if batch_query.max_tokens is not None else vllm_config.get("max_tokens", 512)
        
        logger.info(f"批量配置参数: top_k={top_k}, use_reranker={use_reranker}, temperature={temperature}, max_tokens={max_tokens}")
        
        # 创建所有任务的协程列表
        tasks = []
        for i, question in enumerate(batch_query.questions):
            task = process_single_question(
                rag_pipeline, question, top_k, use_reranker, temperature, max_tokens, i
            )
            tasks.append(task)
        
        # 并发执行所有任务
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        total_time = time.time() - start_time
        
        # 处理结果
        success_results = []
        failed_count = 0
        
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"❌ 问题 {i+1} 处理失败: {result}")
                failed_count += 1
                # 添加失败占位符
                success_results.append(QueryResponse(
                    answer=f"处理失败: {str(result)}",
                    sources=[],
                    query_time=0,
                    retrieval_time=0,
                    generation_time=0,
                    total_docs=0
                ))
            else:
                success_results.append(result)
        
        success_count = len(success_results) - failed_count
        
        logger.info(f"✅ 批量问答完成，总耗时: {total_time:.3f}s, 成功: {success_count}, 失败: {failed_count}")
        
        return BatchQueryResponse(
            results=success_results,
            total_time=round(total_time, 3),
            success_count=success_count,
            failed_count=failed_count
        )
        
    except Exception as e:
        logger.error(f"❌ 批量问答失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"批量查询失败: {str(e)}")


async def process_single_question(
    rag_pipeline, 
    question: str, 
    top_k: int, 
    use_reranker: bool, 
    temperature: float, 
    max_tokens: int,
    index: int
) -> QueryResponse:
    """
    处理单个问题（内部函数）
    
    Args:
        rag_pipeline: RAG Pipeline 实例
        question: 问题文本
        top_k: 检索数量
        use_reranker: 是否重排序
        temperature: 温度参数
        max_tokens: 最大 token 数
        index: 问题索引（用于日志）
    
    Returns:
        QueryResponse: 问答结果
    """
    start_time = time.time()
    
    try:
        logger.info(f"📝 [批量-{index+1}] 处理问题: {question[:30]}...")
        
        # 使用异步查询（支持真正的并发batching）
        response = await rag_pipeline.query_async(
            question=question,
            top_k=top_k,
            use_llm=True,
            use_reranker=use_reranker,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        total_time = time.time() - start_time
        
        # 转换来源文档格式
        sources = []
        if hasattr(response, 'sources') and response.sources:
            for src in response.sources:
                content = src.get('document', '')
                metadata = src.get('metadata', {})
                distance = src.get('distance', 0.0)
                
                source_file = (
                    metadata.get('source_file') or 
                    metadata.get('original_filename') or 
                    metadata.get('file_name') or 
                    'unknown'
                )
                
                sources.append(SourceDocument(
                    content=content[:500] if content else '',
                    source=source_file,
                    page=metadata.get('page') if metadata else None,
                    score=max(0.0, min(1.0, 1.0 - distance)) if distance is not None else 0.0,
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
        
        logger.info(f"✅ [批量-{index+1}] 完成，耗时: {total_time:.3f}s")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ [批量-{index+1}] 处理失败: {e}")
        raise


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
