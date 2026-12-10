#!/usr/bin/env python3
"""
validate_bank.py — 校验本地题库文件格式（CSV / TSV / JSON）。

必填字段：id, subject, stem, answer, knowledge_points, difficulty, score, source_type
可选字段：options, analysis, source_url, grade, images

用法：
    python validate_bank.py --bank <题库.csv|题库.json>
兼容：Python 3.9+
"""

import argparse
import csv
import json
import sys
from pathlib import Path

REQUIRED = ["id", "subject", "stem", "answer",
            "knowledge_points", "difficulty", "score", "source_type"]
ALLOWED_SOURCE_TYPES = {"web", "ai_generated", "local_bank"}
ALLOWED_DIFFICULTY = {"基础", "中档", "较难", "困难", "容易", "中等", "难"}


def read_bank(path):
    """读取题库，返回 list[dict]；结构不合法时给出可读错误。"""
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as exc:
            sys.exit(f"JSON 格式错误: {exc}")
        if isinstance(data, dict):
            data = data.get("questions")
        if not isinstance(data, list):
            sys.exit("JSON 顶层应为数组，或含 questions 数组的对象")
        if not all(isinstance(q, dict) for q in data):
            sys.exit("JSON 中每道题都必须是对象 {...}")
        return data

    if suffix in (".csv", ".tsv"):
        delim = "\t" if suffix == ".tsv" else ","
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f, delimiter=delim))

    sys.exit(f"不支持的题库格式: {suffix}（支持 .json / .csv / .tsv）")


def main():
    ap = argparse.ArgumentParser(description="校验本地题库格式")
    ap.add_argument("--bank", required=True, help="题库文件路径 (.json/.csv/.tsv)")
    args = ap.parse_args()

    path = Path(args.bank)
    if not path.exists():
        sys.exit(f"题库文件不存在: {path}")
    rows = read_bank(path)
    if not rows:
        sys.exit("题库为空")

    errors = []
    warnings = []
    seen_ids = set()

    for i, q in enumerate(rows, 1):
        for field in REQUIRED:
            if q.get(field) in (None, ""):
                errors.append(f"题{i}: 缺少必填字段 {field}")

        qid = q.get("id")
        if qid:
            if qid in seen_ids:
                errors.append(f"题{i}: id 重复 ({qid})")
            seen_ids.add(qid)

        st = q.get("source_type")
        if st and st not in ALLOWED_SOURCE_TYPES:
            errors.append(f"题{i}: source_type 非法 ({st})")
        if st == "web" and not q.get("source_url"):
            errors.append(f"题{i}: 来源为 web 但缺少 source_url")

        diff = q.get("difficulty")
        if diff and diff not in ALLOWED_DIFFICULTY:
            warnings.append(f"题{i}: 难度写法不在建议集合内 ({diff})")

        try:
            float(str(q.get("score", "")).strip())
        except ValueError:
            if q.get("score") not in (None, ""):
                errors.append(f"题{i}: score 不是数字 ({q.get('score')})")

    if warnings:
        print(f"警告 {len(warnings)} 条：")
        for w in warnings:
            print("  ⚠ " + w)

    if errors:
        print(f"校验失败，共 {len(errors)} 个问题：")
        for e in errors:
            print("  ✗ " + e)
        sys.exit(1)

    print(f"✓ 校验通过：{len(rows)} 道题，字段完整、id 唯一、来源合法。")


if __name__ == "__main__":
    main()
