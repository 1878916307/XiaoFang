#!/usr/bin/env python3
"""
Phase 1 集成测试脚本

测试完整的 RAG 流程：
1. 文档加载和解析
2. 文本分块
3. 向量化
4. 向量存储
5. 检索测试
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from loguru import logger
from src.core.rag_pipeline import RAGPipeline


def test_phase1():
    """Phase 1 完整测试"""
    
    logger.info("=" * 80)
    logger.info("Phase 1: MVP 原型 - 集成测试")
    logger.info("=" * 80)
    
    # 配置
    config = {
        "chunk_size": 600,
        "chunk_overlap": 100,
        "embedding": {
            "model_name": "BAAI/bge-m3",
            "model_path": "./model_cache/BAAI/bge-m3",  # 本地模型路径
            "device": "cuda",
            "use_fp16": True,
            "batch_size": 16
        },
        "vector_db": {
            "persist_directory": "./vector_store/phase1_test",
            "collection_name": "phase1_test_collection"
        },
        "retrieval": {
            "top_k": 3
        },
        "llm": {
            "enabled": True,  # 启用 LLM 服务
            "model_name": "Qwen/Qwen2.5-14B-Instruct-AWQ",
            "model_path": "./model_cache/qwen2.5-14b-int4",  # 本地模型路径
            "temperature": 0.7,
            "top_p": 0.9,
            "max_tokens": 2048
        }
    }
    
    try:
        # 1. 初始化 Pipeline
        logger.info("\n【步骤 1】初始化 RAG Pipeline...")
        pipeline = RAGPipeline(config=config)
        logger.info("✓ Pipeline 初始化成功")
        
        # 2. 检查是否有测试文档
        test_doc_dir = project_root / "data" / "raw" / "fire_docs_chinese" / "消防法律及技术文档大全"
        if not test_doc_dir.exists():
            logger.warning(f"测试目录不存在: {test_doc_dir}")
            logger.info("请先解压消防文档到 data/raw/fire_docs_chinese/")
            return False
        
        # 3. 导入文档
        logger.info("\n【步骤 2】导入文档到知识库...")
        stats = pipeline.ingest_documents(str(test_doc_dir), file_types=[".pdf", ".docx"])
        
        if stats["status"] != "success":
            logger.error(f"文档导入失败: {stats}")
            return False
        
        logger.info("✓ 文档导入成功")
        
        # 4. 查询测试
        logger.info("\n【步骤 3】执行查询测试...")
        test_questions = [
            "消防法规定单位和个人有什么义务？",
            "建筑物消防有哪些要求？",
            "发现火灾应该如何处理？",
            "占用消防通道会有什么处罚？",
            "单位的消防安全职责包括哪些？"
        ]
        
        results = []
        for i, question in enumerate(test_questions, 1):
            logger.info(f"\n--- 测试问题 {i}/{len(test_questions)} ---")
            logger.info(f"问题: {question}")
            
            response = pipeline.query(question, top_k=3, use_llm=False)
            
            logger.info(f"答案预览: {response.answer[:100]}...")
            logger.info(f"来源数量: {len(response.sources)}")
            logger.info(f"响应时间: {response.response_time:.2f} 秒")
            
            results.append({
                "question": question,
                "answer_length": len(response.answer),
                "sources_count": len(response.sources),
                "response_time": response.response_time
            })
        
        # 5. 统计结果
        logger.info("\n" + "=" * 80)
        logger.info("测试结果汇总")
        logger.info("=" * 80)
        
        avg_response_time = sum(r["response_time"] for r in results) / len(results)
        avg_sources = sum(r["sources_count"] for r in results) / len(results)
        
        logger.info(f"测试问题数: {len(results)}")
        logger.info(f"平均响应时间: {avg_response_time:.2f} 秒")
        logger.info(f"平均来源数: {avg_sources:.1f}")
        
        # 6. Pipeline 状态
        logger.info("\nPipeline 状态:")
        status = pipeline.get_pipeline_status()
        logger.info(f"  - 文档总数: {status['document_count']}")
        logger.info(f"  - 向量维度: {status['embedding_model']['dimension']}")
        logger.info(f"  - LLM 可用: {status['llm_available']}")
        logger.info("\n" + "=" * 80)
        logger.info("✅ Phase 1 集成测试完成！")
        logger.info("=" * 80)
        
        return True
        
    except Exception as e:
        logger.error(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        # 保留测试数据，不删除
        logger.info(f"\n测试数据库已保留: {project_root / 'vector_store' / 'phase1_test'}")
        logger.info("可以继续使用此数据库进行后续测试")


if __name__ == "__main__":
    success = test_phase1()
    sys.exit(0 if success else 1)
