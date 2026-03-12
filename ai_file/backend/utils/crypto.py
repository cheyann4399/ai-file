"""
使用 cryptography 对 API 密钥进行加密/解密存储
"""
import base64
import os
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def _get_fernet() -> Fernet:
    """从环境变量或默认密钥派生 Fernet 实例"""
    key = os.environ.get("API_CONFIG_ENCRYPTION_KEY")
    if key:
        return Fernet(key.encode() if isinstance(key, str) else key)
    # 默认派生密钥（生产环境应使用 API_CONFIG_ENCRYPTION_KEY）
    salt = b"ai_file_rag_salt"
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
    )
    derived = base64.urlsafe_b64encode(kdf.derive(b"default_secret_change_me"))
    return Fernet(derived)


def encrypt_config(plain: str) -> str:
    """加密 JSON 字符串，返回 base64"""
    f = _get_fernet()
    return f.encrypt(plain.encode()).decode()


def decrypt_config(cipher: str) -> Optional[str]:
    """解密，失败返回 None"""
    try:
        f = _get_fernet()
        return f.decrypt(cipher.encode()).decode()
    except (InvalidToken, Exception):
        return None
