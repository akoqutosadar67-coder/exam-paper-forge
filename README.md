# Exam Paper Forge · 高中全科智能组卷 Skill

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Format](https://img.shields.io/badge/output-DOCX%20%7C%20PDF-orange)

> 一个给 AI Agent 用的组卷技能：说清「知识点 + 难度比例 + 题型分值」，就能得到一份可打印的学生卷和一份独立的答案卷（Word + PDF）。

![学生卷预览](assets/preview_student.png)

## 它能做什么

- **智能组卷**：按知识点范围、难度比例（如 5:3:2）、题型分值结构（如选择 8×5 + 填空 4×5 + 解答 70）生成试卷。
- **三种题源**：优先检索公开网页题目 → 不足时 AI 原创补题（自动标注「待复核」）→ 也支持从你自己的题库抽题。
- **双文件输出**：学生卷（不含答案）+ 答案卷（答案速查表 + 逐题解析），均可转 PDF。
- **自动质检**：题目去重查重、分值核对、难度分布核对、来源标注核对、生成后回读校验。
- **标准卷面**：学校/班级/姓名/考号栏、满分与时长、题型分值小计、页码，A4 打印友好。

## 定位：它不是爬虫，也不是题库

本 skill **不内置爬虫、不需要 API Key、不绕过任何登录或付费墙**。它做的是：

1. 约束 Agent 用什么标准找题、怎么标注来源；
2. 把选好的题用一套可复现的 `spec.json` 固化下来；
3. 用脚本渲染成排版规范的 Word/PDF，并自动校验。

联网检索由宿主 Agent 的网页搜索能力完成。这样既避免版权与反爬风险，也保证每道题来源可追溯。

## 效果预览

| 学生卷（无答案） | 答案卷（速查表 + 解析） |
|---|---|
| ![学生卷](assets/preview_student.png) | ![答案卷](assets/preview_answer.png) |

## 目录结构

```
exam-paper-forge/
├── SKILL.md                      # skill 本体（Agent 读取的入口）
├── README.md
├── LICENSE                       # MIT
├── NOTICE.md                     # 使用边界与免责声明
├── requirements.txt
├── .gitignore
├── .github/workflows/ci.yml      # GitHub Actions 冒烟测试
├── scripts/
│   ├── build_paper.py            # spec.json → 学生卷 + 答案卷 docx
│   ├── docx_to_pdf.py            # docx → PDF（LibreOffice / Word COM）
│   ├── verify_output.py          # 回读校验（题量/答案隔离/页码域）
│   ├── dedupe.py                 # 题目查重
│   ├── validate_bank.py          # 题库格式校验
│   └── spec_template.json        # spec 骨架模板
├── references/
│   ├── workflow.md               # 详细工作流、难度标准、检查表
│   ├── spec_format.md            # spec.json 字段说明
│   ├── question_schema.md        # 题库格式规范
│   ├── source_policy.md          # 来源与合规政策
│   ├── paper_styles.md           # 卷面排版规范
│   └── platform_install.md       # 多平台安装说明
├── assets/
│   ├── question_bank_template.csv
│   ├── sample_bank.json
│   ├── preview_student.png
│   └── preview_answer.png
├── examples/
│   └── sample_spec.json          # 可直接运行的示例
└── tests/
    └── test_smoke.py             # 7 项冒烟测试
```

## 快速开始

要求：Python 3.9+，`python-docx>=1.1`。

```bash
git clone <仓库地址>
cd exam-paper-forge
pip install -r requirements.txt
```

跑一遍示例：

```bash
# 1) 预检：只报方案，不写文件（确认闸门）
python scripts/build_paper.py --spec examples/sample_spec.json --out-dir ./out

# 2) 确认后生成学生卷 + 答案卷
python scripts/build_paper.py --spec examples/sample_spec.json --out-dir ./out --confirmed

# 3) 回读校验
python scripts/verify_output.py --spec examples/sample_spec.json \
  --student "out/高三数学函数与导数专题模拟卷（示例）_学生卷.docx" \
  --answer "out/高三数学函数与导数专题模拟卷（示例）_答案卷.docx"

# 4) 转 PDF（需 LibreOffice 或 Windows 上的 WPS/Word）
python scripts/docx_to_pdf.py --dir ./out

# 5) 跑测试
python tests/test_smoke.py
```

## 安装到 Agent

见 [`references/platform_install.md`](references/platform_install.md)。简述：把整个目录复制到 Agent 的 skills 目录。

- WorkBuddy：`~/.workbuddy/skills/`（Windows 为 `C:\Users\<用户名>\.workbuddy\skills\`）
- Claude Code：`~/.claude/skills/`
- Codex：`~/.codex/skills/`

## 在 Agent 里怎么用

直接说人话即可：

> 用函数与导数、立体几何出一份高三数学模拟卷，选择 8 题填空 4 题解答 4 题，总分 150，难度 5:3:2，时长 120 分钟，要学生卷和答案卷。

Agent 会按 `SKILL.md` 的流程：先复述方案请你确认 → 选题并标注来源 → 生成 `spec.json` → 预检 → 渲染 → 回读校验 → 汇报产物和「公开题 X 道 / AI 生成 Y 道」。

## spec.json 最小示例

```json
{
  "meta": {
    "title": "高三数学模拟卷",
    "subject": "数学",
    "grade": "高三",
    "total_score": 150,
    "duration_minutes": 120
  },
  "sections": [
    {
      "type": "选择题",
      "instruction": "一、选择题：本题共 8 小题，每小题 5 分，共 40 分。",
      "subtotal": 40,
      "questions": [
        {
          "stem": "题干……",
          "options": ["A. ……", "B. ……", "C. ……", "D. ……"],
          "answer": "B",
          "analysis": "解析……",
          "knowledge_points": ["集合的运算"],
          "difficulty": "基础",
          "score": 5,
          "source": {"type": "ai_generated"},
          "review_required": true
        }
      ]
    }
  ]
}
```

完整字段说明见 [`references/spec_format.md`](references/spec_format.md)。

## 自带本地题库（可选）

默认不需要题库。若你有自己的题目，按 [`references/question_schema.md`](references/question_schema.md) 整理成 CSV/JSON，先校验：

```bash
python scripts/validate_bank.py --bank my_bank.csv
```

## 设计亮点

- **确认闸门**：渲染脚本必须带 `--confirmed` 才写文件，先看方案再出卷，避免返工。
- **数据驱动**：所有内容在 `spec.json`，改题目/分值不用碰代码。
- **来源可追溯**：每道题标明公开网页 / AI 生成 / 本地题库，AI 题强制标注待复核。
- **答案隔离**：学生卷不含答案，`verify_output.py` 自动检查是否泄漏。
- **可回归**：7 项冒烟测试 + GitHub Actions，改脚本后能立刻发现回归。

## 已知限制

- 不内置搜索：检索质量取决于宿主 Agent 的网页搜索能力。
- 无法访问登录/付费内容：遇到这类题源会跳过并告知，不会绕过。
- AI 生成题需人工复核：模型可能出错，`review_required` 标记不是形式主义。
- 复杂公式/图形：优先用 Unicode 符号；分式、矩阵、几何图建议转成图片插入。
- PDF 转换依赖环境：LibreOffice（跨平台）或 Windows 上的 WPS/Word COM；两者都没有时只能手动另存。
- 字体回退：文档写入宋体/黑体，未安装这些字体的系统上版式可能轻微变化。
- 查重是文本相似度：语义相同但表述差异大的题可能漏检；题量特别大时两两比对会变慢，重要卷子仍建议人工过一遍。

## 常见问题

**支持初中吗？** 支持。框架与脚本不限定学段，按初中题型和分值填写 `spec.json` 即可。

**能直接连学科网/组卷网抓题吗？** 不能，也不建议。那类站点多数需要登录或付费，批量抓取涉及版权与条款风险。本 skill 只使用公开页面或 AI 原创题。

**学生卷会不会泄题？** 学生卷不写入答案和解析；生成后 `verify_output.py` 会再检查一遍。

**可以商用吗？** 代码是 MIT 协议，可商用；但试卷中题目的版权由使用者自行负责，详见 `NOTICE.md`。

## 免责声明

本工具仅提供组卷与排版的技术能力，不提供任何题目内容，也不提供绕过登录墙、付费墙或验证码的功能。使用者须确保所组试卷中题目的来源合法、有权使用，并遵守原来源网站的服务条款。作者不对使用本工具产生的版权纠纷或法律责任承担责任。详见 [`NOTICE.md`](NOTICE.md)。

## License

[MIT](LICENSE)
