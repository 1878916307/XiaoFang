"""
RAG Pipeline - 检索增强生成流程

功能：
- 整合文档处理、向量化、检索、LLM 生成
- 完整的问答流程
- 上下文管理和 Prompt 工程
"""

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
from src.services.reranker_service import RerankerService
from src.storage.vector_db import VectorDatabase, RAGRetriever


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
            config: 配置字典
        """
        self.config = config or {}
        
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
        
        # 4. 向量数据库
        db_config = self.config.get("vector_db", {})
        self.vector_db = VectorDatabase(
            persist_directory=db_config.get("persist_directory", "./vector_store/chroma_db"),
            collection_name=db_config.get("collection_name", "fire_safety_docs"),
            embedding_dimension=self.embedding_service.dimension
        )
        logger.info("✓ 向量数据库就绪")
        
        # 5. Reranker 服务（可选）
        reranker_config = self.config.get("reranker", {})
        if reranker_config.get("enabled", False):
            try:
                self.reranker_service = RerankerService(
                    model_name=reranker_config.get("model_name", "BAAI/bge-reranker-v2-m3"),
                    model_path=reranker_config.get("model_path"),
                    device=reranker_config.get("device", "cuda"),
                    batch_size=reranker_config.get("batch_size", 64)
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
                    temperature=0.7,
                    top_p=0.9,
                    max_tokens=vllm_config.get("max_tokens", 512),  # 从配置读取
                    quantization="awq"
                )
                logger.info("✓ LLM 服务就绪 (vLLM + Qwen2.5-14B-INT4)")
            except Exception as e:
                self.llm_service = None
                logger.warning(f"⚠ LLM 服务初始化失败: {e}")
        else:
            self.llm_service = None
            logger.info("⚠ LLM 服务未启用（配置中 enabled=False）")
        
        logger.info("=" * 80)
        logger.info("RAG Pipeline 初始化完成")
        logger.info("=" * 80)
    
    def ingest_documents(
        self,
        source_path: str,
        file_types: Optional[List[str]] = None
    ) -> Dict:
        """
        导入文档到知识库
        
        Args:
            source_path: 文档路径（文件或目录）
            file_types: 支持的文件类型列表
            
        Returns:
            导入统计信息
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"开始导入文档: {source_path}")
        logger.info(f"{'='*80}")
        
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
    
    def query(
        self,
        question: str,
        top_k: Optional[int] = None,
        use_llm: bool = True  # 默认启用 LLM
    ) -> RAGResponse:
        """
        查询问答
        
        Args:
            question: 用户问题
            top_k: 检索结果数量
            use_llm: 是否使用 LLM 生成答案（暂未实现）
            
        Returns:
            RAG 响应
        """
        logger.info(f"\n收到查询: {question[:50]}...")
        
        start_time = datetime.now()
        retrieval_start = datetime.now()
        
        # 1. 检索相关文档（扩大检索范围以便重排序）
        logger.info("\n【步骤 1】检索相关文档...")
        
        # 如果启用重排序，先检索更多候选文档
        use_reranker = self.config.get("retrieval", {}).get("use_reranker", False)
        retrieval_top_k = top_k or self.config.get("retrieval", {}).get("top_k", 5)
        
        if use_reranker and self.reranker_service:
            # 重排序模式：检索更多候选（通常 3-5 倍）
            candidate_k = min(retrieval_top_k * 3, 50)
            logger.info(f"  启用重排序，先检索 {candidate_k} 个候选文档")
            search_results = self.retriever.retrieve(
                query=question,
                top_k=candidate_k
            )
        else:
            # 直接检索 top_k
            search_results = self.retriever.retrieve(
                query=question,
                top_k=retrieval_top_k
            )
        
        retrieval_end = datetime.now()
        retrieval_time = (retrieval_end - retrieval_start).total_seconds()
        
        # 2. 重排序（如果启用）
        if use_reranker and self.reranker_service and search_results.count > 0:
            logger.info("\n【步骤 2】重排序...")
            reranked = self.reranker_service.rerank_with_metadata(
                query=question,
                documents=search_results.documents,
                metadatas=search_results.metadatas,
                distances=search_results.distances,
                top_k=retrieval_top_k
            )
            
            # 更新搜索结果
            search_results.documents = reranked["documents"]
            search_results.metadatas = reranked["metadatas"]
            search_results.distances = reranked["distances"]
            logger.info(f"  重排序完成，保留 {reranked['count']} 个结果")
        else:
            logger.info("\n【步骤 2】构建上下文...")
        
        # 3. 构建上下文
        context = self._build_context(search_results)
        
        # 4. 生成答案
        logger.info("\n【步骤 3】生成答案...")
        generation_start = datetime.now()
        if use_llm and self.llm_service:
            answer = self._generate_with_llm(question, context)
        else:
            answer = self._generate_simple_answer(question, search_results)
        generation_end = datetime.now()
        generation_time = (generation_end - generation_start).total_seconds()
        
        end_time = datetime.now()
        response_time = (end_time - start_time).total_seconds()
        
        # 获取知识库文档总数
        total_docs = self.vector_db.get_document_count()
        
        # 构建响应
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
            total_docs=total_docs
        )
        
        logger.info(f"\n查询完成，耗时: {response_time:.2f} 秒 (检索: {retrieval_time:.2f}s, 生成: {generation_time:.2f}s)")
        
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
        
        for i, (doc, meta) in enumerate(zip(search_results.documents, search_results.metadatas)):
            source = meta.get("source", "未知来源")
            page = meta.get("page", "")
            page_info = f" (第{page}页)" if page else ""
            
            context_parts.append(f"[文档 {i+1}] {source}{page_info}\n{doc}\n")
        
        context = "\n".join(context_parts)
        return context
    
    def _build_prompt(self, question: str, context: str) -> str:
        """
        构建 Prompt
        
        Args:
            question: 用户问题
            context: 上下文信息
            
        Returns:
            完整的 Prompt
        """
        prompt = f"""你是一个专业的消防安全知识助手。请根据以下提供的参考资料，回答用户的问题。

【参考资料】
{context}

【用户问题】
{question}

【回答要求】
1. 严格基于参考资料回答，不要编造信息
2. 如果参考资料中没有相关信息，请明确说明
3. 回答要清晰、准确、专业
4. 引用具体的法规条款或标准编号（如果有）
5. 使用中文回答

请开始回答：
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
    
    def _generate_with_llm(self, question: str, context: str) -> str:
        """
        使用 LLM 生成答案
        
        Args:
            question: 用户问题
            context: 上下文
            
        Returns:
            LLM 生成的答案
        """
        if not self.llm_service:
            logger.warning("LLM 服务未初始化，使用简单模板")
            return self._simple_answer_template(question, context)
        
        try:
            # 构建 Prompt
            prompt = self._build_prompt(question, context)
            
            # 调用 LLM 生成
            answer = self.llm_service.generate(prompt=prompt)
            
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

