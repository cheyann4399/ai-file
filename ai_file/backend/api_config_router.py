"""
大模型 API 配置管理：保存、校验
"""
import json
import logging
import urllib.error
import urllib.request
from typing import Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import ApiConfig
from utils.crypto import decrypt_config, encrypt_config

router = APIRouter(prefix="/api", tags=["api-config"])
logger = logging.getLogger(__name__)

VENDOR_QWEN = "qwen"
VENDOR_WENXIN = "wenxin"


class ConfigSaveRequest(BaseModel):
    vendor: str = Field(..., description="qwen | wenxin")
    api_key: str = Field("", description="通义千问: api_key; 文心: api_key")
    secret_key: str = Field("", description="文心一言必填")


class ConfigVerifyRequest(BaseModel):
    vendor: str = Field(..., description="qwen | wenxin")
    api_key: str = Field("", description="通义千问: api_key; 文心: api_key")
    secret_key: str = Field("", description="文心一言必填")


class ConfigResponse(BaseModel):
    success: bool
    message: str


def _verify_qwen(api_key: str) -> Tuple[bool, str]:
    """调用 DashScope 简单对话校验"""
    try:
        from dashscope import Generation

        resp = Generation.call(
            api_key=api_key.strip(),
            model="qwen-turbo",
            messages=[{"role": "user", "content": "hi"}],
            result_format="message",
            max_tokens=10,
        )
        if resp.status_code == 200:
            return True, "配置有效"
        return False, resp.message or f"接口异常(code={resp.code})"
    except Exception as e:
        logger.warning("Qwen verify error: %s", e)
        return False, f"校验失败: {str(e)}"


def _verify_wenxin(api_key: str, secret_key: str) -> Tuple[bool, str]:
    """获取 token 并调用文心简单对话校验"""
    try:
        token_url = (
            "https://aip.baidubce.com/oauth/2.0/token"
            f"?grant_type=client_credentials&client_id={api_key.strip()}&client_secret={secret_key.strip()}"
        )
        req = urllib.request.Request(token_url, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())
        token = data.get("access_token")
        if not token:
            return False, data.get("error_description", "获取 token 失败")

        chat_url = f"https://aip.baidubce.com/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/eb-instant?access_token={token}"
        body = json.dumps({"messages": [{"role": "user", "content": "hi"}], "temperature": 0.1}).encode()
        chat_req = urllib.request.Request(
            chat_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(chat_req, timeout=15) as r:
            out = json.loads(r.read().decode())
        if "result" in out or "choices" in out or "error_code" not in out:
            return True, "配置有效"
        return False, out.get("error_msg", "接口异常")
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        try:
            err = json.loads(body)
            return False, err.get("error_description", err.get("error_msg", body))
        except Exception:
            return False, f"HTTP {e.code}: {body[:200]}"
    except Exception as e:
        logger.warning("Wenxin verify error: %s", e)
        return False, f"校验失败: {str(e)}"


@router.get("/config/status")
async def config_status(db: AsyncSession = Depends(get_db)):
    """检查是否已配置 API（不返回密钥）"""
    result = await db.execute(select(ApiConfig).limit(1))
    row = result.scalars().first()
    return {"configured": row is not None, "vendor": row.vendor if row else None}


@router.post("/config/verify", response_model=ConfigResponse)
def verify_config(body: ConfigVerifyRequest):
    """校验 API 配置是否有效"""
    if body.vendor == VENDOR_QWEN:
        if not body.api_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="通义千问需填写 api_key")
        ok, msg = _verify_qwen(body.api_key)
    elif body.vendor == VENDOR_WENXIN:
        if not body.api_key or not body.secret_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文心一言需填写 api_key 和 secret_key")
        ok, msg = _verify_wenxin(body.api_key, body.secret_key)
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的厂商，请选择 qwen 或 wenxin")

    return ConfigResponse(success=ok, message=msg)


@router.post("/config", response_model=ConfigResponse)
async def save_config(body: ConfigSaveRequest, db: AsyncSession = Depends(get_db)):
    """保存 API 配置（加密存储）"""
    if body.vendor == VENDOR_QWEN:
        if not body.api_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="通义千问需填写 api_key")
        payload = {"api_key": body.api_key}
    elif body.vendor == VENDOR_WENXIN:
        if not body.api_key or not body.secret_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="文心一言需填写 api_key 和 secret_key")
        payload = {"api_key": body.api_key, "secret_key": body.secret_key}
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不支持的厂商")

    # 先校验再保存
    if body.vendor == VENDOR_QWEN:
        ok, msg = _verify_qwen(body.api_key)
    else:
        ok, msg = _verify_wenxin(body.api_key, body.secret_key)
    if not ok:
        return ConfigResponse(success=False, message=msg)

    encrypted = encrypt_config(json.dumps(payload))

    result = await db.execute(select(ApiConfig).limit(1))
    row = result.scalars().first()
    if row:
        row.vendor = body.vendor
        row.encrypted_payload = encrypted
    else:
        db.add(ApiConfig(vendor=body.vendor, encrypted_payload=encrypted))
    await db.commit()
    return ConfigResponse(success=True, message="配置有效")
