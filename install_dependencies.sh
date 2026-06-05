#!/bin/bash
# ============================================================
# 消防知识库 RAG 系统 - 依赖安装脚本
# 使用方法: bash install_dependencies.sh
# ============================================================

set -e  # 遇到错误立即退出

echo "=========================================="
echo "  消防知识库 RAG 系统 - 依赖安装"
echo "=========================================="
echo ""

# 检查 Python 版本
echo "📌 检查 Python 版本..."
PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
echo "   Python 版本: $PYTHON_VERSION"

if [[ ! "$PYTHON_VERSION" =~ ^3\.10 ]]; then
    echo "❌ 错误: 需要 Python 3.10.x，当前版本: $PYTHON_VERSION"
    exit 1
fi
echo "   ✅ Python 版本符合要求"
echo ""

# 检查 CUDA
echo "📌 检查 CUDA..."
if command -v nvidia-smi &> /dev/null; then
    CUDA_VERSION=$(nvidia-smi | grep "CUDA Version" | awk '{print $9}' | cut -c1-4)
    echo "   CUDA 版本: $CUDA_VERSION"
    echo "   ✅ CUDA 可用"
else
    echo "   ⚠️  警告: 未检测到 NVIDIA GPU"
fi
echo ""

# 安装系统依赖
echo "📦 安装系统依赖..."
echo "   正在安装 p7zip-full (用于 CHM 文件解压)..."
sudo apt-get update -qq
sudo apt-get install -y p7zip-full > /dev/null 2>&1
echo "   ✅ p7zip-full 安装完成"
echo ""

# 激活 conda 环境
echo "📌 激活 conda 环境..."
CONDA_ENV="xiaofang"

if conda env list | grep -q "$CONDA_ENV"; then
    echo "   环境 '$CONDA_ENV' 已存在"
else
    echo "   创建新环境 '$CONDA_ENV'..."
    conda create -n $CONDA_ENV python=3.10 -y
fi

source ~/miniconda3/etc/profile.d/conda.sh
conda activate $CONDA_ENV
echo "   ✅ 环境已激活: $CONDA_ENV"
echo ""

# 设置环境变量
echo "🔧 设置环境变量..."
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
echo "   ✅ PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python"
echo ""

# 安装 Python 依赖
echo "📦 安装 Python 依赖（这可能需要 10-30 分钟）..."
echo ""

# 分步安装以避免超时
echo "   [1/6] 安装 PyTorch (GPU 版本)..."
pip install torch==2.7.1 torchaudio==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu118
echo "   ✅ PyTorch 安装完成"
echo ""

echo "   [2/6] 安装核心框架..."
pip install fastapi==0.136.3 uvicorn==0.48.0 pydantic==2.13.4 loguru==0.7.3
echo "   ✅ 核心框架安装完成"
echo ""

echo "   [3/6] 安装 RAG 组件..."
pip install chromadb==0.6.3 qdrant-client==1.7.0 sentence-transformers==5.5.1
echo "   ✅ RAG 组件安装完成"
echo ""

echo "   [4/6] 安装 LLM 引擎..."
pip install vllm==0.10.0 transformers==4.53.2 protobuf==3.20.3
echo "   ✅ LLM 引擎安装完成"
echo ""

echo "   [5/6] 安装文档解析和 OCR..."
pip install PyMuPDF==1.27.2.2 python-docx==1.2.0 python-pptx==1.0.2 beautifulsoup4==4.14.3 lxml==6.0.2
pip install paddlepaddle-gpu==2.6.2 paddleocr==2.7.3
echo "   ✅ 文档解析和 OCR 安装完成"
echo ""

echo "   [6/6] 安装其他依赖..."
pip install redis==5.0.0 slowapi==0.1.9 prometheus-client==0.19.0 httpx==0.28.1 aiohttp==3.13.5 numpy==1.24.3 pandas==2.3.3 pyyaml==6.0.2 tqdm==4.67.3
echo "   ✅ 其他依赖安装完成"
echo ""

# 验证安装
echo "=========================================="
echo "  验证安装"
echo "=========================================="
echo ""

echo "📌 检查关键包版本..."
python -c "
import sys
packages = {
    'fastapi': 'FastAPI',
    'uvicorn': 'Uvicorn',
    'chromadb': 'ChromaDB',
    'vllm': 'vLLM',
    'torch': 'PyTorch',
    'transformers': 'Transformers',
    'paddleocr': 'PaddleOCR',
}

print()
for import_name, display_name in packages.items():
    try:
        module = __import__(import_name)
        version = getattr(module, '__version__', 'unknown')
        print(f'   ✅ {display_name}: {version}')
    except ImportError as e:
        print(f'   ❌ {display_name}: 未安装 ({e})')
        sys.exit(1)

print()
print('✅ 所有关键包安装成功！')
"

echo ""
echo "=========================================="
echo "  安装完成！"
echo "=========================================="
echo ""
echo "📝 下一步："
echo "   1. 下载模型文件到 model_cache/ 目录"
echo "   2. 配置 config/config.yaml"
echo "   3. 运行: python main.py"
echo ""
echo "⚠️  重要提示："
echo "   - 每次启动前执行: export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python"
echo "   - 或使用 start_api.sh 脚本自动设置"
echo ""
