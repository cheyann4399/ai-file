from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 注意：这里使用同目录下的模块，无需作为包导入
from api_config_router import router as api_config_router
from database import init_db
from files_router import router as files_router
from query_router import router as query_router
import models  # noqa: F401  确保模型被导入，从而注册到 Base.metadata

app = FastAPI(title="AI File RAG Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(files_router)
app.include_router(api_config_router)
app.include_router(query_router)


@app.on_event("startup")
async def on_startup() -> None:
    await init_db()


@app.get("/health")
async def health_check():
    return {"status": "ok"}

