"""
统一配置管理器 - 单例模式

功能：
- 从 config.yaml 加载配置
- 提供全局唯一的配置访问点
- 支持配置项的动态读取和验证
"""

import os
from pathlib import Path
from typing import Any, Optional
import yaml
from loguru import logger


class ConfigManager:
    """
    配置管理单例类
    
    使用方式：
        config = ConfigManager.get_instance()
        value = config.get("app.name")
    """
    
    _instance: Optional['ConfigManager'] = None
    _config: dict = {}
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        # 确保只初始化一次
        if self._initialized:
            return
        
        self._initialized = True
        self._load_config()
        logger.info("✅ 配置管理器初始化成功")
    
    def _load_config(self):
        """加载配置文件"""
        # 查找配置文件路径
        config_path = self._find_config_file()
        
        if not config_path or not config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        
        logger.info(f"📄 加载配置文件: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
            
            logger.info(f"✓ 配置加载成功，包含 {len(self._config)} 个顶级配置项")
            
        except Exception as e:
            logger.error(f"❌ 配置文件解析失败: {e}")
            raise
    
    def _find_config_file(self) -> Optional[Path]:
        """
        查找配置文件
        
        搜索顺序：
        1. 环境变量 CONFIG_PATH
        2. 项目根目录/config/config.yaml
        3. 当前目录/config.yaml
        """
        # 1. 检查环境变量
        env_path = os.environ.get('CONFIG_PATH')
        if env_path:
            path = Path(env_path)
            if path.exists():
                return path
        
        # 2. 项目根目录（基于当前文件位置）
        current_file = Path(__file__).resolve()
        project_root = current_file.parent.parent.parent  # src/config -> src -> project_root
        config_in_project = project_root / "config" / "config.yaml"
        if config_in_project.exists():
            return config_in_project
        
        # 3. 当前目录
        local_config = Path.cwd() / "config.yaml"
        if local_config.exists():
            return local_config
        
        return None
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值，支持点号分隔的嵌套键
        
        Args:
            key: 配置键，如 "app.name" 或 "vllm.enabled"
            default: 默认值
            
        Returns:
            配置值
            
        Examples:
            >>> config.get("app.name")
            "消防知识库智能问答系统"
            >>> config.get("vllm.gpu_memory_utilization", 0.9)
            0.65
        """
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        
        return value
    
    def get_section(self, section: str) -> dict:
        """
        获取完整的配置节
        
        Args:
            section: 配置节名称，如 "vllm" 或 "model.embedding"
            
        Returns:
            配置字典
            
        Examples:
            >>> vllm_config = config.get_section("vllm")
            >>> embedding_config = config.get_section("model.embedding")
        """
        return self.get(section, {})
    
    def get_all(self) -> dict:
        """获取完整配置"""
        return self._config.copy()
    
    def reload(self):
        """重新加载配置"""
        logger.info("🔄 重新加载配置...")
        self._load_config()
        logger.info("✓ 配置重新加载成功")
    
    @classmethod
    def get_instance(cls) -> 'ConfigManager':
        """获取配置管理器单例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重置单例（主要用于测试）"""
        cls._instance = None


# 全局便捷访问函数
def get_config() -> ConfigManager:
    """获取配置管理器实例"""
    return ConfigManager.get_instance()


def get_config_value(key: str, default: Any = None) -> Any:
    """快速获取配置值"""
    return ConfigManager.get_instance().get(key, default)


# 测试代码
if __name__ == "__main__":
    print("=" * 80)
    print("配置管理器测试")
    print("=" * 80)
    
    # 获取单例
    config = ConfigManager.get_instance()
    
    # 测试基本读取
    print("\n【测试 1】基本配置读取")
    print(f"应用名称: {config.get('app.name')}")
    print(f"应用版本: {config.get('app.version')}")
    print(f"调试模式: {config.get('app.debug')}")
    
    # 测试嵌套配置
    print("\n【测试 2】嵌套配置读取")
    print(f"vLLM 启用: {config.get('vllm.enabled')}")
    print(f"GPU 内存利用率: {config.get('vllm.gpu_memory_utilization')}")
    print(f"最大模型长度: {config.get('vllm.max_model_len')}")
    
    # 测试配置节
    print("\n【测试 3】配置节读取")
    retrieval_config = config.get_section("retrieval")
    print(f"检索配置: {retrieval_config}")
    
    # 测试默认值
    print("\n【测试 4】默认值测试")
    print(f"不存在的键: {config.get('nonexistent.key', '默认值')}")
    
    # 测试单例特性
    print("\n【测试 5】单例验证")
    config2 = ConfigManager.get_instance()
    print(f"两个实例相同: {config is config2}")
    
    print("\n✅ 所有测试完成！")
