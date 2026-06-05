"""
文本分割器模块
将长文档分割成适合向量化的文本块
"""

from typing import List, Dict, Optional
from dataclasses import dataclass, field
import re
from loguru import logger


@dataclass
class TextChunk:
    """文本块数据类"""
    content: str                    # 文本内容
    chunk_id: str                   # 块ID
    doc_id: str                     # 文档ID
    doc_name: str                   # 文档名称
    chunk_index: int                # 在文档中的索引
    start_pos: int                  # 在原文中的起始位置
    end_pos: int                    # 在原文中的结束位置
    metadata: Dict = field(default_factory=dict)  # 元数据
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'content': self.content,
            'chunk_id': self.chunk_id,
            'doc_id': self.doc_id,
            'doc_name': self.doc_name,
            'chunk_index': self.chunk_index,
            'start_pos': self.start_pos,
            'end_pos': self.end_pos,
            'metadata': self.metadata,
        }


class TextSplitter:
    """文本分割器（按字符数量切分）"""
    
    def __init__(
        self,
        chunk_size: int = 256,
        chunk_overlap: int = 32
    ):
        """
        初始化文本分割器
        
        Args:
            chunk_size: 每个文本块的字符数（默认256）
            chunk_overlap: 文本块之间的重叠字符数（默认32）
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        logger.info(f"TextSplitter 初始化: chunk_size={chunk_size}, overlap={chunk_overlap}")
    
    def _clean_text(self, text: str) -> str:
        """
        清理文本中的多余空白
        
        Args:
            text: 原始文本
            
        Returns:
            清理后的文本
        """
        if not text:
            return text
        
        # 1. 替换多个连续换行为单个换行
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # 2. 替换多个连续空格为单个空格（保留换行）
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # 替换行内多个空格为单个空格
            line = re.sub(r' {2,}', ' ', line)
            # 去除行首行尾空白
            line = line.strip()
            cleaned_lines.append(line)
        
        text = '\n'.join(cleaned_lines)
        
        # 3. 去除开头的空行
        text = text.lstrip('\n')
        
        # 4. 去除结尾的空白
        text = text.rstrip()
        
        return text
    
    def split_text(self, text: str, doc_id: str = "", doc_name: str = "") -> List[TextChunk]:
        """
        分割文本
        
        Args:
            text: 要分割的文本
            doc_id: 文档ID
            doc_name: 文档名称
            
        Returns:
            List[TextChunk]: 文本块列表
        """
        if not text or not text.strip():
            logger.warning("空文本，返回空列表")
            return []
        
        # 预处理：清理多余空白
        text = self._clean_text(text)
        
        logger.debug(f"开始分割文本: 总长度={len(text)}")
        
        # 简单按字符数量切分（固定 chunk_size + overlap）
        chunks = self._split_by_char_count(text)
        
        # 转换为 TextChunk 对象
        text_chunks = []
        
        for i, chunk_text in enumerate(chunks):
            # 计算位置
            if i == 0:
                start_pos = 0
            else:
                # 简化处理：假设连续
                start_pos = text_chunks[-1].end_pos - self.chunk_overlap
            
            end_pos = start_pos + len(chunk_text)
            
            # 生成 chunk_id
            chunk_id = f"{doc_id}_chunk_{i}" if doc_id else f"chunk_{i}"
            
            text_chunk = TextChunk(
                content=chunk_text,
                chunk_id=chunk_id,
                doc_id=doc_id,
                doc_name=doc_name,
                chunk_index=i,
                start_pos=start_pos,
                end_pos=end_pos,
                metadata={
                    'chunk_size': len(chunk_text),
                    'source_file': doc_name,
                    'file_name': doc_name,
                    'original_filename': doc_name,
                    'doc_id': doc_id,
                    'chunk_index': i,
                }
            )
            
            text_chunks.append(text_chunk)
        
        logger.info(f"分割完成: 生成 {len(text_chunks)} 个文本块")
        
        return text_chunks
    
    def _split_by_char_count(self, text: str) -> List[str]:
        """
        按字符数量切分文本（固定 chunk_size + overlap）
        
        Args:
            text: 要分割的文本
            
        Returns:
            文本片段列表
        """
        if not text:
            return []
        
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            # 计算结束位置
            end = start + self.chunk_size
            
            # 如果不是最后一个片段，添加重叠
            if end < text_len and self.chunk_overlap > 0:
                # 确保重叠不超过剩余长度
                actual_end = min(end + self.chunk_overlap, text_len)
                chunk = text[start:actual_end]
            else:
                # 最后一个片段，不添加重叠
                chunk = text[start:end]
            
            chunks.append(chunk)
            
            # 移动到下一个位置（跳过整个 chunk，包括重叠部分）
            start = start + len(chunk)
        
        return chunks
    
    def split_documents(self, documents: List[Dict]) -> List[TextChunk]:
        """
        批量分割文档
        
        Args:
            documents: DocumentLoader 返回的文档列表
            
        Returns:
            List[TextChunk]: 所有文本块
        """
        all_chunks = []
        
        for i, doc in enumerate(documents):
            doc_id = doc.get('file_path', f"doc_{i}")
            doc_name = doc.get('file_name', f"document_{i}")
            content = doc.get('content', '')
            
            chunks = self.split_text(content, doc_id, doc_name)
            all_chunks.extend(chunks)
            
            logger.debug(f"文档 {i+1}/{len(documents)}: {doc_name} → {len(chunks)} 个块")
        
        logger.info(f"批量分割完成: {len(documents)} 个文档 → {len(all_chunks)} 个文本块")
        
        return all_chunks


# 便捷函数
def split_single_document(document: Dict, chunk_size: int = 600, chunk_overlap: int = 100) -> List[TextChunk]:
    """快速分割单个文档"""
    splitter = TextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return splitter.split_documents([document])


if __name__ == "__main__":
    # 测试代码
    test_text = """
    这是第一段测试文本。消防法律法规是保障消防安全的重要依据。
    
    这是第二段。高层建筑需要特别的消防设施配置。包括灭火器、消火栓、喷淋系统等。
    
    第三段内容。电动自行车充电场所应当符合消防安全要求。不得在室内停放和充电。
    
    第四段。消防控制室应当实行24小时值班制度。这是第一段测试文本。消防法律法规是保障消防安全的重要依据。

这是第二段。高层建筑需要特别的消防设施配置。包括灭火器、消火栓、喷淋系统等。

第三段内容。电动自行车充电场所应当符合消防安全要求。不得在...

--- 块 1 (ID: test_doc_chunk_1) ---
长度: 270 字符
内容: 防宣传教育，提高公民的消防安全意识。机关、团体、企业、事业等单位，应当加强对本单位人员的消防宣传教育。应急管理部门及消防救援机构应当加强消防法律、法规的宣传，并督促、指导、协助有关单位做好消防宣传教育值班人员应当持证上岗。
    
    第五段内容较长，用于测试分割效果。根据《中华人民共和国消防法》规定，任何单位和个人都有维护消防安全、保护消防设施、预防火灾、报告火警的义务。任何单位和成年人都有参加有组织的灭火工作的义务。各级人民政府应当组织开展经常性的消防宣传教育，提高公民的消防安全意识。机关、团体、企业、事业等单位，应当加强对本单位人员的消防宣传教育。应急管理部门及消防救援机构应当加强消防法律、法规的宣传，并督促、指导、协助有关单位做好消防宣传教育工作。教育、人力资源行政主管部门和学校、有关职业培训机构应当将消防知识纳入教育、教学、培训的内容。新闻、广播、电视等有关单位，应当有针对性地面向社会进行消防宣传教育。工会、共产主义青年团、妇女联合会等团体应当结合各自工作对象的特点，组织开展消防宣传教育。村民委员会、居民委员会应当协助人民政府以及公安机关、应急管理等部门，加强消防宣传教育。
    """
    
    splitter = TextSplitter(chunk_size=256, chunk_overlap=32)
    chunks = splitter.split_text(test_text, doc_id="test_doc", doc_name="测试文档")
    
    print(f"生成了 {len(chunks)} 个文本块:\n")
    for i, chunk in enumerate(chunks):
        print(f"--- 块 {i} (ID: {chunk.chunk_id}) ---")
        print(f"长度: {len(chunk.content)} 字符")
        print(f"内容: {chunk.content[:100]}...")
        print()
