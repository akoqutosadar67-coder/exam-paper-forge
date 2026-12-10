#!/usr/bin/env python3
"""
dedupe.py — 检测 spec.json 或题库 JSON 内题干的重复与高度相似。

做法：题干归一化（去空白/标点/题号）后两两算 SequenceMatcher 相似度，
超过阈值即报告。默认阈值 0.85，适合几十道题的单套卷。

用法：
    python dedupe.py --spec <spec.json> [--threshold 0.85]
    python dedupe.py --bank <question_bank.json> [--threshold 0.85]
兼容：Python 3.9+
"""

import argparse
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

PUNCT = re.compile(r"[\s，。、；：？！（）()\[\]{}《》<>“”\"'’‘,.;:?!\-_/\\|~`]+")
# 只去掉「1.」「2、」「(3)」这类题号，避免误删题干开头的数字
NUMBER_PREFIX = re.compile(r"^\s*(?:\(\d+\)|（\d+）|\d+\s*[.、．)）])\s*")


def normalize(text):
    text = NUMBER_PREFIX.sub("", str(text or ""))
    text = PUNCT.sub("", text)
    return text.lower()


def iter_questions(data):
    """兼容 spec.json 和题库 json 两种结构，产出 (标识, 题干)。"""
    if isinstance(data, dict) and isinstance(data.get("sections"), list):
        n = 0
        for si, sec in enumerate(data["sections"], 1):
            if not isinstance(sec, dict):
                continue
            for qi, q in enumerate(sec.get("questions") or [], 1):
                if not isinstance(q, dict):
                    continue
                n += 1
                yield f"第{si}部分-{qi}(全局{n})", q.get("stem", "")
    elif isinstance(data, dict) and isinstance(data.get("questions"), list):
        for i, q in enumerate(data["questions"], 1):
            if isinstance(q, dict):
                yield f"题{i}", q.get("stem", "")
    elif isinstance(data, list):
        for i, q in enumerate(data, 1):
            if isinstance(q, dict):
                yield f"题{i}", q.get("stem", "")
            else:
                yield f"题{i}", str(q)
    else:
        sys.exit("无法识别的 JSON 结构：需要 spec（含 sections）或题库（含 questions）")


def find_duplicates(items, threshold):
    normed = [(label, normalize(stem), stem) for label, stem in items]
    hits = []
    for i in range(len(normed)):
        for j in range(i + 1, len(normed)):
            a, b = normed[i], normed[j]
            if not a[1] or not b[1]:
                continue
            ratio = SequenceMatcher(None, a[1], b[1]).ratio()
            if ratio >= threshold:
                hits.append((a[0], b[0], ratio, a[2], b[2]))
    return hits


def main():
    ap = argparse.ArgumentParser(description="题目去重查重")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--spec", help="spec.json 路径")
    g.add_argument("--bank", help="题库 json 路径")
    ap.add_argument("--threshold", type=float, default=0.85,
                    help="相似度阈值 0~1，默认 0.85")
    args = ap.parse_args()

    if not 0 < args.threshold <= 1:
        sys.exit("阈值必须在 (0, 1] 之间")

    path = Path(args.spec or args.bank)
    if not path.exists():
        sys.exit(f"文件不存在: {path}")
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        sys.exit(f"JSON 格式错误: {exc}")

    items = list(iter_questions(data))
    if not items:
        sys.exit("未找到任何题目，请检查 JSON 结构")

    hits = find_duplicates(items, args.threshold)

    print(f"共检查 {len(items)} 道题，阈值 {args.threshold}")
    if not hits:
        print("✓ 未发现重复或高度相似题目")
        return

    print(f"✗ 发现 {len(hits)} 组疑似重复：")
    for a, b, ratio, stem_a, stem_b in hits:
        print(f"\n  [{a}] vs [{b}]  相似度 {ratio:.2f}")
        print(f"    A: {str(stem_a)[:70]}")
        print(f"    B: {str(stem_b)[:70]}")
    sys.exit(1)


if __name__ == "__main__":
    main()
