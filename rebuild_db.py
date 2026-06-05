#!/usr/bin/env python3
"""
重新分片并重建向量数据库
使用 config.yaml 中的配置 (当前 chunk_size=256, chunk_overlap=32)
支持命令行参数和详细日志
"""

import sys
sys.path.insert(0, '/root/autodl-tmp/XiaoFang')

from src.core.rag_pipeline import RAGPipeline
from src.config.config_manager import ConfigManager
import time
import asyncio
import argparse
import json
from datetime import datetime
from pathlib import Path

async def main(args):
    print("=" * 80)
    print("🔄 重新分片并重建向量数据库")
    print("=" * 80)
    
    # 加载配置（使用 ConfigManager 单例）
    config_manager = ConfigManager.get_instance()
    config = config_manager.get_all()
    
    print(f"\n📋 当前配置:")
    print(f"   - 数据源: {args.source}")
    print(f"   - chunk_size: {config['document']['text_splitter']['chunk_size']}")
    print(f"   - chunk_overlap: {config['document']['text_splitter']['chunk_overlap']}")
    print(f"   - 清空数据库: {'是' if args.clear else '否'}")
    print(f"   - 测试查询: {args.test_query or '默认'}")
    
    # 初始化 RAG Pipeline
    print("\n🚀 初始化 RAG Pipeline...")
    rag = RAGPipeline(config=config)
    
    print(f"\n✅ Pipeline 状态:")
    print(f"   - LLM 可用: {rag.llm_service is not None}")
    print(f"   - 当前文档数: {rag.vector_db.get_document_count()}")
    
    # 导入文档
    print("\n📚 开始导入文档...")
    start_time = time.time()
    
    success_files = []
    failed_files = []
    
    try:
        result = rag.ingest_documents(
            source_path=args.source,
            file_types=None,
            clear_before_ingest=args.clear  # 导入前清空数据库
        )
        
        elapsed = time.time() - start_time
        
        print(f"\n{'='*80}")
        print("✅ 导入完成!")
        print(f"{'='*80}")
        print(f"   - 处理文档数: {result.get('documents_processed', 0)}")
        print(f"   - 创建分片数: {result.get('chunks_created', 0)}")
        print(f"   - 总耗时: {elapsed:.2f} 秒 ({elapsed/60:.1f} 分钟)")
        print(f"   - 向量数据库文档总数: {rag.vector_db.get_document_count()}")
        
        # 生成报告
        report = {
            "timestamp": datetime.now().isoformat(),
            "config": {
                "source_path": args.source,
                "chunk_size": config['document']['text_splitter']['chunk_size'],
                "chunk_overlap": config['document']['text_splitter']['chunk_overlap'],
                "clear_before_ingest": args.clear
            },
            "statistics": {
                "documents_processed": result.get('documents_processed', 0),
                "chunks_created": result.get('chunks_created', 0),
                "total_docs_in_db": rag.vector_db.get_document_count(),
                "elapsed_seconds": round(elapsed, 2),
                "elapsed_minutes": round(elapsed / 60, 2)
            }
        }
        
        # 保存报告
        report_path = Path('logs/rebuild_report.json')
        report_dir = report_path.parent
        report_dir.mkdir(exist_ok=True)
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        print(f"\n📄 报告已保存: {report_path}")
        
    except Exception as e:
        print(f"\n❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return
    
    # 测试问答
    test_question = args.test_query or "消防栓损坏怎么办？"
    print(f"\n\n🧪 测试问答功能...")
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
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='重建向量数据库')
    parser.add_argument('--source', type=str, default='./data/raw/fire_docs_chinese',
                        help='文档源路径 (默认: ./data/raw/fire_docs_chinese)')
    parser.add_argument('--clear', action='store_true', default=True,
                        help='清空数据库后重建 (默认: True)')
    parser.add_argument('--no-clear', action='store_false', dest='clear',
                        help='不清空数据库，增量导入')
    parser.add_argument('--test-query', type=str, default=None,
                        help='测试查询问题 (默认: 消防栓损坏怎么办？)')
    
    args = parser.parse_args()
    
    asyncio.run(main(args))
