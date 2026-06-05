# 三机分布式部署指南

## 📋 部署架构

```
┌─────────────────────────────────────────────┐
│           Node1 (172.17.0.4)                │
│  ┌──────────┐ ┌────────┐ ┌──────────────┐  │
│  │ FastAPI  │ │Qdrant  │ │Redis Master  │  │
│  │ :8001    │ │ :6333  │ │ :7001        │  │
│  └──────────┘ └────────┘ └──────────────┘  │
│                        ┌──────────────┐     │
│                        │Redis Slave   │     │
│                        │ :7004        │     │
│                        └──────────────┘     │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│          Node2 (172.17.0.11)                │
│  ┌──────────┐ ┌────────┐ ┌──────────────┐  │
│  │ FastAPI  │ │Qdrant  │ │Redis Master  │  │
│  │ :8002    │ │ :6333  │ │ :7002        │  │
│  └──────────┘ └────────┘ └──────────────┘  │
│                        ┌──────────────┐     │
│                        │Redis Slave   │     │
│                        │ :7005        │     │
│                        └──────────────┘     │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│           Node3 (172.17.0.2)                │
│  ┌──────────┐ ┌────────┐ ┌──────────────┐  │
│  │ FastAPI  │ │Qdrant  │ │Redis Master  │  │
│  │ :8003    │ │ :6333  │ │ :7003        │  │
│  └──────────┘ └────────┘ └──────────────┘  │
│                        ┌──────────────┐     │
│                        │Redis Slave   │     │
│                        │ :7006        │     │
│                        └──────────────┘     │
└─────────────────────────────────────────────┘
```

---

## 🚀 部署步骤

### Step 1: 下载组件（三台机器都执行）

```bash
cd /root/autodl-tmp/XiaoFang
bash scripts/download_components.sh
```

这会下载：
- Qdrant v1.7.0
- Redis (最新稳定版)

---

### Step 2: 启动所有节点（三台机器同时执行）

**在 Node1 (172.17.0.4) 执行：**
```bash
bash scripts/start_node1.sh
```

**在 Node2 (172.17.0.11) 执行：**
```bash
bash scripts/start_node2.sh
```

**在 Node3 (172.17.0.2) 执行：**
```bash
bash scripts/start_node3.sh
```

---

### Step 3: 初始化 Redis Cluster（在任意一台机器执行一次）

```bash
bash scripts/init_redis_cluster.sh
```

这会：
- 检查所有 6 个 Redis 节点是否运行
- 创建 3 主 3 从的 Redis Cluster
- 自动分配槽位和主从关系

---

### Step 4: 初始化 Qdrant Cluster（自动完成）

Qdrant 会在启动时自动发现其他节点并组成集群，无需手动初始化。

验证 Qdrant 集群状态：
```bash
curl http://172.17.0.4:6333/cluster
```

---

### Step 5: 验证部署

#### 检查 FastAPI 服务
```bash
# Node1
curl http://172.17.0.4:8001/health

# Node2
curl http://172.17.0.11:8002/health

# Node3
curl http://172.17.0.2:8003/health
```

#### 检查 Redis Cluster
```bash
./bin/redis-cli -c -h 172.17.0.4 -p 7001 cluster info
./bin/redis-cli -c -h 172.17.0.4 -p 7001 cluster nodes
```

#### 检查 Qdrant Cluster
```bash
curl http://172.17.0.4:6333/cluster | python3 -m json.tool
```

---

## 📊 端口规划

| 组件 | Node1 | Node2 | Node3 | 说明 |
|------|-------|-------|-------|------|
| **FastAPI** | 8001 | 8002 | 8003 | 应用服务 |
| **Qdrant HTTP** | 6333 | 6333 | 6333 | 向量数据库 |
| **Qdrant gRPC** | 6334 | 6334 | 6334 | 内部通信 |
| **Qdrant P2P** | 6335 | 6335 | 6335 | 集群通信 |
| **Redis Master** | 7001 | 7002 | 7003 | 缓存主节点 |
| **Redis Slave** | 7004 | 7005 | 7006 | 缓存从节点 |
| **Redis Bus** | 17001 | 17002 | 17003 | 集群总线 |

---

## 🔧 配置文件说明

### config/config.yaml 关键配置

```yaml
# 向量数据库
vector_db:
  type: "qdrant"
  qdrant:
    url: "http://172.17.0.4:6333"  # 入口节点
    cluster_nodes:
      - "http://172.17.0.4:6333"
      - "http://172.17.0.11:6333"
      - "http://172.17.0.2:6333"

# 缓存
cache:
  enabled: true
  redis_cluster:
    nodes:
      - "172.17.0.4:7001"
      - "172.17.0.11:7002"
      - "172.17.0.2:7003"
      - "172.17.0.4:7004"
      - "172.17.0.11:7005"
      - "172.17.0.2:7006"

# API 限流
api:
  rate_limit:
    enabled: true
```

---

## 🛠️ 常用运维命令

### 查看日志
```bash
# FastAPI 日志
tail -f logs/app_node1.log

# Qdrant 日志
tail -f logs/qdrant.log

# Redis 日志
tail -f logs/redis_master.log
tail -f logs/redis_slave.log
```

### 停止服务
```bash
# 停止 FastAPI
pkill -f "python main.py"

# 停止 Qdrant
pkill -f "qdrant"

# 停止 Redis
pkill -f "redis-server"
```

### 重启单个节点
```bash
# 在对应机器上执行
bash scripts/start_node1.sh  # 或 node2/node3
```

---

## ⚠️ 注意事项

1. **防火墙配置**：确保三台机器之间的端口互通
   ```bash
   # 开放必要端口
   ufw allow 6333:6335/tcp
   ufw allow 7001:7006/tcp
   ufw allow 17001:17003/tcp
   ufw allow 8001:8003/tcp
   ```

2. **时间同步**：确保三台机器时间一致
   ```bash
   ntpdate pool.ntp.org
   ```

3. **资源监控**：每台机器需要约 20GB 显存 + 40GB 内存
   ```bash
   watch -n 1 nvidia-smi
   htop
   ```

4. **数据持久化**：
   - Qdrant 数据：`./qdrant_storage/`
   - Redis 数据：禁用持久化（--save ""），依赖副本高可用
   - ChromaDB 数据：已迁移到 Qdrant

---

## 🎯 下一步

1. **重建向量索引**（如果之前有数据）
   ```bash
   python rebuild_db.py
   ```

2. **测试问答功能**
   ```bash
   curl -X POST http://172.17.0.4:8001/api/v1/chat \
     -H "Content-Type: application/json" \
     -d '{"question": "高层建筑消防要求"}'
   ```

3. **配置负载均衡**（可选）
   - 使用 Nginx 反向代理三个 FastAPI 节点
   - 或使用客户端轮询

---

## 🆘 故障排查

### 问题 1: Redis Cluster 初始化失败
```bash
# 检查所有节点是否运行
ps aux | grep redis-server

# 清理旧配置
rm -f nodes_*.conf

# 重新启动 Redis 节点
bash scripts/start_node1.sh  # 在所有节点执行

# 重新初始化
bash scripts/init_redis_cluster.sh
```

### 问题 2: Qdrant 节点无法加入集群
```bash
# 检查 Qdrant 日志
tail -100 logs/qdrant.log

# 检查网络连通性
curl http://172.17.0.4:6333/healthz
curl http://172.17.0.11:6333/healthz
curl http://172.17.0.2:6333/healthz

# 重启 Qdrant
pkill -f qdrant
bash scripts/start_node1.sh
```

### 问题 3: FastAPI 连接 Redis/Qdrant 超时
```bash
# 检查配置文件中的 IP 是否正确
cat config/config.yaml | grep -A 10 "redis_cluster"
cat config/config.yaml | grep -A 10 "qdrant"

# 测试网络连接
telnet 172.17.0.4 7001
telnet 172.17.0.4 6333
```
