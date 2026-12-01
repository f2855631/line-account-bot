import asyncio
import traceback
from fastapi import APIRouter, Request, Header, HTTPException
from linebot.exceptions import InvalidSignatureError
from linebot.models import (
    MessageEvent, TextMessage, QuickReply,
    QuickReplyButton, MessageAction, TextSendMessage,
    LeaveEvent, PostbackEvent
)

from src.settings.config import line_bot_api, handler
from src.services.accounting_service import handle_logic
from src.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)

DEFAULT_USER_NAME = "使用者"


def attach_quick_reply(reply_obj):
    """為回覆訊息掛載快速回覆按鈕"""
    try:
        items = [
            QuickReplyButton(action=MessageAction(label="📊 查詢總帳", text="查帳")),
            QuickReplyButton(action=MessageAction(label="📜 功能選單", text="選單")),
            QuickReplyButton(action=MessageAction(label="📅 全對象本月", text="查詢全部對象本月總消費")),
            QuickReplyButton(action=MessageAction(label="👤 指定對象本月", text="查詢指定對象本月消費"))
        ]
        reply_obj.quick_reply = QuickReply(items=items)
    except Exception as e:
        logger.warning("掛載 QuickReply 失敗: %s", e)
    return reply_obj


def _fetch_display_name(source_type, context_id, user_id):
    """依聊天室類型取得使用者顯示名稱 (同步呼叫，需在執行緒中執行)"""
    try:
        if source_type == "group":
            profile = line_bot_api.get_group_member_profile(context_id, user_id)
        elif source_type == "room":
            profile = line_bot_api.get_room_member_profile(context_id, user_id)
        else:
            profile = line_bot_api.get_profile(user_id)
        return profile.display_name
    except Exception as e:
        logger.info("取得使用者名稱失敗 (%s): %s", source_type, e)
        return DEFAULT_USER_NAME


async def process_event_task(reply_token, payload, user_id, context_id, source_type):
    try:
        user_name = await asyncio.to_thread(_fetch_display_name, source_type, context_id, user_id)
        is_group = source_type in ("group", "room")

        reply_content = await handle_logic(payload, context_id, user_name, is_group=is_group)

        if reply_content:
            if isinstance(reply_content, TextSendMessage):
                reply_content = attach_quick_reply(reply_content)
            await asyncio.to_thread(line_bot_api.reply_message, reply_token, reply_content)

    except Exception:
        logger.error("Process Event Error:\n%s", traceback.format_exc())
        try:
            await asyncio.to_thread(
                line_bot_api.reply_message, reply_token,
                TextSendMessage(text="管家剛剛打瞌睡了，請再試一次吧 🍨"))
        except Exception as e:
            logger.warning("錯誤回覆也失敗: %s", e)


def _resolve_context(source):
    """回傳 (context_id, source_type)：群組用 group_id、多人聊天室用 room_id、一對一用 user_id"""
    if source.type == "group":
        return source.group_id, "group"
    if source.type == "room":
        return source.room_id, "room"
    return source.user_id, "user"


# 保留背景 task 的強參照，避免被垃圾回收而中途消失
_background_tasks = set()


def _create_task_safe(coro):
    """在現有事件迴圈中建立 Task"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            task = loop.create_task(coro)
            _background_tasks.add(task)
            task.add_done_callback(_background_tasks.discard)
        else:
            loop.run_until_complete(coro)
    except RuntimeError:
        asyncio.run(coro)


@router.post("/callback")
async def callback(request: Request, x_line_signature: str = Header(None)):
    body = await request.body()
    try:
        handler.handle(body.decode("utf-8"), x_line_signature)
    except InvalidSignatureError:
        raise HTTPException(status_code=400)
    return "OK"


@handler.add(MessageEvent, message=TextMessage)
def handle_message(event):
    context_id, source_type = _resolve_context(event.source)
    _create_task_safe(
        process_event_task(event.reply_token, event.message.text.strip(),
                           event.source.user_id, context_id, source_type)
    )


@handler.add(PostbackEvent)
def handle_postback(event):
    context_id, source_type = _resolve_context(event.source)
    _create_task_safe(
        process_event_task(event.reply_token, event.postback.data,
                           event.source.user_id, context_id, source_type)
    )


@handler.add(LeaveEvent)
def handle_leave(event):
    # Bot 被移出群組：保留該群組的記帳資料於 Sheet，不自動刪除
    pass
