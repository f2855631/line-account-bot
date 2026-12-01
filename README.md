# AI 智能記帳管家 (LINE Bot)

LINE 記帳機器人 + LIFF 管理頁面。資料存在 Google Sheets，AI 閒聊使用 Gemini。
隱私權政策見 [PRIVACY.md](PRIVACY.md)。

## 架構

```
src/
  main.py            FastAPI 進入點
  auth.py            LIFF ID token 驗證 + 帳本存取權限檢查
  routers/           webhook (LINE) / records, targets (LIFF API) / liff (頁面、/health)
  services/          accounting (指令與記帳邏輯) / parser / ai / weather
  repositories/      ExpenseRepository：查詢與統計
  database/          SheetsClient：Google Sheets 讀寫 + 記憶體快取
frontend/            LIFF 前端 (templates + static)
tests/               pytest
```

## 使用方式 (LINE 內)

| 輸入 | 說明 |
|---|---|
| `小明 100 午餐` | 記帳；支援算式 `小明 100+50*2`、日期 `2026/3/5 小明 100`，可多行 |
| `查帳` / `選單` | 總帳 / 功能選單 |
| `刪除 小明` | 刪除某對象全部紀錄 |
| `天氣 高雄` / `今天穿什麼` | 天氣與穿搭建議 |
| `帳本ID` | 顯示目前聊天室的帳本 ID |
| `管家 ...` | 在**群組**中與 AI 聊天 (群組內其他訊息 AI 不會回應；一對一聊天不需前綴) |

## 本機開發

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env        # 填入各項金鑰，並自行載入環境變數
uvicorn src.main:app --reload
pytest
```

本機測試 LIFF 頁面時若不想走 LINE 登入，可設定 `DISABLE_AUTH=1`（**正式環境絕對不要設**）。

## API 驗證

`/api/*` 需要帶 `Authorization: Bearer <LIFF ID token>`：

1. 後端向 LINE 驗證 token 取得 userId（Channel ID 由 `LIFF_ID` 推導，或設定 `LINE_LOGIN_CHANNEL_ID`）。
2. 帳本 ID 等於自己的 userId，或本人是該群組 / 聊天室成員（由 Bot 向 LINE 查詢，結果快取 10 分鐘）才放行。

LIFF 設定需開啟 `openid` scope，否則取不到 ID token。Bot 必須仍在群組內才能驗證成員資格。

## 部署

`Procfile` 以單一 uvicorn worker 啟動。資料層快取與 id 產生都在記憶體內，**請不要開多個 worker / 多個實例**。
`GET /health` 會檢查 Sheets 連線，失敗時回 503。
