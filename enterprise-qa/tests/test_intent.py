"""意图识别模块测试"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from qa_skill.intent import IntentRecognizer, QueryType


@pytest.fixture
def recognizer():
    return IntentRecognizer()


class TestDBQueries:
    """纯数据库查询测试"""

    def test_employee_email(self, recognizer):
        intent = recognizer.recognize("张三的邮箱是多少？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.employee_name == "张三"
        assert "employees" in intent.target_tables

    def test_employee_department(self, recognizer):
        intent = recognizer.recognize("张三在哪个部门？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.employee_name == "张三"
        assert "employees" in intent.target_tables

    def test_attendance_late(self, recognizer):
        intent = recognizer.recognize("张三上个月迟到几次？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.employee_name == "张三"
        assert intent.attendance is True
        assert "attendance" in intent.target_tables

    def test_kpi_query(self, recognizer):
        intent = recognizer.recognize("李四的KPI是多少？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.employee_name == "李四"
        assert intent.performance is True
        assert "performance_reviews" in intent.target_tables

    def test_department_projects(self, recognizer):
        intent = recognizer.recognize("研发部有哪些在研项目？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.department == "研发部"
        assert intent.projects is True

    def test_department_headcount(self, recognizer):
        intent = recognizer.recognize("研发部现在有几个人？")
        assert intent.query_type == QueryType.DB_ONLY
        assert intent.department == "研发部"
        assert "employees" in intent.target_tables


class TestKBQueries:
    """纯知识库查询测试"""

    def test_annual_leave(self, recognizer):
        intent = recognizer.recognize("年假怎么算？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "hr_policies.md" in intent.kb_topics

    def test_overtime_rules(self, recognizer):
        intent = recognizer.recognize("加班制度是什么？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "hr_policies.md" in intent.kb_topics

    def test_reimbursement(self, recognizer):
        intent = recognizer.recognize("报销需要什么材料？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "finance_rules.md" in intent.kb_topics

    def test_remote_work(self, recognizer):
        intent = recognizer.recognize("可以远程办公吗？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "faq.md" in intent.kb_topics

    def test_probation(self, recognizer):
        intent = recognizer.recognize("试用期多久？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "faq.md" in intent.kb_topics

    def test_tech_stack(self, recognizer):
        intent = recognizer.recognize("公司技术栈是什么？")
        assert intent.query_type == QueryType.KB_ONLY
        assert "tech_docs.md" in intent.kb_topics


class TestHybridQueries:
    """混合查询测试"""

    def test_promotion_check(self, recognizer):
        intent = recognizer.recognize("王五符合晋升条件吗？")
        assert intent.query_type == QueryType.HYBRID
        assert intent.employee_name == "王五"
        assert intent.promotion is True

    def test_promotion_qualification(self, recognizer):
        intent = recognizer.recognize("张三是否满足晋升资格？")
        assert intent.query_type == QueryType.HYBRID
        assert intent.employee_name == "张三"
        assert intent.promotion is True


class TestUnknownQueries:
    """无法识别的查询"""

    def test_gibberish(self, recognizer):
        intent = recognizer.recognize("asdfghjkl")
        assert intent.query_type == QueryType.UNKNOWN

    def test_empty_question(self, recognizer):
        intent = recognizer.recognize("")
        assert intent.query_type == QueryType.UNKNOWN