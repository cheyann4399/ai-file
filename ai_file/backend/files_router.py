import logging
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from database import BASE_DIR, get_db, update_file_status_sync
from models import FileRecord

router = APIRouter()
logger = logging.getLogger(__name__)

UPLOAD_DIR = BASE_DIR / "storage"
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx", ".xlsx", ".xls", ".csv"}


class FileUploadResponse(BaseModel):
    id: int
    original_filename: str
    size: int
    status: str
    stored_path: str
    text_preview: Optional[str] = None


class FileListItem(BaseModel):
    id: int
    original_filename: str
    size: int
    status: str
    created_at: str


@router.get("/files", response_model=list[FileListItem])
async def list_files(db: AsyncSession = Depends(get_db)):
    """获取文件列表，按上传时间倒序"""
    from sqlalchemy import select

    result = await db.execute(
        select(FileRecord).order_by(FileRecord.created_at.desc())
    )
    rows = result.scalars().all()
    return [
        FileListItem(
            id=r.id,
            original_filename=r.original_filename,
            size=r.size,
            status=r.status,
            created_at=r.created_at.isoformat() if r.created_at else "",
        )
        for r in rows
    ]


def _run_rag_processing(file_id: int, file_path: str, file_name: str) -> None:
    """后台执行 RAG 预处理，更新文件状态。任何异常都会将状态置为 failed 并打日志"""
    from services.rag_pipeline import process_document

    try:
        ok, msg = process_document(file_path, file_id, file_name)
        update_file_status_sync(file_id, "done" if ok else "failed")
        if ok:
            logger.info(f"文件 {file_name} (id={file_id}) RAG 处理成功")
        else:
            logger.warning(f"文件 {file_name} (id={file_id}) RAG 处理失败: {msg}")
    except Exception as e:
        logger.exception(f"文件 {file_name} (id={file_id}) RAG 处理异常: {e}")
        update_file_status_sync(file_id, "failed")


@router.post("/upload", response_model=FileUploadResponse)
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """
    接收上传文件，做基础校验与存储，并写入 SQLite。
    上传成功后后台自动触发 RAG 预处理（解析->切分->向量化->ChromaDB）。
    """
    original_name = file.filename
    if not original_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文件名不能为空")

    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="支持格式：TXT、PDF、Word、Excel、CSV，请检查文件扩展名。",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}{ext}"
    stored_path = UPLOAD_DIR / stored_name

    size = 0
    try:
        with stored_path.open("wb") as dest:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_FILE_SIZE:
                    stored_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="文件过大，单文件最大仅支持 100MB。",
                    )
                dest.write(chunk)
    finally:
        await file.close()

    record = FileRecord(
        original_filename=original_name,
        stored_path=str(stored_path),
        size=size,
        mime_type=file.content_type,
        status="processing",
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    background_tasks.add_task(
        _run_rag_processing,
        file_id=record.id,
        file_path=str(stored_path),
        file_name=original_name,
    )

    text_preview: Optional[str] = None
    try:
        if ext == ".txt":
            content = stored_path.read_text(encoding="utf-8", errors="ignore")
            text_preview = content[:1000]
    except Exception:
        text_preview = None

    return FileUploadResponse(
        id=record.id,
        original_filename=record.original_filename,
        size=record.size,
        status="processing",
        stored_path=record.stored_path,
        text_preview=text_preview,
    )

