# 配置管理使用指南

> **最后更新**: 2026-06-01  
> **当前版本**: v1.1（已包含性能优化配置）

## 概述

本项目使用统一的配置管理单例 `ConfigManager`，所有配置都从 `config/config.yaml` 文件中读取。

## 配置文件位置

- **主配置文件**: `config/config.yaml`
- **环境变量覆盖**: 可通过 `CONFIG_PATH` 环境变量指定其他配置文件路径

## 配置管理器使用

### 1. 基本使用

```python
from src.config.config_manager import ConfigManager

# 获取配置管理器单例
config = ConfigManager.get_instance()

# 读取配置（支持点号分隔的嵌套键）
app_name = config.get("app.name")
vllm_enabled = config.get("vllm.enabled")
gpu_memory = config.get("vllm.gpu_memory_utilization", 0.9)  # 带默认值
```

### 2. 读取配置节

```python
# 获取完整的配置节
vllm_config = config.get_section("vllm")
retrieval_config = config.get_section("retrieval")

# 访问配置节中的字段
print(vllm_config["model_name"])
print(retrieval_config["top_k"])
```

### 3. 便捷函数

```python
from src.config.config_manager import get_config_value

# 快速获取单个配置值
model_path = get_config_value("vllm.model_path")
temperature = get_config_value("vllm.temperature", 0.7)
```

### 4. 在 RAGPipeline 中使用

RAGPipeline 会自动从 ConfigManager 加载配置：

```python
from src.core.rag_pipeline import RAGPipeline

# 方式 1: 不传参数，自动从 ConfigManager 加载
pipeline = RAGPipeline()

# 方式 2: 传入自定义配置（用于测试）
custom_config = {"retrieval": {"top_k": 3}}
pipeline = RAGPipeline(config=custom_config)
```

## 配置项说明

### 应用配置 (app)
```yaml
app:
  name: "消防知识库智能问答系统"
  version: "0.1.0"
  debug: false
  host: "0.0.0.0"
  port: 8000
```

### 模型配置 (model)

#### Embedding 模型
```yaml
model:
  embedding:
    model_name: "BAAI/bge-m3"
    model_path: "/root/autodl-tmp/XiaoFang/model_cache/BAAI/bge-m3"
    device: "cuda"
    use_fp16: true
    batch_size: 32
```

#### Reranker 模型
```yaml
model:
  reranker:
    model_name: "BAAI/bge-reranker-v2-m3"
    model_path: "/root/autodl-tmp/XiaoFang/model_cache/BAAI/bge-reranker-v2-m3"
    device: "cuda"
    batch_size: 64
    enabled: true
    max_length: 512  # 重排序最大序列长度
```

### vLLM 配置
```yaml
vllm:
  enabled: true
  model_name: "qwen2.5-14b-int4"
  model_path: "./model_cache/qwen2.5-14b-int4"  # 本地模型路径
  enable_prefix_caching: true  # 启用前缀缓存，加速重复查询
  swap_space: 4
  dtype: "float16"
  enforce_eager: false  # 启用 torch.compile 优化（启动时预热）
  gpu_memory_utilization: 0.75  # 24GB显卡推荐0.7-0.8
  max_model_len: 2048  # 最大上下文长度（实际需求<2000）
  tensor_parallel_size: 1
  max_tokens: 512  # 最大生成 token 数
  temperature: 0.5  # 采样温度
  top_p: 0.85  # Top-p 采样
  quantization: "awq"  # 量化类型（需与模型 config.json 一致）
```

**性能优化说明**：
- `max_model_len`: 从 8192 降至 2048，KV Cache 减半，提速 20-30%
- `gpu_memory_utilization`: 从 0.65 提升至 0.75，提高并发能力
- `enforce_eager: false` + 启动预热，享受编译优化

### 检索配置 (retrieval)
```yaml
retrieval:
  top_k: 3  # 最终返回的文档数量（重排序后）
  score_threshold: 0.7
  use_hybrid_search: true
  use_reranker: true  # 是否启用重排序
  
  weights:
    vector: 0.5
    bm25: 0.3
    metadata: 0.2
```

**性能优化说明**：
- `top_k`: 从 5 降至 3，减少重排序候选数，节省 0.5-0.7秒
- 如需提高精度，可改回 5（上下文余量充足）

### 向量数据库配置 (vector_db)
```yaml
vector_db:
  type: "chromadb"
  chromadb:
    path: "./vector_store/chroma_db"
    collection_name: "fire_safety_docs"
    index_type: "HNSW"
    metric: "cosine"
    hnsw_params:
      M: 32
      ef_construction: 200
      ef_search: 100
```

### 文档处理配置 (document)
```yaml
document:
  supported_formats:
    - ".pdf"
    - ".doc"
    - ".docx"
    
  text_splitter:
    chunk_size: 256  # 文本分块大小（字符数）
    chunk_overlap: 32  # 重叠大小（约12.5%）
    separators:
      - "\n\n"
      - "\n"
      - "。"
      - "！"
      - "？"
      - "；"
      - "，"
      - " "
      - ""
```

**性能优化说明**：
- `chunk_size`: 从 500 降至 256，加快检索和重排序速度
- `chunk_overlap`: 从 63 降至 32，保持 12.5% 重叠率
- 每个块约 150-200 tokens，更精确匹配

## 修改配置

1. **编辑配置文件**: 直接修改 `config/config.yaml`
2. **重启服务**: 配置在应用启动时加载，修改后需要重启
3. **动态重载** (开发模式): 
   ```python
   config.reload()
   ```

## 注意事项

1. **单例模式**: ConfigManager 是单例，整个应用只有一个实例
2. **配置优先级**: 
   - 代码中传入的配置 > 配置文件中的配置
   - 环境变量 `CONFIG_PATH` > 默认配置文件路径
3. **类型安全**: YAML 会自动处理类型转换（字符串、数字、布尔值等）
4. **缺失配置**: 使用 `get()` 方法时建议提供默认值，避免 KeyError

## 调试技巧

```python
# 查看所有配置
config = ConfigManager.get_instance()
print(config.get_all())

# 查看某个配置节
print(config.get_section("vllm"))

# 检查配置是否存在
value = config.get("nonexistent.key")
if value is None:
    print("配置不存在")
```

## 常见问题

### Q: 如何添加新的配置项？
A: 直接在 `config.yaml` 中添加即可，无需修改代码。使用时通过 `config.get("new.key")` 读取。

### Q: 配置修改后为什么不生效？
A: 配置在应用启动时加载，修改后需要重启服务。开发模式下可以调用 `config.reload()`。

### Q: 如何在测试中使用不同的配置？
A: 创建 RAGPipeline 时传入自定义 config 字典：
```python
test_config = {"retrieval": {"top_k": 3}}
pipeline = RAGPipeline(config=test_config)
```
