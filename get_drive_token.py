"""只要在自己電腦跑一次：登入 Google，取得 GDRIVE_REFRESH_TOKEN。

1. pip install google-auth-oauthlib
2. 把 Google Cloud 下載的 OAuth 用戶端檔案改名為 client_secret.json，放在這個檔案旁邊
3. python get_drive_token.py
4. 瀏覽器登入你的 Google 帳號並同意，終端機會印出三個值，貼到 GitHub Secrets
"""
import json

from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", scopes=["https://www.googleapis.com/auth/drive.file"]
)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.load(open("client_secret.json", encoding="utf-8"))["installed"]
print("\n把下面三個值分別貼到 GitHub Secrets：\n")
print("GDRIVE_CLIENT_ID =", info["client_id"])
print("GDRIVE_CLIENT_SECRET =", info["client_secret"])
print("GDRIVE_REFRESH_TOKEN =", creds.refresh_token)
