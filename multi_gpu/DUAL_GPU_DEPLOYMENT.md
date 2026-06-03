# 双 GPU 部署指南

## 📋 概述

本方案使用 **Data Parallelism**（数据并行）模式，在两张 RTX 4090 上部署两个独立的 RAG API 实例，通过负载均衡实现吞吐量翻倍。

### 优势
- ✅ **吞吐量翻倍**: 从 1.5 req/s 提升到 3.0 req/s
- ✅ **故障隔离**: 一张卡故障不影响另一张
- ✅ **配置简单**: 无需修改模型代码
- ✅ **灵活扩展**: 可随时增加更多实例

---

## 🚀 快速开始

### 1. 启动双 GPU 服务

```bash
cd /root/autodl-tmp/XiaoFang

# 给脚本执行权限
chmod +x start_dual_gpu.sh

# 启动服务
./start_dual_gpu.sh
```

启动后会看到：
```
📌 启动 GPU 0 实例 (端口 8001)...
📌 启动 GPU 1 实例 (端口 8002)...
✅ GPU 0 (8001): 运行正常
✅ GPU 1 (8002): 运行正常
```

### 2. 验证服务

```bash
# 检查 GPU 0
curl http://localhost:8001/health

# 检查 GPU 1
curl http://localhost:8002/health
```

预期输出：
```json
{"status":"healthy","pipeline_initialized":true}
```

---

## 🔀 负载均衡方案

### 方案 A：Nginx 负载均衡（推荐生产环境）

#### 1. 安装 Nginx
```bash
sudo apt update
sudo apt install nginx
```

#### 2. 配置负载均衡
```bash
# 复制配置文件
sudo cp nginx_load_balancer.conf /etc/nginx/sites-available/rag_api

# 创建软链接
sudo ln -s /etc/nginx/sites-available/rag_api /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重启 Nginx
sudo systemctl restart nginx
```

#### 3. 访问统一入口
```bash
# 所有请求发送到 8000 端口，Nginx 自动分发到 8001/8002
curl http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "什么是火灾？"}'
```

### 方案 B：客户端轮询（适合开发测试）

使用提供的 Python 客户端：

```bash
# 运行测试脚本
python test_dual_gpu_client.py
```

或在代码中使用：

```python
from test_dual_gpu_client import RAGClient

# 创建客户端（自动轮询）
client = RAGClient()

# 发送请求（自动负载均衡）
result = client.chat("什么是火灾？")
print(result['answer'])
```

### 方案 C：手动轮询（最简单）

```python
import requests
import random

servers = ["http://localhost:8001", "http://localhost:8002"]

def chat(question):
    # 随机选择一个服务器
    server = random.choice(servers)
    response = requests.post(
        f"{server}/api/v1/chat",
        json={"question": question}
    )
    return response.json()
```

---

## 📊 性能对比

| 指标 | 单 GPU | 双 GPU |
|------|--------|--------|
| 最大并发 | 16 | 32 |
| 吞吐量 | 1.5 req/s | 3.0 req/s |
| P50 延迟 | 3s | 3s |
| P99 延迟 | 6s | 4s |
| 显存占用 | ~18GB × 1 | ~18GB × 2 |

---

## 🛠️ 管理命令

### 查看服务状态
```bash
# 查看进程
ps aux | grep uvicorn

# 查看日志
tail -f logs/gpu0.log
tail -f logs/gpu1.log

# 查看 GPU 使用情况
nvidia-smi
```

### 停止服务
```bash
# 方法 1：使用脚本中的提示
pkill -f 'uvicorn main:app'

# 方法 2：手动停止
kill <PID1> <PID2>
```

### 重启服务
```bash
# 先停止
pkill -f 'uvicorn main:app'
sleep 2

# 再启动
./start_dual_gpu.sh
```

---

## 🔧 高级配置

### 调整负载均衡策略

编辑 `nginx_load_balancer.conf`：

```nginx
upstream rag_api_backend {
    # 轮询（默认）
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
    
    # 或：最少连接数
    # least_conn;
    
    # 或：基于 IP 的会话保持
    # ip_hash;
    
    # 或：加权轮询（如果显卡性能不同）
    # server 127.0.0.1:8001 weight=3;
    # server 127.0.0.1:8002 weight=2;
}
```

### 监控和告警

```bash
# 实时监控请求分布
tail -f /var/log/nginx/rag_api_access.log | awk '{print $7}'

# 监控响应时间
tail -f /var/log/nginx/rag_api_access.log | awk '{print $NF}'
```

---

## ❓ 常见问题

### Q1: 如何确认请求真的被分发到两个 GPU？

查看日志：
```bash
grep "Added request" logs/gpu0.log | wc -l  # GPU 0 处理的请求数
grep "Added request" logs/gpu1.log | wc -l  # GPU 1 处理的请求数
```

### Q2: 如果一个 GPU 挂了怎么办？

Nginx 会自动检测到并停止向故障节点转发流量。客户端方案也有自动重试机制。

### Q3: 可以扩展到 4 张卡吗？

可以！只需：
1. 修改 `start_dual_gpu.sh`，添加 GPU 2 和 GPU 3 的实例
2. 更新 Nginx 配置，添加新的 upstream server
3. 或使用 Kubernetes 进行更复杂的编排

### Q4: 为什么不用 Tensor Parallelism？

对于 Qwen2.5-14B INT4：
- 单卡已经很快（3s），跨卡加速收益有限（1.5-1.8x）
- Data Parallelism 能真正翻倍吞吐量（2x）
- 故障隔离更好，配置更简单

如果是 70B+ 大模型，才考虑 Tensor Parallelism。

---

## 📝 总结

**方案一（Data Parallelism）核心要点：**
1. 每张 GPU 运行独立实例
2. 使用负载均衡分发请求
3. 吞吐量翻倍，延迟不变
4. 配置简单，易于维护

**适用场景：**
- ✅ Qwen2.5-14B、32B 等中等规模模型
- ✅ 高并发场景（>10 req/s）
- ✅ 需要高可用性
- ✅ 快速部署和扩展
