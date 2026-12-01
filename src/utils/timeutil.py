"""時間工具：全專案統一使用台灣時區 (UTC+8)，避免雲端主機 UTC 造成日期差一天。"""
import datetime

TAIWAN_TZ = datetime.timezone(datetime.timedelta(hours=8))


def taiwan_now() -> datetime.datetime:
    return datetime.datetime.now(TAIWAN_TZ)


def taiwan_today() -> datetime.date:
    return taiwan_now().date()


def taiwan_today_str() -> str:
    return taiwan_today().strftime("%Y-%m-%d")
