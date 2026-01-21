"""
配置文件
包含LLM配置、工具配置、任务路由规则等
"""
import os
from typing import Dict, Any

class CompetitionConfig:
    """比赛配置类"""
    
    # LLM配置
    DEFAULT_LLM_API_KEY = os.getenv("DEFAULT_LLM_API_KEY", "")
    DEFAULT_LLM_BASE_URL = os.getenv("DEFAULT_LLM_BASE_URL", "")
    DEFAULT_LLM_MODEL_NAME = os.getenv("DEFAULT_LLM_MODEL_NAME", "gpt-4")
    
    # 备用LLM配置（当主LLM失败时使用）
    FALLBACK_LLM_API_KEY = os.getenv("FALLBACK_LLM_API_KEY", os.getenv("DEFAULT_LLM_API_KEY", ""))
    FALLBACK_LLM_BASE_URL = os.getenv("FALLBACK_LLM_BASE_URL", os.getenv("DEFAULT_LLM_BASE_URL", ""))
    FALLBACK_LLM_MODEL_NAME = os.getenv("FALLBACK_LLM_MODEL_NAME", "gpt-3.5-turbo")  # 默认使用更快的模型
    
    # 多模态LLM配置（用于图片、音频、视频理解）
    MULTIMODAL_LLM_API_KEY = os.getenv("MULTIMODAL_LLM_API_KEY", os.getenv("DEFAULT_LLM_API_KEY", ""))
    MULTIMODAL_LLM_BASE_URL = os.getenv("MULTIMODAL_LLM_BASE_URL", os.getenv("DEFAULT_LLM_BASE_URL", ""))
    MULTIMODAL_LLM_MODEL_NAME = os.getenv("MULTIMODAL_LLM_MODEL_NAME", "gpt-4o")
    
    # 搜索引擎配置
    SEARCH_API_KEY = os.getenv("SEARCH_API_KEY", "")
    SEARCH_ENGINE_ID = os.getenv("SEARCH_ENGINE_ID", "")
    
    # 任务配置
    MAX_REWORK_COUNT = 2  # 最大重试次数
    TASK_TIMEOUT = 300  # 任务超时时间（秒）
    LLM_TIMEOUT = 180  # LLM API调用超时时间（秒）- 主LLM超时时间
    FALLBACK_LLM_TIMEOUT = 60  # 备用LLM超时时间（秒）- 更快的模型应该更快响应
    LLM_MAX_TOKENS = 2000  # LLM最大输出token数
    MIN_ANSWER_LENGTH = 1  # 最小有效答案长度（字符数）
    
    # 文件路径配置
    TEST_DATA_PATH = "./初赛数据集/test/data.jsonl"
    VALID_DATA_PATH = "./初赛数据集/valid/data.jsonl"
    TEST_FILES_DIR = "./初赛数据集/test"  # 文件直接在test目录下
    VALID_FILES_DIR = "./初赛数据集/valid"  # 文件直接在valid目录下
    OUTPUT_PATH = "./result.jsonl"
    
    # 任务路由关键词
    CODE_KEYWORDS = ["计算", "代码", "执行", "创建文件", "运行", "编程", "算法", "函数"]
    WEB_KEYWORDS = ["是什么", "谁是", "在哪里", "什么时候", "搜索", "查找", "github", "百度", "微博"]
    
    # 格式化关键词正则
    FORMAT_PATTERNS = {
        "数字": r"(仅输出|只输出|直接输出)?\s*(数值|数字|阿拉伯数字)",
        "小写": r"(小写|lowercase)",
        "大写": r"(大写|uppercase|UPPERCASE)",
        "原文": r"(用)?原文(回答)?",
        "逗号分隔": r"(用)?英文逗号(间隔|分隔)",
    }
    
    @classmethod
    def get_files_dir(cls, is_test: bool = False) -> str:
        """获取文件目录"""
        return cls.TEST_FILES_DIR if is_test else cls.VALID_FILES_DIR
    
    @classmethod
    def validate(cls) -> bool:
        """验证配置是否完整"""
        if not cls.DEFAULT_LLM_API_KEY:
            print("警告: DEFAULT_LLM_API_KEY 未设置")
            return False
        return True

