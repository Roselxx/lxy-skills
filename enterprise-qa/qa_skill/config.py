"""配置管理模块 - 支持 YAML 配置文件和环境变量覆盖"""
import os
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class DatabaseConfig:
    type: str = "sqlite"
    path: str = "./enterprise.db"


@dataclass
class KnowledgeBaseConfig:
    root_path: str = "./knowledge"
    index_type: str = "bm25"


@dataclass
class LLMConfig:
    provider: str = "openai"
    api_key: str = ""
    api_base: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"


@dataclass
class LoggingConfig:
    level: str = "INFO"
    file: str = "./logs/enterprise-qa.log"


@dataclass
class Config:
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    knowledge_base: KnowledgeBaseConfig = field(default_factory=KnowledgeBaseConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    timezone: str = "Asia/Shanghai"
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    @property
    def db_path(self) -> str:
        """解析后的数据库路径"""
        path = Path(self.database.path)
        if not path.is_absolute():
            path = Path.cwd() / path
        return str(path.resolve())

    @property
    def kb_path(self) -> str:
        """解析后的知识库路径"""
        path = Path(self.knowledge_base.root_path)
        if not path.is_absolute():
            path = Path.cwd() / path
        return str(path.resolve())


def _apply_env_overrides(config: Config) -> Config:
    """用环境变量覆盖配置值，环境变量优先级更高"""
    env_mapping = {
        "ENTERPRISE_QA_DB_PATH": ("database", "path"),
        "ENTERPRISE_QA_KB_PATH": ("knowledge_base", "root_path"),
        "ENTERPRISE_QA_LLM_API_KEY": ("llm", "api_key"),
        "ENTERPRISE_QA_LLM_BASE_URL": ("llm", "api_base"),
        "ENTERPRISE_QA_LLM_MODEL": ("llm", "model"),
        "ENTERPRISE_QA_TIMEZONE": ("timezone", None),
    }

    for env_var, (section, attr) in env_mapping.items():
        value = os.environ.get(env_var)
        if value:
            if attr is None:
                setattr(config, section, value)
            else:
                section_obj = getattr(config, section)
                setattr(section_obj, attr, value)

    return config


def load_config(config_path: Optional[str] = None) -> Config:
    """加载配置文件，支持环境变量覆盖

    Args:
        config_path: 配置文件路径，默认为当前目录下的 config.yaml

    Returns:
        Config 对象
    """
    config = Config()

    if config_path is None:
        # 在多个可能的位置查找配置文件
        candidates = [
            Path.cwd() / "config.yaml",
            Path.cwd() / "config.yaml.example",
        ]
        for candidate in candidates:
            if candidate.exists():
                config_path = str(candidate)
                break

    if config_path and Path(config_path).exists():
        try:
            import yaml
            with open(config_path, "r", encoding="utf-8") as f:
                raw = yaml.safe_load(f)

            if raw is None:
                raw = {}

            if "database" in raw:
                db = raw["database"]
                config.database = DatabaseConfig(
                    type=db.get("type", config.database.type),
                    path=db.get("path", config.database.path),
                )

            if "knowledge_base" in raw:
                kb = raw["knowledge_base"]
                config.knowledge_base = KnowledgeBaseConfig(
                    root_path=kb.get("root_path", config.knowledge_base.root_path),
                    index_type=kb.get("index_type", config.knowledge_base.index_type),
                )

            if "llm" in raw:
                llm = raw["llm"]
                config.llm = LLMConfig(
                    provider=llm.get("provider", config.llm.provider),
                    api_key=llm.get("api_key", config.llm.api_key),
                    api_base=llm.get("api_base", config.llm.api_base),
                    model=llm.get("model", config.llm.model),
                )

            if "timezone" in raw:
                config.timezone = raw["timezone"]

            if "logging" in raw:
                log = raw["logging"]
                config.logging = LoggingConfig(
                    level=log.get("level", config.logging.level),
                    file=log.get("file", config.logging.file),
                )
        except Exception as e:
            logging.warning("配置文件加载失败: %s，使用默认配置", e)

    config = _apply_env_overrides(config)
    return config