# 本地题库格式规范（可选功能）

仅当用户明确提供本地题库时使用。支持 JSON 和 CSV/TSV。

## 必填字段

| 字段 | 说明 |
|---|---|
| id | 题目唯一标识，不可重复 |
| subject | 学科 |
| stem | 题干 |
| answer | 答案 |
| knowledge_points | 知识点，多个用 `\|` 分隔（CSV）或数组（JSON） |
| difficulty | 难度：基础 / 中档 / 较难 |
| score | 分值 |
| source_type | 来源类型：web / ai_generated / local_bank |

## 可选字段

| 字段 | 说明 |
|---|---|
| grade | 学段 |
| options | 选项，CSV 中用 `\|` 分隔，如 `A.甲\|B.乙\|C.丙\|D.丁` |
| analysis | 解析 |
| source_url | 当 source_type=web 时必填，公开来源 URL |
| images | 图片路径，CSV 中用 `\|` 分隔 |

## CSV 示例

见 `assets/question_bank_template.csv`。要点：
- 第一行是表头，字段名与上面一致
- 用 UTF-8 编码（带 BOM 也可）
- 多值字段用 `|` 分隔，不要用逗号（会与 CSV 分隔符冲突）
- 用 Excel 直接双击打开若出现乱码，改用「数据 → 从文本/CSV」导入并选择 UTF-8

## JSON 示例

见 `assets/sample_bank.json`。顶层是 `{"questions": [...]}`。

## 校验

```bash
python scripts/validate_bank.py --bank <你的题库.csv>
```

校验内容：必填字段齐全、id 唯一、source_type 合法、web 来源必须有 source_url。

## 从题库到 spec

本 skill 不自动把题库抽题写进 spec —— 抽题 decisions（按知识点、难度比例）由 Agent 在对话中完成并说明理由，然后手动填入 spec。这样保证每道题的选择都可解释、可追溯。
