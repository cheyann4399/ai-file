from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "app.db"

DATABASE_URL = f"sqlite+aiosqlite:///{DB_PATH}"


class Base(DeclarativeBase):
    pass


engine = create_async_engine(DATABASE_URL, echo=False, future=True)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def init_db() -> None:
    """
    初始化数据库文件并创建基础表结构。
    """
    from models import ApiConfig, FileRecord, QueryRecord  # noqa: F401  确保模型被注册

    DB_PATH.touch(exist_ok=True)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


def update_file_status_sync(file_id: int, status: str) -> None:
    """同步更新文件状态，供后台任务使用"""
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "UPDATE files SET status = ?, updated_at = datetime('now') WHERE id = ?",
            (status, file_id),
        )
        conn.commit()
    finally:
        conn.close()

