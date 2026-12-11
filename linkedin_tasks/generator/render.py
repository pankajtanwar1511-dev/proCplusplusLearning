#!/usr/bin/env python3
"""Render LinkedIn carousel posts from JSON specs into vector PDFs + PNG slides.

Usage:
  python3 render.py <specs_dir> <out_dir> [post_id ...]
  python3 render.py --images-only <specs_dir> <out_dir> [post_id ...]   (cream q.png only)

Each spec file holds one post (or a list of posts). Per post the renderer writes
  <out_dir>/<id>/slides.pdf      1080x1080 vector PDF (upload to LinkedIn as a document)
  <out_dir>/<id>/s-NN.png        1080x1080 PNG per slide (preview / review)

Pages are square: in the LinkedIn mobile feed a square page shows nearly full width
with only a sliver (~10%) of the next page, which falls inside the 72px margin and
never reveals the answer. (An optional pause page exists: AUTO_PAUSE_PAGE.)
  <out_dir>/<id>/post.txt        post text + first comment, ready to paste
  <out_dir>/<id>/q.png           code puzzles: cream single-image question (no answer), 2160x2160
  <out_dir>/<id>/image_post.txt  post text for the image version
  <out_dir>/<id>/answer_comment.txt  next-day answer comment for the image version
and <out_dir>/render_report.json with fit results. Any slide that still
overflows after auto-fit is reported as an error (exit code 1).

Inline markup allowed in every text field: `code`, **bold**, *italic*, and <br>.
See SPEC.md for the slide layouts.
"""
import html, json, re, subprocess, sys, tempfile
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import CppLexer

sys.path.insert(0, str(Path(__file__).parent))
from comments import first_comment  # noqa: E402

CHROME = "google-chrome"
MIN_CODE_PX = 28   # below this, code is hard to read on a phone
MIN_ZOOM = 0.82    # below this, slide text has shrunk too much to read comfortably
PAGE_W, PAGE_H = 1080, 1080
BRAND = "C++ Interview Prep"
FMT = HtmlFormatter(nowrap=True, style="monokai")


# ---------------------------------------------------------------- helpers
def md(text):
    """Escape, then apply the tiny inline markup."""
    if text is None:
        return ""
    parts = re.split(r'(`[^`]+`)', str(text))
    out = []
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
        else:
            e = html.escape(p).replace("&lt;br&gt;", "<br>")
            e = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', e)
            e = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<i>\1</i>', e)
            out.append(e)
    return "".join(out)


def code(src, cls=""):
    return f'<pre class="code {cls}">{highlight(src.strip(chr(10)), CppLexer(), FMT)}</pre>'


def bullets(items, cls=""):
    return f'<ul class="{cls}">' + "".join(f"<li>{md(i)}</li>" for i in items) + "</ul>"


def kicker(s, color=None):
    style = f' style="color:{color}"' if color else ""
    return f'<div class="kicker"{style}>{md(s)}</div>' if s else ""


def columns(cols):
    cells = []
    for c in cols:
        v = ""
        if c.get("verdict"):
            v = f'<div class="verdict {"ok" if c.get("verdict_ok") else "bad"}">{md(c["verdict"])}</div>'
        cells.append(f'<div><div class="colh">{md(c.get("label", ""))}</div>{code(c["code"], "col")}{v}</div>')
    return f'<div class="cols">{"".join(cells)}</div>'


# ---------------------------------------------------------------- slide layouts
def s_puzzle(s):
    h = kicker(s.get("kicker"))
    h += f'<h1>{md(s["title"])}</h1>'
    if s.get("code"):
        h += code(s["code"], "big")
    if s.get("shared_code"):
        h += code(s["shared_code"], "mid")
    if s.get("columns"):
        h += columns(s["columns"])
    if s.get("options"):
        h += '<div class="opts">' + "".join(
            f'<span><b>{chr(65 + i)}</b>{md(o)}</span>' for i, o in enumerate(s["options"])) + "</div>"
    return h


def s_question(s):
    h = kicker(s.get("kicker", "C++ Interview Question"), "#f59e0b")
    h += f'<h1>{md(s["title"])}</h1>'
    if s.get("code"):
        h += code(s["code"], "mid")
    h += '<div class="qopts">' + "".join(
        f'<div><b>{chr(65 + i)}</b>{md(o)}</div>' for i, o in enumerate(s["options"])) + "</div>"
    return h


def s_answer(s):
    h = kicker(s.get("kicker", "Answer"), "#4ade80")
    sub = f'<span>{md(s["verdict_sub"])}</span>' if s.get("verdict_sub") else ""
    h += f'<div class="ans ok">✅ {md(s["verdict"])}{sub}</div>'
    if s.get("text"):
        h += f'<p class="body-p">{md(s["text"])}</p>'
    if s.get("bullets"):
        h += bullets(s["bullets"])
    if s.get("code"):
        h += code(s["code"], "mid")
    if s.get("wrong"):
        h += f'<div class="ans bad">❌ Common wrong answer: {md(s["wrong"])}</div>'
    return h


def s_code(s):
    h = kicker(s.get("kicker", "The fix"))
    if s.get("title"):
        h += f'<h2>{md(s["title"])}</h2>'
    if s.get("code"):
        h += code(s["code"], "big")
    if s.get("columns"):
        h += columns(s["columns"])
    if s.get("bullets"):
        h += bullets(s["bullets"])
    if s.get("tip"):
        h += f'<div class="tip">⚠️ {md(s["tip"])}</div>'
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_wrong_options(s):
    h = kicker(s.get("kicker", "Why the others are wrong"))
    h += "".join(f'<div class="ans bad">❌ {md(i)}</div>' for i in s["items"])
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_cover(s):
    h = kicker(s.get("kicker", "C++ Interview Prep"))
    h += f'<div class="hero">{md(s["hero"])}</div>'
    if s.get("lead"):
        h += f'<p class="lead">{md(s["lead"])}</p>'
    return h


def s_cards(s):
    h = kicker(s.get("kicker")) + (f'<h2>{md(s["title"])}</h2>' if s.get("title") else "")
    h += '<div class="qa2">' + "".join(
        f'<div><b class="lbl">{md(c["label"])}</b>{md(c["text"])}</div>' for c in s["cards"]) + "</div>"
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_table(s):
    h = kicker(s.get("kicker")) + (f'<h2>{md(s["title"])}</h2>' if s.get("title") else "")
    head = ""
    if s.get("header"):
        head = "<tr>" + "".join(f"<th>{md(c)}</th>" for c in s["header"]) + "</tr>"
    rows = "".join("<tr>" + "".join(f"<td>{md(c)}</td>" for c in r) + "</tr>" for r in s["rows"])
    h += f'<table class="tbl">{head}{rows}</table>'
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_chain(s):
    h = kicker(s.get("kicker")) + (f'<h2>{md(s["title"])}</h2>' if s.get("title") else "")
    steps = s["steps"]
    h += '<div class="chain">' + "".join(
        f'<div class="{"fin" if i == len(steps) - 1 and s.get("final_ok", True) else ""}">{md(t)}</div>'
        for i, t in enumerate(steps)) + "</div>"
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_statement(s):
    h = kicker(s.get("kicker", "The trap"))
    h += f'<div class="hero">{md(s["hero"])}</div>'
    if s.get("lead"):
        h += f'<p class="lead">{md(s["lead"])}</p>'
    return h


def s_checklist(s):
    h = kicker(s.get("kicker")) + (f'<h2>{md(s["title"])}</h2>' if s.get("title") else "")
    h += bullets(s["items"], "checks")
    if s.get("code"):
        h += code(s["code"], "mid")
    if s.get("warn"):
        h += f'<div class="ans bad">{md(s["warn"])}</div>'
    if s.get("takeaway"):
        h += f'<div class="take">💡 {md(s["takeaway"])}</div>'
    return h


def s_myths(s):
    h = kicker(s.get("kicker", "Myth busters"), "#f87171")
    h += f'<h2>{md(s.get("title", "Answers that fail interviews"))}</h2>'
    h += '<div class="myths">' + "".join(
        f'<div class="myth"><div class="mx">❌ {md(m["myth"])}</div><div class="mo">✅ {md(m["truth"])}</div></div>'
        for m in s["items"]) + "</div>"
    return h


def s_pause(s):
    """Page 2 of every Q&A post. The mobile feed shows ~70% of page 2 next to page 1,
    so this page keeps the answer off it: one word per line, inside the left half of
    the page, so the whole message is readable in the feed's peek."""
    words = s.get("words", ["Swipe", "right", "to", "see", "answer", "➜"])
    return '<div class="pause-stack">' + "".join(
        f'<div class="pw{" arrow" if w == "➜" else ""}">{w}</div>' for w in words) + "</div>"


def s_takeaway(s):
    h = kicker(s.get("kicker", "Takeaway"))
    h += f'<div class="hero sm">{md(s["hero"])}</div>'
    if s.get("lead"):
        h += f'<p class="lead">{md(s["lead"])}</p>'
    return h


LAYOUTS = {
    "puzzle": s_puzzle, "question": s_question, "answer": s_answer, "code": s_code,
    "wrong_options": s_wrong_options, "cover": s_cover, "cards": s_cards, "table": s_table,
    "chain": s_chain, "statement": s_statement, "checklist": s_checklist, "myths": s_myths,
    "takeaway": s_takeaway, "pause": s_pause,
}


# The LinkedIn mobile feed shows ~70% of page 2 beside page 1 (checked on two phones,
# 20 Nov 2026), which revealed the answer. Every Q&A post gets the pause page as page 2.
AUTO_PAUSE_PAGE = True


def with_pause_page(post):
    """Q&A posts get the pause page inserted as page 2 when AUTO_PAUSE_PAGE is on."""
    slides = post["slides"]
    if not AUTO_PAUSE_PAGE or post.get("type") == "theory" or any(s["layout"] == "pause" for s in slides):
        return slides
    return [slides[0], {"layout": "pause", "cta": "Swipe for the answer ➜"}] + slides[1:]


def render_page(slide, n, total, topic_label, cls="", right=None, inner=None, attrs=""):
    inner = inner if inner is not None else LAYOUTS[slide["layout"]](slide)
    left = (f'<b class="ctaf">{md(slide["cta"])}</b>' if slide.get("cta")
            else f'<span>{html.escape(BRAND)} · {html.escape(topic_label)}</span>')
    right = html.escape(right) if right is not None else f"{n}/{total}"
    return (f'<section class="pg {cls}" data-n="{n}"{attrs}><div class="body"><div class="inner">{inner}</div></div>'
            f'<footer>{left}<span>{right}</span></footer></section>')


CSS = ((Path(__file__).with_name("slides.css")).read_text().replace("1350px", f"{PAGE_H}px")
       + HtmlFormatter(style="monokai").get_style_defs(".code")
       + HtmlFormatter(style="xcode").get_style_defs(".cream .code"))

FIT_JS = """<script>
const report = [];
for (const pg of document.querySelectorAll('.pg')) {
  const pres = [...pg.querySelectorAll('pre.code')];
  const body = pg.querySelector('.body');
  const wide = () => pres.some(p => p.scrollWidth > p.clientWidth + 1 || p.scrollHeight > p.clientHeight + 1);
  // Content is vertically centred, so it can spill past BOTH edges; compare the
  // content block's own height with the space available inside the body.
  const inner = pg.querySelector('.inner');
  const room = () => body.clientHeight - parseFloat(getComputedStyle(body).paddingBottom);
  const tall = () => inner.getBoundingClientRect().height / (parseFloat(body.style.zoom) || 1) > room() + 1;
  const set = v => pres.forEach(p => p.style.fontSize = v + 'px');
  let size = +(pg.dataset.max || 44);
  if (pres.length) { set(size); while (size > 22 && (wide() || tall())) { size -= 1; set(size); } }
  let zoom = 1.0;
  while (zoom > 0.74 && (tall() || wide())) { zoom = +(zoom - 0.02).toFixed(2); body.style.zoom = zoom; }
  const textWide = [...body.querySelectorAll('*')].some(e => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX !== 'visible' && e.tagName !== 'PRE');
  pg.setAttribute('data-fit', JSON.stringify({n: +pg.dataset.n, code_px: pres.length ? size : null, zoom,
    overflow: tall() || wide() || textWide}));
}
</script>"""


def build_html(post, pages=None):
    if pages is None:
        slides = with_pause_page(post)
        pages = "".join(render_page(s, i + 1, len(slides), post.get("topic_short", "Concurrency"))
                        for i, s in enumerate(slides))
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>{pages}{FIT_JS}</body></html>"""


def chrome(args, timeout=120):
    return subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                           "--virtual-time-budget=10000", *args],
                          capture_output=True, text=True, timeout=timeout)


def plain(t):
    """LinkedIn text has no markdown: drop `code` backticks and **bold**/*italic* markers."""
    t = (t or "").replace("`", "").replace("<br>", "\n")
    return re.sub(r'\*\*?(?=\S)(.+?)(?<=\S)\*\*?', r'\1', t)


def post_text(post):
    t = {k: (plain(v) if isinstance(v, str) else v) for k, v in post["text"].items()}
    tags = " ".join("#" + h for h in t.get("hashtags", []))
    body = t["hook"].rstrip() + "\n\n" + t.get("body", "").strip()
    return body.rstrip() + ("\n\n" + tags if tags else "")


IMAGE_CTA = "Comment your answer below. The full explanation goes up in the comments tomorrow."
CAROUSEL_CTA = re.compile(r"Lock in your answer below, then swipe ➜ to verify\.?")


_SETUP = re.compile(r'C\+\+\d\d|GCC(?: \d+)?|Clang(?: \d+)?|libstdc\+\+|libc\+\+|x86-64|MSVC')


def setup_label(post):
    """Version / compiler / platform from the puzzle kicker ("Puzzle · std::expected (C++23, GCC 13)"
    -> "C++23, GCC 13"). The image no longer shows the kicker, so the post text carries it."""
    k = post["slides"][0].get("kicker") or ""
    parts = list(dict.fromkeys(_SETUP.findall(k)))
    if " vs " in k and len(parts) >= 2:
        parts[:2] = [f"{parts[0]} vs {parts[1]}"]
    return ", ".join(parts)


_GENERIC_Q = re.compile(r"(Is this well-defined\? )?(What does (this|it) print\?|What happens\?|Does this compile\?|"
                        r"What prints\?|What is printed\?|What is the output\?)")


def image_question(post):
    """Question line for the post text ("" when it is generic and the hook already ends with a
    question). The options are on the image."""
    s = post["slides"][0]
    q = plain(re.sub(r"<br\s*/?>", " ", s.get("title", ""))).strip()
    hook = CAROUSEL_CTA.sub("", plain(post["text"]["hook"])).rstrip()
    show_q = q and not (_GENERIC_Q.fullmatch(q) and hook.endswith("?"))
    return q if show_q else ""


def image_post_text(post):
    """Post text for the code-only image: hook, the question (and options when needed),
    the setup line when the answer depends on version/compiler, then the comment CTA."""
    t = {k: (plain(v) if isinstance(v, str) else v) for k, v in post["text"].items()}
    hook = CAROUSEL_CTA.sub("", t["hook"]).rstrip()
    q = image_question(post)
    parts = [hook]
    if q:
        parts.append("❓ " + q)
    if setup_label(post):
        parts.append(f"⚙️ Setup: {setup_label(post)}")
    parts.append(IMAGE_CTA)
    if t.get("body", "").strip():
        parts.append(t["body"].strip())
    tags = " ".join("#" + h for h in t.get("hashtags", []))
    if tags:
        parts.append(tags)
    return "\n\n".join(parts)


def answer_comment(post):
    """Next-day comment with the answer, built from the answer slide and the fix/twist slide."""
    ans = next((s for s in post["slides"] if s["layout"] == "answer"), None)
    if not ans:
        return ""
    out = [f"✅ Answer: {plain(ans['verdict'])}"]
    if ans.get("verdict_sub"):
        out.append(plain(ans["verdict_sub"]))
    out += [""] + [f"• {plain(b)}" for b in ans.get("bullets", [])]
    if ans.get("wrong"):
        out += ["", f"❌ Common wrong answer: {plain(ans['wrong'])}"]
    fix = next((s for s in post["slides"] if s["layout"] == "code" and s.get("takeaway")), None)
    if fix:
        out += ["", f"💡 {plain(fix['takeaway'])}"]
    out += ["", "Did you get it? Reply with what you picked 👇"]
    return "\n".join(out)


def image_inner(s):
    """Code + options (the style of the old Q&A posts that did best): no title or footer."""
    h = ""
    if s.get("code"):
        h += code(s["code"], "big")
    if s.get("shared_code"):
        h += code(s["shared_code"], "mid")
    if s.get("columns"):
        h += columns(s["columns"])
    if s.get("options"):
        h += '<div class="opts">' + "".join(
            f'<span><i><b>{chr(65 + i)}</b>{md(o)}</i></span>' for i, o in enumerate(s["options"])) + "</div>"
    return h


def crop_to_code(png, margin=64, max_wide=1.91, max_tall=1.25):
    """Trim the cream page to the code plus a margin, keeping a ratio LinkedIn shows uncropped
    (1.91:1 landscape .. 4:5 portrait)."""
    from PIL import Image, ImageChops
    im = Image.open(png).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((2, 2)))
    l, t, r, b = ImageChops.difference(im, bg).getbbox()
    w, h = r - l + 2 * margin, b - t + 2 * margin
    w, h = max(w, round(h / max_tall)), max(h, round(w / max_wide))
    out = Image.new("RGB", (w, h), im.getpixel((2, 2)))
    out.paste(im.crop((l, t, r, b)), ((w - (r - l)) // 2, (h - (b - t)) // 2))
    out.save(png)


IMAGE_THEME = "dark"   # "dark": VS Code Monokai look of the old Q&A posts; "cream": light variant


def render_image(post, d, tmp):
    """Cream single-image question (page 1 only, no answer): <id>/q.png at 2x."""
    s = post["slides"][0]
    page = render_page(s, 1, 1, "", cls=f"{'cream' if IMAGE_THEME == 'cream' else 'dark'} q", right="", inner=image_inner(s), attrs=" data-max=\"40\"")
    src = Path(tmp) / f"{post['id']}-q.html"
    src.write_text(build_html(post, page))
    dom = chrome(["--dump-dom", f"file://{src}"]).stdout
    fit = [json.loads(html.unescape(m)) for m in re.findall(r'data-fit="([^"]*)"', dom)]
    pdf = Path(tmp) / f"{post['id']}-q.pdf"
    chrome([f"--print-to-pdf={pdf}", f"file://{src}"])
    subprocess.run(["pdftoppm", "-r", "192", "-png", "-singlefile", str(pdf), str(d / "q")], capture_output=True)
    crop_to_code(d / "q.png")
    (d / "image_post.txt").write_text(image_post_text(post) + "\n")
    (d / "answer_comment.txt").write_text(answer_comment(post) + "\n")
    return fit[0] if fit else {}


def render_post(post, out_dir, tmp):
    pid = post["id"]
    d = out_dir / pid
    d.mkdir(parents=True, exist_ok=True)
    src = Path(tmp) / f"{pid}.html"
    src.write_text(build_html(post))
    dom = chrome(["--dump-dom", f"file://{src}"]).stdout
    fits = [json.loads(html.unescape(m)) for m in re.findall(r'data-fit="([^"]*)"', dom)]
    chrome([f"--print-to-pdf={d / 'slides.pdf'}", f"file://{src}"])
    for old in d.glob("s-*.png"):
        old.unlink()
    subprocess.run(["pdftoppm", "-r", "96", "-png", str(d / "slides.pdf"), str(d / "s")],
                   capture_output=True)
    # normalise names to s-01.png ...
    for p in sorted(d.glob("s-*.png")):
        n = int(re.search(r'-(\d+)\.png$', p.name).group(1))
        p.rename(d / f"s-{n:02d}.png")
    img = render_image(post, d, tmp) if post.get("type") == "code_puzzle" else None
    if img:
        fits.append(dict(img, n="q"))
    txt = post_text(post)
    (d / "post.txt").write_text(
        f"=== POST TEXT ===\n{txt}\n\n=== FIRST COMMENT ===\n{first_comment(post)}\n")
    return {"id": pid, "slides": len(with_pause_page(post)), "fit": fits,
            "overflow": [f["n"] for f in fits if f.get("overflow")],
            "small_code": [f["n"] for f in fits if f.get("code_px") and f["code_px"] < MIN_CODE_PX],
            "small_text": [f["n"] for f in fits if f.get("zoom", 1) < MIN_ZOOM],
            "chars": len(txt), "png": len(list(d.glob("s-*.png"))),
            "image": (d / "q.png").exists() if img is not None else None}


def load_specs(specs_dir):
    # The cover kicker defaults to the chapter title from <chapter>/chapter.json.
    meta = Path(specs_dir).parent / "chapter.json"
    title = json.loads(meta.read_text()).get("title") if meta.exists() else None
    posts = []
    for f in sorted(Path(specs_dir).glob("*.json")):
        data = json.loads(f.read_text())
        for p in (data if isinstance(data, list) else data.get("posts", [data])):
            p["_file"] = f.name
            for s in p.get("slides", []):
                if s.get("layout") == "cover" and "kicker" not in s and title:
                    s["kicker"] = title
            posts.append(p)
    return posts


def main():
    args = [a for a in sys.argv[1:] if a != "--images-only"]
    images_only = len(args) != len(sys.argv) - 1
    specs_dir, out_dir = Path(args[0]), Path(args[1])
    only = set(args[2:])
    if images_only:   # cream single-image questions only; carousels are left untouched
        bad = 0
        with tempfile.TemporaryDirectory() as tmp:
            for p in load_specs(specs_dir):
                if p.get("type") != "code_puzzle" or (only and p["id"] not in only):
                    continue
                d = out_dir / p["id"]
                d.mkdir(parents=True, exist_ok=True)
                f = render_image(p, d, tmp)
                ok = (d / "q.png").exists() and not f.get("overflow") and (f.get("code_px") or 99) >= MIN_CODE_PX \
                    and f.get("zoom", 1) >= MIN_ZOOM
                bad += not ok
                print(f'{p["id"]:12s} image  code {f.get("code_px")}px  zoom {f.get("zoom")}  {"ok" if ok else "PROBLEM"}')
        print(f"\nimages done, {bad} with problems")
        sys.exit(1 if bad else 0)
    out_dir.mkdir(parents=True, exist_ok=True)
    posts = [p for p in load_specs(specs_dir) if not only or p["id"] in only]
    rep_path = out_dir / "render_report.json"
    report = json.loads(rep_path.read_text()) if rep_path.exists() and only else {}
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for p in posts:
            r = render_post(p, out_dir, tmp)
            report[p["id"]] = r
            flag = "OVERFLOW slides " + str(r["overflow"]) if r["overflow"] else "ok"
            if r["small_code"]:
                flag += f" SMALL CODE (<{MIN_CODE_PX}px) slides {r['small_code']}"
            if r["small_text"]:
                flag += f" SMALL TEXT (zoom<{MIN_ZOOM}) slides {r['small_text']}"
            if r["overflow"] or r["small_code"] or r["small_text"] or r["png"] != r["slides"]:
                bad += 1
            zooms = [f["zoom"] for f in r["fit"] if f["zoom"] < 1]
            print(f'{p["id"]:12s} {r["slides"]} slides  text {r["chars"]:4d} chars  '
                  f'{"zoom " + str(min(zooms)) if zooms else ""}  {flag}')
    rep_path.write_text(json.dumps(report, indent=1))
    print(f"\n{len(posts)} posts rendered, {bad} with problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
