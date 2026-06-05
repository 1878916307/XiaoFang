"""
数据迁移脚本：ChromaDB → Qdrant

功能：
- 读取 ChromaDB 中的所有文档
- 批量导入到 Qdrant
- 验证数据完整性
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.storage.vector_db import VectorDatabase
from src.storage.qdrant_db import QdrantVectorDB
from loguru import logger


def migrate_chroma_to_qdrant(
    chroma_path: str = "./vector_store/chroma_db",
    qdrant_url: str = "http://localhost:6333",
    collection_name: str = "fire_safety_docs",
    batch_size: int = 1000
):
    """
    迁移 ChromaDB 数据到 Qdrant
    
    Args:
        chroma_path: ChromaDB 路径
        qdrant_url: Qdrant 服务器地址
        collection_name: 集合名称
        batch_size: 批量大小
    """
    logger.info("=" * 80)
    logger.info("开始迁移: ChromaDB → Qdrant")
    logger.info("=" * 80)
    
    # 1. 连接 ChromaDB
    logger.info("\n【步骤 1】连接 ChromaDB...")
    chroma_db = VectorDatabase(persist_directory=chroma_path)
    chroma_count = chroma_db.get_document_count()
    logger.info(f"✓ ChromaDB 文档数量: {chroma_count}")
    
    if chroma_count == 0:
        logger.warning("⚠ ChromaDB 中没有数据，无需迁移")
        return
    
    # 2. 连接 Qdrant
    logger.info("\n【步骤 2】连接 Qdrant...")
    qdrant_db = QdrantVectorDB(
        url=qdrant_url,
        collection_name=collection_name,
        vector_size=1024
    )
    
    # 清空目标集合（如果需要）
    logger.info("清空 Qdrant 集合...")
    qdrant_db.clear_collection()
    
    # 3. 读取 ChromaDB 所有数据
    logger.info("\n【步骤 3】读取 ChromaDB 数据...")
    collection = chroma_db.collection
    
    # 分批读取（避免内存溢出）
    offset = 0
    total_migrated = 0
    
    while offset < chroma_count:
        limit = min(batch_size, chroma_count - offset)
        
        # 获取一批数据
        batch = collection.get(
            limit=limit,
            offset=offset,
            include=["embeddings", "documents", "metadatas", "ids"]
        )
        
        if not batch["ids"]:
            break
        
        # 4. 导入 Qdrant
        logger.info(f"\n【步骤 4】迁移批次 {offset // batch_size + 1}...")
        logger.info(f"  范围: {offset} - {offset + limit}")
        
        success = qdrant_db.add_documents(
            embeddings=batch["embeddings"],
            documents=batch["documents"],
            metadatas=batch["metadatas"],
            ids=batch["ids"]
        )
        
        if success:
            total_migrated += len(batch["ids"])
            logger.info(f"  ✓ 成功迁移 {len(batch['ids'])} 个文档")
        else:
            logger.error(f"  ❌ 批次迁移失败")
        
        offset += limit
    
    # 5. 验证数据
    logger.info("\n【步骤 5】验证数据完整性...")
    qdrant_count = qdrant_db.get_document_count()
    
    logger.info(f"  ChromaDB 文档数: {chroma_count}")
    logger.info(f"  Qdrant 文档数: {qdrant_count}")
    
    if qdrant_count == chroma_count:
        logger.info("  ✅ 数据迁移成功！数量一致")
    else:
        logger.warning(f"  ⚠️  数据不一致！差异: {abs(qdrant_count - chroma_count)}")
    
    # 6. 显示集合信息
    logger.info("\n【步骤 6】Qdrant 集合信息:")
    info = qdrant_db.get_collection_info()
    for key, value in info.items():
        logger.info(f"  {key}: {value}")
    
    logger.info("\n" + "=" * 80)
    logger.info("迁移完成！")
    logger.info("=" * 80)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="迁移 ChromaDB 数据到 Qdrant")
    parser.add_argument("--chroma-path", default="./vector_store/chroma_db", help="ChromaDB 路径")
    parser.add_argument("--qdrant-url", default="http://localhost:6333", help="Qdrant 服务器地址")
    parser.add_argument("--collection", default="fire_safety_docs", help="集合名称")
    parser.add_argument("--batch-size", type=int, default=1000, help="批量大小")
    
    args = parser.parse_args()
    
    migrate_chroma_to_qdrant(
        chroma_path=args.chroma_path,
        qdrant_url=args.qdrant_url,
        collection_name=args.collection,
        batch_size=args.batch_size
    )
