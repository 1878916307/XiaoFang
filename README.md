# 消防知识库智能问答系统

基于 RAG（检索增强生成）技术的消防法律法规智能问答系统，支持高并发、低延迟的商用级服务。

## 🎯 项目目标

- **数据规模**: 4000+ 消防文档（PDF/DOC/DOCX），约 200 万字
- **并发能力**: 支持 100 个同时请求
- **响应时间**: P95 < 3 秒，缓存命中 < 0.5 秒
- **准确率**: 答案准确率 > 90%，引用准确率 > 95%

## 🏗️ 技术架构

- **LLM**: Qwen2.5-32B-Instruct (INT4 量化)
- **Embedding**: BAAI/bge-m3
- **Reranker**: BAAI/bge-reranker-v2-m3
- **推理引擎**: vLLM
- **向量数据库**: ChromaDB
- **缓存**: Redis
- **API 框架**: FastAPI

## 📁 项目结构

```
XiaoFang/
├── FileData/                 # 原始消防文档
├── data/                     # 数据处理
│   ├── raw/                  # 原始文档
│   └── processed/            # 处理后的文本
├── src/                      # 源代码
│   ├── api/                  # API 层
│   ├── core/                 # 核心业务
│   ├── services/             # 服务层
│   ├── models/               # 模型管理
│   └── storage/              # 存储层
├── config/                   # 配置文件
├── scripts/                  # 工具脚本
├── tests/                    # 测试文件
├── vector_store/             # 向量数据库
├── model_cache/              # 模型缓存
├── requirements.txt          # Python 依赖
└── README.md                 # 项目说明
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.10+
- CUDA 11.8+
- NVIDIA GPU (推荐 RTX 4090 24GB 或 A100 80GB)
- 至少 32GB 系统内存
- 至少 500GB 存储空间

### 2. 安装依赖

```bash
# 克隆项目
cd XiaoFang

# 创建虚拟环境
conda create -n xiaofang python=3.10
conda activate xiaofang

# 安装 PyTorch (根据你的 CUDA 版本)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 安装其他依赖
pip install -r requirements.txt
```

**重要**: 
- 本项目使用 `transformers==4.37.2`（稳定版本）
- 不要升级到 transformers 5.x，需要 PyTorch >= 2.4（尚未广泛发布）
- 当前配置：PyTorch 2.3.0 + transformers 4.37.2 = ✅ 稳定兼容

### 3. 验证环境

```bash
python scripts/check_env.py
```

### 4. 下载模型

```bash
# 使用 huggingface-cli 下载模型
huggingface-cli download Qwen/Qwen2.5-32B-Instruct --local-dir ./model_cache/qwen2.5-32b
huggingface-cli download BAAI/bge-m3 --local-dir ./model_cache/bge-m3
huggingface-cli download BAAI/bge-reranker-v2-m3 --local-dir ./model_cache/bge-reranker
```

### 5. 启动服务

```bash
# Phase 1: 测试基础功能
python scripts/test_basic.py

# Phase 2+: 启动 API 服务
uvicorn main:app --host 0.0.0.0 --port 8000
```

## 📖 使用文档

- [FILE_INDEX.md](./FILE_INDEX.md) - 📁 **项目文件索引**（快速查找所有文件）
- [实施计划书.md](./实施计划书.md) - 详细的项目实施计划
- [VERSION_COMPATIBILITY.md](./VERSION_COMPATIBILITY.md) - 版本兼容性说明
- [CONDA_ENV_GUIDE.md](./CONDA_ENV_GUIDE.md) - Conda 环境使用指南
- [API 文档](http://localhost:8000/docs) - Swagger UI（服务启动后访问）

## 🔧 配置说明

主要配置文件：`config/config.yaml`

关键配置项：
- `model.llm`: LLM 模型配置
- `model.embedding`: Embedding 模型配置
- `retrieval`: 检索参数
- `cache`: 缓存配置

## 📊 性能指标

| 指标 | 目标值 |
|------|--------|
| P50 响应时间 | < 2.5秒 |
| P95 响应时间 | < 3秒 |
| 并发能力 | ≥ 100 |
| 吞吐量 | ≥ 30 QPS |
| 缓存命中率 | ≥ 50% |
| 可用性 | ≥ 99.9% |

## 🧪 测试

```bash
# 单元测试
pytest tests/unit/

# 集成测试
pytest tests/integration/

# 压力测试
locust -f tests/performance/locustfile.py
```

## 📝 开发进度

- [x] Phase 0: 环境准备
- [ ] Phase 1: MVP 原型
- [ ] Phase 2: 功能完善
- [ ] Phase 3: 性能优化
- [ ] Phase 4: 生产部署

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

本项目仅供学习和研究使用。

## 📞 联系方式

如有问题，请提交 Issue 或联系项目维护者。

---

**最后更新**: 2026-05-28
