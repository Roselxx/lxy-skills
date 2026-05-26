"""配置管理模块测试"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

# 确保项目根目录在 path 中
sys.path.insert(0, str(Path(__file__).parent.parent))

from qa_skill.config import Config, DatabaseConfig, KnowledgeBaseConfig, LLMConfig, load_config


class TestConfigDefaults:
    """测试默认配置"""

    def test_default_config(self):
        config = Config()
        assert config.database.type == "sqlite"
        assert config.database.path == "./enterprise.db"
        assert config.knowledge_base.root_path == "./knowledge"
        assert config.timezone == "Asia/Shanghai"

    def test_db_path_resolution(self):
        config = Config()
        config.database.path = "./enterprise.db"
        path = config.db_path
        assert path.endswith("enterprise.db")

    def test_kb_path_resolution(self):
        config = Config()
        config.knowledge_base.root_path = "./knowledge"
        path = config.kb_path
        assert path.endswith("knowledge")


class TestConfigFromFile:
    """测试从文件加载配置"""

    def test_load_config_yaml(self):
        """加载 config.yaml"""
        config = load_config()
        assert config.database is not None
        assert config.knowledge_base is not None
        assert config.timezone is not None

    def test_load_config_custom_path(self):
        """从指定路径加载"""
        config = load_config(str(Path(__file__).parent.parent / "config.yaml"))
        assert config.database.type == "sqlite"


class TestEnvVariableOverride:
    """测试环境变量覆盖"""

    def test_env_db_path_override(self, monkeypatch):
        monkeypatch.setenv("ENTERPRISE_QA_DB_PATH", "/custom/path/enterprise.db")
        config = load_config()
        assert config.database.path == "/custom/path/enterprise.db"

    def test_env_kb_path_override(self, monkeypatch):
        monkeypatch.setenv("ENTERPRISE_QA_KB_PATH", "/custom/kb/path")
        config = load_config()
        assert config.knowledge_base.root_path == "/custom/kb/path"

    def test_env_timezone_override(self, monkeypatch):
        monkeypatch.setenv("ENTERPRISE_QA_TIMEZONE", "America/New_York")
        config = load_config()
        assert config.timezone == "America/New_York"