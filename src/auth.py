"""
API 驗證：
1. 驗證前端送來的 LIFF ID token (Authorization: Bearer <token>)，取得 LINE userId。
2. 確認該使用者有權存取請求的帳本 (contextId)：
   - 個人帳本：contextId 必須等於自己的 userId
   - 群組 / 聊天室帳本：使用者必須是該群組 / 聊天室成員 (由 Bot 向 LINE 查詢)
這些函式皆為同步 (含網路呼叫)，請在一般 `def` 路由中使用 (FastAPI 會放進執行緒池)。
"""
import threading
import time
from typing import Optional

import requests
from fastapi import Header, HTTPException

from src.settings.config import (
    line_bot_api, LINE_LOGIN_CHANNEL_ID, DISABLE_AUTH,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

VERIFY_URL = "https://api.line.me/oauth2/v2.1/verify"
MEMBERSHIP_TTL = 600  # 秒：成員資格查詢結果快取，減少打 LINE API 次數

_lock = threading.Lock()
_token_cache = {}       # id_token -> (user_id, exp)
_membership_cache = {}  # (user_id, context_id) -> 到期時間


def _verify_id_token(id_token: str) -> str:
    now = time.time()
    with _lock:
        hit = _token_cache.get(id_token)
        if hit and hit[1] > now:
            return hit[0]

    try:
        resp = requests.post(
            VERIFY_URL,
            data={"id_token": id_token, "client_id": LINE_LOGIN_CHANNEL_ID},
            timeout=5,
        )
    except requests.RequestException as e:
        logger.warning("LIFF token 驗證請求失敗: %s", e)
        raise HTTPException(status_code=503, detail="驗證服務暫時無法使用")

    if resp.status_code != 200:
        logger.info("LIFF token 驗證失敗: %s %s", resp.status_code, resp.text[:200])
        raise HTTPException(status_code=401, detail="登入已過期，請重新開啟頁面")

    data = resp.json()
    user_id = data.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="無效的登入資訊")

    with _lock:
        _token_cache[id_token] = (user_id, float(data.get("exp", now + 300)))
        if len(_token_cache) > 1000:  # 簡單的容量保護
            for k in [k for k, v in _token_cache.items() if v[1] <= now]:
                del _token_cache[k]
    return user_id


def get_current_user(authorization: Optional[str] = Header(None)) -> str:
    """FastAPI dependency：回傳已驗證的 LINE userId"""
    if DISABLE_AUTH:
        return "dev-user"
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="缺少登入資訊")
    return _verify_id_token(authorization[7:].strip())


def _is_member(user_id: str, context_id: str) -> bool:
    try:
        if context_id.startswith("C"):
            line_bot_api.get_group_member_profile(context_id, user_id)
        elif context_id.startswith("R"):
            line_bot_api.get_room_member_profile(context_id, user_id)
        else:
            return False
        return True
    except Exception as e:
        # 非成員 / Bot 已不在群組 / ID 不存在，LINE 都會回 404
        logger.info("成員資格查詢未通過 (%s in %s): %s", user_id, context_id, e)
        return False


def ensure_book_access(user_id: str, context_id: str) -> None:
    """確認 user_id 可存取 context_id 帳本，否則丟 403"""
    if DISABLE_AUTH:
        return
    if not context_id:
        raise HTTPException(status_code=400, detail="缺少帳本 ID")
    if context_id == user_id:
        return

    key = (user_id, context_id)
    now = time.time()
    with _lock:
        if _membership_cache.get(key, 0) > now:
            return

    if not _is_member(user_id, context_id):
        raise HTTPException(status_code=403, detail="無權存取此帳本")

    with _lock:
        _membership_cache[key] = now + MEMBERSHIP_TTL
