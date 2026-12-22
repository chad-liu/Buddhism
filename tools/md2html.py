"""把佛學 wiki 的 Markdown 條目轉成與 html/ 既有頁面同風格的單檔 HTML。

用法：python tools/md2html.py <輸入.md> <輸出.html> [眉標文字]
（省略眉標時，自動取標題括號內的原文，沒有括號則用「佛學<分類> · <標題>」）
例：python tools/md2html.py "D:/佛學研究/wiki/01_概念/五蘊.md" "html/5.名詞術語/主要名詞/五蘊.html" "Pañca-skandha · 構成生命的五類積聚"
轉完記得執行 node build.js 更新左欄目錄（或直接 push，讓 Cloudflare 建置時執行）。
"""
import html
import os
import re
import sys
import urllib.parse

GENERATOR = '<meta name="generator" content="md2html">'

# 回頁首按鈕：在網站外框（index.html）裡由外框自己的按鈕負責，這顆只在單獨開啟本頁時出現
TO_TOP = """<!-- pgTop -->
<style>
  #pgTop{position:fixed;right:22px;bottom:22px;width:42px;height:42px;border-radius:50%;
    border:1px solid var(--rule);background:var(--paper);color:var(--cinnabar);font-size:20px;line-height:1;
    cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.18);opacity:0;visibility:hidden;transition:opacity .2s}
  #pgTop.show{opacity:.9;visibility:visible}
  #pgTop:hover{opacity:1;border-color:var(--cinnabar)}
</style>
<button id="pgTop" title="回頁首" aria-label="回頁首">↑</button>
<script>
(function () {
  let framed = false;
  try { framed = window.top !== window && !!window.parent.document.getElementById('toTop'); } catch (e) {}
  if (framed) return;
  const b = document.getElementById('pgTop');
  addEventListener('scroll', () => b.classList.toggle('show', scrollY > innerHeight / 2));
  b.onclick = () => scrollTo({ top: 0, behavior: 'smooth' });
})();
</script>
"""
SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # repo 根目錄
HTML_DIR = os.path.join(SITE_ROOT, "html")


# 排序序號（01.）與檔名中的生卒年（(602~664)、(約150~250)、(1935~)）
BARE = re.compile(r"^(?:\d+[-_]\d+[.、]?|[\d_-]+[.、])\s*|\((?:約)?前?\d+(?:世紀(?:前期|中期|後期)?|~(?:約)?(?:前?\d+)?(?:世紀)?)\)|[《》]")


def site_pages() -> dict[str, str]:
    """檔名（不含 .html）→ 站內路徑，用來把 [[連結]] 接到網站上已有的頁面。"""
    pages: dict[str, str] = {}
    gen: set[str] = set()
    bare_pages: dict[str, str] = {}
    for root, _, files in os.walk(HTML_DIR):
        for f in files:
            if f.endswith(".html"):
                full = os.path.join(root, f)
                rel = os.path.relpath(full, SITE_ROOT).replace("\\", "/")
                # 同名時優先連到本程式產生的頁面（與 wiki 條目內容一致），其次才是手工頁面
                with open(full, encoding="utf-8", errors="ignore") as fh:
                    generated = GENERATOR in fh.read(2000)
                if f[:-5] not in pages or (generated and f[:-5] not in gen):
                    pages[f[:-5]] = rel
                if generated:
                    gen.add(f[:-5])
                # 也登記去掉排序序號與生卒年的名稱，讓 [[玄奘]] 連得到「01.玄奘(602~664).html」
                bare = BARE.sub("", f[:-5])
                if bare != f[:-5]:
                    bare_pages.setdefault(bare, rel)
    for k, v in bare_pages.items():
        pages.setdefault(k, v)
    return pages


PAGES = site_pages()


def parse_front(text: str) -> tuple[dict, str]:
    meta: dict = {}
    if not text.startswith("---"):
        return meta, text
    end = text.index("\n---", 3)
    block, body = text[3:end], text[end + 4:]
    key = None
    for line in block.splitlines():
        m = re.match(r"^([^\s:][^:]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1).strip(), m.group(2).strip()
            if val.startswith("[") and val.endswith("]"):
                meta[key] = [v.strip().strip('"') for v in val[1:-1].split(",") if v.strip()]
            elif val:
                meta[key] = val
            else:
                meta[key] = []
        elif key and line.strip().startswith("-"):
            meta.setdefault(key, [])
            if isinstance(meta[key], list):
                meta[key].append(line.strip()[1:].strip().strip('"'))
    return meta, body


def wiki_link(m: re.Match) -> str:
    target, _, alias = m.group(1).replace("\\|", "|").partition("|")
    label = alias or target  # 已在 inline() 中跳脫過
    path = PAGES.get(target.strip())
    # 網站上有同名頁面時，可寫完整路徑 [[html/分類/.../檔名.html|名稱]] 指定是哪一頁
    if target.startswith("html/") and os.path.isfile(os.path.join(SITE_ROOT, html.unescape(target))):
        path = html.unescape(target)
    if path:
        href = "/#f=" + urllib.parse.quote(path, safe="")
        return f'<a class="wl" href="{href}" target="_top">{label}</a>'
    return f'<span class="wl">{label}</span>'


def inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"\[\[([^\]]+)\]\]", wiki_link, s)
    s = re.sub(r"\[([^\[\]]+)\]\((https?://[^)\s]+)\)", ext_link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return s


def table(rows: list[str]) -> str:
    # 以「|」切欄，但 [[目標|別名]] 裡的「|」不算欄位分隔
    split = lambda r: [c.strip() for c in re.split(r"(?<!\\)\|(?![^\[]*\]\])", r.strip().strip("|"))]
    cells = [split(r) for r in rows]
    head, body = cells[0], cells[2:]
    out = ['<div class="tbl"><table><thead><tr>']
    out += [f"<th>{inline(c)}</th>" for c in head]
    out.append("</tr></thead><tbody>")
    for r in body:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


MARK = re.compile(r"^([-*]|\d+\.)\s+")
# 獨立成行的連結：[說明](網址) 或 ![說明](網址)
LONE_LINK = re.compile(r"^!?\[((?:\\.|[^\[\]\\])*)\]\((https?://[^)\s]+)\)$")  # 說明文字可含 \[ \]


# 獨立成行的本機圖片：![說明](檔名.png)，圖檔放在 md 旁邊
LOCAL_IMG = re.compile(r"^!\[([^\[\]]*)\]\(([^)\s:]+\.(?:png|jpe?g|webp))\)$", re.I)
local_images: list[str] = []  # convert() 遇到的本機圖檔，build() 再壓縮成 jpg 放到 HTML 旁


def is_image(url: str) -> bool:
    if "/wiki/File" in url:  # Wikimedia 的「File:xxx.jpg」是介紹頁，不是圖檔本身
        return False
    return ("images.openai.com" in url
            or re.search(r"\.(jpe?g|png|gif|webp|svg)(\?|$)", url, re.I) is not None)


def clean_url(url: str) -> str:
    """去掉 Markdown 跳脫的「\\&」與 ChatGPT 加上的 utm_source 追蹤參數。"""
    url = url.replace("\\&", "&")
    url = re.sub(r"([?&])utm_source=chatgpt\.com(&|(?=#)|$)", lambda m: m.group(1) if m.group(2) == "&" else "", url)
    return re.sub(r"[?&](?=#|$)", "", url)


def ext_link(m: re.Match) -> str:
    url = html.escape(clean_url(html.unescape(m.group(2))))
    return f'<a class="ext" href="{url}" target="_blank" rel="noopener">{m.group(1)}</a>'


def gallery(lines: list[str], i: int) -> tuple[str, int]:
    """把連續的獨立圖片行做成圖片列（圖片直接外連原網址，不下載）。
    緊接在圖片後的獨立非圖片連結當作該圖的出處；ChatGPT 匯出時圖片列後的張數（單獨一行數字）略過。"""
    figs: list[list[str]] = []  # [說明, 圖片網址, 出處網址]
    n = len(lines)
    while i < n:
        st = lines[i].strip()
        m = LONE_LINK.match(st)
        if not st or re.fullmatch(r"\d+", st):
            i += 1
        elif m and is_image(m.group(2)):
            figs.append([re.sub(r"\\([\[\]*_])", r"\1", m.group(1)), m.group(2), ""])
            i += 1
        elif m and figs and not figs[-1][2]:
            figs[-1][2] = clean_url(m.group(2))
            i += 1
        else:
            break
    out = ['<div class="gallery">']
    for cap, src, link in figs:
        c = html.escape(cap)
        if link:
            c = f'<a class="ext" href="{html.escape(link)}" target="_blank" rel="noopener">{c}</a>'
        out.append(f'<figure><img src="{html.escape(src)}" alt="{html.escape(cap)}" loading="lazy" '
                   f'referrerpolicy="no-referrer"><figcaption>{c}</figcaption></figure>')
    out.append("</div>")
    return "".join(out), i


def indent(line: str) -> int:
    return len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip())


def parse_list(lines: list[str], i: int) -> tuple[str, int]:
    """從第 i 行開始解析一個清單（可多層縮排、項目之間可空行、項目下可接續段落）。"""
    n, base = len(lines), indent(lines[i])
    ordered = MARK.match(lines[i].strip()).group(1) not in ("-", "*")
    items: list[list[str]] = []
    while i < n:
        line, st = lines[i], lines[i].strip()
        if not st:
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            if j >= n or indent(lines[j]) < base:
                break
            if indent(lines[j]) == base and not MARK.match(lines[j].strip()):
                break
            i += 1
            continue
        ind, m = indent(line), MARK.match(st)
        if ind < base:
            break
        if ind == base:
            if not m or (m.group(1) not in ("-", "*")) != ordered:
                break
            items.append([inline(st[m.end():])])
            i += 1
        elif m:
            sub, i = parse_list(lines, i)
            items[-1].append(sub)
        else:
            items[-1].append('<p class="lp">' + inline(st) + "</p>")
            i += 1
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join("<li>" + "".join(x) + "</li>" for x in items) + f"</{tag}>", i


FAVICON = re.compile(r"^\[[^\]]*\]\(https://www\.google\.com/s2/favicons[^)]*\)$")
SECTION_NO = re.compile(r"^(\*\*)?[一二三四五六七八九十]+、")
NUM_CARD = re.compile(r"^#{2,4}\s+(\*\*)?\d+(\*\*)?\s*$")  # 只有數字的標題：ChatGPT 編號卡片


def latex_plain(s: str) -> str:
    """ChatGPT 的簡單公式 \\[ \\text{緣起} \\Rightarrow \\text{空} \\] → 「緣起 → 空」（網站沒有載入數學排版）"""
    s = re.sub(r"\\(?:text|boxed|mathrm)\{", "", s).replace("}", "")
    s = s.replace("\\Rightarrow", " → ").replace("\\rightarrow", " → ").replace("=", " ＝ ")
    return re.sub(r"\s+", " ", s).strip()


def clean_chatgpt(body: str) -> str:
    """清掉 ChatGPT「複製」帶出來的雜訊：網址裡的 \\& 跳脫與 utm_source 追蹤參數、
    引用小圖示行（favicon）與緊接其後的「來源名+2」標籤。"""
    body = body.replace("\\&", "&").replace("\\*\\*", "**").replace("\\_", "_")
    body = re.sub(r"^(\s*\d+)\\\.", r"\1.", body, flags=re.M)  # 「1\. 無明」→ 一般編號清單
    body = re.sub(r"^\\\\\[\s*(.*?)\s*\\\\\]$", lambda m: "**" + latex_plain(m.group(1)) + "**", body, flags=re.M)
    body = re.sub(r"\?utm_source=chatgpt\.com&", "?", body)
    body = re.sub(r"[?&]utm_source=chatgpt\.com", "", body)
    body = re.sub(r"\\[ \t]*$", "", body, flags=re.M)  # 行尾「\」是 Markdown 強制換行；段落與引言本來就逐行換行
    out: list[str] = []
    skip_tag = False
    for line in body.splitlines():
        st = line.strip()
        if FAVICON.match(st):
            skip_tag = True
            continue
        if skip_tag and st:
            skip_tag = False
            if re.search(r"\+\d+$", st):
                continue
        out.append(line)
    return "\n".join(out)


def convert(body: str) -> tuple[str, str, list[tuple[str, str]]]:
    """回傳（h1 標題、內文 HTML、h2 目錄清單）。"""
    # 略過剪貼來源的私人對話連結（如「來自 <https://claude.ai/chat/...>」），公開網頁不需要
    lines = [l for l in clean_chatgpt(body.strip("\n")).splitlines()
             if not re.match(r"^\s*來自\s*<\[?https://claude\.ai/chat/", l)]
    # ChatGPT 會把圖解卡片的標題複製成 # 或 ## 標題：第一個 # 之後的 # 一律降為小標；
    # 若大節用「一、二、…」編號，沒有編號的 ## 也當作卡片小標，不進目錄
    # 有些稿子大節用「# 一、…」（與頁面標題同級）、小節用 ##：第一個 # 當標題，其後標題各降一級
    #（同一份稿子偶有大節寫成「## 十二、」，這種已經是正確層級的大節不再降）
    h1_secs = sum(1 for l in lines[1:] if re.match(r"^#\s+" + SECTION_NO.pattern[1:], l.strip()))
    h2_secs = sum(1 for l in lines if re.match(r"^##\s+" + SECTION_NO.pattern[1:], l.strip()))
    if h1_secs > h2_secs:
        first = next(k for k, l in enumerate(lines) if re.match(r"^#\s", l))
        lines = [l if k <= first or not re.match(r"^#{1,3}\s", l)
                 or re.match(r"^##\s+" + SECTION_NO.pattern[1:], l.strip()) else "#" + l
                 for k, l in enumerate(lines)]
    numbered = any(re.match(r"^##\s+" + SECTION_NO.pattern[1:], l.strip()) for l in lines)
    out: list[str] = []
    toc: list[tuple[str, str]] = []
    title = ""
    i, n, sec_open = 0, len(lines), False
    para: list[str] = []

    def flush_para() -> None:
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
            para.clear()

    while i < n:
        line = lines[i]
        st = line.strip()
        if st.startswith("```"):
            flush_para()
            j = i + 1
            code = []
            while j < n and not lines[j].strip().startswith("```"):
                code.append(lines[j])
                j += 1
            out.append('<pre class="flow">' + html.escape("\n".join(code)) + "</pre>")
            i = j + 1
            continue
        if not st:
            flush_para()
            i += 1
            continue
        if st == "---":
            flush_para()
            i += 1
            continue
        if NUM_CARD.match(st):
            # ChatGPT 的編號卡片（## 1 / **慧遠** / 334－416 · … / 一祖）：連續幾張卡片合成一個編號清單，
            # 每張卡片的幾行併成一列；張數以外的行數比照第一張，避免吃掉卡片後面的正文
            flush_para()
            cards: list[list[str]] = []
            size = 0
            while i < n and NUM_CARD.match(lines[i].strip()):
                j, body_lines = i + 1, []
                while j < n and not NUM_CARD.match(lines[j].strip()) and not lines[j].lstrip().startswith("#") \
                        and (not size or len(body_lines) < size):
                    if lines[j].strip():
                        body_lines.append(lines[j].strip())
                    j += 1
                size = size or len(body_lines)
                cards.append(body_lines)
                i = j
                while j < n and not lines[j].strip():  # 卡片之間的空行
                    j += 1
                if j < n and NUM_CARD.match(lines[j].strip()):
                    i = j
            out.append('<ol class="cards">' + "".join(
                "<li>" + "　".join(inline(x) for x in c) + "</li>" for c in cards) + "</ol>")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", st)
        if m:
            flush_para()
            level, text = len(m.group(1)), m.group(2)
            if (level == 1 and title) or (level == 2 and numbered and not SECTION_NO.match(text)):
                level = 4
            text = re.sub(r"^\*\*(.+)\*\*$", r"\1", text)  # 整行加粗的標題，粗體多餘
            if level == 1:
                title = text
            elif level == 2:
                if sec_open:
                    out.append("</section>")
                sid = f"s{len(toc) + 1}"
                plain = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]+)\]\]", r"\1", text)
                toc.append((sid, plain))
                out.append(f'<section id="{sid}"><h2>{inline(text)}</h2>')
                sec_open = True
            else:
                out.append(f"<h{level}>{inline(text)}</h{level}>")
            i += 1
            continue
        if st.startswith("|"):
            flush_para()
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out.append(table(rows))
            continue
        if st.startswith(">"):
            flush_para()
            q = []
            while i < n and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + "<br>".join(inline(x) for x in q if x) + "</blockquote>")
            continue
        if MARK.match(st):
            flush_para()
            lst, i = parse_list(lines, i)
            out.append(lst)
            continue
        m = LONE_LINK.match(st)
        if m and "google.com/s2/favicons" in m.group(2):
            # ChatGPT 的引用小圖示，連同下一行的來源標籤（如「OUP Academic+2」）一起略過
            i += 1
            while i < n and not lines[i].strip():
                i += 1
            if i < n and re.fullmatch(r".{1,60}\+\d+", lines[i].strip()):
                i += 1
            continue
        if m and is_image(m.group(2)):
            flush_para()
            g, i = gallery(lines, i)
            out.append(g)
            continue
        m = LOCAL_IMG.match(st)
        if m:
            flush_para()
            local_images.append(m.group(2))
            jpg = os.path.splitext(m.group(2))[0] + ".jpg"
            cap = html.escape(m.group(1))
            out.append(f'<figure class="wide"><img src="{html.escape(jpg)}" alt="{cap}">'
                       f'<figcaption>{cap}</figcaption></figure>')
            i += 1
            continue
        para.append(st)
        i += 1
    flush_para()
    if sec_open:
        out.append("</section>")
    return title, "\n".join(out), toc


CSS = """
  :root{
    --ground:#D8D6CE;--paper:#EEEDE4;--ink:#1C1C18;--muted:#5E5C50;
    --ink-black:#28261E;--cinnabar:#8A3226;--gold:#6D5A1E;--rule:#BEBCA8;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--ground);color:var(--ink);
    font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;
    line-height:1.8;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1000px;margin:0 auto;padding:56px 24px 96px}
  header{border-bottom:1px solid var(--rule);padding-bottom:28px;margin-bottom:32px}
  .eyebrow{font-family:"Noto Serif TC",serif;font-size:13px;color:var(--cinnabar);
    letter-spacing:.3em;margin:0 0 10px;text-transform:uppercase}
  h1{font-family:"Noto Serif TC",serif;font-weight:700;
    font-size:clamp(30px,5vw,42px);letter-spacing:.16em;margin:0 0 14px}
  .lede{margin:0;color:var(--muted);font-size:15px;max-width:66ch}
  .tags{margin-top:16px;display:flex;flex-wrap:wrap;gap:6px}
  .tags span{font-size:11.5px;color:var(--gold);border:1px solid var(--rule);
    background:var(--paper);padding:1px 9px;border-radius:999px;letter-spacing:.06em}
  nav.toc{background:var(--paper);border:1px solid var(--rule);padding:14px 18px;margin-bottom:44px}
  nav.toc b{font-family:"Noto Serif TC",serif;font-size:13px;letter-spacing:.3em;color:var(--cinnabar)}
  nav.toc ol{margin:8px 0 0;padding:0;list-style:none;columns:2 260px;column-gap:28px}
  nav.toc li{font-size:13.5px;break-inside:avoid;padding:2px 0}
  nav.toc a{color:var(--ink-black);text-decoration:none;border-bottom:1px dotted var(--rule)}
  nav.toc a:hover{color:var(--cinnabar);border-bottom-color:var(--cinnabar)}
  section{margin-bottom:52px;scroll-margin-top:16px}
  h2{font-family:"Noto Serif TC",serif;font-weight:600;font-size:21px;letter-spacing:.1em;
    margin:0 0 16px;padding-bottom:8px;border-bottom:1px solid var(--rule)}
  h3{font-family:"Noto Serif TC",serif;font-weight:600;font-size:16.5px;letter-spacing:.06em;
    margin:28px 0 10px;color:var(--cinnabar)}
  p{margin:0 0 12px;font-size:15px}
  ul,ol{margin:0 0 14px;padding-left:1.5em;font-size:15px}
  li ul,li ol{margin:4px 0 6px}
  li .lp{margin:4px 0 6px;font-size:15px}
  h4{font-family:"Noto Serif TC",serif;font-weight:600;font-size:15px;letter-spacing:.05em;
    margin:20px 0 8px;color:var(--gold)}
  li{margin:3px 0}
  strong{color:var(--ink-black);font-weight:600;
    background:linear-gradient(transparent 62%,rgba(109,90,30,.16) 62%)}
  em{color:var(--muted)}
  code{font-size:.9em;background:var(--paper);padding:0 4px;border:1px solid var(--rule)}
  .wl{color:var(--cinnabar);border-bottom:1px dotted var(--cinnabar);text-decoration:none}
  a.wl:hover{border-bottom-style:solid}
  span.wl{border-bottom-color:transparent}
  .tbl{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:4px 0 18px;
    background:var(--paper);border:1px solid var(--rule)}
  table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.65}
  th{font-family:"Noto Serif TC",serif;font-weight:600;text-align:left;color:var(--ink-black);
    background:#E3E1D6;padding:9px 12px;border-bottom:1px solid var(--rule);
    letter-spacing:.06em;white-space:nowrap}
  td{padding:8px 12px;border-bottom:1px solid rgba(190,188,168,.6);vertical-align:top}
  tr:last-child td{border-bottom:0}
  td:first-child{white-space:nowrap}
  blockquote{margin:6px 0 18px;padding:14px 20px;background:var(--paper);
    border-left:3px solid var(--cinnabar);font-family:"Noto Serif TC",serif;
    font-size:15px;letter-spacing:.03em}
  pre.flow{margin:6px 0 18px;padding:16px 20px;background:var(--paper);border:1px solid var(--rule);
    border-left:3px solid var(--gold);font-family:"Noto Serif TC",serif;font-size:14px;
    line-height:1.9;white-space:pre-wrap;overflow-x:auto}
  a.ext{color:var(--cinnabar);text-decoration:none;border-bottom:1px dotted var(--cinnabar)}
  a.ext:hover{border-bottom-style:solid}
  .gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin:6px 0 22px;align-items:start}
  figure{margin:0;background:var(--paper);border:1px solid var(--rule)}
  figure img{display:block;width:100%;height:auto;background:#E3E1D6}  /* 依原圖比例完整顯示，不裁切 */
  figure.wide{margin:6px 0 22px}
  figure.wide img{height:auto;object-fit:contain}
  figcaption{font-size:12px;line-height:1.55;color:var(--muted);padding:7px 10px}
  footer{border-top:1px solid var(--rule);padding-top:20px;color:var(--muted);font-size:12.5px}
  footer ul{padding-left:1.2em;font-size:12.5px;margin:6px 0 10px}
  @media (max-width:600px){ .wrap{padding:36px 16px 72px} td:first-child{white-space:normal} }
"""

# 強調樣式的表格（深金表頭、斑馬紋、首欄加重），只用在列出的資料夾，其他頁面維持原樣
STYLED_TABLE_DIRS = (
    "2-4.印度大乘", "2-5.漢傳佛教",
    # 4.佛學經典
    "1.佛前印度", "2.早期經典", "2.阿毘達磨", "3.初期大乘", "4.般若與中觀系",
    "5.如來藏", "6.瑜伽行系(唯識)", "7.淨土三經", "8.禪宗", "9.其他",
)
TABLE_CSS = """
  .tbl{border:1px solid #A89F7C;border-radius:8px;background:#F6F4EA}
  .tbl table{border-collapse:separate;border-spacing:0}
  .tbl th{background:var(--gold);color:#FBF6EA;font-size:14.5px;letter-spacing:.08em;padding:11px 16px;border-bottom:0}
  .tbl td{padding:11px 16px;border-bottom:1px solid #D3CFB8}
  .tbl tbody tr:nth-child(even) td{background:#ECE9DB}
  .tbl td:first-child{font-family:"Noto Serif TC",serif;font-weight:600;color:#5A4C16;
    box-shadow:inset 5px 0 0 var(--gold);padding-left:20px}
  .tbl th:first-child{padding-left:20px}
  @media (max-width:600px){ .tbl th,.tbl td{padding:9px 11px} .tbl th:first-child,.tbl td:first-child{padding-left:15px}
    .tbl td{min-width:7em} .tbl td:first-child{min-width:5.5em} }
"""


def build(src: str, dst: str, eyebrow: str = "") -> None:
    text = open(src, encoding="utf-8").read()
    meta, body = parse_front(text)
    title, content, toc = convert(body)
    paren = re.search(r"（(.*?)）$", title)
    title = re.sub(r"（.*?）$", "", title).strip() or meta.get("標題", "")
    if not eyebrow:  # 沒給眉標：用標題括號內的原文，否則用分類
        eyebrow = paren.group(1) if paren else f"佛學{meta.get('分類', '概念')} · {title}"

    # 導言：取第一個 h2 之前的第一個引言或段落，移到頁首
    lede = ""
    first_sec = content.find("<section")
    pre, rest = content[:first_sec], content[first_sec:]
    m = re.search(r"<blockquote>(.*?)</blockquote>|<p>(.*?)</p>", pre, re.S)
    if m and "<table" not in pre[:m.start()]:
        lede = m.group(1) or m.group(2)
        pre = pre[:m.start()] + pre[m.end():]
    content = pre + rest

    def as_list(v: object) -> list[str]:  # 單一字串（如 來源: "[[x]]"）也當成一項
        items = v if isinstance(v, list) else [v] if v else []
        return [str(x).strip().strip('"').strip() for x in items if str(x).strip().strip('"')]

    tags = "".join(f"<span>{html.escape(t)}</span>" for t in as_list(meta.get("標籤")))
    toc_html = "".join(f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in toc)
    sources = "".join(
        "<li>" + html.escape(s.strip("[]").strip()) + "</li>" for s in as_list(meta.get("來源"))
    )
    dates = " · ".join(
        f"{k}：{html.escape(meta[k])}" for k in ("建立日期", "最後更新") if isinstance(meta.get(k), str)
    )
    footer = (f"<footer>\n  <div>資料來源：</div>\n  <ul>{sources}</ul>\n  <div>{dates}</div>\n</footer>"
              if sources or dates else "")
    folder = os.path.basename(os.path.dirname(os.path.abspath(dst)))
    css = CSS + (TABLE_CSS if folder in STYLED_TABLE_DIRS else "")
    page = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{GENERATOR}
<title>{html.escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
<style>{css}</style>
</head>
<body>
<div class="wrap">

<header>
  <p class="eyebrow">{html.escape(eyebrow)}</p>
  <h1>{html.escape(title)}</h1>
  <p class="lede">{lede}</p>
  <div class="tags">{tags}</div>
</header>

<nav class="toc"><b>目錄</b><ol>{toc_html}</ol></nav>

{content}

{footer}

</div>
{TO_TOP}</body>
</html>
"""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w", encoding="utf-8", newline="\n").write(page)
    for name in local_images:  # 本機圖檔壓成寬 1600 以內的 jpg，網站載入才不會太重
        from PIL import Image
        img = Image.open(os.path.join(os.path.dirname(src), name)).convert("RGB")
        img.thumbnail((1600, 1600))
        out = os.path.join(os.path.dirname(dst), os.path.splitext(name)[0] + ".jpg")
        img.save(out, "JPEG", quality=85, optimize=True)
        print(f"{out}  ({os.path.getsize(out) // 1024} KB)")
    print(f"{dst}  ({len(page.encode('utf-8')) // 1024} KB, {len(toc)} 節)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 主控台預設 cp950，印不出「睺」等字
    build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
