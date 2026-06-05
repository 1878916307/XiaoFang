"""
Prometheus 监控指标

功能：
- API 请求 metrics
- RAG Pipeline metrics
- 资源使用 metrics
"""

from prometheus_client import Counter, Histogram, Gauge
import time


# ==================== API Metrics ====================

# HTTP 请求总数
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

# HTTP 请求延迟
http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

# 活跃请求数
http_requests_in_progress = Gauge(
    'http_requests_in_progress',
    'Number of HTTP requests in progress',
    ['method', 'endpoint']
)


# ==================== RAG Metrics ====================

# RAG 查询总数
rag_queries_total = Counter(
    'rag_queries_total',
    'Total RAG queries',
    ['cache_hit']  # exact, semantic, miss
)

# RAG 查询延迟
rag_query_duration_seconds = Histogram(
    'rag_query_duration_seconds',
    'RAG query duration in seconds',
    ['stage'],  # retrieval, reranking, generation, total
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

# 检索结果数量
rag_retrieved_docs = Histogram(
    'rag_retrieved_docs',
    'Number of retrieved documents',
    buckets=[1, 3, 5, 10, 15, 20, 30, 50]
)

# 缓存命中率
rag_cache_hit_rate = Gauge(
    'rag_cache_hit_rate',
    'RAG cache hit rate'
)


# ==================== Resource Metrics ====================

# GPU 显存使用
gpu_memory_used_gb = Gauge(
    'gpu_memory_used_gb',
    'GPU memory used in GB',
    ['device']
)

# GPU 利用率
gpu_utilization_percent = Gauge(
    'gpu_utilization_percent',
    'GPU utilization percentage',
    ['device']
)

# 模型加载状态
model_loaded = Gauge(
    'model_loaded',
    'Model loaded status',
    ['model_name', 'model_type']  # embedding, reranker, llm
)


# ==================== Helper Functions ====================

class MetricsMiddleware:
    """Prometheus 监控中间件"""
    
    @staticmethod
    def record_request(method: str, endpoint: str, status: int, duration: float):
        """记录 HTTP 请求"""
        http_requests_total.labels(
            method=method,
            endpoint=endpoint,
            status=status
        ).inc()
        
        http_request_duration_seconds.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)
    
    @staticmethod
    def record_rag_query(cache_hit: str, duration: float, 
                        retrieval_time: float = 0,
                        rerank_time: float = 0,
                        generation_time: float = 0,
                        doc_count: int = 0):
        """记录 RAG 查询"""
        rag_queries_total.labels(cache_hit=cache_hit).inc()
        
        rag_query_duration_seconds.labels(stage='total').observe(duration)
        if retrieval_time > 0:
            rag_query_duration_seconds.labels(stage='retrieval').observe(retrieval_time)
        if rerank_time > 0:
            rag_query_duration_seconds.labels(stage='reranking').observe(rerank_time)
        if generation_time > 0:
            rag_query_duration_seconds.labels(stage='generation').observe(generation_time)
        
        if doc_count > 0:
            rag_retrieved_docs.observe(doc_count)
    
    @staticmethod
    def update_cache_hit_rate(hit_rate: float):
        """更新缓存命中率"""
        rag_cache_hit_rate.set(hit_rate)
    
    @staticmethod
    def record_gpu_metrics(device_id: str, memory_gb: float, utilization: float):
        """记录 GPU 指标"""
        gpu_memory_used_gb.labels(device=device_id).set(memory_gb)
        gpu_utilization_percent.labels(device=device_id).set(utilization)
    
    @staticmethod
    def set_model_loaded(model_name: str, model_type: str, loaded: bool = True):
        """设置模型加载状态"""
        model_loaded.labels(model_name=model_name, model_type=model_type).set(1 if loaded else 0)
