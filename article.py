"""把一篇文章（內文或網址）交給 Gemini，寫成 10 張輪播圖的內容 JSON，再出圖。

用法：python article.py articles/2026-12-11-muse.txt
  - txt 裡可以放整篇內文，也可以只放網址（Gemini 會自己去讀）
  - 產生 articles/同檔名.json，圖片在 output/articles/同檔名/
字超出版面時會自動請 Gemini 改短，最多 2 次。
需要環境變數 GEMINI_API_KEY；可用 GEMINI_MODEL 換模型。
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from google import genai
from google.genai import types

ROOT = Path(__file__).parent
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.6-flash"
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

SLIDE_TYPES = """
可用的版型（type）和欄位。第 1 張一定是 cover，第 10 張一定是 outro，中間 8 張依內容挑最合適的版型，
同一種版型最多連續用 2 次，盡量混用讓整組有變化。

1. cover（封面，綠底）：{"type":"cover","badge":"小標籤，最多 12 字，例如日期或『新功能』",
   "title":"大標題，2–3 行，用 \\n 分行，每行最多 6 個中文字（英文單字算 0.5 字）",
   "sub":"一句副標，最多 40 字","chips":[2–3 個重點標籤，每個最多 7 字]}
2. list（重點清單）：{"type":"list","label":"小標，最多 8 字","title":"標題，1–2 行用 \\n 分行，每行最多 10 字",
   "items":[3–4 項，每項 {"title":"最多 14 字","desc":"最多 24 字"}，或只寫字串（最多 18 字）時可以 4–5 項],
   "note":"選填，補充一句，最多 30 字","source":"資料來源，最多 20 字"}
3. steps（步驟）：{"type":"steps","label","title","steps":[3–4 步，每步 {"title":"最多 12 字","desc":"最多 24 字"}],"note","source"}
4. compare（方案／選項比較，並排卡片，第一張會用綠色強調）：{"type":"compare","label","title",
   "cards":[2–3 張，每張 {"name":"最多 5 字","prefix":"選填，例如『約』","value":"數字或價格，最多 8 字元，例如 NT$650",
   "unit":"最多 6 字，例如『每月』","desc":"最多 12 字"}],"notes":[0–3 句補充，每句最多 28 字],"source"}
5. big（大字重點，一個關鍵數字或代碼）：{"type":"big","label","title","big":"最多 6 字元，例如 10 億、3%、P1CY",
   "caption":"說明，最多 36 字","notes":[0–2 句，每句最多 28 字],"source"}
6. groups（分類清單）：{"type":"groups","label","title","groups":[2–3 組，每組 {"name":"最多 6 字","items":[2–6 個，每個最多 6 字]}],"note","source"}
7. examples（範例指令／用法）：{"type":"examples","label","title","items":[3–5 項，每項 {"title":"最多 10 字","quote":"可直接照抄的一句話，最多 24 字"}],"note","source"}
8. outro（結尾，綠底）：{"type":"outro","title":"一句總結，2 行用 \\n 分行，每行最多 9 字",
   "points":[3 點重點回顧，每點最多 16 字],"cta":"一句行動呼籲，例如『收藏起來，用的時候照著做』，最多 16 字"}
"""

RULES = """
寫作規則（非常重要）：
- 全部用台灣繁體中文、台灣用語，不要出現簡體字或大陸用語（例：資料、軟體、影片、晶片、輝達）。
- 讀者是一般人，用白話講，不要術語；非用不可就順便解釋。
- 只寫文章裡（或你查證過）真的有的事實，數字一定要跟來源一致。不確定的事寫「據報導」，絕對不要編造。
- 英文產品名稱、公司名、功能名保留原文（例如 Minis、Spaces、Live Voice），不要硬翻成中文。
- 每個欄位都嚴格遵守字數上限，超過會排版爆掉。
- 內容裡不要出現任何帳號、@ 標記（帳號會自動放在圖上）。
"""

OUTPUT = """
只輸出一個 JSON 物件，不要任何其他文字、不要 markdown 符號：
{
  "title": "這組輪播圖的主題，最多 20 字",
  "source_url": "原文網址（如果有）",
  "slides": [剛好 10 張],
  "caption": "Threads 貼文文案：開頭一句吸引人的話 + 3–5 個重點條列 + 一句邀請留言的問題 + 3–5 個 hashtag，全長不超過 400 字。不要出現帳號、@ 或『追蹤我』",
  "warnings": ["給審核者看的提醒：文章裡說法不一致、數字有疑慮、或你查不到佐證的地方。沒有就給空陣列"]
}
"""


def ask(prompt: str, tools: bool = False, tries: int = 3):
    config = types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch()), types.Tool(url_context=types.UrlContext())] if tools else None,
        temperature=0.4,
    )
    for n in range(tries):
        try:
            return client.models.generate_content(model=MODEL, contents=prompt, config=config)
        except Exception as e:
            print(f"Gemini 呼叫失敗（第 {n + 1} 次）：{e}")
            if n == tries - 1:
                raise
            time.sleep(20 * (n + 1))


def parse_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text[text.find("{"):text.rfind("}") + 1])


def sources_from(resp) -> list[dict]:
    out = []
    try:
        for cand in resp.candidates:
            meta = cand.grounding_metadata
            for ch in (meta.grounding_chunks or []) if meta else []:
                if ch.web:
                    out.append({"title": ch.web.title, "url": ch.web.uri})
    except Exception:
        pass
    return out


def write_slides(article: str) -> dict:
    only_url = re.fullmatch(r"\s*https?://\S+\s*", article) is not None
    intro = ("下面是一篇文章的網址，請先讀完這篇文章（需要的話用 Google 搜尋補充、查證關鍵數字）：" if only_url
             else "下面是一篇文章的內文。請以它為主，需要的話用 Google 搜尋查證關鍵數字或補充最新資訊：")
    prompt = f"""你是台灣的社群圖文小編，要把一篇文章做成 10 張 Threads 輪播圖。
{intro}

<<<文章開始>>>
{article.strip()}
<<<文章結束>>>

{SLIDE_TYPES}
{RULES}
{OUTPUT}"""
    resp = ask(prompt, tools=True)
    data = parse_json(resp.text)
    data["search_sources"] = sources_from(resp)
    slides = data.get("slides", [])
    if len(slides) != 10 or slides[0].get("type") != "cover" or slides[-1].get("type") != "outro":
        raise ValueError(f"版型不符：共 {len(slides)} 張，第一張 {slides[0].get('type') if slides else '-'}")
    return data


def shorten(data: dict, pages: str) -> dict:
    prompt = f"""下面是一組 10 張輪播圖的 JSON。第 {pages} 張（從 1 開始算）文字太多、排版超出。
請只把這幾張的文字縮短約 30%（可以減少項目數，但不能低於該版型的最少數量），意思不變，其他張完全不要動。
{SLIDE_TYPES}
{RULES}
只輸出修改後的完整 JSON，不要其他文字。

{json.dumps({k: v for k, v in data.items() if k != "search_sources"}, ensure_ascii=False)}"""
    new = parse_json(ask(prompt).text)
    new["search_sources"] = data.get("search_sources", [])
    return new


def main(txt: str) -> None:
    src = Path(txt)
    out_json = src.with_suffix(".json")
    data = write_slides(src.read_text(encoding="utf-8"))
    for attempt in range(3):
        out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROOT / "render_article.py"), str(out_json)], capture_output=True, text=True)
        print(r.stdout, r.stderr)
        if r.returncode == 0:
            return
        over = [l.split(":", 1)[1] for l in r.stdout.splitlines() if l.startswith("OVERFLOW:")]
        if not over or attempt == 2:
            sys.exit("出圖失敗，請看上面的訊息")
        print(f"第 {over[0]} 張太長，請 Gemini 改短後重出")
        data = shorten(data, over[0])


if __name__ == "__main__":
    main(sys.argv[1])
