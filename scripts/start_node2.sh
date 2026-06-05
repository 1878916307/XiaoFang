#!/bin/bash
# ============================================================
# 消防知识库 RAG 系统 - 三机部署启动脚本（Node2）
# IP: 172.17.0.11
# 组件: FastAPI + vLLM + Qdrant + Redis Cluster
# ============================================================

set -e

NODE_IP="172.17.0.11"
APP_PORT=8002
QDRANT_PORT=6333
REDIS_MASTER_PORT=7002
REDIS_SLAVE_PORT=7005

echo "=========================================="
echo "  Node2 启动 (172.17.0.11)"
echo "=========================================="
echo ""

# 激活 conda 环境
echo "📌 激活 conda 环境..."
source ~/miniconda3/etc/profile.d/conda.sh
conda activate xiaofang
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
echo "   ✅ 环境已激活"
echo ""

# 启动 Qdrant（如果未运行）
echo "📌 检查 Qdrant 状态..."
if ! pgrep -f "qdrant" > /dev/null; then
    echo "   启动 Qdrant..."
    nohup ./bin/qdrant --uri "http://$NODE_IP:$QDRANT_PORT" \
        --cluster-enabled true \
        --peer-address "$NODE_IP:6335" \
        > logs/qdrant.log 2>&1 &
    echo "   ✅ Qdrant 已启动 (PID: $!)"
else
    echo "   ✅ Qdrant 已在运行"
fi
echo ""

# 启动 Redis Cluster 节点（如果未运行）
echo "📌 检查 Redis 状态..."
if ! pgrep -f "redis-server.*$REDIS_MASTER_PORT" > /dev/null; then
    echo "   启动 Redis Master ($REDIS_MASTER_PORT)..."
    nohup redis-server --port $REDIS_MASTER_PORT \
        --cluster-enabled yes \
        --cluster-config-file nodes_${REDIS_MASTER_PORT}.conf \
        --cluster-node-timeout 5000 \
        --save "" \
        --appendonly no \
        > logs/redis_master.log 2>&1 &
    echo "   ✅ Redis Master 已启动 (PID: $!)"
else
    echo "   ✅ Redis Master 已在运行"
fi

if ! pgrep -f "redis-server.*$REDIS_SLAVE_PORT" > /dev/null; then
    echo "   启动 Redis Slave ($REDIS_SLAVE_PORT)..."
    nohup redis-server --port $REDIS_SLAVE_PORT \
        --cluster-enabled yes \
        --cluster-config-file nodes_${REDIS_SLAVE_PORT}.conf \
        --cluster-node-timeout 5000 \
        --save "" \
        --appendonly no \
        > logs/redis_slave.log 2>&1 &
    echo "   ✅ Redis Slave 已启动 (PID: $!)"
else
    echo "   ✅ Redis Slave 已在运行"
fi
echo ""

# 启动 FastAPI 应用
echo "📌 启动 FastAPI 应用..."
cd /root/autodl-tmp/XiaoFang
nohup python main.py \
    --host $NODE_IP \
    --port $APP_PORT \
    > logs/app_node2.log 2>&1 &
echo "   ✅ FastAPI 已启动 (PID: $!, 端口: $APP_PORT)"
echo ""

echo "=========================================="
echo "  Node2 启动完成！"
echo "=========================================="
echo ""
echo "📊 服务状态："
echo "   - FastAPI: http://$NODE_IP:$APP_PORT"
echo "   - Qdrant:  http://$NODE_IP:$QDRANT_PORT"
echo "   - Redis:   $NODE_IP:$REDIS_MASTER_PORT, $NODE_IP:$REDIS_SLAVE_PORT"
echo ""
echo "📝 查看日志："
echo "   tail -f logs/app_node2.log"
echo "   tail -f logs/qdrant.log"
echo "   tail -f logs/redis_master.log"
echo ""
