#!/bin/bash
# Redis Cluster 初始化脚本
# 在 Node 1 上执行此脚本

set -e

echo "========================================="
echo "🔧 初始化 Redis Cluster (6节点)"
echo "========================================="
echo ""

# 等待所有节点启动
echo "⏳ 等待 Redis 节点启动..."
sleep 10

# 检查所有节点是否在线
for port in 7001 7002 7003 7004 7005 7006; do
    echo -n "检查端口 $port: "
    if redis-cli -p $port ping > /dev/null 2>&1; then
        echo "✅"
    else
        echo "❌"
        exit 1
    fi
done

echo ""
echo "🚀 创建 Redis Cluster..."

# 创建集群（3主3从）
redis-cli --cluster create \
  192.168.1.101:7001 \
  192.168.1.102:7002 \
  192.168.1.103:7003 \
  192.168.1.101:7004 \
  192.168.1.102:7005 \
  192.168.1.103:7006 \
  --cluster-replicas 1 \
  --cluster-yes

echo ""
echo "✅ Redis Cluster 初始化完成！"
echo ""
echo "📊 查看集群状态:"
redis-cli -h 192.168.1.101 -p 7001 cluster info
echo ""
echo "📋 查看节点信息:"
redis-cli -h 192.168.1.101 -p 7001 cluster nodes
