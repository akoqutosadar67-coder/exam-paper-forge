#!/usr/bin/env python3
"""
冒烟测试：验证组卷主链路能跑通，且确认闸门、校验、去重按预期工作。

运行：
    python tests/test_smoke.py
兼容：Python 3.9+
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SAMPLE = ROOT / "examples" / "sample_spec.json"


def run(script, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, cwd=str(ROOT),
    )


class TestSmoke(unittest.TestCase):
    def test_preflight_gate_does_not_write(self):
        """不带 --confirmed 时只预检，不写任何文件。"""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            result = run("build_paper.py", "--spec", str(SAMPLE), "--out-dir", str(out))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(out.exists() and any(out.iterdir()))

    def test_render_and_verify(self):
        """带 --confirmed 生成两个 docx，并通过回读校验。"""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            result = run("build_paper.py", "--spec", str(SAMPLE),
                         "--out-dir", str(out), "--confirmed")
            self.assertEqual(result.returncode, 0, result.stderr)

            students = list(out.glob("*_学生卷.docx"))
            answers = list(out.glob("*_答案卷.docx"))
            self.assertEqual(len(students), 1)
            self.assertEqual(len(answers), 1)

            verify = run("verify_output.py", "--spec", str(SAMPLE),
                         "--student", str(students[0]), "--answer", str(answers[0]))
            self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)

    def test_dedupe_clean_sample(self):
        result = run("dedupe.py", "--spec", str(SAMPLE))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_dedupe_detects_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            dup = json.loads(SAMPLE.read_text(encoding="utf-8"))
            q = dup["sections"][0]["questions"][0]
            dup["sections"][0]["questions"].append(dict(q))
            dup["sections"][0]["subtotal"] = 15
            dup["meta"]["total_score"] = 40
            path = Path(tmp) / "dup.json"
            path.write_text(json.dumps(dup, ensure_ascii=False), encoding="utf-8")

            result = run("dedupe.py", "--spec", str(path))
            self.assertEqual(result.returncode, 1, "重复题应被检出")
            self.assertIn("疑似重复", result.stdout)

    def test_validate_bank_json_and_csv(self):
        for name in ("sample_bank.json", "question_bank_template.csv"):
            result = run("validate_bank.py", "--bank", str(ROOT / "assets" / name))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_total_score_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            broken = json.loads(SAMPLE.read_text(encoding="utf-8"))
            broken["meta"]["total_score"] = 999
            path = Path(tmp) / "broken.json"
            path.write_text(json.dumps(broken, ensure_ascii=False), encoding="utf-8")
            result = run("build_paper.py", "--spec", str(path),
                         "--out-dir", str(Path(tmp) / "out"), "--confirmed")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("总分", result.stdout)

    def test_fallback_subtotal_and_kp_string(self):
        """无题型说明时自动补小计；知识点用字符串时按顿号拆分而非按字拆。"""
        from docx import Document

        with tempfile.TemporaryDirectory() as tmp:
            spec = json.loads(SAMPLE.read_text(encoding="utf-8"))
            spec["sections"][0].pop("instruction", None)
            spec["sections"][0]["questions"][0]["knowledge_points"] = "集合的运算、交集"

            path = Path(tmp) / "spec.json"
            path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

            out = Path(tmp) / "out"
            result = run("build_paper.py", "--spec", str(path),
                         "--out-dir", str(out), "--confirmed")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            student = Document(str(next(out.glob("*_学生卷.docx"))))
            answer = Document(str(next(out.glob("*_答案卷.docx"))))
            student_text = "\n".join(p.text for p in student.paragraphs)
            answer_text = "\n".join(p.text for p in answer.paragraphs)

            self.assertIn("本大题共 2 小题，共 10 分", student_text)
            self.assertIn("集合的运算、交集", answer_text)
            self.assertNotIn("集、合、的", answer_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
