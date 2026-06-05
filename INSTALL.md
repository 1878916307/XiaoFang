# 依赖安装指南

## 📋 前置要求

- **操作系统**: Ubuntu 20.04/22.04
- **Python**: 3.10.x
- **CUDA**: 11.8+ (GPU 版本)
- **内存**: ≥32GB
- **存储**: ≥50GB (用于依赖和模型)

---

## 🚀 快速安装（推荐）

### 方式 1：使用自动化脚本

```bash
# 进入项目目录
cd /root/autodl-tmp/XiaoFang

# 运行安装脚本
bash install_dependencies.sh
```

脚本会自动：
- ✅ 检查 Python 和 CUDA 版本
- ✅ 安装系统依赖（p7zip-full）
- ✅ 创建/激活 conda 环境
- ✅ 分步安装所有 Python 依赖
- ✅ 验证安装结果

---

### 方式 2：手动安装

#### Step 1: 安装系统依赖

```bash
sudo apt-get update
sudo apt-get install -y p7zip-full
```

#### Step 2: 创建 Conda 环境

```bash
conda create -n xiaofang python=3.10 -y
conda activate xiaofang
```

#### Step 3: 设置环境变量

```bash
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
```

> ⚠️ **重要**: 每次启动服务前都需要设置此环境变量，或添加到 `~/.bashrc`

#### Step 4: 安装 Python 依赖

```bash
# 一次性安装（可能超时）
pip install -r requirements.txt

# 或分步安装（更稳定）
pip install torch==2.7.1 torchaudio==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu118
pip install fastapi==0.136.3 uvicorn==0.48.0 pydantic==2.13.4 loguru==0.7.3
pip install chromadb==0.6.3 qdrant-client==1.7.0 sentence-transformers==5.5.1
pip install vllm==0.10.0 transformers==4.53.2 protobuf==3.20.3
pip install PyMuPDF==1.27.2.2 python-docx==1.2.0 python-pptx==1.0.2 beautifulsoup4==4.14.3 lxml==6.0.2
pip install paddlepaddle-gpu==2.6.2 paddleocr==2.7.3
pip install redis==5.0.0 slowapi==0.1.9 prometheus-client==0.19.0 httpx==0.28.1 aiohttp==3.13.5 numpy==1.24.3 pandas==2.3.3 pyyaml==6.0.2 tqdm==4.67.3
```

---

## ✅ 验证安装

```bash
# 激活环境
conda activate xiaofang

# 检查关键包
python -c "
import fastapi, uvicorn, chromadb, vllm, torch, transformers, paddleocr
print('✅ 所有核心包导入成功')
print(f'FastAPI: {fastapi.__version__}')
print(f'PyTorch: {torch.__version__}')
print(f'vLLM: {vllm.__version__}')
"
```

预期输出：
```
✅ 所有核心包导入成功
FastAPI: 0.136.3
PyTorch: 2.7.1
vLLM: 0.10.0
```

---

## ⚠️ 常见问题

### 1. Protobuf 版本冲突

**错误**:
```
TypeError: Descriptors cannot be created directly.
```

**解决**:
```bash
pip install protobuf==3.20.3
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
```

### 2. PaddleOCR 安装失败

**错误**:
```
ERROR: Could not find a version that satisfies the requirement paddlepaddle-gpu
```

**解决**:
```bash
# 不能用 conda 安装，必须用 pip
pip install paddlepaddle-gpu==2.6.2 paddleocr==2.7.3
```

### 3. Transformers 加载模型错误

**错误**:
```
You are using a model of type ... which is not supported by torch.load
```

**解决**:
```bash
# 升级 PyTorch 到 2.6+
pip install torch==2.7.1
```

### 4. pip 安装超时

**错误**:
```
ReadTimeoutError: HTTPSConnectionPool... Read timed out
```

**解决**:
```bash
# 增加超时时间
pip install --timeout=300 <package_name>

# 或使用国内镜像
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple <package_name>
```

### 5. CHM 文件解析失败

**错误**:
```
FileNotFoundError: 7z not found
```

**解决**:
```bash
sudo apt-get install -y p7zip-full
```

---

## 📦 依赖清单概览

| 类别 | 包数量 | 关键包 |
|------|--------|--------|
| 核心框架 | 5 | fastapi, uvicorn, pydantic |
| RAG 组件 | 4 | chromadb, qdrant-client |
| LLM 引擎 | 5 | vllm, transformers, torch |
| 文档解析 | 6 | PyMuPDF, python-pptx, beautifulsoup4 |
| OCR | 2 | paddlepaddle-gpu, paddleocr |
| 缓存限流 | 4 | redis, slowapi, prometheus |
| 工具库 | 8 | numpy, pandas, httpx |

**总计**: 34 个 Python 包 + 1 个系统包

---

## 🔧 环境变量配置

将以下内容添加到 `~/.bashrc` 或 `~/.zshrc`：

```bash
# 消防知识库 RAG 系统
export PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python
export CUDA_VISIBLE_DEVICES=0
export OMP_NUM_THREADS=1

# Conda 自动激活
conda activate xiaofang 2>/dev/null || true
```

然后执行：
```bash
source ~/.bashrc
```

---

## 📝 下一步

1. **下载模型文件**
   ```bash
   # Embedding 模型
   huggingface-cli download BAAI/bge-m3 --local-dir model_cache/BAAI/bge-m3
   
   # Reranker 模型
   huggingface-cli download BAAI/bge-reranker-v2-m3 --local-dir model_cache/BAAI/bge-reranker-v2-m3
   
   # LLM 模型
   huggingface-cli download Qwen/Qwen2.5-14B-Instruct-AWQ --local-dir model_cache/qwen2.5-14b-int4
   ```

2. **配置文件**
   ```bash
   # 编辑 config/config.yaml
   vim config/config.yaml
   ```

3. **启动服务**
   ```bash
   bash start_api.sh
   # 或
   python main.py
   ```

---

## 🆘 获取帮助

如果遇到问题：

1. 检查日志文件: `logs/api.log`
2. 查看完整依赖列表: `pip list`
3. 重新安装特定包: `pip uninstall <package> && pip install <package>`
