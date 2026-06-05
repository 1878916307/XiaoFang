#!/bin/bash
# 分布式集群部署脚本
# 用法: ./deploy_cluster.sh [node1|node2|node3]

set -e

NODE=$1
if [ -z "$NODE" ]; then
    echo "❌ 请指定节点: ./deploy_cluster.sh [node1|node2|node3]"
    exit 1
fi

echo "========================================="
echo "🚀 部署 $NODE"
echo "========================================="

# 加载环境变量
source .env.$NODE

echo "📋 节点配置:"
echo "  NODE_ID: $NODE_ID"
echo "  NODE_IP: $NODE_IP"
echo "  PEER_URIS: ${PEER_URIS:-无}"
echo ""

# 创建必要的目录
echo "📁 创建数据目录..."
mkdir -p qdrant_storage redis_data

# 复制 Redis 配置
echo "⚙️  配置 Redis..."
cp config/redis.conf.template redis.conf

# 启动 Docker Compose
echo "🐳 启动容器..."
docker-compose -f docker-compose.cluster.yml --env-file .env.$NODE up -d

echo ""
echo "✅ $NODE 部署完成！"
echo ""
echo "📊 检查状态:"
echo "  docker-compose -f docker-compose.cluster.yml --env-file .env.$NODE ps"
echo ""
echo "🔍 查看日志:"
echo "  docker-compose -f docker-compose.cluster.yml --env-file .env.$NODE logs -f"
