---
name: exam-paper-forge
description: 高中全科智能组卷技能。根据知识点、难度比例、题型与分值结构，生成可打印试卷与独立答案卷（Word/PDF），支持题目去重查重。当用户要求组卷、出卷、模拟卷、单元卷、月考/期中/期末卷、按知识点/难度/题型选题、试卷排版或导出时应使用本技能。仅检索公开网页题目或由 AI 原创补题，不绕过登录或付费墙。Supports high-school subjects, spec-driven paper assembly, Word/PDF export, question de-duplication, and answer-sheet generation.
license: MIT
agent_created: true
---

# Exam Paper Forge · 高中全科智能组卷

## 概述

把「知识点 + 难度比例 + 题型分值结构」变成一份可打印的试卷和一份独立的答案卷。所有内容由一份 `spec.json` 驱动，渲染脚本只负责排版，便于复用、修改和版本管理。

本 skill 不内置爬虫、不需要任何 API Key：联网检索由宿主 Agent 的网页搜索能力完成，本 skill 规定检索边界、来源标注和后续排版流程。

## 适用范围

- 适用：高中全科（数学、语文、英语、物理、化学、生物、历史、地理、政治）+ 初中理科；单元卷、月考/期中/期末卷、高考模拟卷、专项练习卷。
- 不适用：从零创作一本教材；从付费题库批量导出题目；需要官方版权授权的正式出版物。

## 四条铁律（不可违反）

1. **来源合规**：只使用公开可访问的网页题目，或 AI 现场原创的题目。遇到登录墙、付费墙、验证码，**立即跳过该题源并告知用户**，不尝试绕过。
2. **确认闸门**：渲染脚本必须带 `--confirmed` 参数才会写出文件。不带该参数时，脚本只打印预检摘要、不写任何文件；由 Agent 把摘要复述给用户并等待确认。
3. **来源标注**：每道题在 spec 里必须写明 `source` 字段（公开 URL / AI 生成 / 用户本地题库）。AI 生成的题必须带 `review_required: true`。
4. **学生卷与答案卷分离**：默认生成两个文件（学生卷不含答案，答案卷含速查表 + 逐题解析）。

## 工作流

### 第 1 步：需求澄清（缺项就问，不要猜）

必须确认以下信息，缺失任何一项都要先问用户：

| 项目 | 示例 | 备注 |
|---|---|---|
| 学科与学段 | 高三数学 | 决定题型惯例与总分 |
| 知识点范围 | 函数与导数、立体几何 | 可多个 |
| 题型与分值结构 | 选择 8×5、填空 4×5、解答 4 道共 70 分 | 必须问清，不要套用其他学科 |
| 难度比例 | 基础:中档:较难 = 5:3:2 | 用户未指定时用 5:3:2 并告知 |
| 考试时长 | 120 分钟 | 卷首展示 |
| 输出格式 | Word + PDF | 默认两者都出 |
| 题目来源 | 联网优先 / AI 补题 / 指定本地题库 | 默认联网优先、AI 补题 |
| 卷首信息 | 学校、班级、姓名、考号栏 | 默认全部保留 |

**学科惯例参考**（仅作提问时的提示，不能替用户拍板）：
- 语文、数学、英语：总分 150；语文时长 150 分钟，数学/英语 120 分钟。
- 物理、化学、生物、政治、历史、地理：总分通常 100，时长 75–100 分钟。
- 不同省份/学校差异较大，必须向用户确认后再写入 `meta`。

收齐后**复述方案并请用户确认**，得到肯定答复才进入第 2 步。

### 第 2 步：选题（默认优先级：联网 → AI；本地题库仅在用户明确指定时启用）

1. **联网检索公开题**：用网页搜索找题干公开的题目页、教育博客、公开试卷转载页。对每条候选检查：
   - 题干是否完整（含选项/设问）；
   - 是否有可追溯的公开来源 URL；
   - 页面是否要求登录/付费/验证码 —— 是则跳过并记录原因。
2. **AI 补题**：公开题数量不足时，按知识点和难度现场原创。必须标记 `"source": {"type": "ai_generated"}` 且 `"review_required": true`，并在解析末尾注明「AI 生成，使用前请人工核对」。
3. **本地题库（可选）**：仅当用户明确指定题库文件时使用。读取前先运行 `scripts/validate_bank.py` 校验格式。题库字段规范见 `references/question_schema.md`。
4. 每道题记录来源，禁止出现来源不明的题。

检索边界与标注规范详见 `references/source_policy.md`。

### 第 3 步：去重与质检

运行 `scripts/dedupe.py` 检查同套卷内题干重复或高度相似（归一化后相似度阈值默认 0.85）。命中重复时替换其中一道并重新检查。同时核对：
- 每道题的分值合计是否等于该题型小计；
- 各题型小计合计是否等于总分；
- 难度分布是否接近用户指定比例；
- 每道题是否有答案和解析。

### 第 4 步：生成 spec.json

以 `scripts/spec_template.json` 为骨架，填入试卷元信息与题目数组。字段含义见 `references/spec_format.md`。把 spec 保存到工作目录，例如 `output/<卷名>/spec.json`。

### 第 5 步：渲染试卷（确认闸门）

```bash
# 先预检（不写文件，只报选题概要）
python scripts/build_paper.py --spec output/<卷名>/spec.json --out-dir output/<卷名>

# 用户确认后渲染
python scripts/build_paper.py --spec output/<卷名>/spec.json --out-dir output/<卷名> --confirmed
```

产出：
- `<卷名>_学生卷.docx` — 含卷首信息栏、标题、满分/时长、题型分值小计、题目、页码；**不含答案**。
- `<卷名>_答案卷.docx` — 含答案速查表、逐题解析、来源与「待复核」标记。

卷面排版规范见 `references/paper_styles.md`。

### 第 6 步：转 PDF

```bash
python scripts/docx_to_pdf.py --dir output/<卷名>
```

优先调用 LibreOffice (`soffice`)；Windows 上若无 soffice，会尝试已注册的 Word/WPS COM 接口。失败时保留 docx 并说明原因，不要谎报成功。

### 第 7 步：回读校验

渲染后运行自动校验脚本：

```bash
python scripts/verify_output.py --spec output/<卷名>/spec.json \
  --student output/<卷名>/<卷名>_学生卷.docx \
  --answer output/<卷名>/<卷名>_答案卷.docx
```

脚本会检查：题量一致、学生卷无答案泄漏、答案卷含速查表与逐题答案、页码域存在。
如有失败项，修正后重新渲染，不要直接交付。

有 PDF 时，进一步用 pypdfium2 渲染逐页抽查排版是否溢出。

### 第 8 步：汇报

给出产物路径、题量、总分、难度分布、来源构成（公开题 X 道 / AI 生成 Y 道 / 本地题库 Z 道），以及需要人工复核的题号列表。

## 常见场景话术

- 「用函数与导数、立体几何出一份高三数学模拟卷，选择 8 题填空 4 题解答 4 题，总分 150，难度 5:3:2」→ 走完整流程。
- 「把这份 spec 重新排版成 A4 试卷」→ 跳到第 5 步，但仍需 `--confirmed`。
- 「给这份卷子去重」→ 只运行 `scripts/dedupe.py`。
- 「从我的题库里抽题组一份单元卷」→ 第 2 步启用本地题库分支，先校验题库。

## 资源

- `references/workflow.md` — 详细工作流、确认话术模板、质量检查表
- `references/spec_format.md` — spec.json 字段全说明与示例
- `references/question_schema.md` — 题库 CSV/JSON 字段规范
- `references/source_policy.md` — 联网检索边界、来源标注、版权免责
- `references/paper_styles.md` — 卷面排版规范
- `references/platform_install.md` — WorkBuddy / Claude Code / Codex 安装说明
- `scripts/build_paper.py` — spec.json → 学生卷 + 答案卷 docx
- `scripts/docx_to_pdf.py` — docx → PDF
- `scripts/verify_output.py` — 回读校验（题量、答案隔离、页码域）
- `scripts/dedupe.py` — 题目去重查重
- `scripts/validate_bank.py` — 题库格式校验
- `scripts/spec_template.json` — spec 骨架模板
- `assets/question_bank_template.csv` — 题库导入模板
- `assets/sample_bank.json` — 示例题库（自造题，无版权）
- `examples/sample_spec.json` — 可直接运行的示例 spec

## 故障排查

- **缺少 python-docx**：`pip install python-docx`；离线环境可先下载 wheel 再 `pip install --no-index --find-links=<目录> python-docx`。
- **PDF 转换失败**：安装 LibreOffice，或确认 Windows 上 WPS/Word 的 COM 组件可用；失败时直接用 Word 打开 docx 另存为 PDF。
- **题目含复杂公式/图形**：优先用 Unicode 数学符号；图片题把图片路径写入 spec 的 `images` 字段，脚本会插图。排版异常时人工复核。
- **检索不到足够公开题**：如实告知用户，询问是否接受 AI 原创补题，不要编造来源 URL。
