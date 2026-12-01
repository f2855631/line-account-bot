from typing import Optional
from fastapi import APIRouter, Depends, Query

from src.auth import get_current_user, ensure_book_access
from src.models import AddRecordRequest, UpdateRequest, DeleteRequest
from src.dependencies import get_db
from src.utils.logger import get_logger

router = APIRouter(prefix="/api")
logger = get_logger(__name__)

# 以下路由刻意使用同步 def：內含 Google Sheets / LINE 的阻塞 I/O，FastAPI 會自動放進執行緒池


@router.get("/get-members")
def get_members(contextId: str = Query(...), user_id: str = Depends(get_current_user)):
    """取得成員清單與本月累積金額"""
    ensure_book_access(user_id, contextId)
    db = get_db()
    try:
        member_names = db.get_recent_targets(contextId)
        stats = db.get_monthly_sums(contextId) or {}
        return {
            "members": [
                {"target_name": name, "amount": stats.get(name, 0)}
                for name in member_names
            ]
        }
    except Exception as e:
        logger.error("API Error (get-members): %s", e)
        return {"members": [], "error": str(e)}


@router.get("/get-history")
def get_history(
    contextId: str = Query(...),
    target: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    user_id: str = Depends(get_current_user),
):
    """取得歷史紀錄"""
    ensure_book_access(user_id, contextId)
    db = get_db()
    try:
        def clean(val):
            if not val or str(val).lower() in ["null", "undefined", ""]:
                return None
            return str(val).strip()

        clean_month = clean(month)
        clean_target = clean(target)

        if clean_month:
            records = db.get_records_by_month(contextId, clean_month, target_name=clean_target)
        elif clean_target:
            records = db.get_target_detail(contextId, clean_target)
        else:
            records = db.get_all_records(contextId)

        formatted_records = [
            r for r in (records or [])
            if r and "初始化成員" not in (r.get("item_name") or "")
        ]
        return {"records": formatted_records}
    except Exception as e:
        logger.error("API Error (get-history): %s", e)
        return {"records": []}


@router.post("/add")
def api_add_record(req: AddRecordRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        success = db.add_expense(
            line_user_id=req.contextId,
            target_name=req.target_name,
            amount=req.amount,
            item_name=req.item,
            user_name=req.user_name,
            expense_date=req.date
        )
        return {"success": success}
    except Exception as e:
        logger.error("API Error (add): %s", e)
        return {"success": False, "message": str(e)}


@router.post("/update")
def api_update_record(req: UpdateRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        success = db.update_expense_by_id(
            expense_id=req.id,
            line_user_id=req.contextId,
            amount=req.amount,
            item_name=req.item,
            date=req.date
        )
        return {"success": success}
    except Exception as e:
        logger.error("API Error (update): %s", e)
        return {"success": False, "message": str(e)}


@router.post("/delete")
def api_delete_record(req: DeleteRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        success = db.delete_expense_by_id(
            expense_id=req.id,
            line_user_id=req.contextId
        )
        return {"success": success}
    except Exception as e:
        logger.error("API Error (delete): %s", e)
        return {"success": False, "message": str(e)}
