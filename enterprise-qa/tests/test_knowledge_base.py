"""知识库检索模块测试"""
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from qa_skill.knowledge_base import KnowledgeBase, KnowledgeBaseError


@pytest.fixture
def test_kb_dir():
    """创建临时知识库目录"""
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)

        # 创建测试文档
        (root / "hr_policies.md").write_text(
            "# 人事制度\n\n## 考勤制度\n\n工作时间：9:00-18:00\n\n## 请假类型\n\n年假：入职满1年享5天。\n",
            encoding="utf-8",
        )

        (root / "promotion_rules.md").write_text(
            "# 晋升标准\n\n## P5→P6\n\n连续2季度KPI≥85\n\n## P6→P7\n\nP6满2年\n",
            encoding="utf-8",
        )

        # 创建子目录文档
        subdir = root / "meeting_notes"
        subdir.mkdir()
        (subdir / "2026-03-01-allhands.md").write_text(
            "# 全员大会\n\n## 产品发布\n\nReMe 2.0上线\n",
            encoding="utf-8",
        )

        yield str(root)


class TestKnowledgeBaseLoad:
    """知识库加载测试"""

    def test_load_documents(self, test_kb_dir):
        kb = KnowledgeBase(test_kb_dir)
        kb.load()
        assert len(kb._chunks) > 0

    def test_load_not_exist(self):
        kb = KnowledgeBase("/nonexistent/path")
        with pytest.raises(KnowledgeBaseError, match="知识库路径不存在"):
            kb.load()

    def test_subdirectory_docs(self, test_kb_dir):
        kb = KnowledgeBase(test_kb_dir)
        kb.load()
        # 应有包含子目录文档在内的所有 chunk
        file_names = set(c.file_name for c in kb._chunks)
        assert "meeting_notes/2026-03-01-allhands.md" in file_names


class TestKnowledgeBaseSearch:
    """知识库搜索测试"""

    @pytest.fixture
    def kb(self, test_kb_dir):
        kb = KnowledgeBase(test_kb_dir)
        kb.load()
        return kb

    def test_keyword_search(self, kb):
        results = kb.search("工作时间")
        assert len(results) > 0
        # 应命中 hr_policies.md 的考勤制度
        assert any("考勤制度" in r.section for r in results)

    def test_search_by_file(self, kb):
        results = kb.search_by_file("P5→P6", "promotion_rules.md")
        assert len(results) > 0
        assert all("promotion_rules.md" in r.file_name for r in results)

    def test_search_no_results(self, kb):
        results = kb.search("不存在的关键词xyz123")
        assert len(results) == 0

    def test_search_top_k_limit(self, kb):
        results = kb.search("制度", top_k=2)
        assert len(results) <= 2

    def test_source_label(self, kb):
        results = kb.search("工作时间")
        assert len(results) > 0
        assert "hr_policies.md" in results[0].source_label
        assert "考勤制度" in results[0].source_label