# 📁 项目文件索引

> **最后更新**: 2026-05-28 (Phase 1 Day 3)  
> **版本**: v1.1  
> **说明**: 本文档列出项目中所有重要文件及其用途，方便快速查阅。

---

## 📋 目录

- [根目录文件](#根目录文件)
- [配置文件](#配置文件)
- [源代码文件](#源代码文件)
- [脚本文件](#脚本文件)
- [测试文件](#测试文件)
- [数据文件](#数据文件)
- [文档文件](#文档文件)
- [目录结构](#目录结构)

---

## 📄 根目录文件

### 核心配置

| 文件名 | 类型 | 用途 | 重要性 |
|--------|------|------|--------|
| `requirements.txt` | Python | Python 依赖包清单 | ⭐⭐⭐⭐⭐ |
| `.gitignore` | Git | Git 忽略规则 | ⭐⭐⭐⭐ |
| `run.sh` | Shell | 快速启动脚本 | ⭐⭐⭐⭐ |
| `PHASE1_PROGRESS.md` | Markdown | Phase 1 开发进度跟踪 | ⭐⭐⭐⭐ |

**详细说明**:

#### `requirements.txt`
```
作用: 定义项目所需的所有 Python 包及其版本
内容: 59个依赖包，包括 PyTorch, transformers, vLLM, FastAPI 等
使用: pip install -r requirements.txt
注意: transformers 固定为 4.37.2（与 PyTorch 2.3 兼容）
```

#### `.gitignore`
```
作用: 指定 Git 应该忽略的文件和目录
包含: 
  - Python 缓存 (__pycache__, *.pyc)
  - 虚拟环境 (venv/, .venv)
  - IDE 配置 (.vscode/, .idea/)
  - 日志文件 (logs/)
  - 模型缓存 (model_cache/)
  - 向量数据库 (vector_store/)
  - 数据文件 (data/raw/, data/processed/)
```

#### `run.sh`
```
作用: 提供快速启动菜单
功能:
  1. 验证环境
  2. 安装依赖
  3. 下载模型
  4. 启动 API 服务
  5. 运行测试
使用: ./run.sh
权限: 需要执行权限 (chmod +x run.sh)
```

---

## ⚙️ 配置文件

### config/ 目录

| 文件名 | 用途 | 行数 | 重要性 |
|--------|------|------|--------|
| `config/config.yaml` | 主配置文件 | 125 | ⭐⭐⭐⭐⭐ |

**详细说明**:

#### `config/config.yaml`
```yaml
作用: 系统的全局配置
包含:
  - 应用配置 (名称、版本、端口)
  - 模型配置 (LLM, Embedding, Reranker)
  - vLLM 配置 (推理引擎参数)
  - 检索配置 (top_k, 阈值, 权重)
  - 向量数据库配置 (ChromaDB)
  - 缓存配置 (Redis, TTL)
  - 文档处理配置 (分块策略)
  - API 配置 (限流、认证)
  - 日志配置
  - 监控配置
  
使用: 在代码中通过 yaml.load() 读取
修改: 根据实际需求调整参数
```

---

## 💻 源代码文件

### src/ 目录结构

```
src/
├── api/                  # API 层（待实现）
│   ├── routes/          # 路由定义
│   └── middleware/      # 中间件
├── core/                # 核心业务逻辑
│   ├── __init__.py              # 模块初始化 ✅ Phase 1 Day 3
│   └── rag_pipeline.py          # RAG 流程管道 ✅ Phase 1 Day 3
├── services/            # 服务层
│   ├── __init__.py              # 模块初始化 ✅ Phase 1 Day 3
│   ├── document_loader.py       # 文档加载器 ✅ Phase 1 Day 1-2
│   ├── text_splitter.py         # 文本分割器 ✅ Phase 1 Day 1-2
│   └── embedding_service.py     # Embedding 服务 ✅ Phase 1 Day 3
├── models/              # 模型管理（待实现）
└── storage/             # 存储层
    ├── __init__.py              # 模块初始化 ✅ Phase 1 Day 3
    └── vector_db.py             # 向量数据库 ✅ Phase 1 Day 3
```

**当前状态**: Phase 1 Day 3 完成，核心服务模块已实现

**详细说明**:

#### `src/services/document_loader.py`
```
作用: 文档加载和解析服务
功能:
  - 支持 PDF、DOCX、DOC 格式
  - 使用 PyMuPDF 解析 PDF
  - 使用 python-docx 解析 DOCX
  - 批量加载目录
  - 提取文档元数据
  
类:
  - DocumentLoader: 主加载器类
  - DocumentMetadataExtractor: 元数据提取器
  
方法:
  - load_document(): 加载单个文档
  - load_directory(): 批量加载目录
  - _load_pdf(): PDF 解析
  - _load_docx(): DOCX 解析
  - _load_doc(): DOC 解析
  
依赖:
  - PyMuPDF (fitz)
  - python-docx
  - pdfplumber (备选)
  
使用:
  from src.services.document_loader import DocumentLoader
  loader = DocumentLoader()
  doc = loader.load_document("path/to/file.pdf")
```

#### `src/services/text_splitter.py`
```
作用: 文本分割服务，将长文档分割成适合向量化的块
功能:
  - 智能文本分块
  - 递归分割策略
  - 支持自定义分隔符
  - 重叠窗口机制
  - 保留位置信息
  
类:
  - TextChunk: 文本块数据类
  - TextSplitter: 文本分割器
  
参数:
  - chunk_size: 600 字符（默认）
  - chunk_overlap: 100 字符（默认）
  - separators: 分隔符优先级列表
  
方法:
  - split_text(): 分割单个文本
  - split_documents(): 批量分割文档
  - _split_text_recursive(): 递归分割
  
特点:
  - 按段落、句子、字符优先级分割
  - 保持语义完整性
  - 重叠设计避免信息丢失
  
使用:
  from src.services.text_splitter import TextSplitter
  splitter = TextSplitter(chunk_size=600, chunk_overlap=100)
  chunks = splitter.split_documents(documents)
```

#### `src/services/embedding_service.py` (新增)
```
作用: 文本向量化服务，使用 BGE-M3 模型
功能:
  - 加载 BGE-M3 模型
  - 批量文本向量化
  - 支持 FP16 精度
  - 相似度计算
  
类:
  - EmbeddingResult: 向量化结果数据类
  - EmbeddingService: Embedding 服务主类
  
参数:
  - model_name: "BAAI/bge-m3"
  - device: "cuda" / "cpu"
  - use_fp16: True (半精度)
  - batch_size: 32 (批处理大小)
  
方法:
  - encode(): 单文本或批量向量化
  - encode_batch(): 带进度回调的批量向量化
  - compute_similarity(): 计算余弦相似度
  - get_model_info(): 获取模型信息
  
特点:
  - 自动检测 GPU/CPU
  - 支持 FP16 加速
  - 批量处理优化
  - 归一化向量输出
  
使用:
  from src.services.embedding_service import EmbeddingService
  service = EmbeddingService(device="cuda", use_fp16=True)
  embeddings = service.encode(["文本1", "文本2"])
```

#### `src/storage/vector_db.py` (新增)
```
作用: 向量数据库服务，基于 ChromaDB 实现
功能:
  - 初始化和管理 ChromaDB Collection
  - 存储和检索向量
  - 相似度搜索（余弦相似度）
  - 元数据过滤
  - 批量操作
  
类:
  - SearchResult: 搜索结果数据类
  - VectorDatabase: 向量数据库主类
  - RAGRetriever: RAG 检索器（整合 Embedding + DB）
  
参数:
  - persist_directory: "./vector_store/chroma_db"
  - collection_name: "fire_safety_docs"
  - embedding_dimension: 1024 (BGE-M3)
  - hnsw_params: HNSW 索引参数
  
方法:
  - add_documents(): 添加文档到数据库
  - search(): 相似度搜索
  - delete_documents(): 删除文档
  - get_document_count(): 获取文档数量
  - clear_collection(): 清空 Collection
  
RAGRetriever 方法:
  - retrieve(): 完整检索流程（向量化 + 搜索）
  - add_documents(): 自动向量化并存储
  
特点:
  - 持久化存储
  - HNSW 高效索引
  - 支持元数据过滤
  - 批量操作优化
  
使用:
  from src.storage.vector_db import VectorDatabase, RAGRetriever
  db = VectorDatabase(persist_directory="./vector_store")
  retriever = RAGRetriever(embedding_service, db, top_k=5)
  results = retriever.retrieve("查询文本")
```

#### `src/core/rag_pipeline.py` (新增)
```
作用: RAG 完整流程管道，整合所有组件
功能:
  - 文档导入流程（加载 -> 分块 -> 向量化 -> 存储）
  - 查询问答流程（检索 -> 上下文构建 -> 生成答案）
  - 组件管理和协调
  - 状态监控
  
类:
  - RAGResponse: RAG 响应数据类
  - RAGPipeline: RAG 流程管道主类
  
工作流程:
  1. 文档加载和解析 (DocumentLoader)
  2. 文本分块 (TextSplitter)
  3. 向量化 (EmbeddingService)
  4. 向量存储 (VectorDatabase)
  5. 查询检索 (RAGRetriever)
  6. LLM 生成答案 (待集成)
  
方法:
  - ingest_documents(): 导入文档到知识库
  - query(): 查询问答
  - get_pipeline_status(): 获取 Pipeline 状态
  - _build_context(): 构建上下文
  - _generate_simple_answer(): 简单答案生成
  - _generate_with_llm(): LLM 生成（待实现）
  
特点:
  - 模块化设计
  - 可配置参数
  - 完整的日志记录
  - 错误处理
  
使用:
  from src.core.rag_pipeline import RAGPipeline
  pipeline = RAGPipeline(config={...})
  stats = pipeline.ingest_documents("./data/raw")
  response = pipeline.query("消防法有什么规定？")
```

#### Phase 1 (MVP 原型)
```
src/services/embedding_service.py   # 向量化服务 ✅ Day 3
src/storage/vector_db.py            # 向量数据库操作 ✅ Day 3
src/core/rag_pipeline.py            # RAG 流程编排 ✅ Day 3
scripts/test_phase1.py              # Phase 1 集成测试脚本 ✅ Day 3
```

#### Phase 2 (功能完善)
```
src/api/routes/chat.py              # 问答接口
src/api/routes/documents.py         # 文档管理接口
src/api/middleware/auth.py          # 认证中间件
src/core/cache_manager.py           # 缓存管理
```

#### Phase 3 (性能优化)
```
src/services/retrieval_service.py   # 检索服务
src/services/reranker_service.py    # 重排序服务
src/services/llm_service.py         # LLM 推理服务
src/core/metrics.py                 # 性能监控
```

---

## 🔧 脚本文件

### scripts/ 目录

| 文件名 | 用途 | 行数 | 状态 |
|--------|------|------|------|
| `scripts/check_env.py` | 环境验证脚本 | 126 | ✅ Phase 0 |
| `scripts/test_phase1.py` | Phase 1 集成测试 | 217 | ✅ Phase 1 Day 3 |

**详细说明**:

#### `scripts/check_env.py`
```python
作用: 验证开发环境是否正确配置
检查项:
  - Python 版本和路径
  - CUDA 可用性和版本
  - GPU 信息和显存
  - PyTorch 版本
  - GPU 计算能力测试
  - 关键依赖包是否安装
  
使用: python scripts/check_env.py
输出: 详细的环境信息和测试结果
频率: 环境配置后、遇到问题时
```

#### `scripts/test_phase1.py` (新增)
```python
作用: Phase 1 集成测试，验证完整 RAG 流程
测试内容:
  - RAG Pipeline 初始化
  - 文档加载和解析
  - 文本分块
  - 向量化和存储
  - 查询检索
  - 性能统计
  
测试步骤:
  1. 初始化 RAGPipeline
  2. 创建示例文档（如果不存在）
  3. 导入文档到知识库
  4. 执行 5 个典型问题查询
  5. 统计响应时间和结果质量
  6. 清理测试数据
  
使用: python scripts/test_phase1.py
输出: 详细的测试日志和统计信息
注意: 需要 BGE-M3 模型已下载
```

**计划添加的脚本**:

```
Phase 1:
  scripts/test_phase1.py          # Phase 1 集成测试 ✅ Day 3
  scripts/ingest_documents.py     # 文档入库脚本 (待实现)

Phase 2:
  scripts/benchmark.py            # 性能基准测试
  scripts/migrate_db.py           # 数据库迁移

Phase 3:
  scripts/optimize_index.py       # 索引优化
  scripts/clear_cache.py          # 清理缓存
```

---

## 🧪 测试文件

### tests/ 目录结构

```
tests/
├── unit/                # 单元测试（待实现）
├── integration/         # 集成测试（待实现）
└── performance/         # 性能测试（待实现）
```

**计划实现的测试**:

#### 单元测试
```
tests/unit/test_document_parser.py    # 文档解析器测试
tests/unit/test_text_splitter.py      # 文本分块测试
tests/unit/test_embedding.py          # 向量化测试
tests/unit/test_retrieval.py          # 检索测试
```

#### 集成测试
```
tests/integration/test_rag_pipeline.py    # RAG 流程测试
tests/integration/test_api_endpoints.py   # API 接口测试
tests/integration/test_cache.py           # 缓存测试
```

#### 性能测试
```
tests/performance/locustfile.py     # Locust 压力测试
tests/performance/benchmark.py      # 性能基准测试
```

---

## 📊 数据文件

### data/ 目录

```
data/
├── raw/                 # 原始文档（待填充）
│   └── .gitkeep        # 保持目录结构
└── processed/           # 处理后的文本（待生成）
    └── .gitkeep        # 保持目录结构
```

**使用说明**:

#### `data/raw/`
```
作用: 存放待处理的原始文档
格式: PDF, DOC, DOCX
来源: 从 FileData/ 复制
注意: 已在 .gitignore 中排除
```

#### `data/processed/`
```
作用: 存放处理后的文本片段
格式: JSON, TXT
内容: 分块后的文本 + 元数据
注意: 已在 .gitignore 中排除
```

---

## 📚 文档文件

### 项目文档

| 文件名 | 类型 | 行数 | 用途 | 重要性 |
|--------|------|------|------|--------|
| `README.md` | Markdown | 164 | 项目说明和快速开始 | ⭐⭐⭐⭐⭐ |
| `实施计划书.md` | Markdown | 850+ | 详细实施计划 | ⭐⭐⭐⭐⭐ |
| `FILE_INDEX.md` | Markdown | 本文件 | 文件索引（本文） | ⭐⭐⭐⭐ |

### Phase 0 文档

| 文件名 | 类型 | 行数 | 用途 |
|--------|------|------|------|
| `Phase_0_完成报告.md` | Markdown | 280 | Phase 0 详细报告 |
| `PHASE0_SUMMARY.md` | Markdown | 203 | Phase 0 简洁总结 |
| `CONDA_ENV_SETUP_REPORT.md` | Markdown | 330 | Conda 环境创建报告 |

### 技术文档

| 文件名 | 类型 | 行数 | 用途 |
|--------|------|------|------|
| `VERSION_COMPATIBILITY.md` | Markdown | 225 | 版本兼容性说明 |
| `CONDA_ENV_GUIDE.md` | Markdown | 355 | Conda 环境使用指南 |

### 详细说明

#### `README.md`
```
作用: 项目的主文档，第一印象
包含:
  - 项目目标和概述
  - 技术架构
  - 项目结构
  - 快速开始指南
  - 配置说明
  - 性能指标
  - 开发进度
  - 联系方式
  
受众: 所有项目参与者
更新频率: 每个阶段完成后
```

#### `实施计划书.md`
```
作用: 详细的项目实施计划
包含:
  - 项目概述和目标
  - 5个阶段的详细计划
  - 每个阶段的任务清单
  - 资源需求（人力、硬件、软件）
  - 风险管理
  - 成功指标
  - 持续优化计划
  
受众: 项目负责人、开发团队
更新频率: 每阶段开始前审查
```

#### `VERSION_COMPATIBILITY.md`
```
作用: 版本兼容性详细说明
包含:
  - 当前使用的版本清单
  - transformers 版本选择原因
  - 安装指南
  - 常见错误及解决
  - 未来升级路径
  - 已验证的兼容性
  
受众: 开发人员、运维人员
更新频率: 版本变更时
```

#### `CONDA_ENV_GUIDE.md`
```
作用: Conda 环境使用完整指南
包含:
  - 环境信息
  - 激活/退出方法
  - 环境管理命令
  - 常见问题解答
  - 最佳实践
  - AutoDL 特定说明
  
受众: 所有开发者
更新频率: 环境变更时
```

#### `Phase_0_完成报告.md`
```
作用: Phase 0 的详细完成报告
包含:
  - 任务清单完成情况
  - 环境验证结果
  - 资源使用情况
  - 注意事项
  - 下一步计划
  
受众: 项目负责人
状态: Phase 0 完成后归档
```

#### `PHASE0_SUMMARY.md`
```
作用: Phase 0 的简洁总结
包含:
  - 已完成工作概览
  - 当前状态
  - 下一步行动建议
  
受众: 快速查阅者
特点: 简洁明了，易于阅读
```

#### `CONDA_ENV_SETUP_REPORT.md`
```
作用: Conda 环境创建报告
包含:
  - 执行的操作
  - 优势对比
  - 环境详情
  - 后续步骤
  - 故障排查
  
受众: 需要了解环境细节的人员
```

---

## 📂 目录结构

### 完整目录树

```
XiaoFang/
│
├── 📄 根目录文件
│   ├── README.md                      # 项目说明
│   ├── 实施计划书.md                   # 实施计划
│   ├── FILE_INDEX.md                  # 文件索引（本文）
│   ├── requirements.txt               # Python 依赖
│   ├── .gitignore                     # Git 忽略规则
│   └── run.sh                         # 启动脚本
│
├── ⚙️ 配置文件
│   └── config/
│       └── config.yaml                # 主配置文件
│
├── 💻 源代码
│   └── src/
│       ├── api/                       # API 层（待实现）
│       ├── core/                      # 核心业务（待实现）
│       ├── services/                  # 服务层（待实现）
│       ├── models/                    # 模型管理（待实现）
│       └── storage/                   # 存储层（待实现）
│
├── 🔧 脚本
│   └── scripts/
│       └── check_env.py               # 环境验证
│
├── 🧪 测试
│   └── tests/
│       ├── unit/                      # 单元测试（待实现）
│       ├── integration/               # 集成测试（待实现）
│       └── performance/               # 性能测试（待实现）
│
├── 📊 数据
│   └── data/
│       ├── raw/                       # 原始文档
│       └── processed/                 # 处理后文本
│
├── 📚 文档
│   ├── VERSION_COMPATIBILITY.md       # 版本兼容性
│   ├── CONDA_ENV_GUIDE.md             # Conda 使用指南
│   ├── Phase_0_完成报告.md             # Phase 0 报告
│   ├── PHASE0_SUMMARY.md              # Phase 0 总结
│   └── CONDA_ENV_SETUP_REPORT.md      # 环境创建报告
│
├── 📦 数据存储
│   ├── model_cache/                   # 模型缓存（.gitignore）
│   ├── vector_store/                  # 向量数据库（.gitignore）
│   └── logs/                          # 日志文件（.gitignore）
│
└── 📁 原始数据
    └── FileData/                      # 消防文档（156个文件）
        ├── 消防法律及技术文档大全.zip
        ├── 设计文档.docx
        └── 需求分析.doc
```

---

## 🔍 快速查找

### 按功能查找

#### 想了解项目？
→ 阅读 `README.md`

#### 想了解实施计划？
→ 阅读 `实施计划书.md`

#### 想查看版本兼容性？
→ 阅读 `VERSION_COMPATIBILITY.md`

#### 想学习如何使用 conda 环境？
→ 阅读 `CONDA_ENV_GUIDE.md`

#### 想验证环境配置？
→ 运行 `python scripts/check_env.py`

#### 想快速启动项目？
→ 运行 `./run.sh`

#### 想查看 Phase 0 完成情况？
→ 阅读 `Phase_0_完成报告.md` 或 `PHASE0_SUMMARY.md`

#### 想了解为什么用 transformers 4.37.2？
→ 阅读 `VERSION_COMPATIBILITY.md`

#### 想查看项目结构？
→ 阅读本文档的"目录结构"部分

---

## 📝 文件命名规范

### 文档文件
```
- 中文文档: 使用中文名称 + .md
  例: 实施计划书.md, Phase_0_完成报告.md
  
- 英文文档: 使用大写 + 下划线 + .md
  例: README.md, FILE_INDEX.md, VERSION_COMPATIBILITY.md
```

### 代码文件
```
- Python: 小写 + 下划线 + .py
  例: check_env.py, document_service.py
  
- Shell: 小写 + .sh
  例: run.sh
```

### 配置文件
```
- YAML: .yaml
  例: config.yaml
  
- Requirements: requirements.txt
```

---

## 🔄 更新记录

| 日期 | 版本 | 更新内容 | 作者 |
|------|------|---------|------|
| 2026-05-28 | v1.1 | 新增 Phase 1 源代码文件 (document_loader.py, text_splitter.py) | AI Assistant |
| 2026-05-28 | v1.0 | 初始版本，创建文件索引 | AI Assistant |

---

## 📊 当前文件统计

**总计**: 12个文件

- 文档文件: 7个 ✅
- 配置文件: 2个 ✅
- 脚本文件: 1个 ✅
- 源代码: 2个 ✅ (Phase 1 进行中)
- 测试文件: 0个 🔜

---

## 💡 维护建议

### **何时更新本文档**

1. ✅ 新增重要文件时
2. ✅ 删除文件时
3. ✅ 文件用途发生重大变化时
4. ✅ 每个 Phase 完成后

### **如何保持文档同步**

```bash
# 定期检查未文档化的文件
find . -name "*.py" -o -name "*.md" -o -name "*.yaml" | grep -v __pycache__

# 对比文件列表和文档描述
# 确保所有重要文件都有说明
```

---

## 📞 问题反馈

如果发现文档有误或缺失，请：
1. 提交 Issue
2. 或直接修改本文档并提交 Pull Request

---

**本文档是项目的导航地图，帮助快速定位和理解各个文件的作用！** 🗺️
