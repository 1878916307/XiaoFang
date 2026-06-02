#!/usr/bin/env python3
"""
LLM 问答功能测试脚本（异步版本）
"""

import sys
sys.path.insert(0, '/root/autodl-tmp/XiaoFang')

from src.core.rag_pipeline import RAGPipeline
import yaml
import time
import asyncio


async def main():
    print("=" * 80)
    print("🧪 LLM 问答功能测试（异步）")
    print("=" * 80)

    # 加载配置
    with open('/root/autodl-tmp/XiaoFang/config/config.yaml', 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # 初始化 RAG Pipeline（使用配置）
    print("\n🚀 初始化 RAG Pipeline...")
    rag = RAGPipeline(config=config)

    print(f"\n✅ Pipeline 状态:")
    print(f"   - LLM 可用: {rag.llm_service is not None}")

    # 测试问题
    test_questions = [
        "什么是火灾？",
        "消防法有哪些主要规定？",
    ]

    for i, question in enumerate(test_questions, 1):
        print(f"\n{'='*80}")
        print(f"📝 测试问题 {i}: {question}")
        print(f"{'='*80}")
        
        start_time = time.time()
        
        try:
            # 执行查询（使用异步 LLM）
            result = await rag.query_async(question, top_k=3, use_llm=True)
            
            elapsed = time.time() - start_time
            
            print(f"\n⏱️  耗时: {elapsed:.2f} 秒")
            print(f"\n💡 答案:\n{result.answer[:500]}...")
            print(f"\n📊 来源文档数: {len(result.sources)}")
            
        except Exception as e:
            print(f"\n❌ 错误: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'='*80}")
    print("✅ 测试完成！")
    print(f"{'='*80}\n")


if __name__ == '__main__':
    asyncio.run(main())
