"""Skill 主入口 - 串联意图识别、数据查询、知识检索、回答生成的完整流程"""
import logging
from typing import Any, Dict, List, Optional

from .config import Config, load_config
from .database import Database, DatabaseError
from .knowledge_base import KnowledgeBase, KnowledgeBaseError
from .intent import IntentRecognizer, QueryType
from .answer import AnswerGenerator

logger = logging.getLogger(__name__)


class EnterpriseQA:
    """企业智能问答助手 Skill"""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or load_config()
        self.db: Optional[Database] = None
        self.kb: Optional[KnowledgeBase] = None
        self.intent_recognizer = IntentRecognizer()
        self.answer_generator = AnswerGenerator()

        # 配置日志
        self._setup_logging()

    def _setup_logging(self):
        """配置日志输出"""
        level = getattr(logging, self.config.logging.level.upper(), logging.INFO)
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )

    @staticmethod
    def _is_sql_injection(text: str) -> bool:
        """检测潜在的 SQL 注入尝试"""
        import re
        # 常见 SQL 注入模式
        patterns = [
            r"(?i)\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|ALTER|CREATE|EXEC)\b",
            r"(?i)('|\")\s*(OR|AND)\s*('|\")?\d",  # '1'='1 或 ' OR 1=1
            r"(?i)\bOR\b\s+\d+\s*=\s*\d+",  # OR 1=1
            r";\s*(DROP|DELETE|UPDATE|INSERT)",  # 分号后跟危险操作
            r"--\s*$",  # SQL 注释结尾
            r"/\*.*\*/",  # 块注释
        ]
        for pattern in patterns:
            if re.search(pattern, text):
                return True
        return False

    def initialize(self) -> str:
        """初始化数据源连接

        Returns:
            初始化结果消息
        """
        messages = []

        # 初始化数据库
        try:
            self.db = Database(self.config.db_path)
            self.db.connect()
            messages.append(f"数据库连接成功: {self.config.db_path}")
        except (DatabaseError, Exception) as e:
            messages.append(f"数据库初始化失败: {e}")
            # 数据库失败不阻断整体初始化，仅记录

        # 初始化知识库
        try:
            self.kb = KnowledgeBase(self.config.kb_path)
            self.kb.load()
            messages.append(f"知识库加载成功: {self.config.kb_path}")
        except (KnowledgeBaseError, Exception) as e:
            messages.append(f"知识库初始化失败: {e}")
            # 知识库失败不阻断整体初始化

        return "\n".join(messages)

    def ask(self, question: str) -> str:
        """回答用户问题

        Args:
            question: 用户自然语言问题

        Returns:
            带来源标注的回答
        """
        if not question.strip():
            return "请输入您的问题。"

        # 安全检查：拦截潜在的 SQL 注入
        if self._is_sql_injection(question):
            logger.warning("检测到潜在的 SQL 注入尝试: %s", question[:100])
            return "抱歉，您的问题包含不安全的字符组合，已被系统拦截。请使用自然语言提问。"

        # 1. 意图识别
        intent = self.intent_recognizer.recognize(question)
        logger.info(
            "意图识别: type=%s, employee=%s, department=%s, tables=%s, kb=%s",
            intent.query_type.value,
            intent.employee_name,
            intent.department,
            intent.target_tables,
            intent.kb_topics,
        )

        if intent.query_type == QueryType.UNKNOWN:
            return (
                "抱歉，我不太确定您想问哪方面的内容。您可以尝试问我：\n"
                "- 制度查询：如「年假怎么算？」「迟到几次扣钱？」「加班怎么补偿？」\n"
                "- 员工信息：如「张三的邮箱是多少？」「研发部有多少人？」「查一下 EMP-001」\n"
                "- 绩效项目：如「张三的绩效如何？」「张三参与了哪些项目？」\n"
                "- 晋升评估：如「张三符合晋升条件吗？」"
            )

        # 2. 数据库查询
        db_results = {}
        if intent.query_type in (QueryType.DB_ONLY, QueryType.HYBRID):
            try:
                if self.db is None:
                    self.db = Database(self.config.db_path)
                    self.db.connect()
                db_results = self._execute_db_queries(intent)
            except DatabaseError as e:
                logger.warning("数据库查询异常: %s", e)
                # 如果混合查询中 DB 失败，继续用 KB 结果
            except Exception as e:
                logger.warning("数据库查询异常: %s", e)

        # 3. 知识库检索
        kb_results = []
        if intent.query_type in (QueryType.KB_ONLY, QueryType.HYBRID):
            try:
                if self.kb is None:
                    self.kb = KnowledgeBase(self.config.kb_path)
                    self.kb.load()
                kb_results = self._execute_kb_search(question, intent)
            except (KnowledgeBaseError, Exception) as e:
                logger.warning("知识库检索异常: %s", e)
                # 如果混合查询中 KB 失败，继续用 DB 结果

        # 4. 生成回答
        return self.answer_generator.generate(question, intent, db_results, kb_results)

    def _execute_db_queries(self, intent) -> Dict[str, Any]:
        """根据意图执行数据库查询"""
        results = {}

        # 员工ID查询
        if intent.employee_id and "employees" in intent.target_tables:
            emp = self.db.get_employee_by_id(intent.employee_id)
            if emp:
                results["employee"] = emp
            else:
                results["employee_not_found"] = True

        # 员工姓名查询
        if intent.employee_name and "employees" in intent.target_tables:
            emp = self.db.get_employee_by_name(intent.employee_name)
            if emp:
                results["employee"] = emp
            elif not results.get("employee"):
                results["employee_not_found"] = True

        # 部门员工查询
        if intent.department and "employees" in intent.target_tables:
            results["department_employees"] = self.db.get_employees_by_department(
                intent.department
            )
            results["department_count"] = self.db.get_employee_count_by_department(
                intent.department
            )

        # 部门项目查询
        if intent.department and intent.projects:
            results["department_projects"] = self.db.get_projects_by_department(
                intent.department
            )

        # 考勤查询
        if intent.attendance and intent.employee_name:
            # 默认查 2026 年 2 月
            results["attendance_late"] = self.db.get_attendance_count(
                intent.employee_name, "late", 2026, 2
            )

        # 绩效查询
        if intent.performance and intent.employee_name:
            results["performance"] = self.db.get_performance_reviews(intent.employee_name)
            results["avg_kpi"] = self.db.get_avg_kpi(intent.employee_name)

        # 员工项目查询
        if intent.employee_name and intent.projects:
            results["employee_projects"] = self.db.get_employee_projects(intent.employee_name)

        return results

    def _execute_kb_search(self, question: str, intent) -> List:
        """根据意图执行知识库检索"""
        all_results = []
        if intent.kb_topics:
            # 在指定文档中搜索
            for doc in intent.kb_topics:
                chunks = self.kb.search_by_file(question, doc)
                all_results.extend(chunks)
        else:
            # 全局搜索
            all_results = self.kb.search(question)

        # 去重
        seen = set()
        unique = []
        for chunk in all_results:
            key = (chunk.file_name, chunk.section, chunk.content[:100])
            if key not in seen:
                seen.add(key)
                unique.append(chunk)

        # 相关度过滤：如果问题中有具体的实体关键词（非通用停用词），
        # 则要求结果中至少有一条包含该关键词
        filtered = self._filter_kb_results_by_relevance(question, unique)

        return filtered[:5]

    @staticmethod
    def _filter_kb_results_by_relevance(question: str, results: List) -> List:
        """过滤知识库结果：如果问题中有具体实体词，要求结果中包含该词"""
        from .knowledge_base import KnowledgeBase

        keywords = KnowledgeBase._extract_keywords(question)
        if not keywords:
            return results

        # 检查是否有具体的实体关键词（长度 >= 3 且不是常见通用词，
        # 且必须原文中存在，不是停用词移除后拼接出来的）
        generic_words = {"报销", "请假", "年假", "加班", "调休", "迟到", "扣款",
                         "晋升", "职级", "考勤", "绩效", "项目", "预算", "发票"}
        entity_keywords = [kw for kw in keywords
                           if len(kw) >= 3
                           and kw not in generic_words
                           and kw in question]

        if not entity_keywords:
            # 没有具体实体词，返回全部结果
            return results

        # 要求结果中至少有一个片段包含某个实体关键词
        relevant = []
        for chunk in results:
            combined = chunk.section + " " + chunk.content
            for ekw in entity_keywords:
                if ekw.lower() in combined.lower():
                    relevant.append(chunk)
                    break

        # 如果没有匹配的结果，返回空（不编造）
        return relevant

    def close(self):
        """关闭资源"""
        if self.db:
            self.db.close()
            self.db = None
        self.kb = None


def main():
    """命令行入口"""
    import sys

    # 初始化
    qa = EnterpriseQA()
    print("=" * 50)
    print("  企业智能问答助手")
    print("=" * 50)

    try:
        init_msg = qa.initialize()
        print(init_msg)
    except Exception as e:
        print(f"初始化失败: {e}")
        print("请确保：")
        print("  1. 数据库已初始化（运行 init_db.sh）")
        print("  2. 知识库文件存在于 knowledge/ 目录下")
        print("  3. config.yaml 配置正确")
        sys.exit(1)

    print("\n输入问题获取回答，输入 'quit' 或 'exit' 退出。\n")

    try:
        while True:
            question = input("> ").strip()
            if question.lower() in ("quit", "exit", "q"):
                print("再见！")
                break
            if not question:
                continue

            print()
            answer = qa.ask(question)
            print(answer)
            print()
    except (KeyboardInterrupt, EOFError):
        print("\n再见！")
    finally:
        qa.close()


if __name__ == "__main__":
    main()