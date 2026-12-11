# ai-daily-carousel

每天自動產生一組 AI 新聞圖文（10 張），審核後由 Muse 發到 Threads。

## 每天的流程

1. **06:17（台灣時間）** GitHub Actions 自動執行
2. Gemini 用 Google 搜尋蒐集過去 24 小時的 AI 新聞，挑 8 則寫成繁體中文白話內容
3. 用固定版型輸出 10 張 1080×1350 的高品質 JPG（字太長會自動請 Gemini 改短再重出）
4. 存到 `output/日期/`，同時複製一份到 `output/latest/`（固定連結，永遠是最新一期）：
   - `01.jpg` ~ `10.jpg`：圖片
   - `caption.txt`：Threads 貼文文案
   - `review.txt`：審核清單（每則新聞的原始連結）
5. 你審核後，請 Muse 發到 Threads

**最新一期固定連結：** https://github.com/dearjoanme-create/ai-daily-carousel/tree/main/output/latest

舊的日期資料夾會一直保留。

（選用）若之後設定了 Google Drive 金鑰（見下方設定二），也會同時上傳一份到 Drive。

也可以隨時到 **Actions → 每日 AI 圖文 → Run workflow** 手動執行一次。

## 文章輪播圖（手動）

把文章內文或網址存成 `articles/日期-主題.txt` 推上來，GitHub 會自動：

1. 請 Gemini 讀文章，挑合適的版型（封面、重點清單、步驟、方案比較、大字重點、分類、範例指令、結尾）寫成 10 張
2. 用深藍＋螢光綠版型出圖，右上角放 @hello20272829
3. 存到 `output/articles/日期-主題/`：`01.jpg`~`10.jpg`、`caption.txt`、`review.txt`（含 Gemini 提醒要確認的地方）

想重做某一篇：Actions → 文章輪播圖 → Run workflow，填檔名。

## 檔案說明

| 檔案 | 用途 |
|---|---|
| `generate.py` | 呼叫 Gemini 蒐集新聞、寫內容 |
| `render.py` | 把內容做成 10 張圖 |
| `templates/style.css` | 版型（顏色、字體、大小）|
| `drive_upload.py` | 上傳到 Google Drive |
| `daily.py` | 把上面串起來的每日流程 |
| `article.py` | 文章 → Gemini 寫 10 張 → 出圖 |
| `render_article.py` | 文章輪播圖的出圖程式 |
| `templates/article.css` | 文章輪播圖版型（深藍＋螢光綠）|
| `get_drive_token.py` | 只在自己電腦跑一次，取得 Drive 授權 |

## 設定一：Gemini API key

1. 到 https://aistudio.google.com/apikey 建立 API key
2. GitHub repo → Settings → Secrets and variables → Actions → **New repository secret**
3. Name 填 `GEMINI_API_KEY`，Secret 貼上 key

（選用）想換模型：同一頁切到 **Variables** 分頁，新增 `GEMINI_MODEL`，例如 `gemini-3.8-flash`。沒設定就用 `gemini-3.6-flash`。

## 設定二：Google Drive（goodnightstory.co@gmail.com）

全程用 **goodnightstory.co@gmail.com** 登入。

1. **建資料夾**：在 Google Drive 建一個資料夾「AI 每日圖文」，打開它，網址最後那串就是資料夾 ID
   （`drive.google.com/drive/folders/這一串`）→ 存成 Secret `GDRIVE_FOLDER_ID`
2. **開 Drive API**：到 https://console.cloud.google.com 建一個專案，搜尋「Google Drive API」→ 啟用
3. **OAuth 同意畫面**：API 和服務 → OAuth 同意畫面 → 外部 → 填應用程式名稱和 email
   → 「測試使用者」加入 goodnightstory.co@gmail.com → 最後把狀態按成「**發布應用程式**」（正式版）
   （停在測試狀態的話，授權 7 天就會失效）
4. **建立用戶端**：憑證 → 建立憑證 → OAuth 用戶端 ID → 類型選「**電腦版應用程式**」
   → 下載 JSON，改名為 `client_secret.json`
5. **取得授權**：在 Zenbook 上，把 `client_secret.json` 和 `get_drive_token.py` 放同一個資料夾，執行
   ```
   pip install google-auth-oauthlib
   python get_drive_token.py
   ```
   瀏覽器跳出來時用 goodnightstory.co@gmail.com 登入並同意（看到「Google 尚未驗證這個應用程式」→ 進階 → 繼續）
6. 終端機會印出三個值，分別存成 Secrets：`GDRIVE_CLIENT_ID`、`GDRIVE_CLIENT_SECRET`、`GDRIVE_REFRESH_TOKEN`
7. 用完把 `client_secret.json` 刪掉，**不要**上傳到 GitHub

Drive 還沒設定好之前，圖片一樣會產生，可以在 repo 的 `output/日期/` 資料夾或 Actions 頁面下載。
