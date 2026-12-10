"""把每日內容 JSON 轉成 10 張 1080x1350 的 PNG 和貼文文案。

用法：python render.py content/2026-12-10.json
輸出：output/2026-12-10/01.jpg ~ 10.jpg、caption.txt
"""
import html
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
CSS = (ROOT / "templates" / "style.css").read_text(encoding="utf-8")


def esc(s: str) -> str:
    return html.escape(s)


def page(body: str, data: dict, n: int, total: int, src: str = "") -> str:
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body>{body.replace("__TOP__", f'''<div class="top"><span class="brand">AI 每日白話</span>
<span class="page">{data["date"]} · {n:02d}/{total}</span></div>''')}
<div class="foot"><span class="src">{esc(src)}</span><span class="handle">@{esc(data["handle"])}</span></div>
</body></html>"""


def build_pages(data: dict) -> list[str]:
    news = data["news"]
    total = len(news) + 2
    pages = []

    c = data["cover"]
    items = "".join(f"<li>{esc(i)}</li>" for i in c["items"])
    pages.append(page(f"""<div class="slide cover">__TOP__
<span class="kicker">{esc(c["kicker"])}</span>
<h1>{esc(c["title"])}</h1>
<div class="sub">{esc(c["sub"])}</div>
<ul>{items}</ul>
<div class="swipe">往左滑 →</div></div>""", data, 1, total))

    for i, item in enumerate(news, start=1):
        pages.append(page(f"""<div class="slide news">__TOP__
<div class="num"><b>{i:02d}</b><span class="tag">{esc(item["tag"])}</span></div>
<h2>{esc(item["title"])}</h2>
<div class="body">{esc(item["body"])}</div>
<div class="why"><div class="label">跟你有什麼關係？</div><p>{esc(item["why"])}</p></div>
</div>""", data, i + 1, total, "資料來源：" + item["source"]))

    o = data["outro"]
    pts = "".join(f"<li>{esc(p)}</li>" for p in o["points"])
    pages.append(page(f"""<div class="slide outro">__TOP__
<h2>{esc(o["title"])}</h2>
<div class="line">{esc(o["line"])}</div>
<ol>{pts}</ol>
<div class="cta">追蹤 @{esc(data["handle"])}<small>{esc(o["cta"])}</small></div>
</div>""", data, total, total))
    return pages


def write_review(data: dict, out: Path) -> None:
    """給本人審核用：每則新聞的原始連結，方便點開核對。"""
    lines = [f"# {data['date']} 審核清單", "", "## 每則新聞的原始報導", ""]
    for i, n in enumerate(data["news"], start=1):
        title = n["title"].replace("\n", "")
        lines.append(f"{i + 1:02d}. {title}（{n['source']}）")
        lines.append(f"    {n.get('url') or '（沒有附網址，請自行確認）'}")
    if data.get("search_sources"):
        lines += ["", "## Gemini 搜尋時參考的網頁", ""]
        lines += [f"- {s['title']}: {s['url']}" for s in data["search_sources"]]
    lines += ["", "## 貼文文案", "", data["caption"]]
    (out / "review.txt").write_text("\n".join(lines), encoding="utf-8")


def main(path: str) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = ROOT / "output" / Path(path).stem
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    pages = build_pages(data)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1080, "height": 1350})
        problems = []
        for i, h in enumerate(pages, start=1):
            tab.set_content(h, wait_until="load")
            overflow = tab.evaluate("""() => {
                const foot = document.querySelector('.foot').getBoundingClientRect().top;
                const els = [...document.querySelectorAll('.slide > *:not(.foot):not(.top)')];
                return els.some(e => e.getBoundingClientRect().bottom > foot - 16);
            }""")
            if overflow:
                problems.append(i)
            tab.screenshot(path=str(out / f"{i:02d}.jpg"), type="jpeg", quality=85)
        browser.close()
    (out / "caption.txt").write_text(data["caption"], encoding="utf-8")
    write_review(data, out)
    print(f"完成：{out}（{len(pages)} 張）")
    if problems:
        print(f"警告：第 {problems} 張文字超出版面，請縮短內容")
        print("OVERFLOW:" + ",".join(map(str, problems)))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
