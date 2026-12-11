"""用 Gemini（含 Google 搜尋）蒐集過去 24 小時的 AI 新聞，寫成 10 張圖文的內容 JSON。

用法：python generate.py            → 產生 content/今天日期.json
      python generate.py --shorten 2,10  → 把今天內容的第 2、10 張改短
需要環境變數 GEMINI_API_KEY；可用 GEMINI_MODEL 換模型。
"""
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google import genai
from google.genai import types

ROOT = Path(__file__).parent
TW = timezone(timedelta(hours=8))
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-3.6-flash"

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

STYLE_RULES = """
寫作規則（非常重要）：
- 全部用台灣繁體中文、台灣用語（例：資料、軟體、影片、晶片、輝達），不要出現簡體字或大陸用語。
- 讀者是一般上班族，不懂技術。用白話講，不要術語；非用不可就順便解釋。
- 只寫新聞裡真的有的事實，數字一定要跟來源一致。不確定的事要寫「據報導」。不要自己編造。
- 字數上限（超過會排版爆掉，務必遵守）：
  - title：兩行，用 \\n 分行，每行最多 10 個全形字（英文字母和數字算半個字）
  - body：最多 60 字
  - why：最多 34 字，講「這跟一般人有什麼關係」
  - tag：2–4 字，例如 AI 助理、晶片、政策、台灣、AI 繪圖、冷知識、產業
  - source：媒體或公司名稱，最多 16 字，例如「OpenAI / 路透社」
"""

SCHEMA_HINT = """
輸出格式：只輸出一個 JSON 物件，不要任何其他文字、不要 markdown 符號：
{
  "cover": {"kicker": "AI 每日白話", "title": "今天 AI 圈\\n發生了什麼事？",
            "sub": "8 則新聞，用白話一次看懂",
            "items": [4 個最吸睛的重點，每個最多 11 字]},
  "news": [8 則，每則 {"tag","title","body","why","source","url"}],
  "outro": {"title": "今天重點\\n一句話",
            "line": "一句總結，兩行，用 \\n 分行，每行最多 10 字",
            "points": [3 點，每點最多 20 字],
            "cta": "追蹤我，每天一篇 AI 白話"},
  "caption": "Threads 貼文文案：開頭一句吸引人的話 + 8 則標題清單（①②…）+ 一句邀請留言的問題 + 5 個 hashtag，全長不超過 450 字。文案裡不要出現任何帳號、@ 標記或「追蹤我」之類的字"
}
url 欄位放該則新聞的原始報導網址（從搜尋結果來，不要編造）。
"""


def ask(prompt: str, search: bool = False, tries: int = 3) -> types.GenerateContentResponse:
    config = types.GenerateContentConfig(
        tools=[types.Tool(google_search=types.GoogleSearch())] if search else None,
        temperature=0.4,
    )
    for n in range(tries):
        try:
            return client.models.generate_content(model=MODEL, contents=prompt, config=config)
        except Exception as e:  # 網路或額度暫時性錯誤：等一下再試
            print(f"Gemini 呼叫失敗（第 {n + 1} 次）：{e}")
            if n == tries - 1:
                raise
            time.sleep(20 * (n + 1))


def parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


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


def recent_titles(today: datetime, days: int = 3) -> str:
    """前幾天已經發過的新聞標題，用來避免重複。"""
    lines = []
    for d in range(1, days + 1):
        p = ROOT / "content" / f"{(today - timedelta(days=d)):%Y-%m-%d}.json"
        if p.exists():
            data = json.loads(p.read_text(encoding="utf-8"))
            for n in data.get("news", []):
                lines.append(f"- {n['title'].replace(chr(10), '')}：{n['body']}")
    return "\n".join(lines)


AVOID = """
以下是前 3 天已經發過的新聞。同一件事（就算換了說法或有後續小更新）不要再選，
除非有真正重大的新進展，而且要在內容裡講清楚「新」在哪裡：
{titles}
"""


def collect(today: datetime) -> tuple[str, list[dict]]:
    since = (today - timedelta(days=1)).strftime("%Y-%m-%d")
    prompt = f"""今天是 {today:%Y-%m-%d}（台灣時間）。請用 Google 搜尋，找出 {since} 到今天這段期間，
全球最重要、一般人也會有興趣的 AI 新聞，列出 12 則候選。
優先順序：一般人用得到的新產品或新功能 > 大公司重大動作 > 跟台灣有關的（半導體、供應鏈） > 政策法規 > 有趣的冷知識。
避免：純學術論文、太技術的模型評測、同一件事重複列。
每則寫：標題、發生什麼事（含關鍵數字）、日期、來源媒體、原始網址。只列真的在這段期間發生、有可靠來源的新聞。"""
    titles = recent_titles(today)
    if titles:
        prompt += AVOID.format(titles=titles)
    resp = ask(prompt, search=True)
    return resp.text, sources_from(resp)


def write(today: datetime, notes: str) -> dict:
    prompt = f"""你是台灣的科技圖文小編。以下是今天蒐集到的 AI 新聞候選：

{notes}

請從中挑 8 則最值得一般人知道的（主題盡量分散），寫成 10 張的 Threads 圖文內容。
{AVOID.format(titles=recent_titles(today)) if recent_titles(today) else ""}
{STYLE_RULES}
{SCHEMA_HINT}"""
    data = parse_json(ask(prompt).text)
    data["date"] = today.strftime("%Y.%m.%d")
    if len(data.get("news", [])) != 8:
        raise ValueError(f"新聞數量應為 8 則，實際 {len(data.get('news', []))} 則")
    return data


def shorten(data: dict, pages: list[int]) -> dict:
    prompt = f"""下面是一組 10 張圖文的 JSON。第 {pages} 張（第 1 張是 cover，第 2–9 張是 news[0]–news[7]，第 10 張是 outro）
文字太長、排版超出。請只把這幾張的文字縮短約 25%，意思不變，其他張完全不要動。
{STYLE_RULES}
只輸出修改後的完整 JSON，不要其他文字。

{json.dumps(data, ensure_ascii=False)}"""
    new = parse_json(ask(prompt).text)
    new["date"] = data["date"]
    return new


def main() -> None:
    today = datetime.now(TW)
    path = ROOT / "content" / f"{today:%Y-%m-%d}.json"
    path.parent.mkdir(exist_ok=True)

    if len(sys.argv) > 2 and sys.argv[1] == "--shorten":
        pages = [int(x) for x in sys.argv[2].split(",")]
        data = shorten(json.loads(path.read_text(encoding="utf-8")), pages)
    else:
        notes, srcs = collect(today)
        data = write(today, notes)
        data["search_sources"] = srcs
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
