"""
文本切分：非结构化按 500 字符切分，结构化已按行拆分则保持
"""
from typing import List

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


def split_unstructured(text: str) -> List[str]:
    """按 500 字符切分非结构化文本，overlap 50"""
    if not text or not text.strip():
        return []
    text = text.strip()
    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - CHUNK_OVERLAP
        if start >= len(text):
            break
    return chunks


def split_content(parts: List[str], is_structured: bool) -> List[str]:
    """
    parts: 解析器返回的片段列表
    is_structured: Excel/CSV 为 True（已按行），TXT/PDF/Word 为 False
    """
    if is_structured:
        return [p.strip() for p in parts if p and p.strip()]
    # 非结构化：合并后按 500 字符切分
    merged = "\n".join(parts)
    return split_unstructured(merged)
