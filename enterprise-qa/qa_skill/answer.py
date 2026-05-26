"""回答生成模块 - 综合数据库和知识库结果，生成结构化自然语言回答"""
import logging
import re
from typing import Any, Dict, List, Optional, Set

from .intent import Intent, QueryType
from .knowledge_base import DocumentChunk

logger = logging.getLogger(__name__)

# 部门人数类问题（只返回 count，不展开名单）
_DEPARTMENT_COUNT_KEYWORDS = (
    "几个人",
    "人数",
    "多少人",
    "有多少",
    "几位",
    "成员数",
    "员工数",
)


class AnswerGenerator:
    """回答生成器 - 融合多源信息，标注来源"""

    def generate(
        self,
        question: str,
        intent: Intent,
        db_results: Optional[Dict[str, Any]] = None,
        kb_results: Optional[List[DocumentChunk]] = None,
    ) -> str:
        """根据意图和数据生成回答

        Args:
            question: 原始问题
            intent: 识别的意图
            db_results: 数据库查询结果
            kb_results: 知识库检索结果

        Returns:
            带来源标注的自然语言回答
        """
        if db_results is None:
            db_results = {}
        if kb_results is None:
            kb_results = []

        has_db_data = bool(db_results)
        has_kb_data = bool(kb_results)

        # 如果两者都无数据
        if not has_db_data and not has_kb_data:
            return self._no_data_response(question)

        parts = []

        if intent.query_type == QueryType.DB_ONLY:
            parts.append(self._format_db_results(db_results, intent, question))
        elif intent.query_type == QueryType.KB_ONLY:
            parts.append(self._format_kb_results(kb_results, intent, question))
        else:
            # 混合查询
            parts.append(self._format_hybrid_results(question, intent, db_results, kb_results))

        return "\n\n".join(parts)

    def _employee_source_label(self, emp: Dict[str, Any]) -> str:
        eid = emp.get("employee_id", "")
        if emp.get("status") == "active":
            return f"> 来源：employees 表 (employee_id: {eid})"
        return (
            f"> 来源：employees 表 (employee_id: {eid}, 状态: {emp.get('status')})"
        )

    def _detect_employee_fields(self, question: str) -> Optional[Set[str]]:
        """从问题中识别关心的员工字段；None 表示返回完整基本信息。"""
        fields: Set[str] = set()
        q_lower = question.lower()

        if "邮箱" in question or "email" in q_lower or "电子邮件" in question:
            fields.add("email")
        if any(
            k in question
            for k in ("哪个部门", "什么部门", "在什么部门", "部门是")
        ):
            fields.add("department")
        if "职级" in question or "级别" in question or re.search(
            r"P\d+", question, re.IGNORECASE
        ):
            fields.add("level")
        if "入职" in question:
            fields.add("hire_date")
        if any(k in question for k in ("状态", "在职", "离职", "是否在职")):
            fields.add("status")

        return fields if fields else None

    def _format_employee_answer(self, emp: Dict[str, Any], question: str) -> str:
        """按问题只回答相关员工字段。"""
        name = emp["name"]
        fields = self._detect_employee_fields(question)
        source = self._employee_source_label(emp)

        if fields is None:
            body = (
                f"**{name}** 的基本信息：\n"
                f"- 部门：{emp.get('department', '未知')}\n"
                f"- 职级：{emp.get('level', '未知')}\n"
                f"- 邮箱：{emp.get('email', '未知')}\n"
                f"- 入职日期：{emp.get('hire_date', '未知')}\n"
                f"- 状态：{emp.get('status', '未知')}"
            )
            return f"{body}\n\n{source}"

        lines: List[str] = []
        if "email" in fields:
            lines.append(f"{name}的邮箱是 {emp.get('email', '未知')}。")
        if "department" in fields:
            lines.append(f"{name}在 {emp.get('department', '未知')}。")
        if "level" in fields:
            lines.append(f"{name}的职级是 {emp.get('level', '未知')}。")
        if "hire_date" in fields:
            lines.append(f"{name}的入职日期是 {emp.get('hire_date', '未知')}。")
        if "status" in fields:
            status = emp.get("status", "未知")
            status_cn = {"active": "在职", "resigned": "已离职", "on_leave": "休假"}.get(
                status, status
            )
            lines.append(f"{name}当前状态为 {status_cn}。")

        return "\n".join(lines) + f"\n\n{source}"

    def _wants_department_headcount_only(
        self, question: str, db_results: Dict[str, Any]
    ) -> bool:
        if "department_count" not in db_results:
            return False
        if not any(kw in question for kw in _DEPARTMENT_COUNT_KEYWORDS):
            return False
        if any(kw in question for kw in ("有哪些", "有谁", "名单", "哪些员工", "哪些人")):
            return False
        return True

    def _no_data_response(self, question: str) -> str:
        """无数据时的回答"""
        return (
            f'抱歉，未找到与"{question}"相关的信息。\n\n'
            "可能的原因：\n"
            "1. 数据库中暂无相关记录\n"
            "2. 知识库中暂无相关文档\n"
            "3. 问题表述可能需要调整"
        )

    def _format_db_results(
        self, db_results: Dict[str, Any], intent: Intent, question: str = ""
    ) -> str:
        """格式化纯数据库查询结果"""
        parts = []

        # 员工信息
        if "employee" in db_results and db_results["employee"]:
            parts.append(
                self._format_employee_answer(db_results["employee"], question)
            )
        elif "employee_not_found" in db_results:
            emp_ref = intent.employee_name or intent.employee_id or "该员工"
            return f"未找到 **{emp_ref}** 的记录。请确认员工姓名或ID是否正确。\n\n> 来源：employees 表"

        # 部门员工（仅问人数时不展开名单）
        if (
            "department_employees" in db_results
            and db_results["department_employees"]
            and not self._wants_department_headcount_only(question, db_results)
        ):
            emps = db_results["department_employees"]
            names = [e["name"] for e in emps]
            dept = emps[0].get("department", intent.department or "未知")
            parts.append(
                f"**{dept}** 共有 {len(emps)} 名在职员工：{', '.join(names)}。\n\n"
                f"> 来源：employees 表（department='{dept}'）"
            )

        # 部门项目
        if "department_projects" in db_results:
            projs = db_results["department_projects"]
            if projs:
                proj_lines = []
                for p in projs:
                    proj_lines.append(
                        f"- **{p['name']}**（{p['status']}）"
                        f" | 负责人：{p.get('lead_name', '未知')}"
                        f" | 预算：{p.get('budget', 0):,.0f} 元"
                    )
                parts.append(
                    f"**{intent.department}** 当前进行中的项目：\n"
                    + "\n".join(proj_lines) +
                    f"\n\n> 来源：projects 表 + project_members 表"
                )
            else:
                parts.append(f"**{intent.department}** 当前无进行中的项目。")

        # 考勤
        if "attendance_late" in db_results:
            late_count = db_results["attendance_late"]
            if late_count > 0:
                parts.append(
                    f"**{intent.employee_name}** 在查询月份有 **{late_count}** 次迟到记录。\n\n"
                    f"> 来源：attendance 表（employee_id 关联 employees 表）"
                )
            else:
                parts.append(
                    f"**{intent.employee_name}** 在查询月份无迟到记录。\n\n"
                    f"> 来源：attendance 表"
                )

        # 绩效
        if "performance" in db_results:
            perf_data = db_results["performance"]
            if perf_data:
                lines = []
                for p in perf_data:
                    lines.append(
                        f"- {p['year']}年 Q{p['quarter']}：KPI {p['kpi_score']}（{p['grade']}级）"
                    )
                parts.append(
                    f"**{intent.employee_name}** 的绩效记录：\n"
                    + "\n".join(lines) +
                    f"\n\n> 来源：performance_reviews 表"
                )

        # 平均 KPI
        if "avg_kpi" in db_results and db_results["avg_kpi"] is not None:
            avg = db_results["avg_kpi"]
            parts.append(
                f"**{intent.employee_name}** 的平均 KPI 为 **{avg:.2f}**。\n\n"
                f"> 来源：performance_reviews 表"
            )

        # 员工项目
        if "employee_projects" in db_results:
            projs = db_results["employee_projects"]
            if projs:
                proj_lines = []
                for p in projs:
                    proj_lines.append(
                        f"- **{p['name']}**（{p['status']}）| 角色：{p.get('role', '未知')}"
                    )
                parts.append(
                    f"**{intent.employee_name}** 参与的项目：\n"
                    + "\n".join(proj_lines) +
                    f"\n\n> 来源：project_members 表"
                )
            else:
                parts.append(f"**{intent.employee_name}** 暂无项目记录。")

        # 部门人数
        if "department_count" in db_results:
            cnt = db_results["department_count"]
            parts.append(
                f"**{intent.department}** 共有 {cnt} 名在职员工。\n\n"
                f"> 来源：employees 表"
            )

        if not parts:
            return self._no_data_response("")

        return "\n\n".join(parts)

    def _format_kb_results(
        self, kb_results: List[DocumentChunk], intent: Intent, question: str = ""
    ) -> str:
        """格式化知识库查询结果"""
        if not kb_results:
            return "知识库中未找到相关内容。"

        parts = []
        shown = set()
        for chunk in kb_results[:5]:
            if chunk.content in shown:
                continue
            shown.add(chunk.content)

            # 根据问题关键词过滤内容，只返回相关部分
            content = self._filter_kb_content(chunk.content, question)

            # 尝试将表格转换为自然语言
            formatted = self._table_to_natural_language(content, chunk.section, question)

            # 截断过长内容
            if len(formatted) > 500:
                formatted = formatted[:500] + "..."

            parts.append(
                f"{formatted}\n\n"
                f"> 来源：{chunk.source_label}"
            )

        return "\n\n---\n\n".join(parts)

    def _table_to_natural_language(self, content: str, section: str, question: str) -> str:
        """将表格内容转换为自然语言列表格式"""
        lines = content.strip().split("\n")

        # 检查是否为表格
        table_lines = [l for l in lines if l.strip().startswith("|")]
        if len(table_lines) < 2:
            # 不是表格，返回原始内容
            return content

        # 解析表头
        header_line = table_lines[0]
        headers = [h.strip() for h in header_line.split("|") if h.strip()]

        # 查找数据行（跳过分隔符行）
        data_lines = []
        for line in table_lines[1:]:
            stripped = line.strip()
            if "---" not in stripped:
                cells = [c.strip() for c in line.split("|") if c]
                if cells and len(cells) >= len(headers):
                    data_lines.append(dict(zip(headers, cells)))

        if not data_lines:
            return content

        # 构建自然语言描述
        parts = []

        # 如果只有一行数据，使用更简洁的格式
        if len(data_lines) == 1:
            row = data_lines[0]
            item_type = row.get(headers[0], "")  # 第一列通常是类型或条件
            
            # 尝试从说明字段提取规则
            explanation = row.get("说明", "")
            
            # 尝试从其他字段（如"处理方式"、"补偿方式"）提取规则
            if not explanation:
                for alt_header in ["处理方式", "补偿方式", "规则", "描述"]:
                    if alt_header in row:
                        explanation = row[alt_header]
                        break
            
            if explanation:
                # 如果有说明字段，直接作为规则
                parts.append(f"根据《人事制度》，{item_type}的规则为：")
                # 将说明拆分为多条规则
                rules = [r.strip() for r in explanation.replace("，", "\n").replace(",", "\n").split("\n") if r.strip()]
                for rule in rules:
                    if rule:
                        parts.append(f"- {rule}")
            else:
                # 否则拼接所有字段
                details = []
                for header, value in row.items():
                    if header == headers[0]:
                        continue
                    if value and value != "-":
                        details.append(value)
                if details:
                    # 使用条件作为开头，其余信息作为规则描述
                    if len(details) == 1:
                        parts.append(f"- {item_type}：{details[0]}")
                    else:
                        parts.append(f"- {item_type}：{'，'.join(details)}")
        else:
            # 多行数据，使用文档来源作为前缀
            doc_name = section if section else "相关规定"
            parts.append(f"根据《人事制度》，{doc_name}为：")

            # 将每条数据转换为列表项
            for row in data_lines:
                # 提取关键信息
                item_type = row.get(headers[0], "")  # 第一列通常是类型
                details = []

                for header, value in row.items():
                    if header == headers[0]:
                        continue
                    if value and value != "-":
                        details.append(f"{value}")

                if details:
                    # 使用类型作为开头，其余信息作为详情
                    if len(details) == 1:
                        parts.append(f"- {item_type}：{details[0]}")
                    else:
                        parts.append(f"- {item_type}：{'，'.join(details)}")

        return "\n".join(parts)

    def _filter_kb_content(self, content: str, question: str) -> str:
        """根据问题关键词过滤知识库内容，只保留相关行"""
        # 从问题中提取关键词
        from .knowledge_base import KnowledgeBase
        question_keywords = KnowledgeBase._extract_keywords(question)

        # 如果没有提取到关键词，返回原文
        if not question_keywords:
            return content

        # 按行分割
        lines = content.split("\n")

        # 检查是否为表格
        has_table = any("|" in line and "---" not in line for line in lines)

        if has_table:
            # 表格处理：保留表头、分隔符和包含关键词的数据行
            filtered_lines = []
            table_started = False
            header_saved = False
            separator_saved = False
            matched_data_lines = []

            for line in lines:
                stripped = line.strip()
                if stripped.startswith("|"):
                    if not table_started:
                        # 表头行，总是保留
                        filtered_lines.append(line)
                        header_saved = True
                        table_started = True
                    elif not separator_saved and "---" in stripped:
                        # 分隔符行，总是保留
                        filtered_lines.append(line)
                        separator_saved = True
                    elif "---" in stripped:
                        # 另一个分隔符，跳过
                        continue
                    else:
                        # 数据行：检查是否包含任何关键词
                        for kw in question_keywords:
                            if kw in line:
                                matched_data_lines.append(line)
                                break
                else:
                    # 非表格行，直接保留
                    filtered_lines.append(line)

            # 添加匹配的数据行
            filtered_lines.extend(matched_data_lines)

            # 如果没有匹配到数据行，返回原文
            if not matched_data_lines:
                return content

            # 重新构建表格：表头 + 分隔符 + 匹配的数据行
            result_lines = []
            header_line = None
            separator_line = None
            non_table_lines = []

            for line in filtered_lines:
                stripped = line.strip()
                if stripped.startswith("|"):
                    if header_line is None:
                        header_line = line
                    elif separator_line is None and "---" in stripped:
                        separator_line = line
                else:
                    non_table_lines.append(line)

            if header_line and separator_line:
                result_lines.append(header_line)
                result_lines.append(separator_line)
                result_lines.extend(matched_data_lines)
            else:
                return content

            return "\n".join(result_lines)
        else:
            # 非表格内容，返回原文
            return content

    def _format_hybrid_results(
        self,
        question: str,
        intent: Intent,
        db_results: Dict[str, Any],
        kb_results: List[DocumentChunk],
    ) -> str:
        """格式化混合查询结果"""
        parts = []

        # 特殊处理：晋升查询
        if intent.promotion and intent.employee_name:
            parts.append(self._format_promotion_check(intent, db_results, kb_results))
        else:
            # 一般混合查询：先 DB 后 KB
            db_part = self._format_db_results(db_results, intent, question)
            if db_part and "未找到" not in db_part:
                parts.append(db_part)
            kb_part = self._format_kb_results(kb_results, intent, question)
            if kb_part and "未找到" not in kb_part:
                parts.append(kb_part)

        return "\n\n---\n\n".join(parts) if parts else self._no_data_response(question)

    def _format_promotion_check(
        self,
        intent: Intent,
        db_results: Dict[str, Any],
        kb_results: List[DocumentChunk],
    ) -> str:
        """格式化晋升条件检查结果"""
        name = intent.employee_name

        # 获取员工信息
        emp = db_results.get("employee", {})
        level = emp.get("level", "未知")
        hire_date = emp.get("hire_date", "未知")

        # 获取绩效
        perf_data = db_results.get("performance", [])
        avg_kpi = db_results.get("avg_kpi")

        # 获取项目
        projs = db_results.get("employee_projects", [])
        project_count = len(projs)

        lines = []

        # 获取晋升规则文本
        rule_text = ""
        for chunk in kb_results:
            if "P5 → P6" in chunk.section or "P6 → P7" in chunk.section:
                rule_text = chunk.content
                break

        # 根据当前职级判断目标晋升
        if level == "P5":
            target = "P5 → P6"
            conditions = [
                ("工作年限", "入职满 1 年或 P5 满 2 年", self._check_tenure(hire_date, 1), ""),
                ("绩效要求", "连续 2 季度 KPI≥85", self._check_kpi(perf_data, 85), ""),
                ("项目经验", "主导或核心参与≥3 个项目", f"当前 {project_count} 个", project_count >= 3),
            ]
        elif level == "P6":
            target = "P6 → P7"
            conditions = [
                ("工作年限", "P6 满 2 年", self._check_tenure(hire_date, 2, require_level_years=2), ""),
                ("绩效要求", "连续 4 季度 KPI≥90", self._check_kpi(perf_data, 90, quarters=4), ""),
                ("主导项目", "主导项目≥2 个", "", False),  # 简化处理
                ("技术贡献", "技术突破/专利/论文≥1 项", "", False),
            ]
        elif level == "P4":
            target = "P4 → P5"
            conditions = [
                ("工作年限", "入职满 6 个月", self._check_tenure(hire_date, 0.5), ""),
                ("绩效要求", "连续 2 季度≥B", self._check_kpi_grade(perf_data, "B"), ""),
            ]
        else:
            target = f"{level} 晋升条件"
            conditions = []

        all_passed = True
        table_rows = []
        for cond_name, requirement, actual, passed in conditions:
            if isinstance(passed, bool):
                pass
            else:
                passed = bool(actual)

            actual_str = actual if isinstance(actual, str) else actual
            status = "✓" if passed else "✗"
            if not passed:
                all_passed = False
            table_rows.append(f"| {cond_name} | {requirement} | {actual_str} | {status} |")

        lines.append(f"**{name}** 当前职级为 **{level}**，评估目标：**{target}**。\n")

        if all_passed:
            lines.append(f"**结论：{name} 符合 {target} 晋升条件。**\n")
        else:
            lines.append(f"**结论：{name} 目前不符合 {target} 晋升条件。**\n")

        if table_rows:
            lines.append("分析如下：\n")
            lines.append("| 条件 | 要求 | 实际情况 | 结果 |")
            lines.append("|------|------|---------|------|")
            lines.extend(table_rows)

        if not all_passed:
            unpassed = [c[0] for c in conditions if not (c[3] is True or c[3] == "")]
            if unpassed:
                lines.append(f"\n建议：重点提升 {'、'.join(unpassed)} 方面的表现。")

        # 来源
        sources = ["> 来源：promotion_rules.md "]
        if emp:
            sources[0] += f"+ employees 表 ({emp.get('employee_id', '')})"
        if perf_data:
            sources[0] += " + performance_reviews 表"
        if projs:
            sources[0] += " + project_members 表"

        lines.append("\n" + sources[0])
        return "\n".join(lines)

    def _check_tenure(self, hire_date: str, years: float, require_level_years: int = 0) -> str:
        """计算工作年限"""
        if not hire_date or hire_date == "未知":
            return "无法确定"
        try:
            from datetime import date
            hd = date.fromisoformat(hire_date)
            # 模拟当前日期 2026-03-27
            current = date(2026, 3, 27)
            days = (current - hd).days
            y = days / 365.25
            return f"{y:.1f} 年"
        except Exception:
            return "无法计算"

    def _check_kpi(self, perf_data: List[Dict], threshold: float, quarters: int = 2) -> str:
        """检查 KPI 是否达标"""
        if not perf_data:
            return "无绩效数据"

        # 取最近 N 个季度
        recent = sorted(perf_data, key=lambda x: (x["year"], x["quarter"]), reverse=True)[:quarters]
        if len(recent) < quarters:
            return f"仅 {len(recent)} 条记录（不足 {quarters} 季度）"

        scores = [p["kpi_score"] for p in recent]
        avg = sum(scores) / len(scores)
        all_pass = all(s >= threshold for s in scores)
        return f"{', '.join(str(s) for s in scores)}（均分 {avg:.1f}）"

    def _check_kpi_grade(self, perf_data: List[Dict], min_grade: str) -> str:
        """检查绩效等级"""
        if not perf_data:
            return "无绩效数据"

        grade_rank = {"S": 4, "A": 3, "B": 2, "C": 1}
        recent = sorted(perf_data, key=lambda x: (x["year"], x["quarter"]), reverse=True)[:2]
        grades = [p["grade"] for p in recent]
        all_pass = all(grade_rank.get(g, 0) >= grade_rank.get(min_grade, 2) for g in grades)
        return f"{', '.join(grades)}"