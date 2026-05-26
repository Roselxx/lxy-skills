"""数据库查询模块测试"""
import os
import sys
import tempfile
import sqlite3
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from qa_skill.database import Database, DatabaseError


@pytest.fixture
def test_db():
    """创建临时测试数据库"""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE employees (
            employee_id VARCHAR(20) PRIMARY KEY,
            name VARCHAR(50),
            department VARCHAR(50),
            level VARCHAR(20),
            hire_date DATE,
            email VARCHAR(100),
            status VARCHAR(20)
        );

        INSERT INTO employees VALUES
        ('EMP-001', '张三', '研发部', 'P6', '2023-06-15', 'zhangsan@company.com', 'active'),
        ('EMP-002', '李四', '研发部', 'P7', '2022-03-01', 'lisi@company.com', 'active'),
        ('EMP-009', '离职员工', '研发部', 'P5', '2022-01-01', 'left@company.com', 'resigned');
    """)
    conn.commit()
    conn.close()

    yield path
    os.unlink(path)


@pytest.fixture
def db(test_db):
    database = Database(test_db)
    database.connect()
    yield database
    database.close()


class TestDatabaseQuery:
    """数据库查询测试"""

    def test_connect_fail(self):
        db = Database("/nonexistent/path.db")
        with pytest.raises(DatabaseError, match="数据库文件不存在"):
            db.connect()

    def test_get_employee_by_name(self, db):
        emp = db.get_employee_by_name("张三")
        assert emp is not None
        assert emp["name"] == "张三"
        assert emp["email"] == "zhangsan@company.com"
        assert emp["level"] == "P6"

    def test_get_employee_not_found(self, db):
        emp = db.get_employee_by_name("不存在的员工")
        assert emp is None

    def test_get_employees_by_department(self, db):
        emps = db.get_employees_by_department("研发部")
        # 默认不包含离职员工
        names = [e["name"] for e in emps]
        assert "张三" in names
        assert "李四" in names
        assert "离职员工" not in names

    def test_get_employees_by_department_include_resigned(self, db):
        emps = db.get_employees_by_department("研发部", include_resigned=True)
        names = [e["name"] for e in emps]
        assert "离职员工" in names

    def test_employee_count_by_department(self, db):
        count = db.get_employee_count_by_department("研发部")
        assert count == 2  # 不含离职


class TestParameterizedQuery:
    """参数化查询安全性测试"""

    def test_no_sql_injection(self, test_db):
        db = Database(test_db)
        db.connect()
        # 尝试 SQL 注入：参数化查询会自动转义
        emp = db.get_employee_by_name("' OR 1=1 --")
        assert emp is None
        db.close()