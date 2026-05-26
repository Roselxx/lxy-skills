# 企业智能问答助手

基于规则的企业智能问答 Skill，支持**数据库查询**（员工、考勤、绩效、项目）和**知识库检索**（人事/财务/晋升制度等）的智能问答。

## 功能概览

| 查询类型 | 示例问题 | 数据源 |
|---------|---------|--------|
| 员工信息 | 张三的邮箱是多少？| employees 表 |
| 员工ID | 查一下 EMP-001 | employees 表 |
| 部门人数 | 研发部有多少人？| employees 表 |
| 制度查询 | 年假怎么算？| 知识库 |
| 考勤扣款 | 迟到几次扣钱？| 知识库 |
| 绩效项目 | 张三的绩效如何？| 数据库 |
| 晋升评估 | 张三符合晋升条件吗？| 数据库 + 知识库 |

---

## 安装方式

### 1. 环境要求

- Python 3.8+
- SQLite（Python 自带）

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 初始化数据库

```bash
python init_db.py
```

### 4. 验证安装

```bash
python qa_skill/main.py
# 或
python .cursor/skills/enterprise-qa/scripts/ask.py "年假怎么算？"
```

---

## Skill 使用说明

### 触发词

直接向 Skill 提问即可，系统会自动识别意图：

- **员工姓名**：张三、李四、王五等
- **员工ID**：EMP-001 格式
- **部门名称**：研发部、产品部、市场部、管理层
- **制度关键词**：年假、请假、加班、迟到、报销、晋升等

### 命令行调用

```bash
# 单次查询
python .cursor/skills/enterprise-qa/scripts/ask.py "张三的邮箱是多少？"

# 交互式问答
python qa_skill/main.py
```

### 支持的问题类型

**制度查询**：年假怎么算？迟到几次扣钱？加班怎么补偿？

**员工信息**：张三的邮箱是多少？研发部有多少人？查一下 EMP-001

**绩效项目**：张三的绩效如何？张三参与了哪些项目？

**晋升评估**：张三符合晋升条件吗？

---

## 测试用例运行方式

### 运行全部测试

```bash
python -m pytest tests/ -v
```

### 运行单个测试模块

```bash
# 意图识别测试
python -m pytest tests/test_intent.py -v

# 知识库检索测试
python -m pytest tests/test_knowledge_base.py -v

# 数据库查询测试
python -m pytest tests/test_database.py -v

# 回答生成测试
python -m pytest tests/test_answer.py -v

# 配置测试
python -m pytest tests/test_config.py -v
```

### 运行测试并生成覆盖率报告

```bash
python -m pytest tests/ -v --cov=qa_skill --cov-report=html
# 报告生成在 htmlcov/ 目录
```

### 快速验证（手动测试）

```bash
# 员工查询
python .cursor/skills/enterprise-qa/scripts/ask.py "张三的邮箱是多少？"

# 制度查询
python .cursor/skills/enterprise-qa/scripts/ask.py "年假怎么算？"

# 考勤查询
python .cursor/skills/enterprise-qa/scripts/ask.py "迟到几次扣钱？"

# 部门人数
python .cursor/skills/enterprise-qa/scripts/ask.py "研发部有多少人？"

# 晋升评估
python .cursor/skills/enterprise-qa/scripts/ask.py "张三符合晋升条件吗？"

# 员工ID查询（不存在）
python .cursor/skills/enterprise-qa/scripts/ask.py "查一下 EMP-999"

# SQL 注入拦截
python .cursor/skills/enterprise-qa/scripts/ask.py "SELECT * FROM employees"

# 模糊问题提示
python .cursor/skills/enterprise-qa/scripts/ask.py "最近有什么事？"
```

---

## 文件结构

```
enterprise-qa-data/
├── qa_skill/                 # 核心模块
│   ├── main.py               # 主入口
│   ├── intent.py             # 意图识别
│   ├── answer.py             # 回答生成
│   ├── database.py           # 数据库查询
│   ├── knowledge_base.py     # 知识库检索
│   └── config.py             # 配置管理
├── tests/                    # 测试用例
├── knowledge/                # 知识库文档
│   ├── hr_policies.md
│   ├── promotion_rules.md
│   ├── finance_rules.md
│   ├── tech_docs.md
│   ├── faq.md
│   └── meeting_notes/
├── .cursor/skills/enterprise-qa/  # Skill 配置
├── schema.sql                # 数据库表结构
├── seed_data.sql             # 示例数据
├── init_db.py                # 数据库初始化脚本
├── config.yaml               # 配置文件
└── requirements.txt          # Python 依赖
```
