#!/usr/bin/env python3
"""
build_paper.py — 把 spec.json 渲染成「学生卷 + 答案卷」两个 docx。

用法：
    python build_paper.py --spec <spec.json> --out-dir <输出目录> [--confirmed]

不带 --confirmed 时只做预检并复述方案，不写任何文件（确认闸门）。
依赖：python-docx>=1.1（pip install python-docx）
兼容：Python 3.9+
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
except ImportError:
    sys.exit("缺少依赖 python-docx，请先运行：pip install python-docx")

__version__ = "1.0.0"


# ---------------------------------------------------------------- 通用工具

def as_number(value):
    """把 5 / 5.0 / "5" 统一成 float；无法转换时返回 None。"""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def fmt_num(value):
    """去掉无意义的小数点：150.0 → 150。"""
    if value is None:
        return ""
    if abs(value - int(value)) < 1e-9:
        return str(int(value))
    return str(value)


def kp_list(value):
    """知识点兼容数组和字符串两种写法，避免把字符串按字符拆开。"""
    if not value:
        return []
    if isinstance(value, str):
        parts = re.split(r"[|、,，;；]", value)
        return [p.strip() for p in parts if p.strip()]
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if str(x).strip()]
    return [str(value)]


def as_options(value):
    """选项必须是列表；字符串视为单个选项，避免按字符遍历。"""
    if not value:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [str(x) for x in value]
    return []


# ---------------------------------------------------------------- 样式工具

def set_cn_font(run, name="宋体", size=10.5, bold=False, color=None):
    """统一设置中英文字体、字号、加粗、颜色。"""
    run.font.name = name
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")


def add_paragraph(doc, text="", size=10.5, bold=False, align=None,
                  font="宋体", space_after=4, color=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.line_spacing = 1.25
    if text:
        run = p.add_run(text)
        set_cn_font(run, font, size, bold, color)
    return p


def add_page_number_footer(doc):
    """在页脚写入「第 X 页 共 Y 页」域（含 separate，兼容 MS Word 与 WPS）。"""
    section = doc.sections[0]
    footer = section.footer
    p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def add_field(paragraph, instr, placeholder="1"):
        """按 OOXML 规范把域拆到独立 run：begin → instrText → separate → 结果 → end。"""
        def new_run():
            run = paragraph.add_run()
            set_cn_font(run, "宋体", 9)
            return run

        begin = OxmlElement("w:fldChar")
        begin.set(qn("w:fldCharType"), "begin")
        new_run()._r.append(begin)

        instr_el = OxmlElement("w:instrText")
        instr_el.set(qn("xml:space"), "preserve")
        instr_el.text = instr
        new_run()._r.append(instr_el)

        separate = OxmlElement("w:fldChar")
        separate.set(qn("w:fldCharType"), "separate")
        new_run()._r.append(separate)

        text_el = OxmlElement("w:t")
        text_el.text = placeholder
        new_run()._r.append(text_el)

        end = OxmlElement("w:fldChar")
        end.set(qn("w:fldCharType"), "end")
        new_run()._r.append(end)

    r = p.add_run("第 ")
    set_cn_font(r, "宋体", 9)
    add_field(p, " PAGE ")
    r = p.add_run(" 页 共 ")
    set_cn_font(r, "宋体", 9)
    add_field(p, " NUMPAGES ")
    r = p.add_run(" 页")
    set_cn_font(r, "宋体", 9)


def setup_page(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    add_page_number_footer(doc)


def add_images(doc, images, base_dir):
    if not images:
        return
    if isinstance(images, str):
        images = [images]
    for img in images:
        path = Path(img) if os.path.isabs(str(img)) else base_dir / str(img)
        if path.exists():
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            try:
                p.add_run().add_picture(str(path), width=Cm(12))
            except Exception as exc:
                add_paragraph(doc, f"[图片插入失败: {exc}]", size=9, color=(192, 0, 0))


# ---------------------------------------------------------------- 预检

def preflight(spec, base_dir):
    """检查 spec 结构，返回 (errors, warnings, summary)。"""
    errors, warnings = [], []
    if not isinstance(spec, dict):
        sys.exit("spec.json 顶层必须是 JSON 对象（{...}）")

    meta = spec.get("meta") or {}
    if not isinstance(meta, dict):
        errors.append("meta 必须是对象")
        meta = {}

    sections = spec.get("sections") or []
    if not isinstance(sections, list):
        errors.append("sections 必须是数组")
        sections = []

    if not meta.get("title"):
        errors.append("meta.title 缺失")
    if not sections:
        errors.append("sections 为空")

    total_declared_raw = meta.get("total_score")
    total_declared = as_number(total_declared_raw)
    if total_declared_raw is not None and total_declared is None:
        errors.append(f"meta.total_score 不是数字: {total_declared_raw!r}")

    total_calc = 0.0
    q_count = 0
    for si, sec in enumerate(sections, 1):
        if not isinstance(sec, dict):
            errors.append(f"第 {si} 个题型不是对象")
            continue

        qs = sec.get("questions") or []
        if not isinstance(qs, list):
            errors.append(f"第 {si} 个题型的 questions 必须是数组")
            qs = []
        if not qs:
            warnings.append(f"第 {si} 个题型没有任何题目")

        sec_sum = 0.0
        for qi, q in enumerate(qs, 1):
            if not isinstance(q, dict):
                errors.append(f"第{si}部分第{qi}题不是对象")
                continue
            q_count += 1

            score_raw = q.get("score", 0)
            score = as_number(score_raw)
            if score is None:
                errors.append(f"第{si}部分第{qi}题 score 不是数字: {score_raw!r}")
                score = 0.0
            sec_sum += score

            if not q.get("stem"):
                errors.append(f"第{si}部分第{qi}题题干为空")
            if not q.get("answer"):
                warnings.append(f"第{si}部分第{qi}题缺少答案")

            opts = as_options(q.get("options"))
            if "选择" in str(sec.get("type", "")) and opts and len(opts) != 4:
                warnings.append(
                    f"第{si}部分第{qi}题为选择题，但选项数为 {len(opts)}（通常为 4）"
                )

            src = q.get("source") or {}
            if not isinstance(src, dict):
                src = {}
            if not src.get("type"):
                warnings.append(f"第{si}部分第{qi}题缺少来源标注")
            if q.get("review_required") and src.get("type") != "ai_generated":
                warnings.append(f"第{si}部分第{qi}题标记待复核但来源不是 AI 生成")
            if src.get("type") == "ai_generated" and not q.get("review_required"):
                warnings.append(
                    f"第{si}部分第{qi}题为 AI 生成但未标记 review_required，"
                    f"答案卷仍会显示待复核提示"
                )

            images = q.get("images") or []
            if isinstance(images, str):
                images = [images]
            for img in images:
                path = Path(str(img)) if os.path.isabs(str(img)) else base_dir / str(img)
                if not path.exists():
                    warnings.append(f"第{si}部分第{qi}题图片不存在: {img}")

        sub_raw = sec.get("subtotal")
        if sub_raw is not None:
            sub = as_number(sub_raw)
            if sub is None:
                errors.append(f"第{si}部分 subtotal 不是数字: {sub_raw!r}")
            elif abs(sub - sec_sum) > 1e-6:
                errors.append(
                    f"第{si}部分 [{sec.get('type','')}] 小计 {fmt_num(sub)} 分，"
                    f"但题目分值合计 {fmt_num(sec_sum)} 分"
                )
        total_calc += sec_sum

    if total_declared is not None and abs(total_declared - total_calc) > 1e-6:
        errors.append(
            f"试卷总分声明为 {fmt_num(total_declared)}，"
            f"但各题合计 {fmt_num(total_calc)} 分"
        )

    src_count = {"web": 0, "ai_generated": 0, "local_bank": 0, "unknown": 0}
    diff_count = {}
    for sec in sections:
        if not isinstance(sec, dict):
            continue
        for q in sec.get("questions") or []:
            if not isinstance(q, dict):
                continue
            t = (q.get("source") or {}).get("type", "unknown")
            src_count[t] = src_count.get(t, 0) + 1
            d = q.get("difficulty") or "未标注"
            diff_count[d] = diff_count.get(d, 0) + 1

    summary = {
        "标题": meta.get("title", "(未命名)"),
        "题型数": len(sections),
        "题目数": q_count,
        "总分": fmt_num(total_calc),
        "考试时长": meta.get("duration_minutes", "未指定"),
        "来源构成": src_count,
        "难度分布": diff_count,
        "待复核题数": sum(
            1 for sec in sections if isinstance(sec, dict)
            for q in (sec.get("questions") or [])
            if isinstance(q, dict) and q.get("review_required")
        ),
    }
    return errors, warnings, summary


# ---------------------------------------------------------------- 渲染学生卷

def render_student_paper(spec, base_dir):
    doc = Document()
    setup_page(doc)
    meta = spec.get("meta") or {}

    # 卷首信息栏
    if meta.get("show_info_line", True):
        add_paragraph(
            doc,
            "学校：________________  班级：____________  姓名：____________  考号：____________",
            size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10,
        )

    # 标题
    add_paragraph(
        doc, str(meta.get("title") or "试卷"), size=16, bold=True,
        align=WD_ALIGN_PARAGRAPH.CENTER, font="黑体", space_after=6,
    )
    subtitle_bits = []
    if meta.get("subject"):
        subtitle_bits.append(str(meta["subject"]))
    if meta.get("grade"):
        subtitle_bits.append(str(meta["grade"]))
    total_score = as_number(meta.get("total_score"))
    if total_score is not None:
        subtitle_bits.append(f"满分 {fmt_num(total_score)} 分")
    if meta.get("duration_minutes") is not None:
        subtitle_bits.append(f"考试时间 {meta['duration_minutes']} 分钟")
    if meta.get("date"):
        subtitle_bits.append(str(meta["date"]))
    if subtitle_bits:
        add_paragraph(
            doc, "　".join(subtitle_bits), size=10.5,
            align=WD_ALIGN_PARAGRAPH.CENTER, color=(89, 89, 89), space_after=12,
        )

    if meta.get("notice"):
        add_paragraph(doc, "考生须知：" + str(meta["notice"]), size=10, space_after=10)

    # 题目
    q_no = 0
    for sec in spec.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        qs = [q for q in (sec.get("questions") or []) if isinstance(q, dict)]
        if sec.get("instruction"):
            add_paragraph(doc, str(sec["instruction"]), size=11, bold=True, space_after=6)
        elif sec.get("type"):
            add_paragraph(doc, str(sec["type"]), size=11, bold=True, space_after=2)
            # 未提供题型说明时，自动补一行分值小计
            sec_total = sum((as_number(q.get("score")) or 0) for q in qs)
            add_paragraph(
                doc,
                f"（本大题共 {len(qs)} 小题，共 {fmt_num(sec_total)} 分）",
                size=10, color=(89, 89, 89), space_after=6,
            )

        for q in qs:
            q_no += 1
            stem = f"{q_no}. {q.get('stem') or ''}"
            score = as_number(q.get("score"))
            if score is not None:
                stem += f"　（{fmt_num(score)} 分）"
            add_paragraph(doc, stem, size=10.5, space_after=2)

            for opt in as_options(q.get("options")):
                add_paragraph(doc, "    " + opt, size=10.5, space_after=1)

            add_images(doc, q.get("images"), base_dir)

            # 解答题预留作答空间
            lines = as_number(sec.get("answer_space_lines")) or 0
            for _ in range(int(lines)):
                add_paragraph(doc, "_" * 46, size=10.5, space_after=8)

    return doc


# ---------------------------------------------------------------- 渲染答案卷

def render_answer_paper(spec, base_dir):
    doc = Document()
    setup_page(doc)
    meta = spec.get("meta") or {}

    add_paragraph(
        doc, str(meta.get("title") or "试卷") + " · 参考答案与解析",
        size=16, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
        font="黑体", space_after=12,
    )

    # 答案速查表：短答案直接列，长答案标注「见解析」
    add_paragraph(doc, "答案速查表", size=12, bold=True,
                  font="黑体", color=(31, 78, 121), space_after=6)

    answers = []
    for sec in spec.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        for q in sec.get("questions") or []:
            if isinstance(q, dict):
                answers.append(str(q.get("answer") or "—"))

    if answers:
        table = doc.add_table(rows=0, cols=1)
        table.style = "Table Grid"
        line = []
        for no, ans in enumerate(answers, 1):
            short = ans.replace("\n", " ").strip()
            if len(short) > 12:
                short = "见解析"
            line.append(f"{no}. {short}")
            if len(line) == 4:
                cell = table.add_row().cells[0]
                r = cell.paragraphs[0].add_run("　　".join(line))
                set_cn_font(r, "宋体", 9.5)
                line = []
        if line:
            cell = table.add_row().cells[0]
            r = cell.paragraphs[0].add_run("　　".join(line))
            set_cn_font(r, "宋体", 9.5)
    add_paragraph(doc, "", space_after=6)

    # 逐题解析
    q_no = 0
    for sec in spec.get("sections") or []:
        if not isinstance(sec, dict):
            continue
        if sec.get("instruction"):
            add_paragraph(doc, str(sec["instruction"]), size=11, bold=True, space_after=4)
        for q in sec.get("questions") or []:
            if not isinstance(q, dict):
                continue
            q_no += 1
            add_paragraph(
                doc, f"{q_no}. 【答案】{q.get('answer') or '—'}",
                size=10.5, bold=True, color=(192, 0, 0), space_after=2,
            )
            add_paragraph(
                doc, "　　" + str(q.get("analysis") or "（暂无解析）"),
                size=10.5, space_after=2,
            )
            src = q.get("source") or {}
            if not isinstance(src, dict):
                src = {}
            src_text = {
                "web": f"公开网络：{src.get('url','')}",
                "ai_generated": "AI 生成",
                "local_bank": f"本地题库：{src.get('file','')}",
            }.get(src.get("type"), "来源未知")
            tags = [f"来源：{src_text}"]
            kps = kp_list(q.get("knowledge_points"))
            if kps:
                tags.append("知识点：" + "、".join(kps))
            if q.get("difficulty"):
                tags.append("难度：" + str(q["difficulty"]))
            add_paragraph(doc, "　　" + "　|　".join(tags), size=9,
                          color=(128, 128, 128), space_after=2)
            if q.get("review_required") or src.get("type") == "ai_generated":
                add_paragraph(
                    doc, "　　⚠ 本题由 AI 生成，使用前请人工核对答案与解析。",
                    size=9, bold=True, color=(192, 0, 0), space_after=2,
                )
            add_images(doc, q.get("images"), base_dir)

    return doc


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="spec.json → 学生卷 + 答案卷 docx")
    ap.add_argument("--spec", required=True, help="spec.json 路径")
    ap.add_argument("--out-dir", required=True, help="输出目录")
    ap.add_argument("--confirmed", action="store_true",
                    help="确认闸门：不带此参数不写文件")
    ap.add_argument("--version", action="version", version=f"exam-paper-forge {__version__}")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    out_dir = Path(args.out_dir)
    if not spec_path.exists():
        sys.exit(f"spec 文件不存在: {spec_path}")
    try:
        with spec_path.open("r", encoding="utf-8") as f:
            spec = json.load(f)
    except json.JSONDecodeError as exc:
        sys.exit(f"spec.json 格式错误: {exc}")

    errors, warnings, summary = preflight(spec, spec_path.parent)
    print("=== 预检结果 ===")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    if warnings:
        print("\n=== 警告 ===")
        for w in warnings:
            print("  ⚠ " + w)
    if errors:
        print("\n=== 错误 ===")
        for e in errors:
            print("  ✗ " + e)
        sys.exit("预检未通过，已停止。请修正 spec.json 后重试。")

    if not args.confirmed:
        print("\n[确认闸门] 以上为组卷方案预检结果，未写入任何文件。")
        print("确认无误后，请加上 --confirmed 参数重新运行以生成 docx。")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    title = str(spec.get("meta", {}).get("title") or "试卷")
    safe = "".join(c for c in title if c not in '\\/:*?"<>|').strip().rstrip(".")
    safe = safe[:80] or "试卷"

    student_path = out_dir / f"{safe}_学生卷.docx"
    answer_path = out_dir / f"{safe}_答案卷.docx"

    render_student_paper(spec, spec_path.parent).save(student_path)
    render_answer_paper(spec, spec_path.parent).save(answer_path)

    print("\n=== 已生成 ===")
    print(f"  学生卷: {student_path}")
    print(f"  答案卷: {answer_path}")


if __name__ == "__main__":
    main()
