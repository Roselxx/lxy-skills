---
name: enterprise-qa
description: >-
  Answers company HR, attendance, performance, project, and policy questions by
  querying the enterprise SQLite database and knowledge/ Markdown docs. Use when
  the user asks about employees (张三, 李四), departments (研发部), projects, KPI,
  考勤/迟到, 晋升, 年假, 报销, 制度, or anything in enterprise-qa-data knowledge/.
---

# 企业智能问答 (enterprise-qa)

## 何时使用

用户问题涉及**结构化数据**（员工、项目、考勤、绩效）或**制度文档**（人事、财务、晋升、FAQ、会议纪要）时，**必须**通过本 Skill 查询，禁止凭记忆编造员工数据或制度条款。

## 前置检查

在仓库根目录（含 `qa_skill/`、`schema.sql`）执行：

1. **依赖**：`pip install -r requirements.txt`
2. **数据库**：若不存在 `enterprise.db`，初始化：
   - 任意平台（推荐）: `python init_db.py`
   - Linux/macOS: `bash init_db.sh`
   - 仅当已安装 sqlite3 CLI: `sqlite3 enterprise.db < schema.sql` 等
3. **配置**：`config.yaml` 或环境变量 `ENTERPRISE_QA_DB_PATH`、`ENTERPRISE_QA_KB_PATH`

**设定日期**：数据包以 **2026-03-27** 为“今天”；考勤样本主要为 **2026 年 2 月**；绩效为 **2025 年各季度**。

## 标准工作流

```
任务进度:
- [ ] 1. cd 到 enterprise-qa-data 根目录
- [ ] 2. 运行 ask 脚本（见下方）
- [ ] 3. 将脚本输出原样或略作排版呈现给用户
- [ ] 4. 保留回答中的「来源」标注，不得删除
```

### 单次提问（首选）

从仓库根目录执行：

```bash
python .cursor/skills/enterprise-qa/scripts/ask.py "用户的问题原文"
```

脚本会：加载配置 → 连接 DB / 知识库 → 意图识别 → 查询 → 生成带来源的回答。

### 交互模式（调试）

```bash
python -m qa_skill
```

## 回答规范

- **优先**使用 `ask.py` 的输出；其中已含 `employees` 表、`hr_policies.md` 等来源标注。
- **禁止**在未查询时断言具体邮箱、KPI、迟到次数、晋升结论。
- **禁止**把原始 SQL 结果块直接 dump 给用户；若脚本失败，再按 [reference.md](reference.md) 手动查询，并同样标注来源。
- 信息不足时明确说明，**不要**用常识补全公司制度或员工数据。

## 问题类型速查

| 类型 | 示例 | 数据源 |
|------|------|--------|
| 纯数据库 | 张三的邮箱、研发部人数、2月迟到几次 | SQLite |
| 纯知识库 | 年假怎么算、报销需要什么材料 | `knowledge/*.md` |
| 混合 | 王五符合晋升条件吗 | DB + `promotion_rules.md` |

意图由 `qa_skill/intent.py` 规则识别；实现细节见 [reference.md](reference.md)。

## 脚本失败时

1. 阅读 stderr（常见：未初始化 DB、路径错误、缺少 PyYAML）。
2. 验证：`sqlite3 enterprise.db "SELECT name FROM employees WHERE employee_id='EMP-001';"` 应返回 `张三`。
3. 仍失败时，可只读查阅 `knowledge/` 与 `schema.sql`，但回答必须带 `> 来源：...`。
4. 修改 `qa_skill/` 逻辑后运行：`python -m pytest tests/ -q`

## 开发与扩展

- 规格：`.trae/specs/add-enterprise-qa-skill/spec.md`
- 新表/新文档：更新 `schema.sql` / `knowledge/` 后重新 `init_db.sh`，并扩展 `intent.py` 与测试。
- SQL **必须**参数化，禁止字符串拼接用户输入。

## 附加资源

- 表结构、环境变量、验收用例：[reference.md](reference.md)
