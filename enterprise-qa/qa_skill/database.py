"""数据库查询模块 - SQLite 参数化查询，防 SQL 注入"""
import sqlite3
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """数据库操作异常"""


class Database:
    """SQLite 数据库查询封装，仅提供只读查询（参数化）"""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def connect(self) -> None:
        """建立数据库连接"""
        if not Path(self.db_path).exists():
            raise DatabaseError(
                f"数据库文件不存在: {self.db_path}。请先运行 init_db.sh 初始化数据库。"
            )
        try:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
            # 启用 WAL 模式以提高并发读性能
            self._conn.execute("PRAGMA journal_mode=WAL")
            logger.info("数据库连接成功: %s", self.db_path)
        except sqlite3.Error as e:
            raise DatabaseError(f"数据库连接失败: {e}")

    def close(self) -> None:
        """关闭数据库连接"""
        if self._conn:
            self._conn.close()
            self._conn = None

    @property
    def conn(self) -> sqlite3.Connection:
        """获取连接（自动连接）"""
        if self._conn is None:
            self.connect()
        return self._conn

    def query(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        """执行参数化查询，返回结果列表

        Args:
            sql: SQL 查询语句（使用 ? 占位符）
            params: 参数元组

        Returns:
            查询结果列表，每行为 dict
        """
        try:
            cursor = self.conn.execute(sql, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except sqlite3.Error as e:
            raise DatabaseError(f"查询执行失败: {e}")

    def query_one(self, sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
        """执行参数化查询，返回单行结果"""
        results = self.query(sql, params)
        return results[0] if results else None

    # ---- 预定义的安全查询方法 ----

    def get_employee_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """按姓名查询员工"""
        return self.query_one(
            "SELECT employee_id, name, department, level, hire_date, email, status "
            "FROM employees WHERE name = ?",
            (name,),
        )

    def get_employee_by_id(self, employee_id: str) -> Optional[Dict[str, Any]]:
        """按员工ID查询员工"""
        return self.query_one(
            "SELECT employee_id, name, department, level, hire_date, email, status "
            "FROM employees WHERE employee_id = ?",
            (employee_id,),
        )

    def get_employees_by_department(self, department: str, include_resigned: bool = False) -> List[Dict[str, Any]]:
        """按部门查询员工"""
        if include_resigned:
            return self.query(
                "SELECT employee_id, name, department, level, hire_date, email, status "
                "FROM employees WHERE department = ?",
                (department,),
            )
        return self.query(
            "SELECT employee_id, name, department, level, hire_date, email, status "
            "FROM employees WHERE department = ? AND status = 'active'",
            (department,),
        )

    def get_projects_by_department(self, department: str) -> List[Dict[str, Any]]:
        """查询某部门参与的项目（通过项目成员关联）"""
        return self.query(
            "SELECT DISTINCT p.project_id, p.name, p.status, p.start_date, p.end_date, p.budget, "
            "e.name as lead_name "
            "FROM projects p "
            "JOIN project_members pm ON p.project_id = pm.project_id "
            "JOIN employees e ON p.lead_id = e.employee_id "
            "JOIN employees mem ON pm.employee_id = mem.employee_id "
            "WHERE mem.department = ? AND p.status = 'active'",
            (department,),
        )

    def get_active_projects(self) -> List[Dict[str, Any]]:
        """获取所有进行中项目"""
        return self.query(
            "SELECT p.project_id, p.name, p.status, p.start_date, p.end_date, p.budget, "
            "e.name as lead_name "
            "FROM projects p "
            "JOIN employees e ON p.lead_id = e.employee_id "
            "WHERE p.status = 'active'",
        )

    def get_project_members(self, project_id: str) -> List[Dict[str, Any]]:
        """查询项目成员"""
        return self.query(
            "SELECT e.name, e.department, pm.role, pm.join_date "
            "FROM project_members pm "
            "JOIN employees e ON pm.employee_id = e.employee_id "
            "WHERE pm.project_id = ?",
            (project_id,),
        )

    def get_employee_projects(self, employee_name: str) -> List[Dict[str, Any]]:
        """查询某员工参与的项目"""
        return self.query(
            "SELECT p.project_id, p.name, p.status, pm.role, pm.join_date "
            "FROM project_members pm "
            "JOIN projects p ON pm.project_id = p.project_id "
            "JOIN employees e ON pm.employee_id = e.employee_id "
            "WHERE e.name = ?",
            (employee_name,),
        )

    def get_attendance_count(
        self, employee_name: str, status: str, year: int, month: int
    ) -> int:
        """查询某员工某月考勤次数"""
        result = self.query_one(
            "SELECT COUNT(*) as cnt FROM attendance a "
            "JOIN employees e ON a.employee_id = e.employee_id "
            "WHERE e.name = ? AND a.status = ? "
            "AND a.date >= ? AND a.date < ?",
            (
                employee_name,
                status,
                f"{year}-{month:02d}-01",
                f"{year}-{month + 1:02d}-01" if month < 12 else f"{year + 1}-01-01",
            ),
        )
        return result["cnt"] if result else 0

    def get_performance_reviews(
        self, employee_name: str, year: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """查询员工绩效记录"""
        if year:
            return self.query(
                "SELECT pr.year, pr.quarter, pr.kpi_score, pr.grade "
                "FROM performance_reviews pr "
                "JOIN employees e ON pr.employee_id = e.employee_id "
                "WHERE e.name = ? AND pr.year = ? "
                "ORDER BY pr.quarter",
                (employee_name, year),
            )
        return self.query(
            "SELECT pr.year, pr.quarter, pr.kpi_score, pr.grade "
            "FROM performance_reviews pr "
            "JOIN employees e ON pr.employee_id = e.employee_id "
            "WHERE e.name = ? "
            "ORDER BY pr.year, pr.quarter",
            (employee_name,),
        )

    def get_avg_kpi(self, employee_name: str) -> Optional[float]:
        """获取员工平均 KPI"""
        result = self.query_one(
            "SELECT AVG(pr.kpi_score) as avg_kpi "
            "FROM performance_reviews pr "
            "JOIN employees e ON pr.employee_id = e.employee_id "
            "WHERE e.name = ?",
            (employee_name,),
        )
        return result["avg_kpi"] if result else None

    def get_employee_count_by_department(self, department: str) -> int:
        """获取某部门在职员工数"""
        result = self.query_one(
            "SELECT COUNT(*) as cnt FROM employees "
            "WHERE department = ? AND status = 'active'",
            (department,),
        )
        return result["cnt"] if result else 0

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()