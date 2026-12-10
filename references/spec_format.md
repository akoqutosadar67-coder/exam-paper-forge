# spec.json 字段说明

spec.json 是组卷的唯一数据源。渲染脚本只读取它，不改它。

## 顶层结构

```json
{
  "meta": { ... },
  "sections": [ ... ]
}
```

## meta（试卷元信息）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| title | string | 是 | 试卷标题，用于文件名和卷首 |
| subject | string | 否 | 学科，如「数学」 |
| grade | string | 否 | 学段，如「高三」 |
| total_score | number | 否 | 总分，脚本会与各题分值之和核对 |
| duration_minutes | number | 否 | 考试时长，卷首显示 |
| date | string | 否 | 日期，卷首显示 |
| show_info_line | boolean | 否 | 是否显示学校/班级/姓名/考号栏，默认 true |
| notice | string | 否 | 考生须知，卷首显示 |
| knowledge_scope | array | 否 | 知识点范围，仅作记录，不渲染 |

## sections（题型分组）

数组，每个元素代表一个题型：

| 字段 | 类型 | 说明 |
|---|---|---|
| type | string | 题型名，如「选择题」 |
| instruction | string | 题型说明文字（大题前的小字） |
| subtotal | number | 本部分小计分，脚本会核对 |
| answer_space_lines | number | 学生卷每题后预留的作答横线行数，选择题填 0，解答题填 6 左右 |
| questions | array | 本部分题目列表 |

## questions（题目）

| 字段 | 类型 | 说明 |
|---|---|---|
| no | number | 题号（在题型内的序号，仅作记录） |
| stem | string | 题干，必填 |
| options | array | 选项列表，如 `["A. ...", "B. ..."]`；填空题留空数组 |
| answer | string | 答案，如「B」或「(1) ... (2) ...」 |
| analysis | string | 详细解析 |
| knowledge_points | array/string | 知识点标签；也接受 `"函数、导数"` 这类字符串（按顿号/逗号/竖线拆分） |
| difficulty | string | 难度：基础 / 中档 / 较难 |
| score | number | 本题分值；也接受 `"5"` 这类字符串，脚本会自动转数字 |
| source | object | 来源，见下表 |
| review_required | boolean | 是否需人工复核；AI 生成题必须为 true |
| images | array | 图片路径数组，相对 spec 所在目录或绝对路径 |

### source 来源对象

| type 值 | 必需字段 | 含义 |
|---|---|---|
| `web` | `url` | 公开网页题目 |
| `ai_generated` | 无 | AI 现场原创 |
| `local_bank` | `file` | 用户本地题库 |

## 校验规则（脚本自动执行）

1. meta.title 非空
2. sections 非空，每部分至少一道题（否则警告）
3. 每题 stem 非空
4. 每部分题目 score 之和 = subtotal（不符则报错）
5. 全部 score 之和 = meta.total_score（不符则报错）
6. review_required=true 的题 source.type 应为 ai_generated（否则警告）
7. images 路径存在（否则警告）

完整示例见 `examples/sample_spec.json`，骨架模板见 `scripts/spec_template.json`。
