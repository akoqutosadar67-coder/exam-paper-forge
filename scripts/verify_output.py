#!/usr/bin/env python3
"""
verify_output.py — 回读校验生成的试卷，确保结构正确、答案未泄漏。

检查项：
    1. 学生卷题号数量与 spec 一致
    2. 学生卷不含答案（无「【答案】」「答案速查表」）
    3. 答案卷含速查表与逐题解析，题号数量与 spec 一致
    4. 两个文件页脚都含 PAGE / NUMPAGES 域

用法：
    python verify_output.py --spec <spec.json> --student <学生卷.docx> --answer <答案卷.docx>
兼容：Python 3.9+
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from docx import Document
except ImportError:
    sys.exit("缺少依赖 python-docx，请先运行：pip install python-docx")

NUMBERED = re.compile(r"^\s*(\d+)\.\s")

# 供测试导入使用
def count_numbered(paragraphs):
    return sum(1 for p in paragraphs if NUMBERED.match(p))


def footer_has_field(doc, field_name):
    """检查页脚 XML 中是否含指定域指令（PAGE / NUMPAGES），按词精确匹配避免 PAGE 命中 NUMPAGES。"""
    for section in doc.sections:
        for paragraph in section.footer.paragraphs:
            for node in paragraph._p.iter():
                if node.tag.endswith("}instrText") and node.text:
                    if field_name in node.text.upper().split():
                        return True
    return False


def main():
    ap = argparse.ArgumentParser(description="回读校验试卷结构")
    ap.add_argument("--spec", required=True, help="spec.json 路径")
    ap.add_argument("--student", required=True, help="学生卷 docx")
    ap.add_argument("--answer", required=True, help="答案卷 docx")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    student_path = Path(args.student)
    answer_path = Path(args.answer)

    for p in (spec_path, student_path, answer_path):
        if not p.exists():
            sys.exit(f"文件不存在: {p}")

    with spec_path.open("r", encoding="utf-8") as f:
        spec = json.load(f)

    expected = 0
    for sec in spec.get("sections") or []:
        if isinstance(sec, dict):
            expected += len([q for q in (sec.get("questions") or []) if isinstance(q, dict)])

    student = Document(str(student_path))
    answer = Document(str(answer_path))

    student_paras = [p.text for p in student.paragraphs]
    answer_paras = [p.text for p in answer.paragraphs]

    student_count = count_numbered(student_paras)
    # 答案卷以「【答案】」标记计数，避免解析正文恰好以数字开头造成误计
    answer_count = sum(1 for p in answer_paras if "【答案】" in p)
    student_text = "\n".join(student_paras)
    answer_text = "\n".join(answer_paras)

    student_has_page = footer_has_field(student, "PAGE") and footer_has_field(student, "NUMPAGES")
    answer_has_page = footer_has_field(answer, "PAGE") and footer_has_field(answer, "NUMPAGES")

    def detail(ok, ok_msg, fail_msg):
        return ok_msg if ok else fail_msg

    checks = [
        ("题量一致", student_count == expected,
         detail(student_count == expected,
                f"spec {expected} 题，学生卷 {student_count} 题",
                f"spec {expected} 题，学生卷仅识别到 {student_count} 题")),
        ("学生卷无答案泄漏",
         "【答案】" not in student_text and "答案速查表" not in student_text,
         detail("【答案】" not in student_text and "答案速查表" not in student_text,
                "未发现答案标记", "学生卷出现答案标记")),
        ("答案卷含速查表", "答案速查表" in answer_text,
         detail("答案速查表" in answer_text, "已包含", "缺少「答案速查表」")),
        ("答案卷题量一致", answer_count == expected,
         detail(answer_count == expected,
                f"spec {expected} 题，答案卷 {answer_count} 题",
                f"应有 {expected} 处【答案】，实际 {answer_count} 处")),
        ("学生卷页码域", student_has_page,
         detail(student_has_page, "PAGE/NUMPAGES 域存在", "缺少 PAGE/NUMPAGES 域")),
        ("答案卷页码域", answer_has_page,
         detail(answer_has_page, "PAGE/NUMPAGES 域存在", "缺少 PAGE/NUMPAGES 域")),
    ]

    failed = 0
    print("=== 回读校验 ===")
    for name, passed, detail in checks:
        print(f"  {'✓' if passed else '✗'} {name}：{detail}")
        if not passed:
            failed += 1

    if failed:
        print(f"\n校验未通过：{failed} 项失败")
        sys.exit(1)
    print("\n✓ 全部通过")


if __name__ == "__main__":
    main()
