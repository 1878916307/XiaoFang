#!/bin/bash
# 双 GPU 负载均衡启动脚本

echo "========================================="
echo "🚀 启动双 GPU RAG API 服务"
echo "========================================="

# 清理旧进程
echo "🧹 清理旧进程..."
pkill -f "uvicorn main:app" 2>/dev/null || true
sleep 2

# 启动 GPU 0 实例
echo "📌 启动 GPU 0 实例 (端口 8001)..."
CUDA_VISIBLE_DEVICES=0 nohup /root/miniconda3/envs/xiaofang/bin/python -m uvicorn main:app \
    --host 0.0.0.0 \
    --port 8001 \
    --workers 1 \
    > logs/gpu0.log 2>&1 &
GPU0_PID=$!
echo "   PID: $GPU0_PID"

# 启动 GPU 1 实例
echo "📌 启动 GPU 1 实例 (端口 8002)..."
CUDA_VISIBLE_DEVICES=1 nohup /root/miniconda3/envs/xiaofang/bin/python -m uvicorn main:app \
    --host 0.0.0.0 \
    --port 8002 \
    --workers 1 \
    > logs/gpu1.log 2>&1 &
GPU1_PID=$!
echo "   PID: $GPU1_PID"

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 15

# 检查服务状态
echo ""
echo "📊 服务状态检查:"
if curl -s http://localhost:8001/health | grep -q "healthy"; then
    echo "   ✅ GPU 0 (8001): 运行正常"
else
    echo "   ❌ GPU 0 (8001): 启动失败，查看 logs/gpu0.log"
fi

if curl -s http://localhost:8002/health | grep -q "healthy"; then
    echo "   ✅ GPU 1 (8002): 运行正常"
else
    echo "   ❌ GPU 1 (8002): 启动失败，查看 logs/gpu1.log"
fi

echo ""
echo "========================================="
echo "✅ 双 GPU 服务启动完成！"
echo "========================================="
echo ""
echo "📝 使用说明:"
echo "   - GPU 0: http://localhost:8001"
echo "   - GPU 1: http://localhost:8002"
echo ""
echo "🔀 负载均衡配置 (Nginx 示例):"
echo "   upstream rag_api {"
echo "       server localhost:8001;"
echo "       server localhost:8002;"
echo "   }"
echo ""
echo "🛑 停止服务: pkill -f 'uvicorn main:app'"
echo ""
