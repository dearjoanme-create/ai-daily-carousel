"""每日流程：蒐集新聞 → 寫內容 → 出圖（超出版面就自動改短，最多 2 次）→ 上傳 Google Drive。"""
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone

PY = sys.executable
today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
content = f"content/{today}.json"

# 定時排程（含 07:17 備援）：今天已經產生過就跳過；手動按 Run workflow 則一律重做
if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and os.path.exists(f"output/{today}/10.jpg"):
    print(f"今天（{today}）已經產生過，跳過")
    sys.exit(0)


def run(*args: str) -> subprocess.CompletedProcess:
    r = subprocess.run([PY, *args], capture_output=True, text=True)
    print(r.stdout, r.stderr, sep="\n")
    return r


if run("generate.py").returncode != 0:
    sys.exit("產生內容失敗")

for attempt in range(3):
    r = run("render.py", content)
    if r.returncode == 0:
        break
    over = [l.split(":", 1)[1] for l in r.stdout.splitlines() if l.startswith("OVERFLOW:")]
    if not over or attempt == 2:
        sys.exit("出圖失敗，請查看上面的訊息")
    print(f"第 {over[0]} 張太長，請 Gemini 改短後重新出圖")
    if run("generate.py", "--shorten", over[0]).returncode != 0:
        sys.exit("改短失敗")

# 固定連結：把今天這組複製一份到 output/latest/
shutil.rmtree("output/latest", ignore_errors=True)
shutil.copytree(f"output/{today}", "output/latest")
print("已更新 output/latest")

run("drive_upload.py", f"output/{today}")
