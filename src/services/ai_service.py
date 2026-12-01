import os
import time

from google import genai
from google.genai import types

from src.settings.config import GEMINI_API_KEY
from src.utils.logger import get_logger

logger = get_logger(__name__)

# 主要 / 備援模型可用環境變數覆寫
PRIMARY_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
FALLBACK_MODEL = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash-lite")
REQUEST_TIMEOUT_MS = int(os.environ.get("GEMINI_TIMEOUT_MS", 10000))
RETRIES_PER_MODEL = 2  # 每個模型最多嘗試次數
RETRY_DELAY_SEC = 1.0

SYSTEM_PROMPT = "你是一個幽默、貼心的萬能管家，會根據使用者的訊息給予簡短有趣的對話。"
ERROR_REPLY = "哎呀，管家剛剛去倒茶了，請稍後再跟我聊天吧！"

# 明確指定 v1beta：system_instruction (Developer instruction) 在 v1 不支援
client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(api_version="v1beta", timeout=REQUEST_TIMEOUT_MS),
)


def _generate(model, user_msg):
    response = client.models.generate_content(
        model=model,
        contents=f"使用者說：{user_msg}",
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.7),
    )
    text = (response.text or "").strip()
    if not text:
        raise ValueError("模型回傳空內容")
    return text


def get_ai_response(user_msg):
    """呼叫 Gemini 取得幽默管家的回覆：逾時 / 失敗時先重試，再改用備援模型。"""
    models = [PRIMARY_MODEL]
    if FALLBACK_MODEL and FALLBACK_MODEL != PRIMARY_MODEL:
        models.append(FALLBACK_MODEL)

    for model in models:
        for attempt in range(1, RETRIES_PER_MODEL + 1):
            try:
                return _generate(model, user_msg)
            except Exception as e:
                logger.warning("AI 生成失敗 (model=%s, 第 %d 次): %s", model, attempt, e)
                if attempt < RETRIES_PER_MODEL:
                    time.sleep(RETRY_DELAY_SEC)
    return ERROR_REPLY
