"""把 output/日期/ 整個資料夾上傳到 Google Drive 的指定資料夾底下（建立同名子資料夾）。

需要 GitHub Secrets：GDRIVE_CLIENT_ID、GDRIVE_CLIENT_SECRET、GDRIVE_REFRESH_TOKEN、GDRIVE_FOLDER_ID
（取得方式見 README「設定 Google Drive」）。沒設定就略過，不算失敗。
"""
import os
import sys
from pathlib import Path

KEYS = ["GDRIVE_CLIENT_ID", "GDRIVE_CLIENT_SECRET", "GDRIVE_REFRESH_TOKEN", "GDRIVE_FOLDER_ID"]


def main(folder: str) -> None:
    if not all(os.environ.get(k) for k in KEYS):
        print("沒有設定 Google Drive 金鑰，略過上傳（圖片仍可在 GitHub 下載）")
        return

    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        token=None,
        refresh_token=os.environ["GDRIVE_REFRESH_TOKEN"],
        client_id=os.environ["GDRIVE_CLIENT_ID"],
        client_secret=os.environ["GDRIVE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/drive.file"],
    )
    drive = build("drive", "v3", credentials=creds)
    src = Path(folder)
    sub = drive.files().create(
        body={"name": src.name, "mimeType": "application/vnd.google-apps.folder",
              "parents": [os.environ["GDRIVE_FOLDER_ID"]]},
        fields="id, webViewLink",
    ).execute()
    for f in sorted(src.iterdir()):
        mime = "image/jpeg" if f.suffix == ".jpg" else "text/plain"
        drive.files().create(
            body={"name": f.name, "parents": [sub["id"]]},
            media_body=MediaFileUpload(str(f), mimetype=mime),
        ).execute()
    print(f"已上傳到 Google Drive：{sub['webViewLink']}")


if __name__ == "__main__":
    main(sys.argv[1])
