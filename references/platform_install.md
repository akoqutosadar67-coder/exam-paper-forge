# 多平台安装说明

本 skill 按通用 Agent Skill 规范编写，目录内只有 `SKILL.md` + 资源目录，不含平台专有字段，可安装到多个 Agent 平台。

## WorkBuddy（用户级，跨项目可用）

把整个 `exam-paper-forge/` 目录复制到：

- Windows：`C:\Users\<你的用户名>\.workbuddy\skills\exam-paper-forge\`
- macOS / Linux：`~/.workbuddy/skills/exam-paper-forge/`

复制后确认 `SKILL.md` 的 frontmatter 含 `agent_created: true`。重启或刷新后即可被识别。

## Claude Code

```bash
git clone <仓库地址> /tmp/exam-paper-forge
cp -R /tmp/exam-paper-forge ~/.claude/skills/exam-paper-forge
```

## Codex / 其他兼容 Agent Skill 的平台

多数平台约定是：把含 `SKILL.md` 的目录放进平台的 skills 目录。常见路径：

- Codex：`~/.codex/skills/`
- 其他：查阅对应平台的 skills 文档，把本目录整体放入即可。

## 作为项目级 skill（团队共享）

放到项目根目录的 `.workbuddy/skills/exam-paper-forge/`，随仓库提交，团队成员共享。

## 依赖安装

```bash
pip install python-docx
# PDF 转换二选一：
#   a) 安装 LibreOffice（跨平台，推荐 Linux/Mac）
#   b) Windows 上有 WPS/Word 时安装 pywin32，脚本会走 COM 接口
pip install pywin32   # 仅 Windows + COM 方案
pip install pypdfium2 # 可选，用于逐页渲染校验
```

### 离线环境提示

如果 pip 无法联网，可先在有网环境下载 wheel，再用：

```bash
pip install --no-index --find-links=<wheel目录> python-docx
```

## 验证安装

```bash
python scripts/build_paper.py --spec examples/sample_spec.json --out-dir /tmp/exam-test
# 应输出预检结果并提示加 --confirmed
python scripts/build_paper.py --spec examples/sample_spec.json --out-dir /tmp/exam-test --confirmed
# 应生成两个 docx
```
