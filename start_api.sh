#!/bin/bash

# 消防知识库智能问答系统 - API 服务启动脚本

echo "======================================"
echo "  消防知识库智能问答系统"
echo "  API 服务启动脚本"
echo "======================================"
echo ""

# 激活 conda 环境
echo "🔧 激活 conda 环境..."
source activate xiaofang

# 设置环境变量
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

# 检查配置文件
if [ ! -f "config/config.yaml" ]; then
    echo "❌ 错误: config/config.yaml 不存在"
    exit 1
fi

# 创建必要的目录
mkdir -p data/raw
mkdir -p data/processed
mkdir -p vector_store
mkdir -p logs

echo "✅ 环境准备完成"
echo ""

# 检查是否指定 worker 数量
WORKERS=${1:-1}  # 默认1个worker，可通过参数指定
echo "🚀 启动 FastAPI 服务 ($WORKERS workers)..."
echo "   访问地址: http://0.0.0.0:8000"
echo "   API 文档: http://0.0.0.0:8000/docs"
echo "   Worker 数量: $WORKERS"
echo ""

# 启动服务（支持多worker）
if [ "$WORKERS" -gt 1 ]; then
    echo "⚠️  注意: 多worker模式下，每个worker会独立加载模型，显存占用将增加$WORKERS倍"
    echo "   当前配置: gpu_memory_utilization=0.5, 建议最多2-3个worker"
    echo ""
    uvicorn main:app --host 0.0.0.0 --port 8000 --workers $WORKERS
else
    python main.py
fi
