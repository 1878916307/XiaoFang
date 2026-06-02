"""
LLM 推理服务 - 基于 vLLM

提供大语言模型的推理能力，支持：
- Qwen2.5 系列模型
- INT4 量化推理
- 流式输出
- 批量推理
"""

from typing import Optional, List, Dict, Any, Generator
from loguru import logger
import torch
import threading


class LLMService:
    """
    LLM 推理服务
    
    基于 vLLM 实现高性能的 LLM 推理
    """
    
    def __init__(
        self,
        model_name: str = "qwen2.5-14b-int4",
        model_path: Optional[str] = None,
        tensor_parallel_size: int = 1,
        gpu_memory_utilization: float = 0.9,
        max_model_len: int = 8192,
        temperature: float = 0.7,
        top_p: float = 0.9,
        max_tokens: int = 2048,
        quantization: Optional[str] = "awq",  # INT4 量化类型
        enforce_eager: bool = False,  # 是否禁用 torch.compile
        enable_prefix_caching: bool = True  # 是否启用前缀缓存
    ):
        """
        初始化 LLM 服务
        
        Args:
            model_name: 模型名称或路径
            model_path: 本地模型路径（可选）
            tensor_parallel_size: Tensor 并行度（多 GPU）
            gpu_memory_utilization: GPU 内存利用率 (0.0-1.0)
            max_model_len: 最大序列长度
            temperature: 采样温度（越高越随机）
            top_p: Top-p 采样参数
            max_tokens: 最大生成 token 数
            quantization: 量化类型 (awq_int4, gptq, bf16)
            enforce_eager: 是否禁用 torch.compile
            enable_prefix_caching: 是否启用前缀缓存
        """
        self.model_name = model_name
        self.model_path = model_path or model_name
        self.tensor_parallel_size = tensor_parallel_size
        self.gpu_memory_utilization = gpu_memory_utilization
        self.max_model_len = max_model_len
        self.temperature = temperature
        self.top_p = top_p
        self.max_tokens = max_tokens
        self.quantization = quantization  # 量化类型
        self.enforce_eager = enforce_eager
        self.enable_prefix_caching = enable_prefix_caching
        
        # vLLM 引擎（同步）
        self.engine = None
        # vLLM 异步引擎
        self.async_engine = None
        self.tokenizer = None
        
        # 线程锁，保护 vLLM 引擎的并发访问
        self._lock = threading.Lock()
        
        logger.info("初始化 LLM 服务")
        logger.info(f"  - 模型: {model_name}")
        logger.info(f"  - 本地路径: {self.model_path}")
        logger.info(f"  - GPU 内存利用率: {gpu_memory_utilization}")
        
        # 延迟初始化（避免导入失败）
        self._initialized = False
    
    def _initialize(self):
        """
        延迟初始化 vLLM 引擎
        """
        if self._initialized:
            return
        
        try:
            from vllm import LLM, SamplingParams
            
            logger.info("正在加载 vLLM 引擎...")
            logger.info(f"  - enforce_eager: {self.enforce_eager}")
            if not self.enforce_eager:
                logger.info("  - torch.compile 已启用，正在进行模型编译（可能需要几分钟）...")
            
            # 配置 vLLM - 针对 INT4 量化模型优化
            llm_kwargs = {
                "model": self.model_path,
                "tensor_parallel_size": self.tensor_parallel_size,
                "gpu_memory_utilization": self.gpu_memory_utilization,
                "max_model_len": self.max_model_len,
                "dtype": "float16",  # vLLM 内部会将 INT4 权重转换为 FP16 进行计算
                "trust_remote_code": True,
                "enforce_eager": self.enforce_eager,  # 从配置读取
                "enable_prefix_caching": self.enable_prefix_caching  # 从配置读取
            }
            
            # 如果指定了量化类型，添加 quantization 参数
            if self.quantization:
                llm_kwargs["quantization"] = self.quantization
                logger.info(f"  - 量化类型: {self.quantization}")
            
            self.engine = LLM(**llm_kwargs)
            
            # 获取 tokenizer
            self.tokenizer = self.engine.get_tokenizer()
            
            self._initialized = True
            logger.info("✓ vLLM 引擎加载成功")
            if not self.enforce_eager:
                logger.info("✓ torch.compile 编译完成，后续推理将使用优化后的计算图")
            
        except ImportError as e:
            logger.error(f"vLLM 未安装: {e}")
            logger.warning("请使用以下命令安装 vLLM:")
            logger.warning("  pip install vllm>=0.4.0")
            raise
        except Exception as e:
            logger.error(f"vLLM 引擎初始化失败: {e}")
            raise
    
    def _initialize_async(self):
        """
        延迟初始化 vLLM 异步引擎
        """
        if self.async_engine is not None:
            return
        
        try:
            from vllm import AsyncLLMEngine, AsyncEngineArgs
            
            logger.info("正在加载 vLLM 异步引擎...")
            
            # 配置异步引擎参数
            engine_args = AsyncEngineArgs(
                model=self.model_path,
                tensor_parallel_size=self.tensor_parallel_size,
                gpu_memory_utilization=self.gpu_memory_utilization,
                max_model_len=self.max_model_len,
                dtype="float16",
                trust_remote_code=True,
                enforce_eager=self.enforce_eager,
                enable_prefix_caching=self.enable_prefix_caching,
            )
            
            # 如果指定了量化类型，添加 quantization 参数
            if self.quantization:
                engine_args.quantization = self.quantization
            
            self.async_engine = AsyncLLMEngine.from_engine_args(engine_args)
            
            # 获取 tokenizer - 直接从模型路径加载，不依赖同步引擎
            if self.tokenizer is None:
                try:
                    from transformers import AutoTokenizer
                    logger.info("正在加载 tokenizer...")
                    self.tokenizer = AutoTokenizer.from_pretrained(
                        self.model_path,
                        trust_remote_code=True
                    )
                    logger.info("✓ Tokenizer 加载成功")
                except Exception as e:
                    logger.warning(f"Tokenizer 加载失败，尝试从 async_engine 获取: {e}")
                    # 备用方案：从async_engine获取
                    self.tokenizer = self.async_engine.engine.tokenizer.tokenizer
                
            logger.info("✓ vLLM 异步引擎加载成功")
            
        except ImportError as e:
            logger.error(f"vLLM 未安装: {e}")
            raise
        except Exception as e:
            logger.error(f"vLLM 异步引擎初始化失败: {e}")
            raise
    
    def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None
    ) -> str:
        """
        生成文本
        
        Args:
            prompt: 输入提示词（可以是原始文本或已格式化的 chat 模板）
            temperature: 采样温度（覆盖默认值）
            top_p: Top-p 采样（覆盖默认值）
            max_tokens: 最大生成 token 数（覆盖默认值）
            stop_sequences: 停止序列列表
            
        Returns:
            生成的文本
        """
        self._initialize()
        
        from vllm import SamplingParams
        import uuid
        
        # 如果 prompt 包含 Qwen chat 模板标记，直接使用
        # 否则当作普通文本处理
        if '<|im_start|>' in prompt:
            # 已经是格式化好的 chat 模板，直接传入
            formatted_prompt = prompt
        else:
            # 普通文本，需要应用 chat 模板
            messages = [
                {"role": "user", "content": prompt}
            ]
            formatted_prompt = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )
        
        # 配置采样参数
        sampling_params = SamplingParams(
            temperature=temperature or self.temperature,
            top_p=top_p or self.top_p,
            max_tokens=max_tokens or self.max_tokens,
            stop=stop_sequences
        )
        
        # 执行推理 - 使用线程锁保护，确保并发安全
        with self._lock:
            outputs = self.engine.generate([formatted_prompt], sampling_params)
        
        # 提取结果
        generated_text = outputs[0].outputs[0].text
        
        logger.debug(f"生成完成，长度: {len(generated_text)} 字符")
        
        return generated_text
    
    async def generate_async(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None
    ) -> str:
        """
        异步生成文本（支持真正的并发batching）
        
        Args:
            prompt: 输入提示词
            temperature: 采样温度
            top_p: Top-p 采样
            max_tokens: 最大生成 token 数
            stop_sequences: 停止序列列表
            
        Returns:
            生成的文本
        """
        self._initialize_async()
        
        from vllm import SamplingParams
        import uuid
        
        # 如果 prompt 包含 Qwen chat 模板标记，直接使用
        if '<|im_start|>' in prompt:
            formatted_prompt = prompt
        else:
            messages = [
                {"role": "user", "content": prompt}
            ]
            formatted_prompt = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )
        
        # 配置采样参数
        sampling_params = SamplingParams(
            temperature=temperature or self.temperature,
            top_p=top_p or self.top_p,
            max_tokens=max_tokens or self.max_tokens,
            stop=stop_sequences
        )
        
        # 执行异步推理 - vLLM会自动batch处理多个并发请求
        request_id = str(uuid.uuid4())
        results_generator = self.async_engine.generate(formatted_prompt, sampling_params, request_id=request_id)
        
        # 收集输出
        final_output = None
        async for output in results_generator:
            final_output = output
        
        # 提取结果
        generated_text = final_output.outputs[0].text
        
        logger.debug(f"异步生成完成，长度: {len(generated_text)} 字符")
        
        return generated_text
    
    def generate_stream(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stop_sequences: Optional[List[str]] = None
    ) -> Generator[str, None, None]:
        """
        流式生成文本
        
        Args:
            prompt: 输入提示词
            temperature: 采样温度
            top_p: Top-p 采样
            max_tokens: 最大生成 token 数
            stop_sequences: 停止序列列表
            
        Yields:
            生成的文本片段
        """
        self._initialize()
        
        from vllm import SamplingParams
        
        # 配置采样参数
        sampling_params = SamplingParams(
            temperature=temperature or self.temperature,
            top_p=top_p or self.top_p,
            max_tokens=max_tokens or self.max_tokens,
            stop=stop_sequences
        )
        
        # 执行流式推理
        outputs = self.engine.generate([prompt], sampling_params, use_tqdm=False)
        
        # 流式输出
        for output in outputs:
            for completion in output.outputs:
                yield completion.text
    
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        对话模式
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            temperature: 采样温度
            top_p: Top-p 采样
            max_tokens: 最大生成 token 数
            
        Returns:
            AI 回复
        """
        self._initialize()
        
        # 应用聊天模板
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        
        # 生成回复
        response = self.generate(
            prompt=prompt,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens
        )
        
        return response
    
    def batch_generate(
        self,
        prompts: List[str],
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> List[str]:
        """
        批量生成
        
        Args:
            prompts: 提示词列表
            temperature: 采样温度
            top_p: Top-p 采样
            max_tokens: 最大生成 token 数
            
        Returns:
            生成的文本列表
        """
        self._initialize()
        
        from vllm import SamplingParams
        
        # 配置采样参数
        sampling_params = SamplingParams(
            temperature=temperature or self.temperature,
            top_p=top_p or self.top_p,
            max_tokens=max_tokens or self.max_tokens
        )
        
        # 批量推理
        outputs = self.engine.generate(prompts, sampling_params)
        
        # 提取结果
        results = [output.outputs[0].text for output in outputs]
        
        logger.info(f"批量生成完成: {len(results)} 个结果")
        
        return results
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        获取模型信息
        
        Returns:
            模型信息字典
        """
        return {
            "model_name": self.model_name,
            "model_path": self.model_path,
            "tensor_parallel_size": self.tensor_parallel_size,
            "max_model_len": self.max_model_len,
            "gpu_memory_utilization": self.gpu_memory_utilization,
            "initialized": self._initialized
        }
    
    def close(self):
        """关闭服务，释放资源"""
        if self.engine:
            del self.engine
            self.engine = None
            self._initialized = False
            logger.info("LLM 服务已关闭")


# 全局单例
_llm_service_instance: Optional[LLMService] = None


def get_llm_service(**kwargs) -> LLMService:
    """
    获取 LLM 服务单例
    
    Args:
        **kwargs: 传递给 LLMService 的参数
        
    Returns:
        LLMService 实例
    """
    global _llm_service_instance
    
    if _llm_service_instance is None:
        _llm_service_instance = LLMService(**kwargs)
    
    return _llm_service_instance


def reset_llm_service():
    """重置 LLM 服务单例"""
    global _llm_service_instance
    if _llm_service_instance:
        _llm_service_instance.close()
        _llm_service_instance = None
