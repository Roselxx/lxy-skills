"""回答生成模块测试"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from qa_skill.answer import AnswerGenerator
from qa_skill.intent import Intent, QueryType
from qa_skill.knowledge_base import DocumentChunk


@pytest.fixture
def generator():
    return AnswerGenerator()


def make_chunk(section, content, file_name="test.md"):
    return DocumentChunk(
        file_path=f"/fake/{file_name}",
        file_name=file_name,
        section=section,
        content=content,
    )


class TestDBSourceLabel:
    """数据库回答来源标注"""

    def test_employee_source_label(self, generator):
        intent = Intent(
            query_type=QueryType.DB_ONLY,
            employee_name="张三",
        )
        db_results = {
            "employee": {
                "employee_id": "EMP-001",
                "name": "张三",
                "department": "研发部",
                "level": "P6",
                "email": "zhangsan@company.com",
                "hire_date": "2023-06-15",
                "status": "active",
            }
        }
        answer = generator.generate("张三的邮箱是多少？", intent, db_results, [])
        assert "zhangsan@company.com" in answer
        assert "张三的邮箱是" in answer
        assert "基本信息" not in answer
        assert "employees 表" in answer
        assert "EMP-001" in answer

    def test_employee_department_only(self, generator):
        intent = Intent(
            query_type=QueryType.DB_ONLY,
            employee_name="张三",
        )
        db_results = {
            "employee": {
                "employee_id": "EMP-001",
                "name": "张三",
                "department": "研发部",
                "level": "P6",
                "email": "zhangsan@company.com",
                "hire_date": "2023-06-15",
                "status": "active",
            }
        }
        answer = generator.generate("张三在哪个部门？", intent, db_results, [])
        assert "研发部" in answer
        assert "张三在" in answer
        assert "zhangsan@company.com" not in answer
        assert "基本信息" not in answer

    def test_employee_full_profile_when_generic(self, generator):
        intent = Intent(
            query_type=QueryType.DB_ONLY,
            employee_name="张三",
        )
        db_results = {
            "employee": {
                "employee_id": "EMP-001",
                "name": "张三",
                "department": "研发部",
                "level": "P6",
                "email": "zhangsan@company.com",
                "hire_date": "2023-06-15",
                "status": "active",
            }
        }
        answer = generator.generate("介绍一下张三", intent, db_results, [])
        assert "基本信息" in answer
        assert "邮箱" in answer

    def test_department_employees_source_label(self, generator):
        intent = Intent(
            query_type=QueryType.DB_ONLY,
            department="研发部",
        )
        db_results = {
            "department_employees": [
                {"name": "张三", "department": "研发部"},
                {"name": "李四", "department": "研发部"},
            ],
            "department_count": 2,
        }
        answer = generator.generate("研发部有哪些人？", intent, db_results, [])
        assert "张三" in answer
        assert "李四" in answer
        assert "employees 表" in answer

    def test_department_headcount_only(self, generator):
        intent = Intent(
            query_type=QueryType.DB_ONLY,
            department="研发部",
        )
        db_results = {
            "department_employees": [
                {"name": "张三", "department": "研发部"},
                {"name": "李四", "department": "研发部"},
            ],
            "department_count": 4,
        }
        answer = generator.generate("研发部现在有几个人？", intent, db_results, [])
        assert "4" in answer
        assert "共有" in answer
        assert "张三" not in answer


class TestKBSourceLabel:
    """知识库回答来源标注"""

    def test_kb_source_label(self, generator):
        intent = Intent(
            query_type=QueryType.KB_ONLY,
            kb_topics=["hr_policies.md"],
        )
        chunks = [
            make_chunk("考勤制度", "工作时间：9:00-18:00", "hr_policies.md"),
        ]
        answer = generator.generate("工作时间？", intent, {}, chunks)
        assert "考勤制度" in answer
        assert "hr_policies.md" in answer


class TestHybridFormat:
    """混合查询格式"""

    def test_promotion_format(self, generator):
        intent = Intent(
            query_type=QueryType.HYBRID,
            employee_name="王五",
            promotion=True,
            target_tables=["employees", "performance_reviews", "projects", "project_members"],
            kb_topics=["promotion_rules.md"],
        )
        db_results = {
            "employee": {
                "employee_id": "EMP-003",
                "name": "王五",
                "department": "产品部",
                "level": "P5",
                "hire_date": "2024-01-10",
                "status": "active",
            },
            "performance": [
                {"year": 2025, "quarter": 3, "kpi_score": 78, "grade": "B"},
                {"year": 2025, "quarter": 4, "kpi_score": 82, "grade": "B"},
            ],
            "avg_kpi": 80.0,
            "employee_projects": [
                {"name": "官网改版", "status": "on_hold", "role": "core"},
            ],
        }
        kb_results = [
            make_chunk("P5→P6", "入职满1年\n连续2季度KPI≥85\n主导或核心参与≥3个", "promotion_rules.md"),
        ]
        answer = generator.generate("王五符合晋升条件吗？", intent, db_results, kb_results)
        assert "王五" in answer
        assert "P5" in answer
        assert "P6" in answer
        assert "promotion_rules.md" in answer


class TestNoData:
    """无数据情况"""

    def test_no_data_response(self, generator):
        intent = Intent(query_type=QueryType.DB_ONLY)
        answer = generator.generate("测试问题", intent, {}, [])
        assert "未找到" in answer or "抱歉" in answer

    def test_no_kb_data(self, generator):
        intent = Intent(query_type=QueryType.KB_ONLY)
        answer = generator.generate("测试问题", intent, {}, [])
        assert "未找到" in answer or "抱歉" in answer