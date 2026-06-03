"""
批量向量化服务

功能：
- 将多个并发请求合并为批量处理
- 提高 GPU 利用率
- 降低平均响应时间
"""

import asyncio
import time
import numpy as np
from typing import List
from loguru import logger


class BatchEmbeddingService:
    """
    批量向量化服务
    
    核心逻辑:
    1. 接收单个文本编码请求
    2. 将请求放入队列
    3. 后台任务定期从队列取出一批请求
    4. 批量调用 GPU 编码
    5. 分别返回结果给各个请求
    """
    
    def __init__(
        self,
        embedding_service,
        batch_size: int = 16,
        max_wait_ms: int = 50
    ):
        """
        初始化批量编码服务
        
        Args:
            embedding_service: 原始 EmbeddingService 实例
            batch_size: 批量大小（最多收集多少个请求一起处理）
            max_wait_ms: 最大等待时间（毫秒），超时立即处理
        """
        self.embedding_service = embedding_service
        self.batch_size = batch_size
        self.max_wait_ms = max_wait_ms
        
        # 请求队列: Queue[(text, future)]
        self.request_queue = asyncio.Queue()
        
        # 后台批处理任务
        self._batch_task = None
        
        # 统计信息
        self.total_requests = 0
        self.total_batches = 0
        self.avg_batch_size = 0.0
        
        logger.info(f"批量编码服务初始化")
        logger.info(f"  - 批量大小: {batch_size}")
        logger.info(f"  - 最大等待: {max_wait_ms}ms")
    
    async def start(self):
        """启动后台批处理任务"""
        if self._batch_task is None:
            self._batch_task = asyncio.create_task(self._process_batches())
            logger.info("✅ 后台批处理任务已启动")
    
    async def stop(self):
        """停止后台批处理任务"""
        if self._batch_task:
            self._batch_task.cancel()
            try:
                await self._batch_task
            except asyncio.CancelledError:
                pass
            self._batch_task = None
            logger.info("🛑 后台批处理任务已停止")
    
    async def encode(self, text: str) -> np.ndarray:
        """
        单个文本编码（对外接口）
        
        Args:
            text: 待编码的文本
        
        Returns:
            向量数组 (dimension,)
        """
        self.total_requests += 1
        
        # 创建 Future 对象（用于异步等待结果）
        future = asyncio.get_event_loop().create_future()
        
        # 将请求放入队列
        await self.request_queue.put((text, future))
        
        # 等待批处理完成并返回结果
        try:
            result = await asyncio.wait_for(future, timeout=10.0)
            return result
        except asyncio.TimeoutError:
            logger.error(f"⚠️ 编码超时: {text[:50]}...")
            raise
    
    async def _process_batches(self):
        """
        后台批处理任务（核心逻辑）
        
        工作流程:
        1. 从队列中收集一批请求
        2. 批量调用 GPU 编码
        3. 分别返回结果
        4. 循环继续
        """
        logger.info("🔄 开始批处理循环")
        
        while True:
            try:
                # ===== 步骤 1: 收集一批请求 =====
                batch_texts = []
                batch_futures = []
                
                start_time = time.time()
                
                # 持续收集，直到达到 batch_size 或超时
                while len(batch_texts) < self.batch_size:
                    elapsed_ms = (time.time() - start_time) * 1000
                    
                    # 如果已经等待超过最大时间，立即处理
                    if elapsed_ms > self.max_wait_ms and len(batch_texts) > 0:
                        break
                    
                    try:
                        # 从队列获取一个请求（非阻塞）
                        text, future = await asyncio.wait_for(
                            self.request_queue.get(),
                            timeout=0.01  # 10ms 超时
                        )
                        batch_texts.append(text)
                        batch_futures.append(future)
                    
                    except asyncio.TimeoutError:
                        # 队列为空，继续等待
                        continue
                
                # 如果没有收集到任何请求，跳过本次循环
                if not batch_texts:
                    await asyncio.sleep(0.01)
                    continue
                
                # ===== 步骤 2: 批量编码 =====
                logger.debug(
                    f"📦 批处理: {len(batch_texts)} 个请求 | "
                    f"等待时间: {(time.time() - start_time)*1000:.1f}ms"
                )
                
                # 调用原始服务的批量编码方法
                embeddings = self.embedding_service.encode(
                    texts=batch_texts,
                    normalize=True,
                    batch_size=self.batch_size
                )
                
                # ===== 步骤 3: 分发结果 =====
                for i, (future, embedding) in enumerate(zip(batch_futures, embeddings)):
                    if not future.done():
                        future.set_result(embedding)
                
                # 更新统计
                self.total_batches += 1
                self.avg_batch_size = (
                    (self.avg_batch_size * (self.total_batches - 1) + len(batch_texts))
                    / self.total_batches
                )
                
                logger.debug(
                    f"✅ 批处理完成 | "
                    f"平均批量: {self.avg_batch_size:.1f} | "
                    f"总批次: {self.total_batches}"
                )
            
            except asyncio.CancelledError:
                # 任务被取消，优雅退出
                logger.info("🛑 批处理任务被取消")
                break
            
            except Exception as e:
                logger.error(f"❌ 批处理异常: {e}", exc_info=True)
                # 出错时，将所有 pending futures 设为异常
                for future in batch_futures:
                    if not future.done():
                        future.set_exception(e)
                
                # 短暂休眠，避免错误循环
                await asyncio.sleep(0.1)
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "total_requests": self.total_requests,
            "total_batches": self.total_batches,
            "avg_batch_size": round(self.avg_batch_size, 2),
            "queue_size": self.request_queue.qsize()
        }
