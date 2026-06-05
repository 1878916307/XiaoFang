#!/bin/bash
# ============================================================
# 下载 Qdrant 和 Redis 二进制文件
# ============================================================

set -e

echo "=========================================="
echo "  下载分布式组件"
echo "=========================================="
echo ""

# 创建 bin 目录
mkdir -p bin

# 下载 Qdrant
echo "📦 下载 Qdrant..."
if [ ! -f "bin/qdrant" ]; then
    wget -q https://github.com/qdrant/qdrant/releases/download/v1.7.0/qdrant-x86_64-unknown-linux-gnu.tar.gz -O /tmp/qdrant.tar.gz
    tar -xzf /tmp/qdrant -C bin/
    chmod +x bin/qdrant
    echo "   ✅ Qdrant 下载完成"
else
    echo "   ✅ Qdrant 已存在"
fi
echo ""

# 下载 Redis
echo "📦 下载 Redis..."
if [ ! -f "bin/redis-server" ]; then
    wget -q https://download.redis.io/redis-stable.tar.gz -O /tmp/redis.tar.gz
    cd /tmp
    tar -xzf redis.tar.gz
    cd redis-stable
    make -j$(nproc) > /dev/null 2>&1
    cp src/redis-server src/redis-cli /root/autodl-tmp/XiaoFang/bin/
    cd /root/autodl-tmp/XiaoFang
    chmod +x bin/redis-server bin/redis-cli
    echo "   ✅ Redis 编译完成"
else
    echo "   ✅ Redis 已存在"
fi
echo ""

echo "=========================================="
echo "  下载完成！"
echo "=========================================="
echo ""
echo "📊 文件列表："
ls -lh bin/
echo ""
