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
    """文本分割器"""
    
    def __init__(
        self,
        chunk_size: int = 600,
        chunk_overlap: int = 100,
        separators: Optional[List[str]] = None
    ):
        """
        初始化文本分割器
        
        Args:
            chunk_size: 每个文本块的目标字符数
            chunk_overlap: 文本块之间的重叠字符数
            separators: 分隔符列表（按优先级排序）
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        # 默认分隔符（按优先级从高到低）
        if separators is None:
            self.separators = [
                "\n\n",      # 段落
                "\n",        # 换行
                "。",        # 句号
                "！",        # 感叹号
                "？",        # 问号
                "；",        # 分号
                "，",        # 逗号
                " ",         # 空格
                "",          # 字符级
            ]
        else:
            self.separators = separators
        
        logger.info(f"TextSplitter 初始化: chunk_size={chunk_size}, overlap={chunk_overlap}")
    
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
        
        logger.debug(f"开始分割文本: 总长度={len(text)}")
        
        # 使用递归分割策略
        chunks = self._split_text_recursive(text, self.separators)
        
        # 转换为 TextChunk 对象
        text_chunks = []
        for i, chunk_text in enumerate(chunks):
            if not chunk_text.strip():
                continue
            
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
                content=chunk_text.strip(),
                chunk_id=chunk_id,
                doc_id=doc_id,
                doc_name=doc_name,
                chunk_index=i,
                start_pos=start_pos,
                end_pos=end_pos,
                metadata={
                    'chunk_size': len(chunk_text),
                    'source_file': doc_name,  # 添加文件名
                    'file_name': doc_name,    # 兼容不同字段名
                    'original_filename': doc_name,
                    'doc_id': doc_id,
                    'chunk_index': i,
                }
            )
            
            text_chunks.append(text_chunk)
        
        logger.info(f"分割完成: 生成 {len(text_chunks)} 个文本块")
        
        return text_chunks
    
    def _split_text_recursive(self, text: str, separators: List[str]) -> List[str]:
        """
        递归分割文本
        
        尝试使用优先级最高的分隔符分割，如果片段仍然太大，
        则使用下一个分隔符继续分割。
        """
        final_chunks = []
        
        # 获取当前优先级的分隔符
        separator = separators[-1]
        new_separators = separators[:-1]
        
        if separator:
            # 使用正则表达式分割，保留分隔符
            splits = self._split_with_separator(text, separator)
        else:
            # 字符级分割
            splits = self._split_into_characters(text)
        
        # 处理每个分割片段
        good_splits = []
        
        for split in splits:
            if len(split) < self.chunk_size:
                # 片段足够小，可以合并
                good_splits.append(split)
            else:
                # 片段仍然太大
                if good_splits:
                    # 先合并之前的小片段
                    merged = self._merge_splits(good_splits, separator)
                    final_chunks.extend(merged)
                    good_splits = []
                
                # 如果有更多分隔符，继续递归分割
                if new_separators:
                    sub_chunks = self._split_text_recursive(split, new_separators)
                    final_chunks.extend(sub_chunks)
                else:
                    # 没有更多分隔符，直接截断
                    final_chunks.append(split[:self.chunk_size])
        
        # 处理剩余的小片段
        if good_splits:
            merged = self._merge_splits(good_splits, separator)
            final_chunks.extend(merged)
        
        return final_chunks
    
    def _split_with_separator(self, text: str, separator: str) -> List[str]:
        """
        使用分隔符分割文本，保留分隔符在片段末尾
        """
        if not separator:
            return [text]
        
        # 使用正则表达式分割
        if separator in ["\n\n", "\n"]:
            # 对于换行符，保留在片段末尾
            splits = text.split(separator)
            result = []
            for i, split in enumerate(splits):
                if i < len(splits) - 1:
                    result.append(split + separator)
                else:
                    if split:
                        result.append(split)
            return result
        else:
            # 对于标点符号，保留在片段末尾
            splits = re.split(f'({re.escape(separator)})', text)
            result = []
            for i in range(0, len(splits) - 1, 2):
                combined = splits[i] + (splits[i+1] if i+1 < len(splits) else "")
                if combined:
                    result.append(combined)
            if len(splits) % 2 == 1 and splits[-1]:
                result.append(splits[-1])
            return result
    
    def _split_into_characters(self, text: str) -> List[str]:
        """
        将文本分割为单个字符
        """
        return list(text)
    
    def _merge_splits(self, splits: List[str], separator: str) -> List[str]:
        """
        合并小片段，确保不超过 chunk_size
        """
        merged_chunks = []
        current_chunk = ""
        
        for split in splits:
            if not split:
                continue
            
            # 如果添加这个片段会超过限制
            if len(current_chunk) + len(split) > self.chunk_size:
                if current_chunk:
                    merged_chunks.append(current_chunk)
                current_chunk = split
            else:
                current_chunk += split
        
        # 添加最后一个片段
        if current_chunk:
            merged_chunks.append(current_chunk)
        
        # 添加重叠部分
        if self.chunk_overlap > 0 and len(merged_chunks) > 1:
            merged_chunks_with_overlap = []
            for i, chunk in enumerate(merged_chunks):
                if i > 0:
                    # 添加前一个片段的末尾作为重叠
                    prev_chunk = merged_chunks[i-1]
                    overlap_text = prev_chunk[-self.chunk_overlap:]
                    chunk = overlap_text + chunk
                
                merged_chunks_with_overlap.append(chunk)
            
            return merged_chunks_with_overlap
        
        return merged_chunks
    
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
    
    第四段。消防控制室应当实行24小时值班制度。值班人员应当持证上岗。
    
    第五段内容较长，用于测试分割效果。根据《中华人民共和国消防法》规定，任何单位和个人都有维护消防安全、保护消防设施、预防火灾、报告火警的义务。任何单位和成年人都有参加有组织的灭火工作的义务。各级人民政府应当组织开展经常性的消防宣传教育，提高公民的消防安全意识。机关、团体、企业、事业等单位，应当加强对本单位人员的消防宣传教育。应急管理部门及消防救援机构应当加强消防法律、法规的宣传，并督促、指导、协助有关单位做好消防宣传教育工作。教育、人力资源行政主管部门和学校、有关职业培训机构应当将消防知识纳入教育、教学、培训的内容。新闻、广播、电视等有关单位，应当有针对性地面向社会进行消防宣传教育。工会、共产主义青年团、妇女联合会等团体应当结合各自工作对象的特点，组织开展消防宣传教育。村民委员会、居民委员会应当协助人民政府以及公安机关、应急管理等部门，加强消防宣传教育。
    """
    
    splitter = TextSplitter(chunk_size=200, chunk_overlap=30)
    chunks = splitter.split_text(test_text, doc_id="test_doc", doc_name="测试文档")
    
    print(f"生成了 {len(chunks)} 个文本块:\n")
    for i, chunk in enumerate(chunks):
        print(f"--- 块 {i} (ID: {chunk.chunk_id}) ---")
        print(f"长度: {len(chunk.content)} 字符")
        print(f"内容: {chunk.content[:100]}...")
        print()
