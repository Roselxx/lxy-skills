# Enterprise QA — Reference

## Environment variables

| Variable | Overrides | Default |
|----------|-----------|---------|
| `ENTERPRISE_QA_DB_PATH` | `database.path` in config | `./enterprise.db` |
| `ENTERPRISE_QA_KB_PATH` | `knowledge_base.root_path` | `./knowledge` |

Config file: `config.yaml` at repo root (see `config.yaml.example` if missing).

## SQLite tables

| Table | Purpose |
|-------|---------|
| `employees` | 员工 ID、姓名、部门、职级、邮箱、状态 |
| `projects` | 项目 ID、名称、负责人、状态、预算 |
| `project_members` | 项目成员与角色 |
| `attendance` | 日考勤（on_time / late / absent / on_leave） |
| `performance_reviews` | 季度 KPI、评级 |

Full DDL: `schema.sql`. Seed data: `seed_data.sql`.

## Knowledge files

| File | Topics |
|------|--------|
| `knowledge/hr_policies.md` | 考勤、请假、加班 |
| `knowledge/promotion_rules.md` | 晋升标准 |
| `knowledge/finance_rules.md` | 报销 |
| `knowledge/tech_docs.md` | 技术规范 |
| `knowledge/faq.md` | 常见问题 |
| `knowledge/meeting_notes/*.md` | 会议纪要 |

## Sample employees (active)

| Name | ID | Dept | Level |
|------|-----|------|-------|
| 张三 | EMP-001 | 研发部 | P6 |
| 李四 | EMP-002 | 研发部 | P7 |
| 王五 | EMP-003 | 产品部 | P5 |
| 赵六 | EMP-004 | 产品部 | P6 |
| 钱七 | EMP-005 | 研发部 | P5 |

## Acceptance spot-checks

```bash
sqlite3 enterprise.db "SELECT department FROM employees WHERE employee_id='EMP-001';"
# 研发部

sqlite3 enterprise.db "SELECT COUNT(*) FROM employees WHERE department='研发部' AND status='active';"
# 4

sqlite3 enterprise.db "SELECT COUNT(*) FROM attendance WHERE employee_id='EMP-001' AND status='late' AND date LIKE '2026-02-%';"
# 2

sqlite3 enterprise.db "SELECT AVG(kpi_score) FROM performance_reviews WHERE employee_id='EMP-003';"
# 80.0
```

## `qa_skill` module map

| Module | Role |
|--------|------|
| `config.py` | YAML + env loading |
| `intent.py` | db / kb / hybrid classification |
| `database.py` | Parameterized SQLite access |
| `knowledge_base.py` | Markdown keyword search |
| `answer.py` | Merge results + source citations |
| `main.py` | `EnterpriseQA.ask()` orchestration |

## Tests

```bash
pip install -r requirements.txt
python -m pytest tests/ --cov=qa_skill --cov-report=term-missing
```

Target: core modules ≥80% coverage per project checklist.
