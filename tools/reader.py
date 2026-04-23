"""
tools/reader.py — read_file MCP ツール

指定されたファイルのテキスト内容を返す。
Office 系ファイル・PDF はテキスト抽出を行う。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 定数
# ---------------------------------------------------------------------------

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

# プレーンテキストとして読み込む拡張子
PLAIN_TEXT_EXTENSIONS = {
    ".txt", ".md", ".csv", ".log", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".conf", ".py", ".js", ".ts",
    ".jsx", ".tsx", ".html", ".htm", ".xml", ".css", ".scss",
    ".sass", ".less", ".sh", ".bash", ".zsh", ".bat", ".ps1",
    ".rb", ".go", ".rs", ".java", ".c", ".cpp", ".h", ".hpp",
    ".cs", ".php", ".swift", ".kt", ".r", ".sql", ".tex",
    ".rst", ".env", ".gitignore", ".dockerfile",
}


# ---------------------------------------------------------------------------
# パス検証ヘルパー
# ---------------------------------------------------------------------------

def _resolve_and_validate(path_arg: str, root: str) -> Path:
    """
    path_arg を解決して root 配下であることを確認する。
    root 相対パスまたは絶対パスを受け付ける。
    """
    real_root = Path(os.path.realpath(root))

    candidate = Path(path_arg)
    if not candidate.is_absolute():
        candidate = real_root / candidate

    real_candidate = Path(os.path.realpath(str(candidate)))

    try:
        real_candidate.relative_to(real_root)
    except ValueError:
        raise ValueError(
            f"パスがルートディレクトリの範囲外です: {path_arg!r} "
            f"(root={real_root})"
        )

    return real_candidate


# ---------------------------------------------------------------------------
# エンコーディング検出ヘルパー
# ---------------------------------------------------------------------------

def _detect_encoding(raw: bytes) -> str:
    """chardet でエンコーディングを推定する。失敗時は utf-8 を返す。"""
    try:
        import chardet
        result = chardet.detect(raw)
        enc = result.get("encoding") or "utf-8"
        return enc
    except ImportError:
        return "utf-8"


def _decode_bytes(raw: bytes, encoding: str) -> tuple[str, str]:
    """
    raw バイト列を文字列にデコードする。
    encoding が "auto" の場合は chardet で自動判定する。
    (decoded_text, actual_encoding) を返す。
    """
    if encoding.lower() == "auto":
        actual_enc = _detect_encoding(raw)
    else:
        actual_enc = encoding

    try:
        text = raw.decode(actual_enc, errors="replace")
    except (LookupError, UnicodeDecodeError):
        text = raw.decode("utf-8", errors="replace")
        actual_enc = "utf-8"

    return text, actual_enc


# ---------------------------------------------------------------------------
# ファイル種別ごとの読み込み処理
# ---------------------------------------------------------------------------

def _read_plain_text(file_path: Path, encoding: str) -> tuple[str, str]:
    """プレーンテキストファイルを読み込む。"""
    raw = file_path.read_bytes()
    return _decode_bytes(raw, encoding)


def _read_docx(file_path: Path) -> str:
    """python-docx で .docx の本文段落を抽出する。"""
    try:
        from docx import Document  # type: ignore
    except ImportError:
        raise ImportError("python-docx がインストールされていません: pip install python-docx")

    doc = Document(str(file_path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n".join(paragraphs)


def _read_xlsx(file_path: Path) -> str:
    """openpyxl で .xlsx のシートとセル内容を抽出する。"""
    try:
        import openpyxl  # type: ignore
    except ImportError:
        raise ImportError("openpyxl がインストールされていません: pip install openpyxl")

    wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)
    lines: list[str] = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        lines.append(f"=== シート: {sheet_name} ===")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            # 空行はスキップ
            if any(c.strip() for c in cells):
                lines.append("\t".join(cells))
    wb.close()
    return "\n".join(lines)


def _read_xls(file_path: Path) -> str:
    """xlrd で .xls のシートとセル内容を抽出する。"""
    try:
        import xlrd  # type: ignore
    except ImportError:
        raise ImportError("xlrd がインストールされていません: pip install xlrd")

    wb = xlrd.open_workbook(str(file_path))
    lines: list[str] = []
    for sheet in wb.sheets():
        lines.append(f"=== シート: {sheet.name} ===")
        for row_idx in range(sheet.nrows):
            cells = [str(sheet.cell_value(row_idx, col)) for col in range(sheet.ncols)]
            if any(c.strip() for c in cells):
                lines.append("\t".join(cells))
    return "\n".join(lines)


def _read_pptx(file_path: Path) -> str:
    """python-pptx で .pptx の各スライドのテキストを抽出する。"""
    try:
        from pptx import Presentation  # type: ignore
    except ImportError:
        raise ImportError("python-pptx がインストールされていません: pip install python-pptx")

    prs = Presentation(str(file_path))
    lines: list[str] = []
    for slide_num, slide in enumerate(prs.slides, start=1):
        lines.append(f"=== スライド {slide_num} ===")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        lines.append(text)
    return "\n".join(lines)


def _read_pdf(file_path: Path) -> str:
    """pdfminer.six で .pdf のテキストレイヤーを抽出する。"""
    try:
        from pdfminer.high_level import extract_text  # type: ignore
    except ImportError:
        raise ImportError("pdfminer.six がインストールされていません: pip install pdfminer.six")

    text = extract_text(str(file_path))
    return text or ""


# ---------------------------------------------------------------------------
# メイン処理
# ---------------------------------------------------------------------------

async def read_file_impl(root: str, path: str, encoding: str = "auto") -> dict[str, Any]:
    """
    read_file ツールの実装。
    解決したパスのファイルを読み込み、内容を含む dict を返す。
    """
    real_path = _resolve_and_validate(path, root)

    if not real_path.exists():
        raise FileNotFoundError(f"ファイルが見つかりません: {path!r}")
    if not real_path.is_file():
        raise ValueError(f"指定されたパスはファイルではありません: {path!r}")

    size_bytes = real_path.stat().st_size
    if size_bytes > MAX_FILE_SIZE:
        raise ValueError(
            f"ファイルサイズが上限 ({MAX_FILE_SIZE // 1024 // 1024} MB) を超えています: "
            f"{size_bytes} bytes ({path!r})"
        )

    suffix = real_path.suffix.lower()
    actual_encoding = encoding
    content: str

    try:
        if suffix in PLAIN_TEXT_EXTENSIONS:
            content, actual_encoding = _read_plain_text(real_path, encoding)

        elif suffix == ".docx":
            content = _read_docx(real_path)
            actual_encoding = "utf-8"

        elif suffix == ".xlsx":
            content = _read_xlsx(real_path)
            actual_encoding = "utf-8"

        elif suffix == ".xls":
            content = _read_xls(real_path)
            actual_encoding = "utf-8"

        elif suffix == ".pptx":
            content = _read_pptx(real_path)
            actual_encoding = "utf-8"

        elif suffix == ".pdf":
            content = _read_pdf(real_path)
            actual_encoding = "utf-8"

        else:
            # 未対応バイナリ: エラーメッセージを返却
            content = (
                f"[非対応ファイル形式] 拡張子 '{suffix}' のファイルは "
                "テキスト抽出に対応していません。"
            )
            actual_encoding = "n/a"

    except (ImportError, Exception) as exc:
        content = f"[読み込みエラー] {type(exc).__name__}: {exc}"
        actual_encoding = "n/a"

    # root からの相対パスを返却
    real_root = Path(os.path.realpath(root))
    try:
        rel_path = str(real_path.relative_to(real_root))
    except ValueError:
        rel_path = str(real_path)

    return {
        "path": rel_path,
        "content": content,
        "encoding": actual_encoding,
        "size_bytes": size_bytes,
    }