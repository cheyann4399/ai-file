"""
文档解析模块：支持 TXT、PDF、Word、Excel、CSV
"""
from pathlib import Path
from typing import List

import pandas as pd
from docx import Document
from PyPDF2 import PdfReader


def _clean_text(text: str) -> str:
    """过滤乱码、空值，保留有效文本"""
    if not text or not isinstance(text, str):
        return ""
    # 移除控制字符和多余空白
    cleaned = "".join(c for c in text if c.isprintable() or c in "\n\r\t")
    return " ".join(cleaned.split())


def parse_txt(path: Path) -> List[str]:
    """解析 TXT：提取纯文本，按段落返回（非结构化）"""
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        content = path.read_text(encoding="gbk", errors="ignore")
    text = _clean_text(content)
    if not text:
        return []
    return [text]  # 作为整块返回，后续切分


def parse_pdf(path: Path) -> List[str]:
    """解析 PDF：提取文本（非结构化）"""
    reader = PdfReader(str(path))
    parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            parts.append(_clean_text(text))
    return ["\n".join(parts)] if parts else []


def parse_docx(path: Path) -> List[str]:
    """解析 Word：提取段落文本（非结构化）"""
    doc = Document(str(path))
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(_clean_text(para.text))
    # 表格
    for table in doc.tables:
        for row in table.rows:
            cells = [_clean_text(c.text) for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return ["\n".join(parts)] if parts else []


def parse_excel(path: Path) -> List[str]:
    """解析 Excel/CSV：按行提取（结构化，每行一个片段）"""
    ext = path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(path, encoding="utf-8", errors="ignore", dtype=str)
    else:
        df = pd.read_excel(path, sheet_name=None, dtype=str)
        # 合并所有 sheet
        parts = []
        for _name, sheet in df.items():
            for _, row in sheet.iterrows():
                cells = [str(v).strip() for v in row.values if pd.notna(v) and str(v).strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return parts

    parts = []
    for _, row in df.iterrows():
        cells = [str(v).strip() for v in row.values if pd.notna(v) and str(v).strip()]
        if cells:
            parts.append(" | ".join(cells))
    return parts


def parse_document(path: Path) -> List[str]:
    """
    根据扩展名选择解析器，返回文本片段列表。
    非结构化（TXT/PDF/Word）：返回整块文本，供后续按 500 字符切分；
    结构化（Excel/CSV）：返回按行拆分的列表。
    """
    ext = path.suffix.lower()
    if ext == ".txt":
        return parse_txt(path)
    if ext == ".pdf":
        return parse_pdf(path)
    if ext == ".docx":
        return parse_docx(path)
    if ext in (".xlsx", ".xls", ".csv"):
        return parse_excel(path)
    raise ValueError(f"不支持的格式: {ext}")
