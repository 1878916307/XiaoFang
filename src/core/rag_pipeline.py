"""
RAG Pipeline - 检索增强生成流程

功能：
- 整合文档处理、向量化、检索、LLM 生成
- 完整的问答流程
- 上下文管理和 Prompt 工程
"""

import asyncio
import os
from typing import List, Dict, Optional
from dataclasses import dataclass, field
from loguru import logger
from datetime import datetime
import sys
sys.path.insert(0, '/root/autodl-tmp/XiaoFang')

from src.services.document_loader import DocumentLoader
from src.services.text_splitter import TextSplitter, TextChunk
from src.services.embedding_service import EmbeddingService
from src.services.batch_embedding_service import BatchEmbeddingService
from src.services.reranker_service import RerankerService
from src.services.cache_manager import RedisCacheManager
from src.storage.vector_db import VectorDatabase, RAGRetriever
from src.config.config_manager import ConfigManager


@dataclass
class RAGResponse:
    """RAG 响应"""
    answer: str                   # LLM 生成的答案
    sources: List[Dict]          # 参考来源列表
    query: str                   # 原始查询
    response_time: float         # 总响应时间（秒）
    retrieval_time: float = 0.0  # 检索时间（秒）
    generation_time: float = 0.0 # 生成时间（秒）
    total_docs: int = 0          # 知识库文档总数
    metadata: Dict = field(default_factory=dict)  # 额外元数据


class RAGPipeline:
    """
    RAG 完整流程管道
    
    工作流程：
    1. 文档加载和解析
    2. 文本分块
    3. 向量化并存储
    4. 查询检索
    5. LLM 生成答案
    """
    
    def __init__(
        self,
        config: Optional[Dict] = None
    ):
        """
        初始化 RAG Pipeline
        
        Args:
            config: 配置字典（可选，如果不提供则从 ConfigManager 加载）
        """
        # 如果未提供 config，从 ConfigManager 获取
        if config is None:
            self.config_manager = ConfigManager.get_instance()
            self.config = self.config_manager.get_all()
        else:
            self.config_manager = None
            self.config = config
        
        logger.info("=" * 80)
        logger.info("初始化 RAG Pipeline")
        logger.info("=" * 80)
        
        # 初始化各组件
        self._init_components()
        
    def _init_components(self):
        """初始化所有组件"""
        
        # 1. 文档加载器
        self.doc_loader = DocumentLoader()
        logger.info("✓ 文档加载器就绪")
        
        # 2. 文本分割器
        chunk_size = self.config.get("document", {}).get("text_splitter", {}).get("chunk_size", 600)
        chunk_overlap = self.config.get("document", {}).get("text_splitter", {}).get("chunk_overlap", 100)
        self.text_splitter = TextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
        logger.info(f"✓ 文本分割器就绪 (chunk_size={chunk_size}, overlap={chunk_overlap})")
        
        # 3. Embedding 服务
        embedding_config = self.config.get("model", {}).get("embedding", {})
        self.embedding_service = EmbeddingService(
            model_name=embedding_config.get("model_name", "BAAI/bge-m3"),
            model_path=embedding_config.get("model_path"),
            device=embedding_config.get("device", "cuda"),
            use_fp16=embedding_config.get("use_fp16", True),
            batch_size=embedding_config.get("batch_size", 32)
        )
        logger.info("✓ Embedding 服务就绪")
        
        # 3.5 批量编码服务（可选）
        batch_config = self.config.get("performance", {}).get("batch_embedding", {})
        if batch_config.get("enabled", False):
            self.batch_embedding_service = BatchEmbeddingService(
                embedding_service=self.embedding_service,
                batch_size=batch_config.get("batch_size", 16),
                max_wait_ms=batch_config.get("max_wait_ms", 50)
            )
            logger.info(f"✓ 批量编码服务就绪 (batch_size={batch_config.get('batch_size', 16)}, max_wait={batch_config.get('max_wait_ms', 50)}ms)")
        else:
            self.batch_embedding_service = None
            logger.info("⚠ 批量编码服务未启用")
        
        # 4. 向量数据库（支持 ChromaDB 和 Qdrant）
        db_type = self.config.get("vector_db", {}).get("type", "chromadb")
        
        if db_type == "qdrant":
            # 使用 Qdrant
            qdrant_config = self.config.get("vector_db", {}).get("qdrant", {})
            try:
                from src.storage.qdrant_db import QdrantVectorDB
                
                self.vector_db = QdrantVectorDB(
                    url=qdrant_config.get("url", "http://localhost:6333"),
                    collection_name=qdrant_config.get("collection_name", "fire_safety_docs"),
                    vector_size=qdrant_config.get("vector_size", 1024)
                )
                logger.info(f"✓ Qdrant 向量数据库就绪 (url={qdrant_config.get('url')})")
            except Exception as e:
                logger.error(f"❌ Qdrant 初始化失败: {e}")
                raise
        else:
            # 使用 ChromaDB（默认）
            db_config = self.config.get("vector_db", {}).get("chromadb", {})
            hnsw_params = db_config.get("hnsw_params", {})
            self.vector_db = VectorDatabase(
                persist_directory=db_config.get("path", "./vector_store/chroma_db"),
                collection_name=db_config.get("collection_name", "fire_safety_docs"),
                embedding_dimension=self.embedding_service.dimension,
                hnsw_params={
                    "M": hnsw_params.get("M", 32),
                    "ef_construction": hnsw_params.get("ef_construction", 200),
                    "ef_search": hnsw_params.get("ef_search", 100)
                }
            )
            logger.info("✓ ChromaDB 向量数据库就绪")
        
        # 5. Reranker 服务（可选）
        reranker_config = self.config.get("model", {}).get("reranker", {})
        if reranker_config.get("enabled", False):
            try:
                self.reranker_service = RerankerService(
                    model_name=reranker_config.get("model_name", "BAAI/bge-reranker-v2-m3"),
                    model_path=reranker_config.get("model_path"),
                    device=reranker_config.get("device", "cuda"),
                    batch_size=reranker_config.get("batch_size", 64),
                    max_length=reranker_config.get("max_length", 512)
                )
                logger.info("✓ Reranker 服务就绪")
            except Exception as e:
                self.reranker_service = None
                logger.warning(f"⚠ Reranker 服务初始化失败: {e}")
        else:
            self.reranker_service = None
            logger.info("⚠ Reranker 服务未启用")
        
        # 6. RAG 检索器
        top_k = self.config.get("retrieval", {}).get("top_k", 5)
        
        # RAGRetriever 始终使用原始 EmbeddingService（add_documents 需要同步方法）
        # 批量编码服务仅用于异步检索场景
        self.retriever = RAGRetriever(
            embedding_service=self.embedding_service,
            vector_db=self.vector_db,
            top_k=top_k
        )
        logger.info(f"✓ RAG 检索器就绪 (top_k={top_k})")
        
        # 7. LLM 服务
        vllm_config = self.config.get("vllm", {})
        if vllm_config.get("enabled", False):
            try:
                from src.services.llm_service import LLMService
                
                self.llm_service = LLMService(
                    model_name=vllm_config.get("model_name", "qwen2.5-14b-int4"),
                    model_path=vllm_config.get("model_path"),
                    gpu_memory_utilization=vllm_config.get("gpu_memory_utilization", 0.85),
                    max_model_len=vllm_config.get("max_model_len", 8192),
                    tensor_parallel_size=vllm_config.get("tensor_parallel_size", 1),
                    temperature=vllm_config.get("temperature", 0.5),
                    top_p=vllm_config.get("top_p", 0.9),
                    max_tokens=vllm_config.get("max_tokens", 512),
                    quantization=vllm_config.get("quantization", "awq"),
                    enforce_eager=vllm_config.get("enforce_eager", False),
                    enable_prefix_caching=vllm_config.get("enable_prefix_caching", True)
                )
                logger.info("✓ LLM 服务就绪 (vLLM + Qwen2.5-14B-INT4)")
            except Exception as e:
                self.llm_service = None
                logger.warning(f"⚠ LLM 服务初始化失败: {e}")
        else:
            self.llm_service = None
            logger.info("⚠ LLM 服务未启用（配置中 enabled=False）")
        
        # 8. Redis 缓存管理器（可选）
        cache_config = self.config.get("cache", {})
        if cache_config.get("enabled", False):
            try:
                # 支持单机版和集群版 Redis
                redis_nodes = cache_config.get("redis_cluster", {}).get("nodes", [])
                redis_single = cache_config.get("redis", {})
                
                if redis_nodes:
                    # 集群模式
                    self.cache_manager = RedisCacheManager(
                        redis_nodes=redis_nodes,
                        exact_match_ttl=cache_config.get("ttl", {}).get("exact_match", 604800),
                        semantic_ttl=cache_config.get("ttl", {}).get("semantic_similar", 86400),
                        similarity_threshold=cache_config.get("similarity_threshold", 0.95)
                    )
                    logger.info(f"✅ Redis 缓存管理器就绪 (集群模式, nodes={len(redis_nodes)})")
                elif redis_single.get("host"):
                    # 单机模式
                    self.cache_manager = RedisCacheManager(
                        redis_nodes=[{"host": redis_single["host"], "port": redis_single.get("port", 6379)}],
                        exact_match_ttl=cache_config.get("semantic_cache", {}).get("ttl", 3600),
                        semantic_ttl=cache_config.get("semantic_cache", {}).get("ttl", 3600),
                        similarity_threshold=cache_config.get("semantic_cache", {}).get("similarity_threshold", 0.95),
                        is_cluster=False,  # 单机模式
                        max_size=cache_config.get("semantic_cache", {}).get("max_size", 1000),
                        cleanup_interval=cache_config.get("semantic_cache", {}).get("cleanup_interval", 300)
                    )
                    logger.info(f"✅ Redis 缓存管理器就绪 (单机模式, {redis_single['host']}:{redis_single.get('port', 6379)})")
                else:
                    self.cache_manager = None
                    logger.warning("⚠ Redis 配置缺失，缓存功能禁用")
            except Exception as e:
                self.cache_manager = None
                logger.warning(f"⚠ Redis 缓存管理器初始化失败: {e}")
        else:
            self.cache_manager = None
            logger.info("⚠ 缓存功能未启用")
        
        logger.info("=" * 80)
        logger.info("RAG Pipeline 初始化完成")
        logger.info("=" * 80)
    
    async def start(self):
        """启动 RAG Pipeline（启动后台任务）"""
        if self.batch_embedding_service:
            await self.batch_embedding_service.start()
        logger.info("✅ RAG Pipeline 已启动")
    
    async def stop(self):
        """停止 RAG Pipeline（停止后台任务）"""
        if self.batch_embedding_service:
            await self.batch_embedding_service.stop()
        logger.info("🛑 RAG Pipeline 已停止")
    
    def ingest_documents(
        self,
        source_path: str,
        file_types: Optional[List[str]] = None,
        clear_before_ingest: bool = False  # 是否在导入前清空数据库
    ) -> Dict:
        """
        导入文档到知识库
        
        Args:
            source_path: 文档路径（文件或目录）
            file_types: 支持的文件类型列表
            clear_before_ingest: 是否在导入前清空现有数据
            
        Returns:
            导入统计信息
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"开始导入文档: {source_path}")
        logger.info(f"{'='*80}")
        
        # 如果需要，先清空数据库
        if clear_before_ingest:
            logger.info("\n【步骤 0】清空现有数据库...")
            self.vector_db.clear_collection()
            logger.info("✅ 数据库已清空")
        
        start_time = datetime.now()
        
        # 1. 加载文档
        logger.info("\n【步骤 1】加载文档...")
        if os.path.isfile(source_path):
            documents = [self.doc_loader.load_document(source_path)]
        else:
            documents = self.doc_loader.load_directory(
                directory=source_path,
                recursive=True,  # 递归搜索子目录
                file_types=file_types
            )
        
        if not documents:
            logger.warning("未找到任何文档")
            return {"status": "error", "message": "未找到文档"}
        
        logger.info(f"成功加载 {len(documents)} 个文档")
        
        # 2. 文本分块
        logger.info("\n【步骤 2】文本分块...")
        all_chunks = self.text_splitter.split_documents(documents)
        
        logger.info(f"生成 {len(all_chunks)} 个文本块")
        
        # 3. 准备数据
        logger.info("\n【步骤 3】准备向量化数据...")
        texts = [chunk.content for chunk in all_chunks]
        metadatas = [chunk.metadata for chunk in all_chunks]
        ids = [chunk.chunk_id for chunk in all_chunks]
        
        # 4. 添加到向量数据库
        logger.info("\n【步骤 4】向量化并存储...")
        success = self.retriever.add_documents(
            texts=texts,
            metadatas=metadatas,
            ids=ids
        )
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        # 统计信息
        stats = {
            "status": "success" if success else "error",
            "documents_loaded": len(documents),
            "chunks_created": len(all_chunks),
            "duration_seconds": duration,
            "avg_chunk_size": sum(len(t) for t in texts) / len(texts) if texts else 0
        }
        
        logger.info(f"\n{'='*80}")
        logger.info(f"导入完成统计:")
        logger.info(f"  - 文档数量: {stats['documents_loaded']}")
        logger.info(f"  - 文本块数量: {stats['chunks_created']}")
        logger.info(f"  - 平均块大小: {stats['avg_chunk_size']:.0f} 字符")
        logger.info(f"  - 耗时: {duration:.2f} 秒")
        logger.info(f"{'='*80}\n")
        
        return stats
    
    async def query_async(
        self,
        question: str,
        top_k: Optional[int] = None,
        use_llm: bool = True,
        use_reranker: Optional[bool] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> RAGResponse:
        """
        异步查询问答（支持真正的并发batching）
        
        Args:
            question: 用户问题
            top_k: 检索结果数量
            use_llm: 是否使用 LLM 生成答案
            use_reranker: 是否启用重排序
            temperature: 采样温度
            max_tokens: 最大生成 token 数
            
        Returns:
            RAG 响应
        """
        logger.info(f"\n收到异步查询: {question[:50]}...")
        
        start_time = datetime.now()
        
        # 0. 检查缓存
        if self.cache_manager:
            # 先检查精确匹配
            cached_answer = self.cache_manager.get_exact_match(question)
            if cached_answer:
                response_time = (datetime.now() - start_time).total_seconds()
                logger.info(f"✅ 精确匹配缓存命中，耗时: {response_time:.3f}s")
                return RAGResponse(
                    answer=cached_answer,
                    sources=[],
                    query=question,
                    response_time=response_time,
                    metadata={"cache_hit": "exact"}
                )
            
            # 再检查语义相似
            query_vector = self.embedding_service.encode(question)
            semantic_result = self.cache_manager.search_semantic(query_vector, top_k=1)
            if semantic_result:
                response_time = (datetime.now() - start_time).total_seconds()
                logger.info(f"✅ 语义缓存命中 (相似度: {semantic_result['similarity']:.3f})，耗时: {response_time:.3f}s")
                return RAGResponse(
                    answer=semantic_result["answer"],
                    sources=[{"question": semantic_result["question"], "similarity": semantic_result["similarity"]}],
                    query=question,
                    response_time=response_time,
                    metadata={"cache_hit": "semantic"}
                )
        
        retrieval_start = datetime.now()
        
        # 1. 检索相关文档（同步，因为向量检索很快）
        if top_k is None:
            top_k = self.config.get("retrieval", {}).get("top_k", 3)
        
        use_reranker_config = self.config.get("retrieval", {}).get("use_reranker", True)
        use_reranker_final = use_reranker if use_reranker is not None else use_reranker_config
        
        # 如果启用重排序，先检索更多候选
        initial_k = top_k * 3 if use_reranker_final else top_k
        
        logger.info(f"\n【步骤 1】检索相关文档...")
        if use_reranker_final:
            logger.info(f"  启用重排序，先检索 {initial_k} 个候选文档")
        
        # 使用异步检索（支持批量编码）
        search_results = await self.retriever.retrieve_async(question, top_k=initial_k)
        
        if not search_results or search_results.count == 0:
            logger.warning("未找到相关文档")
            retrieval_end = datetime.now()
            retrieval_time = (retrieval_end - retrieval_start).total_seconds()
            end_time = datetime.now()
            response_time = (end_time - start_time).total_seconds()
            return RAGResponse(
                answer="抱歉，未在知识库中找到相关信息。",
                sources=[],
                query=question,
                response_time=response_time,
                retrieval_time=retrieval_time,
                generation_time=0.0,
                total_docs=self.vector_db.get_document_count()
            )
        
        retrieval_end = datetime.now()
        retrieval_time = (retrieval_end - retrieval_start).total_seconds()
        logger.info(f"  检索完成，耗时: {retrieval_time:.2f}s，找到 {search_results.count} 个结果")
        
        # 2. 重排序（如果需要）
        rerank_start = datetime.now()
        if use_reranker_final and self.reranker_service and search_results.count > 0:
            logger.info(f"\n【步骤 2】重排序...")
            reranked = self.reranker_service.rerank_with_metadata(
                query=question,
                documents=search_results.documents,
                metadatas=search_results.metadatas,
                distances=search_results.distances,
                top_k=top_k
            )
            
            # 更新搜索结果
            search_results.documents = reranked["documents"]
            search_results.metadatas = reranked["metadatas"]
            search_results.distances = reranked["distances"]
            logger.info(f"  重排序完成，保留 {reranked['count']} 个结果")
        else:
            # 如果不重排序，直接截取 top_k
            search_results.documents = search_results.documents[:top_k]
            search_results.metadatas = search_results.metadatas[:top_k]
            search_results.distances = search_results.distances[:top_k]
        
        rerank_end = datetime.now()
        rerank_time = (rerank_end - rerank_start).total_seconds()
        
        # 3. 构建上下文
        context = self._build_context(search_results)
        
        # 4. 生成答案
        generation_start = datetime.now()
        if use_llm and self.llm_service:
            logger.info(f"\n【步骤 3】生成答案...")
            try:
                # 使用异步 LLM 生成
                answer = await self.llm_service.generate_async(
                    prompt=self._build_prompt(question, context),
                    temperature=temperature,
                    max_tokens=max_tokens
                )
            except Exception as e:
                logger.error(f"LLM 生成失败: {e}，使用模板回答")
                answer = self._generate_simple_answer(question, context)
        else:
            answer = self._generate_simple_answer(question, context)
        
        generation_end = datetime.now()
        generation_time = (generation_end - generation_start).total_seconds()
        
        # 5. 写入缓存
        if self.cache_manager and use_llm:
            try:
                # 精确匹配缓存
                self.cache_manager.set_exact_match(question, answer)
                
                # 语义缓存（需要向量）
                query_vector = self.embedding_service.encode(question)
                self.cache_manager.add_semantic_cache(question, answer, query_vector)
                
                logger.info("✅ 答案已写入缓存")
            except Exception as e:
                logger.warning(f"⚠ 写入缓存失败: {e}")
        
        # 5. 构建响应
        end_time = datetime.now()
        response_time = (end_time - start_time).total_seconds()
        
        response = RAGResponse(
            answer=answer,
            sources=[
                {
                    "document": doc,
                    "metadata": meta,
                    "distance": dist
                }
                for doc, meta, dist in zip(
                    search_results.documents,
                    search_results.metadatas,
                    search_results.distances
                )
            ],
            query=question,
            response_time=response_time,
            retrieval_time=retrieval_time,
            generation_time=generation_time,
            total_docs=self.vector_db.get_document_count()
        )
        
        logger.info(f"\n异步查询完成，耗时: {response_time:.2f} 秒 (检索: {retrieval_time:.2f}s, 生成: {generation_time:.2f}s)")
        
        return response
    
    def _build_context(self, search_results) -> str:
        """
        构建上下文文本
        
        Args:
            search_results: 搜索结果
            
        Returns:
            格式化的上下文字符串
        """
        context_parts = []
        
        for i, (doc, meta, dist) in enumerate(zip(
            search_results.documents, 
            search_results.metadatas,
            search_results.distances
        )):
            # 提取来源信息
            source_file = (
                meta.get('source_file') or 
                meta.get('original_filename') or 
                meta.get('file_name') or 
                '未知文档'
            )
            page = meta.get('page', '')
            page_info = f" (第{page}页)" if page else ""
            
            # 计算相似度分数（距离转相似度）
            similarity = round(1.0 - dist, 3) if dist else 0.0
            
            context_parts.append(
                f"[参考资料 {i+1}] {source_file}{page_info} [相似度: {similarity}]\n"
                f"{doc}\n"
            )
        
        context = "\n".join(context_parts)
        return context
    
    def _build_prompt(self, question: str, context: str) -> str:
        """
        构建 Prompt（使用 Qwen2.5 标准 chat 模板）
        
        Args:
            question: 用户问题
            context: 上下文信息
            
        Returns:
            完整的 Prompt
        """
        # System prompt：定义助手角色和任务
        system_content = "你是消防安全知识助手，请根据参考资料简洁准确地回答问题。"
        
        # User prompt：包含参考资料和问题
        user_content = f"""【参考资料】
        {context}

        【用户问题】
        {question}

        【回答要求】
        1. 参考资料有多份，答案可能在一份或者多份当中，要自己根据问题内容，选择最相关的参考资料进行回答
        2. 先回答问题，然后列出你回答问题依据的文件名，目录名和法规内容，要准确的。可以切割内容，格式要适合阅读
        3. 简洁明了，不要说多余话
        4. 不要重复相同内容
        """
        
        # 使用 Qwen2.5 标准 chat 模板格式
        prompt = f"""<|im_start|>system
        {system_content}<|im_end|>
        <|im_start|>user
        {user_content}<|im_end|>
        <|im_start|>assistant
        """
        return prompt
    
    def _simple_answer_template(self, question: str, context: str) -> str:
        """
        简单答案模板（LLM 不可用时的降级方案）
        
        Args:
            question: 用户问题
            context: 上下文信息
            
        Returns:
            格式化的答案
        """
        answer = f"""根据检索到的消防知识库资料：

{context}

---
提示：以上是基于向量检索返回的相关文档片段。安装并启用 LLM 服务后，将生成更自然、完整的答案。"""
        return answer
    
    def _generate_simple_answer(
        self,
        question: str,
        search_results
    ) -> str:
        """
        简单答案生成（基于检索结果）
        
        Args:
            question: 用户问题
            search_results: 搜索结果
            
        Returns:
            答案文本
        """
        # 暂时返回最相关的文档内容
        if search_results.count > 0:
            most_relevant = search_results.documents[0]
            answer = f"根据检索到的相关信息：\n\n{most_relevant}\n\n"
            answer += f"(共找到 {search_results.count} 条相关文档)"
        else:
            answer = "抱歉，未找到相关的消防知识文档。"
        
        return answer
    
    def _generate_with_llm(self, question: str, context: str, temperature: Optional[float] = None, max_tokens: Optional[int] = None) -> str:
        """
        使用 LLM 生成答案
        
        Args:
            question: 用户问题
            context: 上下文
            temperature: 采样温度（可选，覆盖默认值）
            max_tokens: 最大生成 token 数（可选，覆盖默认值）
            
        Returns:
            LLM 生成的答案
        """
        if not self.llm_service:
            logger.warning("LLM 服务未初始化，使用简单模板")
            return self._simple_answer_template(question, context)
        
        try:
            # 构建 Prompt
            prompt = self._build_prompt(question, context)
            
            # 调用 LLM 生成（支持运行时参数覆盖）
            answer = self.llm_service.generate(
                prompt=prompt,
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            logger.debug(f"LLM 生成完成，长度: {len(answer)} 字符")
            
            return answer
            
        except Exception as e:
            logger.error(f"LLM 生成失败: {e}")
            # 降级到简单模板
            return self._simple_answer_template(question, context)
    
    def get_pipeline_status(self) -> Dict:
        """获取 Pipeline 状态"""
        return {
            "document_count": self.vector_db.get_document_count(),
            "embedding_model": self.embedding_service.get_model_info(),
            "vector_db_info": self.vector_db.get_collection_info(),
            "llm_available": self.llm_service is not None
        }


# 测试代码
if __name__ == "__main__":
    
    print("=" * 80)
    print("RAG Pipeline 测试")
    print("=" * 80)
    
    # 初始化 Pipeline
    pipeline = RAGPipeline(config={
        "chunk_size": 500,
        "chunk_overlap": 63,
        "embedding": {
            "model_name": "BAAI/bge-m3",
            "device": "cuda",
            "use_fp16": True,
            "batch_size": 16
        },
        "vector_db": {
            "persist_directory": "./vector_store/test_rag_db",
            "collection_name": "test_collection"
        },
        "retrieval": {
            "top_k": 3
        }
    })
    
    # 测试文档导入（如果有测试文档）
    test_doc_path = "./data/raw"
    if os.path.exists(test_doc_path):
        print("\n【测试 1】导入文档")
        stats = pipeline.ingest_documents(test_doc_path)
        print(f"导入统计: {stats}")
    else:
        print("\n⚠ 跳过文档导入测试（测试目录不存在）")
    
    # 测试查询
    print("\n【测试 2】查询测试")
    test_questions = [
        "消防法规定单位和个人有什么义务？",
        "建筑物消防设施有哪些要求？",
        "火灾发生时应该如何应对？"
    ]
    
    for question in test_questions:
        print(f"\n问题: {question}")
        response = pipeline.query(question, top_k=3, use_llm=False)
        print(f"答案:\n{response.answer[:200]}...")
        print(f"来源数量: {len(response.sources)}")
        print(f"响应时间: {response.response_time:.2f} 秒")
    
    # 查看状态
    print("\n【Pipeline 状态】")
    status = pipeline.get_pipeline_status()
    print(f"文档总数: {status['document_count']}")
    print(f"LLM 可用: {status['llm_available']}")
    
    # 清理测试数据
    print("\n【清理】删除测试数据库")
    import shutil
    test_dir = "./vector_store/test_rag_db"
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)
        print(f"已删除: {test_dir}")
    
    print("\n✅ 所有测试完成！")

