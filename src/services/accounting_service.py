import asyncio
from urllib.parse import parse_qs

from linebot.models import TextSendMessage

from src.dependencies import get_db
from src.services.ai_service import get_ai_response
from src.services.parser_service import parse_accounting_content
from src.services.weather_service import get_weather_reply
from src.utils.logger import get_logger
from src import flex_templates as flex

logger = get_logger(__name__)

# 群組內只有以此前綴開頭的訊息才會交給 AI，避免機器人對一般聊天插話
AI_GROUP_PREFIX = "管家"


async def handle_logic(user_msg, context_id, user_name, is_group=False):
    """
    核心業務邏輯：處理 LINE 訊息、Postback 指令及自動記帳解析。
    內部大量同步 I/O (Google Sheets / Gemini / 天氣 API)，整體丟到執行緒執行，避免卡住 event loop。
    """
    return await asyncio.to_thread(_handle_logic_sync, user_msg, context_id, user_name, is_group)


def _handle_logic_sync(user_msg, context_id, user_name, is_group=False):
    db = get_db()
    clean_msg = user_msg.strip()

    # --- 0. 處理 Postback 點擊邏輯 (例如來自 Flex 卡片按鈕) ---
    if "action=" in clean_msg:
        try:
            params = {k: v[0] for k, v in parse_qs(clean_msg).items()}
            action = params.get("action")

            if action == "query_target_month":
                target_name = params.get("target")
                if target_name:
                    monthly_data = db.get_monthly_sums(context_id)
                    monthly_val = monthly_data.get(target_name, 0)
                    return flex.get_monthly_report_flex(
                        {target_name: monthly_val},
                        monthly_val,
                        context_id=context_id
                    )
        except Exception as e:
            logger.warning("Postback Error: %s", e)
            return TextSendMessage(text="指令解析失敗，請稍後再試")

    # --- 查詢目前聊天室的帳本 ID (遷移與除錯用) ---
    if clean_msg in ["帳本ID", "帳本id"]:
        return TextSendMessage(text=context_id)

    # --- 天氣與穿搭建議：「天氣」「天氣 高雄」「今天穿什麼」 ---
    if clean_msg == "今天穿什麼" or (
        clean_msg.startswith("天氣") and len(clean_msg) <= 12
        and not any(ch.isdigit() for ch in clean_msg)
    ):
        city = clean_msg[2:].strip() if clean_msg.startswith("天氣") else None
        text = get_weather_reply(city or None)
        return TextSendMessage(text=text)

    # --- A. 選單與功能切換 ---
    if clean_msg in ["選單", "menu", "功能"]:
        return flex.get_menu_flex(context_id=context_id)

    if clean_msg == "查帳":
        debt_data = db.get_all_sums(context_id)
        if debt_data:
            return flex.get_all_debts_flex(debt_data, context_id=context_id)
        return TextSendMessage(text="目前尚無帳務紀錄")

    # --- B. 彈出成員選擇清單 ---
    if clean_msg == "查詢指定對象本月消費":
        targets = db.get_recent_targets(context_id)
        if not targets:
            return TextSendMessage(text="目前名單為空，請先輸入指令記帳（例如：小明 100 午餐）")
        return flex.get_target_selection_flex(targets, context_id=context_id)

    # --- C. 全體月報表 ---
    if clean_msg == "查詢全部對象本月總消費":
        monthly_data = db.get_monthly_sums(context_id)
        total_sum = db.get_monthly_total_all(context_id)
        if not monthly_data:
            return TextSendMessage(text="本月尚無開銷紀錄")
        return flex.get_monthly_report_flex(monthly_data, total_sum, context_id=context_id)

    # --- D. 解析記帳 (格式：[日期] 對象 金額或算式 [品項]) ---
    parsed_results = parse_accounting_content(clean_msg)

    if parsed_results:
        debt_results = []
        running_sums = dict(db.get_all_sums(context_id))

        for res in parsed_results:
            target = res.get('name')
            amount = res.get('amount')
            item = res.get('item') or "一般消費"
            record_date = res.get('date')

            if db.add_expense(context_id, target, amount, item, user_name, expense_date=record_date):
                # 同一則訊息中同一對象出現多行時，累計金額要連續累加
                running_sums[target] = running_sums.get(target, 0) + amount
                debt_results.append({
                    "name": target,
                    "total": running_sums[target],
                    "diff": f"{amount:+}",
                    "item": item
                })

        if debt_results:
            return flex.get_debt_report_flex(debt_results, context_id=context_id)

    # --- E. 指令式刪除 ---
    if clean_msg.startswith("刪除"):
        target_to_del = clean_msg.replace("刪除", "").strip()
        if target_to_del:
            if db.delete_target_records(context_id, target_to_del):
                return TextSendMessage(text=f"已成功刪除 {target_to_del} 的所有相關紀錄")
            return TextSendMessage(text=f"找不到成員或該成員無紀錄: {target_to_del}")

    # --- F. AI 萬用閒聊 ---
    # 群組：只有「管家 ...」開頭才回應；一對一聊天：照常回應
    if is_group:
        if not clean_msg.startswith(AI_GROUP_PREFIX):
            return None
        question = clean_msg[len(AI_GROUP_PREFIX):].lstrip(" ,，:：")
        if not question:
            return TextSendMessage(text="我在！想聊什麼可以說「管家 你好」😄")
        return TextSendMessage(text=get_ai_response(question))

    return TextSendMessage(text=get_ai_response(user_msg))
