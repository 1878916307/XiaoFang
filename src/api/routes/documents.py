"""
文档管理 API 路由

提供文档管理接口，支持：
- 上传文档
- 查询文档列表
- 删除文档
- 文档入库
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional, List
from loguru import logger
import time
from pathlib import Path

router = APIRouter()


class DocumentInfo(BaseModel):
    """文档信息模型"""
    filename: str = Field(..., description="文件名")
    file_type: str = Field(..., description="文件类型")
    file_size: int = Field(..., description="文件大小（字节）")
    upload_time: Optional[str] = Field(None, description="上传时间")
    status: str = Field("pending", description="状态: pending/processing/completed/failed")
    chunks_count: Optional[int] = Field(None, description="分块数量")


class IngestRequest(BaseModel):
    """文档入库请求"""
    directory: str = Field("./data/raw", description="文档目录路径")
    recursive: bool = Field(True, description="是否递归扫描子目录")


class IngestResponse(BaseModel):
    """文档入库响应"""
    total_files: int = Field(..., description="处理的文件总数")
    successful: int = Field(..., description="成功处理数量")
    failed: int = Field(..., description="失败数量")
    total_chunks: int = Field(..., description="生成的文本块总数")
    processing_time: float = Field(..., description="处理耗时（秒）")
    errors: List[str] = Field([], description="错误信息列表")


@router.post("/documents/upload", summary="上传文档")
async def upload_document(
    file: UploadFile = File(..., description="要上传的文档文件"),
    background_tasks: BackgroundTasks = None
):
    """
    上传单个文档到系统
    
    **支持格式**: PDF, DOC, DOCX
    
    **参数**:
    - `file`: 要上传的文件
    
    **返回**:
    ```json
    {
        "filename": "消防法.pdf",
        "file_type": "application/pdf",
        "file_size": 1234567,
        "status": "uploaded"
    }
    ```
    """
    try:
        # 验证文件类型
        allowed_types = [
            "application/pdf",
            "application/msword",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]
        
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"不支持的文件类型: {file.content_type}。支持: PDF, DOC, DOCX"
            )
        
        # 保存文件
        upload_dir = Path("./data/raw")
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = upload_dir / file.filename
        
        # 读取并保存文件
        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        logger.info(f"📄 文档上传成功: {file.filename} ({len(content)} bytes)")
        
        return {
            "filename": file.filename,
            "file_type": file.content_type,
            "file_size": len(content),
            "status": "uploaded",
            "path": str(file_path)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 文档上传失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.get("/documents", response_model=List[DocumentInfo], summary="查询文档列表")
async def list_documents(
    status: Optional[str] = None,
    limit: int = 100
):
    """
    查询已上传的文档列表
    
    **参数**:
    - `status`: 过滤状态 (pending/processing/completed/failed)
    - `limit`: 返回数量限制
    
    **返回**: 文档列表
    """
    try:
        # 扫描 data/raw 目录
        raw_dir = Path("./data/raw")
        if not raw_dir.exists():
            return []
        
        documents = []
        for file_path in raw_dir.glob("*"):
            if file_path.is_file() and file_path.suffix.lower() in ['.pdf', '.doc', '.docx']:
                stat = file_path.stat()
                documents.append(DocumentInfo(
                    filename=file_path.name,
                    file_type=file_path.suffix[1:].upper(),
                    file_size=stat.st_size,
                    upload_time=str(stat.st_ctime),
                    status="uploaded"
                ))
        
        # 过滤和限制
        if status:
            documents = [d for d in documents if d.status == status]
        
        return documents[:limit]
        
    except Exception as e:
        logger.error(f"❌ 查询文档列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.post("/documents/ingest", response_model=IngestResponse, summary="文档入库")
async def ingest_documents(request: IngestRequest):
    """
    将文档导入到知识库
    
    此操作会：
    1. 加载文档
    2. 文本分块
    3. 向量化
    4. 存储到向量数据库
    
    **参数**:
    - `directory`: 文档目录路径
    - `recursive`: 是否递归扫描
    
    **返回**: 入库统计信息
    """
    start_time = time.time()
    
    try:
        logger.info(f"📥 开始文档入库: {request.directory}")
        
        # 获取全局 RAG Pipeline
        from main import rag_pipeline
        
        if rag_pipeline is None:
            raise HTTPException(status_code=503, detail="RAG Pipeline 未初始化")
        
        # 执行文档入库
        stats = rag_pipeline.ingest_documents(
            source_path=request.directory,
            file_types=None
        )
        
        processing_time = time.time() - start_time
        
        result = IngestResponse(
            total_files=stats.get('documents_loaded', 0),
            successful=stats.get('documents_loaded', 0) if stats.get('status') == 'success' else 0,
            failed=0 if stats.get('status') == 'success' else stats.get('documents_loaded', 0),
            total_chunks=stats.get('chunks_created', 0),
            processing_time=round(processing_time, 3),
            errors=[]
        )
        
        logger.info(f"✅ 文档入库完成: {result.successful}/{result.total_files} 成功")
        
        return result
        
    except Exception as e:
        logger.error(f"❌ 文档入库失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"入库失败: {str(e)}")


@router.delete("/documents/{filename}", summary="删除文档")
async def delete_document(filename: str):
    """
    删除指定文档
    
    **参数**:
    - `filename`: 文件名
    
    **返回**: 删除结果
    """
    try:
        file_path = Path("./data/raw") / filename
        
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"文件不存在: {filename}")
        
        # 删除文件
        file_path.unlink()
        
        logger.info(f"🗑️ 文档已删除: {filename}")
        
        return {
            "filename": filename,
            "status": "deleted"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 删除文档失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.get("/documents/stats", summary="文档统计")
async def get_document_stats():
    """
    获取文档统计信息
    
    **返回**:
    ```json
    {
        "total_files": 100,
        "total_size_mb": 256.5,
        "file_types": {
            "PDF": 80,
            "DOCX": 15,
            "DOC": 5
        },
        "vector_db_docs": 1234
    }
    ```
    """
    try:
        # 获取全局 RAG Pipeline
        from main import rag_pipeline
        
        raw_dir = Path("./data/raw")
        
        # 统计文件
        total_files = 0
        total_size = 0
        file_types = {}
        
        if raw_dir.exists():
            for file_path in raw_dir.glob("*"):
                if file_path.is_file() and file_path.suffix.lower() in ['.pdf', '.doc', '.docx']:
                    total_files += 1
                    total_size += file_path.stat().st_size
                    
                    ext = file_path.suffix[1:].upper()
                    file_types[ext] = file_types.get(ext, 0) + 1
        
        # 获取向量数据库文档数
        vector_db_docs = 0
        if rag_pipeline and hasattr(rag_pipeline, 'retriever'):
            try:
                vector_db_docs = rag_pipeline.retriever.vector_db.get_document_count()
            except:
                pass
        
        return {
            "total_files": total_files,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "file_types": file_types,
            "vector_db_docs": vector_db_docs
        }
        
    except Exception as e:
        logger.error(f"❌ 获取统计信息失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"统计失败: {str(e)}")

