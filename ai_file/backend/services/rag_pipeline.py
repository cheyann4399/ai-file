"""
RAG 预处理管道：解析 -> 切分 -> 向量化 -> 存入 ChromaDB
"""
import logging
from pathlib import Path
from typing import List, Optional, Tuple

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from services.document_parser import parse_document
from services.text_splitter import split_content

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_DIR = BASE_DIR / "chroma_db"
EMBEDDING_MODEL = "BAAI/bge-small-zh-v1.5"

# 懒加载模型与 Chroma 客户端（使用 Optional 兼容 Python 3.9）
_model: Optional[SentenceTransformer] = None
_chroma_client: Optional[chromadb.PersistentClient] = None
_collection_name = "documents"


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        logger.info("加载 BGE-small-zh 模型...")
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model


def _get_chroma() -> chromadb.PersistentClient:
    global _chroma_client
    if _chroma_client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
    return _chroma_client


def process_document(
    file_path: str,
    file_id: int,
    file_name: str,
) -> Tuple[bool, str]:
    """
    执行完整 RAG 预处理流程。
    返回 (success, message)。
    """
    path = Path(file_path)
    if not path.exists():
        return False, "文件不存在"

    ext = path.suffix.lower()
    is_structured = ext in (".xlsx", ".xls", ".csv")

    try:
        # 1. 解析
        parts = parse_document(path)
        if not parts:
            return False, "文档内容无法识别或为空"

        # 2. 切分
        chunks = split_content(parts, is_structured)
        if not chunks:
            return False, "切分后无有效片段"

        # 3. 向量化
        model = _get_model()
        embeddings = model.encode(chunks, normalize_embeddings=True)

        # 4. 存入 ChromaDB
        client = _get_chroma()
        coll = client.get_or_create_collection(
            _collection_name,
            metadata={"hnsw:space": "cosine"},
        )

        ids = [f"{file_id}_{i}" for i in range(len(chunks))]
        metadatas = [
            {"file_id": str(file_id), "file_name": file_name}
            for _ in chunks
        ]

        coll.add(
            ids=ids,
            embeddings=embeddings.tolist(),
            documents=chunks,
            metadatas=metadatas,
        )

        logger.info(f"文件 {file_name} (id={file_id}) 处理完成，共 {len(chunks)} 个片段")
        return True, "处理完成"

    except ValueError as e:
        logger.warning(f"解析失败 {file_name}: {e}")
        return False, str(e)
    except Exception as e:
        logger.exception(f"处理异常 {file_name}: {e}")
        return False, f"处理异常: {e}"
