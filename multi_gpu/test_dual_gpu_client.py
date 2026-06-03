"""
双 GPU 客户端负载均衡示例

使用方法：
1. 先启动双 GPU 服务: ./start_dual_gpu.sh
2. 使用这个客户端发送请求（自动轮询两个 GPU）
"""

import requests
import time
from itertools import cycle


class RAGClient:
    """RAG API 客户端，支持双 GPU 负载均衡"""
    
    def __init__(self, base_urls=None):
        """
        初始化客户端
        
        Args:
            base_urls: API 地址列表，默认使用双 GPU 配置
        """
        if base_urls is None:
            base_urls = [
                "http://localhost:8001",
                "http://localhost:8002"
            ]
        
        self.base_urls = base_urls
        self.url_cycle = cycle(base_urls)  # 轮询器
    
    def _get_next_url(self):
        """获取下一个可用的 API 地址（轮询）"""
        return next(self.url_cycle)
    
    def chat(self, question: str, top_k: int = 3, use_reranker: bool = True, 
             temperature: float = 0.7, max_tokens: int = 512) -> dict:
        """
        发送问答请求（自动负载均衡）
        
        Args:
            question: 用户问题
            top_k: 检索文档数量
            use_reranker: 是否启用重排序
            temperature: 采样温度
            max_tokens: 最大生成 token 数
            
        Returns:
            API 响应字典
        """
        url = self._get_next_url()
        endpoint = f"{url}/api/v1/chat"
        
        payload = {
            "question": question,
            "top_k": top_k,
            "use_reranker": use_reranker,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        try:
            start_time = time.time()
            response = requests.post(endpoint, json=payload, timeout=60)
            elapsed = time.time() - start_time
            
            if response.status_code == 200:
                result = response.json()
                result['_server'] = url  # 记录使用的服务器
                result['_total_time'] = elapsed
                return result
            else:
                raise Exception(f"HTTP {response.status_code}: {response.text}")
                
        except requests.exceptions.ConnectionError:
            # 如果当前服务器不可用，尝试另一个
            print(f"⚠️  {url} 连接失败，尝试其他服务器...")
            return self.chat(question, top_k, use_reranker, temperature, max_tokens)
    
    def health_check(self) -> dict:
        """检查所有服务器的健康状态"""
        results = {}
        for url in self.base_urls:
            try:
                response = requests.get(f"{url}/health", timeout=5)
                results[url] = {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "response_time": response.elapsed.total_seconds()
                }
            except Exception as e:
                results[url] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return results
    
    def get_status(self) -> dict:
        """获取系统状态（从第一个可用服务器）"""
        for url in self.base_urls:
            try:
                response = requests.get(f"{url}/status", timeout=5)
                if response.status_code == 200:
                    return response.json()
            except:
                continue
        
        raise Exception("所有服务器都不可用")


# 使用示例
if __name__ == "__main__":
    print("=" * 80)
    print("🧪 双 GPU 负载均衡测试")
    print("=" * 80)
    
    # 创建客户端
    client = RAGClient()
    
    # 1. 健康检查
    print("\n【步骤 1】健康检查")
    health = client.health_check()
    for url, status in health.items():
        print(f"  {url}: {status['status']}")
    
    # 2. 获取系统状态
    print("\n【步骤 2】系统状态")
    try:
        status = client.get_status()
        print(f"  文档总数: {status.get('document_count', 'N/A')}")
        print(f"  LLM 可用: {status.get('llm_available', 'N/A')}")
    except Exception as e:
        print(f"  ⚠️ 无法获取状态: {e}")
    
    # 3. 发送多个请求（测试负载均衡）
    print("\n【步骤 3】发送测试请求")
    test_questions = [
        "什么是火灾？",
        "消防法有哪些规定？",
        "如何预防火灾？",
        "灭火器如何使用？"
    ]
    
    for i, question in enumerate(test_questions, 1):
        print(f"\n  请求 {i}: {question}")
        try:
            result = client.chat(question)
            print(f"    ✅ 服务器: {result['_server']}")
            print(f"    ⏱️  耗时: {result['_total_time']:.2f}s")
            print(f"    📝 答案长度: {len(result['answer'])} 字符")
        except Exception as e:
            print(f"    ❌ 错误: {e}")
    
    print("\n" + "=" * 80)
    print("✅ 测试完成！")
    print("=" * 80)
