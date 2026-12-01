from typing import Optional
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from src.settings.config import LIFF_ID
from src.dependencies import get_db

router = APIRouter()
templates = Jinja2Templates(directory="frontend/templates")


@router.get("/health")
def health_check():
    """實際嘗試讀取 Sheets (走快取，不會每次打 API)，連不上時回 503 讓平台能偵測到"""
    try:
        get_db().db.load()
        return {"status": "ok", "db_ready": True}
    except Exception as e:
        return JSONResponse(status_code=503, content={"status": "error", "db_ready": False, "error": str(e)})


@router.get("/", response_class=HTMLResponse)
@router.get("/liff", response_class=HTMLResponse)
async def index_page(request: Request, bookId: Optional[str] = Query(None)):
    """渲染 LIFF 前端頁面"""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"LIFF_ID": LIFF_ID, "bookId": bookId}
    )
