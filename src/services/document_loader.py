"""
文档加载器模块
支持 PDF、DOC、DOCX、PPT、PPTX、CHM 格式文档的文本提取
"""

import os
from typing import List, Dict, Optional
from pathlib import Path
from loguru import logger


class DocumentLoader:
    """文档加载器，支持多种格式的文档解析"""
    
    def __init__(self):
        self.supported_formats = {
            '.pdf': self._load_pdf,
            '.docx': self._load_docx,
            '.doc': self._load_doc,
            '.pptx': self._load_pptx,
            '.ppt': self._load_ppt,
            '.chm': self._load_chm,
        }
        
    def load_document(self, file_path: str) -> Dict:
        """
        加载单个文档
        
        Args:
            file_path: 文档路径
            
        Returns:
            Dict: {
                'file_path': str,
                'file_name': str,
                'file_type': str,
                'content': str,
                'metadata': Dict
            }
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        file_ext = file_path.suffix.lower()
        
        if file_ext not in self.supported_formats:
            raise ValueError(f"不支持的文件格式: {file_ext}，支持的格式: {list(self.supported_formats.keys())}")
        
        logger.info(f"正在加载文档: {file_path.name}")
        
        try:
            # 提取文本
            content = self.supported_formats[file_ext](file_path)
            
            # 清理空白（所有格式统一处理）
            content = self._clean_document_content(content)
            
            # 构建返回结果
            result = {
                'file_path': str(file_path),
                'file_name': file_path.name,
                'file_type': file_ext,
                'content': content,
                'metadata': {
                    'source_file': file_path.name,  # 用于 API 显示
                    'original_filename': file_path.name,  # 原始文件名
                    'file_size': file_path.stat().st_size,
                    'char_count': len(content),
                }
            }
            
            logger.info(f"文档加载成功: {file_path.name}, 字符数: {len(content)}")
            return result
            
        except Exception as e:
            logger.error(f"文档加载失败: {file_path.name}, 错误: {str(e)}")
            raise
    
    def load_directory(
        self, 
        directory: str, 
        recursive: bool = False,
        file_types: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        批量加载目录下的所有文档
        
        Args:
            directory: 目录路径
            recursive: 是否递归子目录
            file_types: 指定文件类型列表（如 ['.pdf', '.docx']），None 表示全部支持类型
            
        Returns:
            List[Dict]: 文档列表
        """
        directory = Path(directory)
        
        if not directory.exists():
            raise FileNotFoundError(f"目录不存在: {directory}")
        
        documents = []
        
        # 确定要加载的文件类型
        target_types = file_types if file_types else list(self.supported_formats.keys())
        
        # 获取所有支持的文件
        if recursive:
            files = [f for f in directory.rglob('*') if f.suffix.lower() in target_types]
        else:
            files = [f for f in directory.iterdir() if f.is_file() and f.suffix.lower() in target_types]
        
        logger.info(f"找到 {len(files)} 个文档")
        
        # 逐个加载
        success_count = 0
        fail_count = 0
        
        for file_path in files:
            try:
                doc = self.load_document(file_path)
                documents.append(doc)
                success_count += 1
            except Exception as e:
                logger.warning(f"跳过文件 {file_path.name}: {str(e)}")
                fail_count += 1
        
        logger.info(f"加载完成: 成功 {success_count}, 失败 {fail_count}")
        
        return documents
    
    def _clean_document_content(self, content: str) -> str:
        """
        清理文档内容中的多余空白（所有格式统一处理）
        
        Args:
            content: 原始文档内容
            
        Returns:
            清理后的内容
        """
        if not content:
            return content
        
        import re
        
        # 1. 替换多个连续换行为单个换行（保留段落分隔）
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        # 2. 去除每行首尾空白
        lines = content.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line:  # 跳过空行
                cleaned_lines.append(line)
        
        content = '\n'.join(cleaned_lines)
        
        # 3. 去除开头和结尾的空白
        content = content.strip()
        
        return content
    
    def _load_pdf(self, file_path: Path) -> str:
        """
        加载 PDF 文件
        
        使用 PyMuPDF (fitz) 提取文本，智能检测并OCR处理图片
        策略：如果页面有图片，优先整页OCR以保留文字顺序
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError("请安装 PyMuPDF: pip install PyMuPDF")
        
        text_parts = []
        image_count = 0
        ocr_page_count = 0
        
        try:
            doc = fitz.open(file_path)
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # 检测页面是否有图片
                image_list = page.get_images(full=True)
                
                if image_list and len(image_list) > 0:
                    # 策略：页面有图片时，整页OCR以保留文字顺序
                    image_count += len(image_list)
                    logger.debug(f"PDF 第{page_num+1}页检测到 {len(image_list)} 张图片，使用整页OCR")
                    
                    # 整页渲染为图片后OCR
                    ocr_text = self._ocr_entire_page(page, page_num)
                    if ocr_text and len(ocr_text.strip()) > 20:
                        text_parts.append(ocr_text)
                        ocr_page_count += 1
                    else:
                        # OCR失败或无内容，回退到普通文本提取
                        text = page.get_text()
                        if text.strip():
                            text_parts.append(text)
                else:
                    # 无图片的页面，直接提取文本
                    text = page.get_text()
                    if text.strip():
                        text_parts.append(text)
            
            doc.close()
            
            if image_count > 0:
                logger.info(f"PDF 共检测到 {image_count} 张图片，整页OCR处理 {ocr_page_count} 页")
            
        except Exception as e:
            logger.error(f"PDF 解析失败: {file_path.name}, 错误: {str(e)}")
            return self._load_pdf_fallback(file_path)
        
        return '\n'.join(text_parts)
    
    def _ocr_entire_page(self, page, page_num):
        """
        对整个PDF页面进行OCR（保留文字顺序）
        
        Args:
            page: PyMuPDF页面对象
            page_num: 页码
            
        Returns:
            str: OCR识别的文本
        """
        try:
            from PIL import Image
            import io
            
            # 将页面渲染为图片（300 DPI保证清晰度）
            mat = fitz.Matrix(300/72, 300/72)  # 缩放因子
            pix = page.get_pixmap(matrix=mat)
            
            # 转换为PIL Image
            image = Image.open(io.BytesIO(pix.tobytes("png")))
            
            # 执行OCR
            ocr_text = self._perform_ocr(image, f"PDF第{page_num+1}页")
            return ocr_text if ocr_text else ""
            
        except Exception as e:
            logger.debug(f"整页OCR失败 (第{page_num+1}页): {str(e)}")
            return ""
    
    def _ocr_pdf_images(self, page, image_list, page_num):
        """
        对PDF页面中的图片进行OCR识别
        
        Args:
            page: PyMuPDF页面对象
            image_list: 图片列表
            page_num: 页码
            
        Returns:
            str: OCR识别的文本，失败返回空字符串
        """
        try:
            from PIL import Image
            import io
        except ImportError:
            logger.warning("请安装 Pillow: pip install Pillow")
            return ""
        
        ocr_results = []
        
        for img_index, img_info in enumerate(image_list):
            try:
                # 提取图片
                xref = img_info[0]
                base_image = page.parent.extract_image(xref)
                image_bytes = base_image["image"]
                
                # 转换为PIL Image
                image = Image.open(io.BytesIO(image_bytes))
                
                # 检查图片大小，太小的图片跳过
                if image.size[0] < 50 or image.size[1] < 50:
                    continue
                
                # 执行OCR
                ocr_text = self._perform_ocr(image, f"PDF第{page_num+1}页-图片{img_index+1}")
                if ocr_text and len(ocr_text.strip()) > 10:  # 至少10个字符才认为有效
                    ocr_results.append(ocr_text)
                    
            except Exception as e:
                logger.debug(f"PDF图片OCR失败 (第{page_num+1}页-图片{img_index+1}): {str(e)}")
                continue
        
        return '\n'.join(ocr_results) if ocr_results else ""
    
    def _perform_ocr(self, image, description=""):
        """
        执行OCR识别
        
        Args:
            image: PIL Image对象
            description: 图片描述（用于日志）
            
        Returns:
            str: 识别的文本
        """
        try:
            # 尝试使用 PaddleOCR
            try:
                from paddleocr import PaddleOCR
                
                # 初始化OCR（首次调用会下载模型）
                if not hasattr(self, '_ocr_engine'):
                    logger.info("初始化 PaddleOCR 引擎 (GPU模式)...")
                    # PaddleOCR 3.x 版本API有变化，尝试多种参数组合
                    try:
                        self._ocr_engine = PaddleOCR(
                            use_angle_cls=True, 
                            lang='ch',
                            use_gpu=True,
                            show_log=False
                        )
                    except TypeError as e1:
                        try:
                            # 移除 show_log
                            self._ocr_engine = PaddleOCR(
                                use_angle_cls=True, 
                                lang='ch',
                                use_gpu=True
                            )
                        except TypeError as e2:
                            # 移除 use_gpu (最新版本)
                            self._ocr_engine = PaddleOCR(
                                use_angle_cls=True, 
                                lang='ch'
                            )
                    logger.info("PaddleOCR 引擎初始化成功 (GPU)")
                
                # 转换为numpy数组
                import numpy as np
                image_np = np.array(image)
                
                # 执行OCR
                result = self._ocr_engine.ocr(image_np, cls=True)
                
                # 提取文本（处理 result[0] 为 None 的情况）
                texts = []
                if result[0] is None:
                    logger.debug(f"OCR结果为空 ({description})")
                    return ""
                
                for line in result[0]:
                    if line and len(line) >= 2:
                        text = line[1][0]  # 提取识别结果
                        confidence = line[1][1]  # 置信度
                        if confidence > 0.6:  # 只保留高置信度的结果
                            texts.append(text)
                
                ocr_text = ' '.join(texts)
                
                if ocr_text.strip():
                    logger.info(f"OCR识别成功 ({description}): {len(ocr_text)} 字符")
                    return ocr_text
                else:
                    logger.debug(f"OCR未识别到文本 ({description})")
                    return ""
                    
            except ImportError:
                logger.warning("PaddleOCR 未安装，跳过图片OCR。安装命令: pip install paddlepaddle paddleocr")
                return ""
                
        except Exception as e:
            logger.error(f"OCR处理失败 ({description}): {str(e)}")
            return ""
    
    def _load_pdf_fallback(self, file_path: Path) -> str:
        """
        PDF 解析备选方案（使用 pdfplumber）
        """
        try:
            import pdfplumber
        except ImportError:
            raise ImportError("请安装 pdfplumber: pip install pdfplumber")
        
        text_parts = []
        
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        
        return '\n'.join(text_parts)
    
    def _load_docx(self, file_path: Path) -> str:
        """
        加载 DOCX 文件
        
        使用 python-docx 提取文本，失败时尝试备选方案
        """
        try:
            from docx import Document
        except ImportError:
            raise ImportError("请安装 python-docx: pip install python-docx")
        
        # 方案1：标准 python-docx 解析
        try:
            doc = Document(file_path)
                        
            # 按顺序提取所有内容（段落、表格、图片）
            text_parts = []
            image_count = 0
                        
            # 提取段落（包含内嵌图片的位置信息）
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)
                            
                # 检查段落中是否有图片
                for run in paragraph.runs:
                    if 'graphicData' in str(run._element.xml):
                        try:
                            # 提取段落中的图片
                            for rel_id in run._element.xpath('.//a:blip/@r:embed'):
                                if rel_id in doc.part.rels:
                                    rel = doc.part.rels[rel_id]
                                    if "image" in rel.target_ref:
                                        image_part = rel.target_part
                                        image_bytes = image_part.blob
                                                    
                                        from PIL import Image
                                        import io
                                        image = Image.open(io.BytesIO(image_bytes))
                                                    
                                        if image.size[0] < 50 or image.size[1] < 50:
                                            continue
                                                    
                                        image_count += 1
                                        logger.debug(f"DOCX 检测到段落图片 #{image_count}")
                                                    
                                        ocr_text = self._perform_ocr(image, f"DOCX图片{image_count}")
                                        if ocr_text and len(ocr_text.strip()) > 10:
                                            text_parts.append(ocr_text)
                        except Exception as e:
                            logger.debug(f"DOCX段落图片提取失败: {str(e)}")
                        
            # 提取表格中的文本
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text)
                    if row_text:
                        text_parts.append(' | '.join(row_text))
                        
            # 提取独立图片（不在段落中的）
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        image_part = rel.target_part
                        image_bytes = image_part.blob
                                    
                        from PIL import Image
                        import io
                        image = Image.open(io.BytesIO(image_bytes))
                                    
                        if image.size[0] < 50 or image.size[1] < 50:
                            continue
                                    
                        image_count += 1
                        logger.debug(f"DOCX 检测到独立图片 #{image_count}")
                                    
                        ocr_text = self._perform_ocr(image, f"DOCX图片{image_count}")
                        if ocr_text and len(ocr_text.strip()) > 10:
                            text_parts.append(ocr_text)
                                        
                    except Exception as e:
                        logger.debug(f"DOCX图片处理失败: {str(e)}")
                        continue
                        
            if image_count > 0:
                logger.info(f"DOCX 共检测到 {image_count} 张图片，OCR识别完成")
                        
            content = '\n'.join(text_parts)
            
            if content.strip():
                return content
            else:
                logger.warning(f"DOCX 未提取到文本，尝试备选方案: {file_path.name}")
                
        except Exception as e:
            logger.warning(f"DOCX 标准解析失败，尝试备选方案: {file_path.name}, 错误: {str(e)}")
        
        # 方案2：尝试用 zipfile 直接读取（处理部分损坏的文件）
        try:
            return self._load_docx_fallback_zip(file_path)
        except Exception as e:
            logger.warning(f"DOCX ZIP备选方案失败: {file_path.name}, 错误: {str(e)}")
        
        # 方案3：尝试用纯文本方式读取（处理非标准格式）
        try:
            return self._load_docx_fallback_text(file_path)
        except Exception as e:
            logger.error(f"DOCX 所有解析方案均失败: {file_path.name}")
            raise
    
    def _load_docx_fallback_zip(self, file_path: Path) -> str:
        """
        DOCX 备选方案1：直接用 zipfile 读取 XML 内容
        """
        import zipfile
        import xml.etree.ElementTree as ET
        
        text_parts = []
        
        with zipfile.ZipFile(file_path, 'r') as zip_file:
            # 读取 document.xml
            if 'word/document.xml' in zip_file.namelist():
                xml_content = zip_file.read('word/document.xml')
                root = ET.fromstring(xml_content)
                
                # 提取所有文本节点
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                for text_elem in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t'):
                    if text_elem.text and text_elem.text.strip():
                        text_parts.append(text_elem.text)
        
        content = '\n'.join(text_parts)
        
        if not content.strip():
            raise ValueError("ZIP方案未提取到文本")
        
        logger.info(f"DOCX ZIP备选方案成功: {file_path.name}, 字符数: {len(content)}")
        return content
    
    def _load_docx_fallback_text(self, file_path: Path) -> str:
        """
        DOCX 备选方案2：尝试作为纯文本读取
        """
        try:
            # 尝试以 UTF-8 读取
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception:
            # 尝试以二进制读取并解码
            with open(file_path, 'rb') as f:
                raw_data = f.read()
                content = raw_data.decode('utf-8', errors='ignore')
        
        # 清理不可打印字符
        import re
        content = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', content)
        content = content.strip()
        
        if not content:
            raise ValueError("纯文本方案未提取到内容")
        
        logger.info(f"DOCX 纯文本备选方案成功: {file_path.name}, 字符数: {len(content)}")
        return content
    
    def _load_doc(self, file_path: Path) -> str:
        """
        加载 DOC 文件（旧版 Word 格式）
        
        将 .doc 文件重命名为 .docx 后加载
        """
        # 将 .doc 后缀改为 .docx
        docx_path = file_path.with_suffix('.docx')
        
        try:
            # 重命名文件
            file_path.rename(docx_path)
            logger.info(f"已将 {file_path.name} 重命名为 {docx_path.name}")
            
            # 使用 _load_docx 方法加载
            content = self._load_docx(docx_path)
            
            # 可选：如果需要保留原文件名，可以改回来
            # docx_path.rename(file_path)
            
            return content
            
        except Exception as e:
            logger.error(f"DOC 文件处理失败: {file_path.name}, 错误: {str(e)}")
            raise
    
    def _load_pptx(self, file_path: Path) -> str:
        """
        加载 PPTX 文件（新版 PowerPoint）
        
        使用 python-pptx 提取幻灯片文本，支持图片 OCR
        """
        try:
            from pptx import Presentation
        except ImportError:
            raise ImportError("请安装 python-pptx: pip install python-pptx")
        
        try:
            prs = Presentation(file_path)
            text_parts = []
            slide_count = 0
            image_count = 0
            ocr_results = []
            
            for slide_num, slide in enumerate(prs.slides, 1):
                slide_texts = []
                
                # 提取形状中的文本
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text = shape.text.strip()
                        if text:
                            slide_texts.append(text)
                    
                    # 检测图片并 OCR
                    if shape.shape_type == 13:  # MSO_SHAPE_TYPE.PICTURE = 13
                        try:
                            image_count += 1
                            logger.info(f"PPTX 第{slide_num}页检测到图片 #{image_count}")
                            
                            # 提取图片数据
                            image_part = shape.image
                            image_bytes = image_part.blob
                            
                            # 转换为 PIL Image
                            from PIL import Image
                            import io
                            image = Image.open(io.BytesIO(image_bytes))
                            
                            # 检查图片大小
                            if image.size[0] < 50 or image.size[1] < 50:
                                continue
                            
                            # 执行 OCR
                            ocr_text = self._perform_ocr(image, f"PPTX第{slide_num}页-图片{image_count}")
                            if ocr_text and len(ocr_text.strip()) > 10:
                                ocr_results.append(ocr_text)
                                
                        except Exception as e:
                            logger.debug(f"PPTX图片OCR失败 (第{slide_num}页-图片{image_count}): {str(e)}")
                            continue
                
                if slide_texts:
                    slide_count += 1
                    text_parts.append('\n'.join(slide_texts))
            
            # 添加 OCR 结果
            if ocr_results:
                text_parts.extend(ocr_results)
                logger.info(f"PPTX 共检测到 {image_count} 张图片，OCR识别 {len(ocr_results)} 张")
            
            content = '\n'.join(text_parts)
            
            if content.strip():
                logger.info(f"PPTX 加载成功: {file_path.name}, {slide_count} 页, {len(content)} 字符")
                return content
            else:
                raise ValueError("未提取到文本内容")
                
        except Exception as e:
            logger.error(f"PPTX 解析失败: {file_path.name}, 错误: {str(e)}")
            raise
    
    def _load_ppt(self, file_path: Path) -> str:
        """
        加载 PPT 文件（旧版 PowerPoint）
        
        尝试将 .ppt 转换为 .pptx 后加载
        注意：仅支持标准 OLE2 格式的 PPT，不支持损坏或非标准格式
        """
        # 将 .ppt 后缀改为 .pptx
        pptx_path = file_path.with_suffix('.pptx')
        
        try:
            # 重命名文件
            file_path.rename(pptx_path)
            logger.info(f"已将 {file_path.name} 重命名为 {pptx_path.name}")
            
            # 使用 _load_pptx 方法加载
            content = self._load_pptx(pptx_path)
            
            return content
            
        except KeyError as e:
            # 非标准 PPTX 格式（旧版二进制 PPT）
            logger.warning(f"⚠ PPT 文件格式不支持（旧版二进制格式）: {file_path.name}")
            logger.warning(f"   建议：使用 LibreOffice 手动转换为 PPTX 格式")
            logger.warning(f"   命令: libreoffice --headless --convert-to pptx {file_path.name}")
            raise ValueError(f"不支持的 PPT 格式（旧版二进制）: {file_path.name}。请使用 LibreOffice 转换为 PPTX 格式")
            
        except Exception as e:
            logger.error(f"PPT 文件处理失败: {file_path.name}, 错误: {str(e)}")
            raise
    
    def _load_chm(self, file_path: Path) -> str:
        """
        加载 CHM 文件（Compiled HTML Help）
        
        使用 7z 解压后解析 HTML 文件
        注意：需要安装 p7zip-full: apt-get install -y p7zip-full
        """
        import subprocess
        import tempfile
        import shutil
        from bs4 import BeautifulSoup
        
        try:
            # 创建临时目录
            temp_dir = tempfile.mkdtemp(prefix="chm_extract_")
            logger.info(f"提取 CHM 到临时目录: {temp_dir}")
            
            # 使用 7z 解压 CHM 文件
            result = subprocess.run(
                ['7z', 'x', str(file_path), f'-o{temp_dir}', '-y'],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode != 0:
                raise RuntimeError(f"7z 解压失败: {result.stderr}")
            
            text_parts = []
            html_count = 0
            
            # 遍历解压后的 HTML 文件
            for root, dirs, files in os.walk(temp_dir):
                for filename in sorted(files):
                    if not filename.lower().endswith(('.html', '.htm')):
                        continue
                    
                    file_path_full = os.path.join(root, filename)
                    
                    try:
                        with open(file_path_full, 'r', encoding='utf-8', errors='ignore') as f:
                            html_content = f.read()
                        
                        html_count += 1
                        
                        # 解析 HTML 提取文本
                        soup = BeautifulSoup(html_content, 'lxml')
                        
                        # 移除脚本和样式
                        for script in soup(["script", "style"]):
                            script.decompose()
                        
                        # 提取文本
                        text = soup.get_text(separator='\n', strip=True)
                        
                        if text and len(text.strip()) > 20:  # 至少20个字符
                            title = filename.replace('.html', '').replace('.htm', '')
                            text_parts.append(f"\n[{title}]\n{text}")
                            
                    except Exception as e:
                        logger.debug(f"CHM HTML文件解析失败 ({filename}): {str(e)}")
                        continue
            
            # 清理临时目录
            shutil.rmtree(temp_dir, ignore_errors=True)
            
            content = '\n'.join(text_parts)
            
            if content.strip():
                logger.info(f"CHM 加载成功: {file_path.name}, {html_count} 个HTML页面, {len(content)} 字符")
                return content
            else:
                raise ValueError("未提取到文本内容")
                
        except FileNotFoundError:
            logger.error("❌ 7z 未安装，请执行: apt-get install -y p7zip-full")
            raise ImportError("请安装 7z: apt-get install -y p7zip-full")
        except Exception as e:
            logger.error(f"CHM 解析失败: {file_path.name}, 错误: {str(e)}")
            raise


class DocumentMetadataExtractor:
    """文档元数据提取器"""
    
    @staticmethod
    def extract_metadata(document: Dict) -> Dict:
        """
        从文档中提取更多元数据
        
        Args:
            document: DocumentLoader 返回的文档字典
            
        Returns:
            Dict: 增强的元数据
        """
        metadata = document.get('metadata', {}).copy()
        
        # 添加更多元数据
        metadata.update({
            'word_count': len(document['content'].split()),
            'line_count': len(document['content'].split('\n')),
            'has_chinese': any('\u4e00' <= char <= '\u9fff' for char in document['content'][:1000]),
        })
        
        # 尝试从文件名提取信息
        file_name = document['file_name']
        metadata['original_filename'] = file_name
        
        return metadata

if __name__ == "__main__":
    # 测试代码
    test_path = "/root/autodl-tmp/XiaoFang/data/raw/fire_docs_chinese"    
    loader = DocumentLoader()
    
    if os.path.isfile(test_path):
        doc = loader.load_document(test_path)
        print(f"文件: {doc['file_name']}")
        print(f"类型: {doc['file_type']}")
        print(f"字符数: {doc['metadata']['char_count']}")
        print(f"前500字符:\n{doc['content'][:500]}")
    elif os.path.isdir(test_path):
        # 先统计文件总数
        import os
        file_count = 0
        for root, dirs, files in os.walk(test_path):
            for file in files:
                file_ext = os.path.splitext(file)[1].lower()
                if file_ext in ['.pdf', '.doc', '.docx', '.txt', '.md']:
                    file_count += 1
        
        print(f"\n目录: {test_path}")
        print(f"文件总数: {file_count} 个")
        print("="*60)
        
        # 加载文档
        docs = loader.load_directory(test_path, recursive=True)
        print(f"成功加载: {len(docs)} 个文档")
        print(f"失败/跳过: {file_count - len(docs)} 个")
        print("="*60)
        
        # 显示前3个文档详情
        print("\n前3个文档示例:")
        for i, doc in enumerate(docs[:3], 1):
            print(f"{i}. {doc['file_name']}")
            print(f"   类型: {doc['file_type']}")
            print(f"   字符数: {doc['metadata']['char_count']}")
            print()
   
