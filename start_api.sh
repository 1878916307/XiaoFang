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
echo "🚀 启动 FastAPI 服务..."
echo "   访问地址: http://0.0.0.0:8000"
echo "   API 文档: http://0.0.0.0:8000/docs"
echo ""

# 启动服务
python main.py
