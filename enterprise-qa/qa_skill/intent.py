"""意图识别模块 - 分析用户问题，判断查询类型和数据源"""
import re
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class QueryType(Enum):
    DB_ONLY = "db"           # 纯数据库查询
    KB_ONLY = "kb"           # 纯知识库查询
    HYBRID = "hybrid"        # 混合查询（DB + KB）
    UNKNOWN = "unknown"      # 无法识别


@dataclass
class Intent:
    """用户查询意图"""
    query_type: QueryType
    employee_name: Optional[str] = None     # 涉及员工姓名
    employee_id: Optional[str] = None       # 涉及员工ID
    department: Optional[str] = None        # 涉及部门
    projects: bool = False                  # 是否涉及项目
    attendance: bool = False                # 是否涉及考勤
    performance: bool = False               # 是否涉及绩效
    promotion: bool = False                 # 是否涉及晋升
    kb_topics: List[str] = None             # 知识库相关主题
    target_tables: List[str] = None         # 目标数据库表

    def __post_init__(self):
        if self.kb_topics is None:
            self.kb_topics = []
        if self.target_tables is None:
            self.target_tables = []


class IntentRecognizer:
    """基于规则的意图识别器"""

    # 员工姓名映射
    EMPLOYEE_NAMES = {
        "张三", "李四", "王五", "赵六", "钱七", "孙八", "周九", "吴十",
        "CEO", "ceo", "离职员工",
    }

    # 部门名称映射
    DEPARTMENT_NAMES = {
        "研发部", "产品部", "市场部", "管理层",
    }

    # 数据库查询关键字 → 对应表
    DB_KEYWORDS = {
        "email": ["employees"],
        "邮箱": ["employees"],
        "部门": ["employees"],
        "职级": ["employees"],
        "P4": ["employees"],
        "P5": ["employees"],
        "P6": ["employees"],
        "P7": ["employees"],
        "P8": ["employees"],
        "P9": ["employees"],
        "P10": ["employees"],
        "入职": ["employees"],
        "离职": ["employees"],
        "项目": ["projects", "project_members"],
        "参与": ["projects", "project_members"],
        "负责": ["projects"],
        "主导": ["projects", "project_members"],
        "在研": ["projects"],
        "进行中": ["projects"],
        "完成": ["projects"],
        "预算": ["projects"],
        "考勤": ["attendance"],
        "迟到": ["attendance"],
        "旷工": ["attendance"],
        "请假": ["attendance"],
        "绩效": ["performance_reviews"],
        "KPI": ["performance_reviews"],
        "kpi": ["performance_reviews"],
        "考核": ["performance_reviews"],
        "评级": ["performance_reviews"],
        "S级": ["performance_reviews"],
        "A级": ["performance_reviews"],
        "B级": ["performance_reviews"],
        "平均": ["performance_reviews"],
        "几个人": ["employees"],
        "人数": ["employees"],
        "多少人": ["employees"],
        "有多少": ["employees"],
        "几位": ["employees"],
        "成员": ["employees"],
    }

    # 部门人数类问题（含部门名但未必出现「部门」二字）
    DEPARTMENT_COUNT_KEYWORDS = (
        "几个人",
        "人数",
        "多少人",
        "有多少",
        "几位",
        "成员数",
        "员工数",
    )

    # 知识库查询关键字 → 对应文档
    KB_KEYWORDS = {
        "年假": ["hr_policies.md"],
        "请假": ["hr_policies.md"],
        "加班": ["hr_policies.md"],
        "调休": ["hr_policies.md"],
        "工作时间": ["hr_policies.md"],
        "弹性": ["hr_policies.md"],
        "考勤制度": ["hr_policies.md"],
        "打卡": ["hr_policies.md"],
        "迟到": ["hr_policies.md"],
        "扣款": ["hr_policies.md"],
        "病假": ["hr_policies.md"],
        "事假": ["hr_policies.md"],
        "婚假": ["hr_policies.md"],
        "产假": ["hr_policies.md"],
        "陪产假": ["hr_policies.md"],
        "丧假": ["hr_policies.md"],
        "晋升": ["promotion_rules.md"],
        "职级": ["promotion_rules.md"],
        "技术栈": ["tech_docs.md"],
        "代码规范": ["tech_docs.md"],
        "开发流程": ["tech_docs.md"],
        "Code Review": ["tech_docs.md"],
        "技术债": ["tech_docs.md"],
        "报销": ["finance_rules.md"],
        "差旅": ["finance_rules.md"],
        "招待": ["finance_rules.md"],
        "办公用品": ["finance_rules.md"],
        "培训": ["finance_rules.md"],
        "发票": ["finance_rules.md"],
        "酒店": ["finance_rules.md"],
        "机票": ["finance_rules.md"],
        "试用期": ["faq.md"],
        "五险一金": ["faq.md"],
        "工资": ["faq.md"],
        "远程": ["faq.md"],
        "宵夜": ["faq.md"],
        "停车": ["faq.md"],
        "会议室": ["faq.md"],
        "体检": ["faq.md"],
        "补充医疗": ["faq.md"],
        "期权": ["faq.md"],
        "大会": ["meeting_notes/2026-03-01-allhands.md"],
        "全员大会": ["meeting_notes/2026-03-01-allhands.md"],
        "技术同步": ["meeting_notes/2026-03-15-tech-sync.md"],
        "MCP": ["meeting_notes/2026-03-15-tech-sync.md"],
        "ReMe": ["meeting_notes/2026-03-15-tech-sync.md", "meeting_notes/2026-03-01-allhands.md"],
    }

    # 混合查询关键字（需要 DB + KB 联合查询）
    HYBRID_KEYWORDS = {
        "晋升条件", "是否符合晋升", "满足晋升", "晋升资格",
    }

    def recognize(self, question: str) -> Intent:
        """分析用户问题，识别意图

        Args:
            question: 用户自然语言问题

        Returns:
            Intent 对象
        """
        intent = Intent(query_type=QueryType.UNKNOWN)

        # 1. 提取员工姓名、员工ID和部门
        intent.employee_name = self._extract_employee_name(question)
        intent.employee_id = self._extract_employee_id(question)
        intent.department = self._extract_department(question)

        # 2. 识别涉及的数据表
        intent.target_tables = self._identify_tables(question)
        if intent.department and self._is_department_headcount(question):
            if "employees" not in intent.target_tables:
                intent.target_tables.append("employees")
        # 员工ID查询也指向 employees 表
        if intent.employee_id and "employees" not in intent.target_tables:
            intent.target_tables.append("employees")
        intent.attendance = "attendance" in intent.target_tables
        intent.performance = "performance_reviews" in intent.target_tables

        # 3. 识别知识库主题
        intent.kb_topics = self._identify_kb_topics(question)

        # 4. 判断是否为混合查询
        intent.promotion = self._check_hybrid(question)

        # 5. 判断项目相关
        intent.projects = "projects" in intent.target_tables

        # 6. 确定查询类型
        has_db = len(intent.target_tables) > 0
        has_kb = len(intent.kb_topics) > 0

        if intent.promotion:
            intent.query_type = QueryType.HYBRID
            # 晋升需要补充相关表
            if "promotion_rules.md" not in intent.kb_topics:
                intent.kb_topics.append("promotion_rules.md")
            for tbl in ["employees", "performance_reviews", "projects", "project_members"]:
                if tbl not in intent.target_tables:
                    intent.target_tables.append(tbl)
        elif has_db and has_kb:
            intent.query_type = QueryType.HYBRID
        elif has_db:
            intent.query_type = QueryType.DB_ONLY
        elif has_kb:
            intent.query_type = QueryType.KB_ONLY
        else:
            intent.query_type = QueryType.UNKNOWN

        return intent

    def _extract_employee_id(self, question: str) -> Optional[str]:
        """从问题中提取员工ID（如 EMP-001）"""
        import re
        match = re.search(r"EMP-\d+", question, re.IGNORECASE)
        if match:
            return match.group(0).upper()
        return None

    def _extract_employee_name(self, question: str) -> Optional[str]:
        """从问题中提取员工姓名"""
        for name in sorted(self.EMPLOYEE_NAMES, key=len, reverse=True):
            if name in question:
                return name
        return None

    def _extract_department(self, question: str) -> Optional[str]:
        """从问题中提取部门名"""
        for dept in sorted(self.DEPARTMENT_NAMES, key=len, reverse=True):
            if dept in question:
                return dept
        return None

    def _identify_tables(self, question: str) -> List[str]:
        """识别问题涉及的数据表"""
        tables = set()
        for keyword, tbls in self.DB_KEYWORDS.items():
            if keyword in question:
                tables.update(tbls)
        return sorted(tables)

    def _identify_kb_topics(self, question: str) -> List[str]:
        """识别知识库相关文档"""
        topics = set()
        for keyword, files in self.KB_KEYWORDS.items():
            if keyword in question:
                topics.update(files)
        return sorted(topics)

    def _check_hybrid(self, question: str) -> bool:
        """检查是否为混合查询"""
        for kw in self.HYBRID_KEYWORDS:
            if kw in question:
                return True
        return False

    def _is_department_headcount(self, question: str) -> bool:
        """是否为部门人数统计类问题"""
        return any(kw in question for kw in self.DEPARTMENT_COUNT_KEYWORDS)