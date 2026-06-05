#!/usr/bin/env python3
"""测试 PPTX 文件解析功能"""

from src.services.document_loader import DocumentLoader
import sys

def test_pptx():
    loader = DocumentLoader()
    
    # 测试带图片的 PPTX 文件（110 张图片）
    pptx_file = '/root/autodl-tmp/XiaoFang/data/raw/fire_docs_chinese/消防法律及技术文档大全/技术标准类/国家技术标准巡回培训课件/建筑/2015-10-25新建规+15指南宣贯通稿OK.pptx'
    
    print('=== 测试 PPTX 文件解析（带 110 张图片 + OCR） ===')
    print(f'文件: {pptx_file}')
    print()
    
    try:
        doc = loader.load_document(pptx_file)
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
    success = test_pptx()
    sys.exit(0 if success else 1)
