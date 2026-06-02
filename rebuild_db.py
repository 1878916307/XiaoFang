#!/usr/bin/env python3
"""
重新分片并重建向量数据库
使用新的 chunk_size=500, chunk_overlap=63
"""

import sys
sys.path.insert(0, '/root/autodl-tmp/XiaoFang')

from src.core.rag_pipeline import RAGPipeline
from src.config.config_manager import ConfigManager
import time
import asyncio

async def main():
    print("=" * 80)
    print("🔄 重新分片并重建向量数据库")
    print("=" * 80)
    
    # 加载配置（使用 ConfigManager 单例）
    config_manager = ConfigManager.get_instance()
    config = config_manager.get_all()
    
    print(f"\n📋 当前配置:")
    print(f"   - chunk_size: {config['document']['text_splitter']['chunk_size']}")
    print(f"   - chunk_overlap: {config['document']['text_splitter']['chunk_overlap']}")
    
    # 初始化 RAG Pipeline
    print("\n🚀 初始化 RAG Pipeline...")
    rag = RAGPipeline(config=config)
    
    print(f"\n✅ Pipeline 状态:")
    print(f"   - LLM 可用: {rag.llm_service is not None}")
    print(f"   - 当前文档数: {rag.vector_db.get_document_count()}")
    
    # 导入文档
    print("\n📚 开始导入文档...")
    start_time = time.time()
    
    try:
        result = rag.ingest_documents(
            source_path='./data/raw/fire_docs_chinese',
            file_types=None,
            clear_before_ingest=True  # 导入前清空数据库
        )
        
        elapsed = time.time() - start_time
        
        print(f"\n{'='*80}")
        print("✅ 导入完成!")
        print(f"{'='*80}")
        print(f"   - 处理文档数: {result.get('documents_processed', 0)}")
        print(f"   - 创建分片数: {result.get('chunks_created', 0)}")
        print(f"   - 总耗时: {elapsed:.2f} 秒 ({elapsed/60:.1f} 分钟)")
        print(f"   - 向量数据库文档总数: {rag.vector_db.get_document_count()}")
        
    except Exception as e:
        print(f"\n❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return
    
    # 测试问答
    print("\n\n🧪 测试问答功能...")
    test_question = "消防栓损坏怎么办？"
    print(f"问题: {test_question}")
    
    try:
        response = await rag.query_async(test_question)
        print(f"\n回答: {response.answer[:200]}...")
        print(f"\n来源文档数: {len(response.sources) if response.sources else 0}")
        if response.sources:
            for i, src in enumerate(response.sources[:2], 1):
                print(f"  {i}. {src.get('metadata', {}).get('source_file', 'unknown')}")
    except Exception as e:
        print(f"测试失败: {str(e)}")
    
    print("\n" + "=" * 80)
    print("🎉 数据库重建完成！")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(main())
