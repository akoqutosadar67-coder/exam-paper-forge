#!/usr/bin/env python3
"""
docx_to_pdf.py — 把目录下的 docx 批量转成 PDF。

转换顺序：
    1) LibreOffice (soffice)
    2) Windows 上已注册的 Word.Application COM（本机 WPS 兼容此 ProgID）

COM 采用「整批复用一个 Word 实例」的方式，避免逐个 Dispatch 触发 RPC 不可用。
失败时明确报错并保留 docx，不谎报成功。

用法：
    python docx_to_pdf.py --dir <输出目录>
    python docx_to_pdf.py --dir <输出目录> --file <单个docx>
兼容：Python 3.9+
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

SOFFICE_CANDIDATES = [
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/usr/bin/soffice",
    "/usr/local/bin/soffice",
]


def find_soffice():
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    for candidate in SOFFICE_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return None


def _clear_stale(pdf: Path):
    if pdf.exists():
        try:
            pdf.unlink()
        except OSError:
            pass


def _valid(pdf: Path) -> bool:
    return pdf.exists() and pdf.stat().st_size > 0


def convert_with_soffice(docx: Path, outdir: Path):
    exe = find_soffice()
    if not exe:
        return False, "未找到 LibreOffice (soffice)"
    pdf = outdir / (docx.stem + ".pdf")
    _clear_stale(pdf)
    try:
        subprocess.run(
            [exe, "--headless", "--norestore", "--convert-to", "pdf",
             "--outdir", str(outdir), str(docx)],
            check=True, timeout=180,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as exc:
        return False, f"LibreOffice 转换失败（退出码 {exc.returncode}）"
    except subprocess.TimeoutExpired:
        return False, "LibreOffice 转换超时"
    if not _valid(pdf):
        return False, "LibreOffice 未产出有效 PDF"
    return True, ""


def convert_batch_with_com(docxs, progress=None):
    """整批复用一个 Word 实例转换。返回 {docx: (ok, reason)}。"""
    results = {}
    if sys.platform != "win32":
        return {d: (False, "非 Windows 平台，跳过 COM 转换") for d in docxs}
    try:
        import win32com.client  # noqa
    except ImportError:
        return {d: (False, "未安装 pywin32（pip install pywin32）") for d in docxs}

    app = None
    try:
        app = win32com.client.Dispatch("Word.Application")
        app.Visible = False
        app.DisplayAlerts = 0
    except Exception as exc:
        return {d: (False, f"无法启动 Word/WPS COM: {exc}") for d in docxs}

    try:
        for docx in docxs:
            if progress:
                progress(docx)
            pdf = docx.parent / (docx.stem + ".pdf")
            _clear_stale(pdf)
            ok, reason = False, ""
            for attempt in range(2):  # RPC 抖动时重试一次
                doc = None
                try:
                    doc = app.Documents.Open(str(docx))
                    doc.ExportAsFixedFormat(str(pdf), 17)  # 17 = wdExportFormatPDF
                    ok = _valid(pdf)
                    reason = "" if ok else "COM 未产出有效 PDF"
                except Exception as exc:
                    ok, reason = False, f"COM 转换异常: {exc}"
                finally:
                    if doc is not None:
                        try:
                            doc.Close(False)
                        except Exception:
                            pass
                if ok:
                    break
                time.sleep(1)
            results[docx] = (ok, reason)
    finally:
        if app is not None:
            try:
                app.Quit()
            except Exception:
                pass
    return results


def main():
    ap = argparse.ArgumentParser(description="docx → PDF 批量转换")
    ap.add_argument("--dir", required=True, help="待转换 docx 所在目录")
    ap.add_argument("--file", help="仅转换指定文件名（位于 --dir 下）")
    args = ap.parse_args()

    directory = Path(args.dir)
    if not directory.is_dir():
        sys.exit(f"目录不存在: {directory}")

    docxs = [directory / args.file] if args.file else sorted(directory.glob("*.docx"))
    docxs = [d.resolve() for d in docxs if d.exists()]
    if not docxs:
        sys.exit("没有找到需要转换的 docx 文件")

    results = {}
    print("尝试 LibreOffice ...")
    for docx in docxs:
        ok, reason = convert_with_soffice(docx, docx.parent)
        results[docx] = (ok, reason)
        if ok:
            print(f"  ✓ {docx.name}")

    remaining = [d for d in docxs if not results[d][0]]
    if remaining:
        if find_soffice():
            print("LibreOffice 未能转换全部文件，尝试 COM ...")
        else:
            print("未找到 LibreOffice，尝试 Word/WPS COM ...")

        def progress(d):
            print(f"  转换中: {d.name}")

        com_results = convert_batch_with_com(remaining, progress)
        results.update(com_results)

    ok_count, failed = 0, []
    print("\n=== 结果 ===")
    for docx in docxs:
        ok, reason = results[docx]
        if ok:
            print(f"  ✓ {docx.name} → {docx.stem}.pdf")
            ok_count += 1
        else:
            print(f"  ✗ {docx.name}：{reason or '未知原因'}")
            failed.append(docx.name)

    print(f"\n完成：成功 {ok_count}，失败 {len(failed)}")
    if failed:
        print("失败文件：" + "、".join(failed))
        print("提示：安装 LibreOffice，或在 Windows 上确认已安装 WPS/Word；"
              "也可直接用 Word 打开 docx 另存为 PDF。")
        sys.exit(1)


if __name__ == "__main__":
    main()
