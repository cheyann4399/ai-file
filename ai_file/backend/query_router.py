"""
RAG 查询接口：POST /query，分步状态 + 结果
"""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from datetime import datetime
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import ApiConfig, QueryRecord
from services.rag_query import run_rag_query
from utils.crypto import decrypt_config

router = APIRouter(tags=["query"])
logger = logging.getLogger(__name__)


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=200, description="自然语言查询")


class SourceItem(BaseModel):
    file_name: str
    snippet: str


class QueryResponse(BaseModel):
    status: str  # done | error
    answer: str = ""
    sources: list = []
    elapsed_seconds: float = 0
    message: str = ""  # error 时使用


class QueryHistoryItem(BaseModel):
    id: int
    query: str
    status: str
    answer_preview: str = ""
    created_at: datetime


class QueryHistoryResponse(BaseModel):
    items: list[QueryHistoryItem]


@router.post("/query", response_model=QueryResponse)
async def query(body: QueryRequest, db: AsyncSession = Depends(get_db)):
    """
    RAG 查询：向量检索 + 大模型生成。
    分步状态通过日志输出：searching -> processing -> done/error
    """
    # 1. 获取 API 配置
    result = await db.execute(select(ApiConfig).limit(1))
    row = result.scalars().first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请先配置大模型 API",
        )

    plain = decrypt_config(row.encrypted_payload)
    if not plain:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API 配置解析失败",
        )
    api_config = json.loads(plain)
    api_config["vendor"] = row.vendor

    # 2. 执行 RAG 查询（内部依次输出 searching -> processing -> done/error）
    try:
        answer, sources, elapsed = run_rag_query(body.query.strip(), api_config)
    except Exception as e:
        logger.exception("[query] status=error, 异常: %s", e)
        # 记录失败查询
        db.add(
            QueryRecord(
                query=body.query.strip(),
                status="error",
                answer_preview=f"查询异常: {str(e)}"[:500],
            )
        )
        await db.commit()
        return QueryResponse(
            status="error",
            message=f"查询异常: {str(e)}",
            sources=[],
            elapsed_seconds=0,
        )

    # 3. 根据结果返回 done 或 error，并记录查询历史
    is_error = "API 调用失败" in answer or "未找到相关数据" in answer
    status_str = "error" if is_error else "done"

    db.add(
        QueryRecord(
            query=body.query.strip(),
            status=status_str,
            answer_preview=answer[:500],
        )
    )
    await db.commit()

    if is_error:
        logger.info("[query] status=error, %s", answer)
        return QueryResponse(
            status="error",
            answer=answer,
            sources=[{"file_name": s["file_name"], "snippet": s["snippet"]} for s in sources],
            elapsed_seconds=elapsed,
            message=answer,
        )

    return QueryResponse(
        status="done",
        answer=answer,
        sources=[{"file_name": s["file_name"], "snippet": s["snippet"]} for s in sources],
        elapsed_seconds=elapsed,
    )


@router.get("/query/history", response_model=QueryHistoryResponse)
async def query_history(limit: int = 10, db: AsyncSession = Depends(get_db)):
    """
    查询历史记录，按时间倒序，默认最多返回 10 条。
    """
    result = await db.execute(
        select(QueryRecord).order_by(desc(QueryRecord.created_at)).limit(limit)
    )
    rows = result.scalars().all()
    items = [
        QueryHistoryItem(
            id=r.id,
            query=r.query,
            status=r.status,
            answer_preview=r.answer_preview or "",
            created_at=r.created_at,
        )
        for r in rows
    ]
    return QueryHistoryResponse(items=items)


@router.delete("/query/history", status_code=204)
async def clear_query_history(db: AsyncSession = Depends(get_db)):
    """
    清空所有查询历史记录。
    """
    await db.execute(QueryRecord.__table__.delete())
    await db.commit()
