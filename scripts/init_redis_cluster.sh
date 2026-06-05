#!/bin/bash
# ============================================================
# 初始化 Redis Cluster（在任意一台机器上执行一次）
# ============================================================

set -e

echo "=========================================="
echo "  初始化 Redis Cluster"
echo "=========================================="
echo ""

# Redis Cluster 节点列表
REDIS_NODES=(
    "172.17.0.4:7001"
    "172.17.0.11:7002"
    "172.17.0.2:7003"
    "172.17.0.4:7004"
    "172.17.0.11:7005"
    "172.17.0.2:7006"
)

echo "📌 检查所有 Redis 节点是否运行..."
for node in "${REDIS_NODES[@]}"; do
    host=$(echo $node | cut -d: -f1)
    port=$(echo $node | cut -d: -f2)
    
    if ssh $host "pgrep -f redis-server.*$port > /dev/null" 2>/dev/null; then
        echo "   ✅ $node 正在运行"
    else
        echo "   ❌ $node 未运行，请先启动所有节点"
        exit 1
    fi
done
echo ""

echo "📌 创建 Redis Cluster..."
./bin/redis-cli --cluster create \
    ${REDIS_NODES[0]} ${REDIS_NODES[1]} ${REDIS_NODES[2]} \
    ${REDIS_NODES[3]} ${REDIS_NODES[4]} ${REDIS_NODES[5]} \
    --cluster-replicas 1 \
    --cluster-yes

echo ""
echo "=========================================="
echo "  Redis Cluster 初始化完成！"
echo "=========================================="
echo ""
echo "📊 查看集群状态："
echo "   ./bin/redis-cli -c -h 172.17.0.4 -p 7001 cluster info"
echo "   ./bin/redis-cli -c -h 172.17.0.4 -p 7001 cluster nodes"
echo ""
