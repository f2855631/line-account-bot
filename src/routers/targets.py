from fastapi import APIRouter, Depends

from src.auth import get_current_user, ensure_book_access
from src.models import AddTargetRequest, DeleteTargetRequest, RenameTargetRequest
from src.dependencies import get_db
from src.utils.logger import get_logger

router = APIRouter(prefix="/api")
logger = get_logger(__name__)


@router.post("/add-target")
def api_add_target(req: AddTargetRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        success = db.add_target_member(req.contextId, req.target_name)
        return {"success": success}
    except Exception as e:
        logger.error("API Error (add-target): %s", e)
        return {"success": False}


@router.post("/delete-target")
def api_delete_target(req: DeleteTargetRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        success = db.delete_target_records(req.contextId, req.target_name)
        return {"success": success}
    except Exception as e:
        logger.error("API Error (delete-target): %s", e)
        return {"success": False}


@router.post("/rename-target")
def api_rename_target(req: RenameTargetRequest, user_id: str = Depends(get_current_user)):
    ensure_book_access(user_id, req.contextId)
    db = get_db()
    try:
        if not req.new_name or not req.new_name.strip():
            return {"success": False, "message": "新名稱不能為空"}
        success = db.rename_target(req.contextId, req.old_name, req.new_name.strip())
        return {"success": success}
    except Exception as e:
        logger.error("API Error (rename-target): %s", e)
        return {"success": False, "message": str(e)}
