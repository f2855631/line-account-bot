import asyncio
import os
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from src.dependencies import get_db
from src.routers import liff, records, targets, webhook
from src.settings.config import ALLOWED_ORIGINS, DISABLE_AUTH
from src.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("App starting, connecting to Google Sheets...")
    if DISABLE_AUTH:
        logger.warning("DISABLE_AUTH=1：API 驗證已關閉，請勿用於正式環境")
    db = get_db()
    retries = 5
    while retries > 0:
        try:
            await asyncio.to_thread(db.db.load, True)
            logger.info("Google Sheets Connected & Ready!")
            break
        except Exception as e:
            retries -= 1
            logger.error("DB connection failed. Retries left: %s. Error: %s", retries, e)
            if retries == 0:
                logger.critical("Could not connect to DB. Application might not work properly.")
            await asyncio.sleep(5)
    yield
    logger.info("App shutting down...")


app = FastAPI(lifespan=lifespan)

app.mount("/static", StaticFiles(directory="frontend/static"), name="static")

# LIFF 頁面與 API 同源，通常不需要 CORS；只有明確設定 ALLOWED_ORIGINS 時才開放，且不帶 cookie
if ALLOWED_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.include_router(liff.router)
app.include_router(records.router)
app.include_router(targets.router)
app.include_router(webhook.router)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("src.main:app", host="0.0.0.0", port=port, reload=False)
