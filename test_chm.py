#!/usr/bin/env python3
"""测试 CHM 文件解析功能"""

from src.services.document_loader import DocumentLoader
import sys

def test_chm():
    loader = DocumentLoader()
    
    # 测试 CHM 文件
    chm_file = '/root/autodl-tmp/XiaoFang/data/raw/fire_docs_chinese/消防法律及技术文档大全/技术标准类/建筑-2010.chm'
    
    print('=== 测试 CHM 文件解析 ===')
    print(f'文件: {chm_file}')
    print()
    
    try:
        doc = loader.load_document(chm_file)
        print(f'✅ 解析成功!')
        print(f'文件名: {doc["file_name"]}')
        print(f'文件类型: {doc["file_type"]}')
        print(f'字符数: {doc["metadata"]["char_count"]}')
        print()
        print('前1000字符:')
        print(doc['content'][:1000])
        print()
        print('='*60)
        return True
    except Exception as e:
        print(f'❌ 解析失败: {e}')
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = test_chm()
    sys.exit(0 if success else 1)
