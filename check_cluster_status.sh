#!/bin/bash
# 集群状态检查脚本

echo "========================================="
echo "🔍 检查集群状态"
echo "========================================="
echo ""

# 检查 Qdrant 集群
echo "📊 Qdrant Cluster 状态:"
echo "-----------------------------------------"
for node in 192.168.1.101 192.168.1.102 192.168.1.103; do
    echo -n "  $node: "
    if curl -s --connect-timeout 2 "http://$node:6333/cluster" > /dev/null 2>&1; then
        echo "✅ 在线"
    else
        echo "❌ 离线"
    fi
done
echo ""

# 检查 Redis Cluster
echo "📊 Redis Cluster 状态:"
echo "-----------------------------------------"
for node in 192.168.1.101:7001 192.168.1.102:7002 192.168.1.103:7003; do
    echo -n "  $node: "
    if redis-cli -h ${node%%:*} -p ${node##*:} ping > /dev/null 2>&1; then
        echo "✅ 在线"
    else
        echo "❌ 离线"
    fi
done
echo ""

# 检查 FastAPI 服务
echo "📊 FastAPI 服务状态:"
echo "-----------------------------------------"
for node in 192.168.1.101:8001 192.168.1.102:8002 192.168.1.103:8003; do
    echo -n "  $node: "
    if curl -s --connect-timeout 2 "http://$node/health" > /dev/null 2>&1; then
        echo "✅ 在线"
    else
        echo "❌ 离线"
    fi
done
echo ""

# 显示 Qdrant 集群详情
echo "📋 Qdrant 集群详情:"
echo "-----------------------------------------"
curl -s "http://192.168.1.101:6333/cluster" | python3 -m json.tool 2>/dev/null || echo "无法获取集群信息"
echo ""

# 显示 Redis Cluster 信息
echo "📋 Redis Cluster 信息:"
echo "-----------------------------------------"
redis-cli -h 192.168.1.101 -p 7001 cluster info 2>/dev/null || echo "无法获取集群信息"
echo ""

echo "========================================="
echo "✅ 检查完成"
echo "========================================="
