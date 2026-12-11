"""把文章輪播圖的內容 JSON 做成 10 張 1080x1350 JPG（深藍＋螢光綠版型）。

用法：python render_article.py articles/2026-12-11-muse.json
輸出：output/articles/2026-12-11-muse/01.jpg ~ 10.jpg、caption.txt、review.txt
字超出版面時會印出 OVERFLOW:頁碼 並回傳 1。
"""
import html
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
TEMPLATES = ROOT / "templates"
HANDLE = "hello20272829"
ARROW = ('<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="#C8F04A" stroke-width="2.4" '
         'stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"></path><path d="M13 6l6 6-6 6"></path></svg>')


def e(s) -> str:
    return html.escape(str(s or ""))


def head(n: int, total: int) -> str:
    return f'<div class="top"><span class="handle">@{HANDLE}</span><span class="page">{n:02d} / {total}</span></div>'


def tail(s: dict) -> str:
    out = f'<div class="note">{e(s["note"])}</div>' if s.get("note") else ""
    if s.get("source"):
        out += f'<div class="source">資料：{e(s["source"])}</div>'
    return out


def title(s: dict) -> str:
    return f'<div class="label">{e(s.get("label"))}</div><h1>{e(s.get("title"))}</h1>'


def slide_cover(s, n, total):
    chips = "".join(f"<span>{e(c)}</span>" for c in s.get("chips", []))
    return f'''<div class="slide lime cover"><div class="deco1"></div><div class="deco2"></div>{head(n, total)}
<div class="badge">{e(s.get("badge"))}</div><h1>{e(s["title"])}</h1>
<div class="sub">{e(s.get("sub"))}</div><div class="chips">{chips}</div>
<div class="swipe"><span>往右滑</span>{ARROW}</div></div>'''


def slide_list(s, n, total):
    items = ""
    for i, it in enumerate(s.get("items", []), start=1):
        if isinstance(it, dict):
            body = f'<div><div class="t">{e(it.get("title"))}</div><div class="d">{e(it.get("desc"))}</div></div>'
        else:
            body = f'<div class="t">{e(it)}</div>'
        items += f'<div class="bullet"><span class="n">{i}</span>{body}</div>'
    return f'<div class="slide">{head(n, total)}{title(s)}<div class="content">{items}</div>{tail(s)}</div>'


def slide_steps(s, n, total):
    items = "".join(
        f'<div class="step"><span class="n">{i}</span><div class="body"><div class="t">{e(st.get("title"))}</div>'
        f'<div class="d">{e(st.get("desc"))}</div></div></div>'
        for i, st in enumerate(s.get("steps", []), start=1))
    return f'<div class="slide">{head(n, total)}{title(s)}<div class="content" style="gap:22px">{items}</div>{tail(s)}</div>'


def slides_notes(s):
    notes = "".join(f"<div><b>／</b><span>{e(x)}</span></div>" for x in s.get("notes", []))
    return f'<div class="slashes">{notes}</div>' if notes else ""


def slide_compare(s, n, total):
    cards = s.get("cards", [])
    cls = "c2" if len(cards) == 2 else "c3"
    body = "".join(
        f'<div class="pcard{" hi" if i == 0 else ""}"><div class="name">{e(c.get("name"))}</div>'
        f'<div class="pre">{e(c.get("prefix"))}</div><div class="val">{e(c.get("value"))}</div>'
        f'<div class="unit">{e(c.get("unit"))}</div><div class="desc">{e(c.get("desc"))}</div></div>'
        for i, c in enumerate(cards))
    return f'<div class="slide">{head(n, total)}{title(s)}<div class="cards {cls}">{body}</div>{slides_notes(s)}{tail(s)}</div>'


def slide_big(s, n, total):
    return (f'<div class="slide">{head(n, total)}{title(s)}<div class="bigbox"><div class="big">{e(s.get("big"))}</div>'
            f'<div class="cap">{e(s.get("caption"))}</div></div>{slides_notes(s)}{tail(s)}</div>')


def slide_groups(s, n, total):
    body = "".join(
        f'<div class="group"><div class="gname">{e(g.get("name"))}</div>'
        f'<div class="chips">{"".join(f"<span>{e(x)}</span>" for x in g.get("items", []))}</div></div>'
        for g in s.get("groups", []))
    return f'<div class="slide">{head(n, total)}{title(s)}<div class="content">{body}</div>{tail(s)}</div>'


def slide_examples(s, n, total):
    items = [{"title": it.get("title"), "desc": f'「{it.get("quote", "")}」'} for it in s.get("items", [])]
    return slide_list({**s, "items": items}, n, total)


def slide_outro(s, n, total):
    pts = "".join(f"<div><b>{i}</b><span>{e(p)}</span></div>" for i, p in enumerate(s.get("points", []), start=1))
    return f'''<div class="slide lime outro">{head(n, total)}<h1>{e(s.get("title"))}</h1>
<div class="points">{pts}</div>
<div class="ctabox"><div class="c1">{e(s.get("cta"))}</div><div class="c2">追蹤 @{HANDLE}</div></div></div>'''


KINDS = {"cover": slide_cover, "list": slide_list, "steps": slide_steps, "compare": slide_compare,
         "big": slide_big, "groups": slide_groups, "examples": slide_examples, "outro": slide_outro}


def build(data: dict) -> list[str]:
    css = (TEMPLATES / "article.css").read_text(encoding="utf-8")
    slides = data["slides"]
    pages = []
    for i, s in enumerate(slides, start=1):
        maker = KINDS.get(s.get("type"), slide_list)
        pages.append(f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{css}</style></head>'
                     f'<body>{maker(s, i, len(slides))}</body></html>')
    return pages


def write_review(data: dict, out: Path) -> None:
    lines = [f"# {data.get('title', out.name)} 審核清單", ""]
    if data.get("source_url"):
        lines += [f"原文：{data['source_url']}", ""]
    if data.get("warnings"):
        lines += ["## 要特別確認的地方", ""] + [f"- {w}" for w in data["warnings"]] + [""]
    if data.get("search_sources"):
        lines += ["## Gemini 參考的網頁", ""] + [f"- {s['title']}: {s['url']}" for s in data["search_sources"]] + [""]
    lines += ["## 貼文文案", "", data.get("caption", "")]
    (out / "review.txt").write_text("\n".join(lines), encoding="utf-8")


def main(path: str) -> None:
    src = Path(path)
    data = json.loads(src.read_text(encoding="utf-8"))
    out = ROOT / "output" / "articles" / src.stem
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.jpg"):
        old.unlink()
    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1080, "height": 1350})
        for i, h in enumerate(build(data), start=1):
            # 用 file:// 開，字型檔（templates/fonts）才讀得到
            tmp = TEMPLATES / "_page.html"
            tmp.write_text(h, encoding="utf-8")
            tab.goto(tmp.resolve().as_uri(), wait_until="load")
            tab.evaluate("document.fonts.ready")
            bad = tab.evaluate("""() => {
                const s = document.querySelector('.slide');
                const bottom = s.getBoundingClientRect().bottom - 60;
                const src = s.querySelector('.source, .ctabox, .swipe');
                const limit = src ? src.getBoundingClientRect().top + 1 : bottom;
                const blocks = [...s.querySelectorAll('h1, .content, .cards, .slashes, .bigbox, .note, .points, .sub, .slide > .chips')];
                if (blocks.some(el => el.getBoundingClientRect().bottom > limit)) return true;
                return [...s.querySelectorAll('h1, .content, .cards, .slashes, .bigbox, .note, .points, .sub, .slide > .chips, .ctabox')]
                    .some(el => el.getBoundingClientRect().bottom > bottom);
            }""")
            if bad:
                problems.append(i)
            tab.screenshot(path=str(out / f"{i:02d}.jpg"), type="jpeg", quality=85)
        (TEMPLATES / "_page.html").unlink(missing_ok=True)
        browser.close()
    (out / "caption.txt").write_text(data.get("caption", ""), encoding="utf-8")
    write_review(data, out)
    print(f"完成：{out}（{len(data['slides'])} 張）")
    if problems:
        print(f"警告：第 {problems} 張文字超出版面")
        print("OVERFLOW:" + ",".join(map(str, problems)))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1])
