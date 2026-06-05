# Phase 4 分布式集群部署指南（3节点混部）

## 📋 前置要求

### 硬件环境
- 3台 RTX 4090 (24GB) 机器
- 网络互通（内网）
- 每台机器至少 32GB 内存

### 软件环境
- Docker >= 20.10
- Docker Compose >= 2.0
- NVIDIA Container Toolkit
- Redis CLI 工具（可选，用于检查）

---

## 🏗️ 架构说明

### 3节点混部方案

```
Node 1 (192.168.1.101):
├── FastAPI :8001
├── vLLM (GPU)
├── Embedding + Reranker
├── Qdrant :6333
├── Redis Master :7001 (槽位 0-5461)
└── Redis Slave :7004 (复制 7003)

Node 2 (192.168.1.102):
├── FastAPI :8002
├── vLLM (GPU)
├── Embedding + Reranker
├── Qdrant :6333
├── Redis Master :7002 (槽位 5462-10922)
└── Redis Slave :7005 (复制 7001)

Node 3 (192.168.1.103):
├── FastAPI :8003
├── vLLM (GPU)
├── Embedding + Reranker
├── Qdrant :6333
├── Redis Master :7003 (槽位 10923-16383)
└── Redis Slave :7006 (复制 7002)
```

**优势**：
- ✅ 成本低（只需3台机器）
- ✅ 架构完整，支持高可用
- ✅ Qdrant 自动副本分布
- ✅ Redis 主从复制，容忍节点故障
- ⚠️ 资源和数据库混部，可能相互影响

---

## 🚀 部署步骤

### Step 1: 准备三台机器

```
Node 1: 192.168.1.101
Node 2: 192.168.1.102
Node 3: 192.168.1.103
```

**在每台机器上执行**：
直接 克隆

```bash
# 1. 克隆代码
cd /root/autodl-tmp
git clone <your-repo> XiaoFang
cd XiaoFang

# 2. 安装依赖
pip install -r requirements.txt

# 3. 赋予脚本执行权限
chmod +x deploy_cluster.sh check_cluster_status.sh
```

---

### Step 2: 按顺序启动集群

#### ⚠️ 重要：必须按顺序启动！

**Node 1 (第一个节点)**：
```bash
./deploy_cluster.sh node1
```

**等待 Node 1 完全启动后**（约 2-3 分钟），再启动 Node 2：

```bash
./deploy_cluster.sh node2
```

**等待 Node 2 加入集群后**，再启动 Node 3：

```bash
./deploy_cluster.sh node3
```

---

### Step 3: 初始化 Redis Cluster

**在 Node 1 上执行**：

```bash
# 赋予脚本执行权限
chmod +x init_redis_cluster.sh

# 初始化 Redis Cluster (3主3从)
./init_redis_cluster.sh
```

**预期输出**：
```
✅ Redis Cluster 初始化完成！

cluster_state:ok
cluster_slots_assigned:16384
cluster_known_nodes:6
```

---

### Step 4: 验证集群状态

```bash
./check_cluster_status.sh
```

**预期输出**：
```
📊 Qdrant Cluster 状态:
-----------------------------------------
  192.168.1.101: ✅ 在线
  192.168.1.102: ✅ 在线
  192.168.1.103: ✅ 在线

📊 Redis Cluster 状态:
-----------------------------------------
  192.168.1.101:7001: ✅ 在线
  192.168.1.102:7002: ✅ 在线
  192.168.1.103:7003: ✅ 在线

📊 FastAPI 服务状态:
-----------------------------------------
  192.168.1.101:8001: ✅ 在线
  192.168.1.102:8002: ✅ 在线
  192.168.1.103:8003: ✅ 在线
```

---

### Step 5: 配置 Nginx 负载均衡

**在任意一台机器或独立服务器上**：

```bash
# 1. 安装 Nginx
sudo apt update
sudo apt install nginx

# 2. 复制配置文件
cp config/nginx_load_balancer.conf /etc/nginx/sites-available/fire-rag

# 3. 启用配置
sudo ln -s /etc/nginx/sites-available/fire-rag /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default

# 4. 测试并重启
sudo nginx -t
sudo systemctl restart nginx
```

---

### Step 6: 迁移数据到 Qdrant 不用迁移

**在 Node 1 上执行**：

```bash
python migrate_to_qdrant.py \
    --chroma-path ./vector_store/chroma_db \
    --qdrant-url http://localhost:6333 \
    --collection-name fire_safety_docs
```

---

## 🔧 常用操作

### 查看日志

```bash
# 查看所有容器日志
docker-compose -f docker-compose.cluster.yml --env-file .env.node1 logs -f

# 查看特定容器
docker logs -f qdrant-node
docker logs -f redis-node
docker logs -f fire-rag-app
```

### 停止集群

```bash
# 在每台机器上执行
docker-compose -f docker-compose.cluster.yml --env-file .env.nodeX down
```

### 重启单个节点

```bash
# 停止
docker-compose -f docker-compose.cluster.yml --env-file .env.node1 down

# 启动
docker-compose -f docker-compose.cluster.yml --env-file .env.node1 up -d
```

---

## 🐛 故障排查

### Qdrant 节点无法加入集群

**症状**：Node 2/3 启动后显示离线

**解决**：
```bash
# 1. 检查 Node 1 是否正常运行
curl http://192.168.1.101:6333/cluster

# 2. 检查网络连接
ping 192.168.1.101

# 3. 查看日志
docker logs qdrant-node

# 4. 重新启动 Node 2/3
./deploy_cluster.sh node2
```

### Redis Cluster 初始化失败

**症状**：Redis 节点无法形成集群

**解决**：
```bash
# 1. 清除旧数据
rm -rf redis_data/*

# 2. 重新启动
docker-compose -f docker-compose.cluster.yml --env-file .env.node1 restart redis

# 3. 手动初始化集群（如果需要）
redis-cli --cluster create \
  192.168.1.101:7001 \
  192.168.1.102:7002 \
  192.168.1.103:7003 \
  --cluster-replicas 0
```

### FastAPI 服务启动失败

**症状**：应用容器退出

**解决**：
```bash
# 查看日志
docker logs fire-rag-app

# 常见原因：
# 1. GPU 不可用 → 检查 nvidia-docker
# 2. 模型加载失败 → 检查 model_cache 挂载
# 3. Qdrant/Redis 未就绪 → 等待依赖服务启动
```

---

## 📊 性能监控

### 查看资源使用

```bash
# GPU 使用情况
nvidia-smi

# 容器资源使用
docker stats

# Qdrant 存储大小
du -sh qdrant_storage/

# Redis 内存使用
redis-cli -h 192.168.1.101 -p 7001 info memory
```

---

## 🎯 下一步

1. **并发测试**：运行 `test_concurrent.sh` 验证多节点负载
2. **故障转移测试**：手动停止一个节点，验证服务不中断
3. **性能调优**：根据实际负载调整资源配置
4. **迁移到 A800**：修改配置中的 GPU 显存参数

---

## 📝 配置文件说明

| 文件 | 用途 |
|------|------|
| `docker-compose.cluster.yml` | Docker Compose 主配置 |
| `.env.node1/2/3` | 各节点环境变量 |
| `config/redis.conf.template` | Redis 配置模板 |
| `config/nginx_load_balancer.conf` | Nginx 负载均衡配置 |
| `deploy_cluster.sh` | 自动化部署脚本 |
| `check_cluster_status.sh` | 集群状态检查脚本 |
