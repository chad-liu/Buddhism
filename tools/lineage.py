"""把 html/3.宗派人物/8.傳承流變 底下各頁的流變圖整合成一個大網頁。

用法：python tools/lineage.py
輸出 html/1.佛學總論/2.分類總表/3-4.傳承流變總圖.html。順序照左欄目錄（index.html 的 TREE），
所以新增、搬移流變圖之後，先 node build.js，再執行本程式，最後再 node build.js 一次。

每張圖原本是獨立頁面、各自帶一份 <style>，類別名稱（.main、.left……）彼此重複但定義不同。
整合時把每份樣式的選擇器都加上該圖的區塊 id（#d3 .main），:root／html／body 換成區塊本身，
各圖的樣式就不會互相干擾。原頁不動，改了原頁重跑本程式即可。
"""
import html
import json
import os
import re
import urllib.parse

from md2html import TO_TOP

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = "html/3.宗派人物/8.傳承流變"
OUT = "html/1.佛學總論/2.分類總表/3-4.傳承流變總圖.html"


def tree_order() -> list[tuple[str, list[str]]]:
    """左欄目錄裡「宗派人物 › 傳承流變」的分組與檔案路徑；白板動畫版與原圖重複，不收。"""
    doc = open(os.path.join(SITE_ROOT, "index.html"), encoding="utf-8").read()
    tree = json.loads(re.search(r"var TREE = (.*);", doc).group(1))
    people = next(c for c in tree if c["name"] == "宗派人物")
    group = next(x for x in people["files"] if x.get("group") and x["n"] == "傳承流變")
    out: list[tuple[str, list[str]]] = []
    loose = [x["p"] for x in group["children"] if "p" in x and x["p"] != OUT]
    if loose:
        out.append(("其他", loose))
    for sub in group["children"]:
        if sub.get("group"):
            out.append((sub["n"], [x["p"] for x in sub["children"] if "p" in x and "白板動畫" not in x["n"]]))
    return out


def scope_css(css: str, sid: str) -> str:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        parts = []
        for s in sel.split(","):
            s = s.strip()
            if s in (":root", "html", "body", "html body"):
                parts.append(sid)
            elif s.startswith(("body ", "html ")):
                parts.append(sid + " " + s.split(" ", 1)[1])
            else:
                parts.append(sid + " " + s)
        out.append(", ".join(parts) + " {" + body + "}")
    return "\n".join(out)


def read_page(path: str) -> tuple[str, str, str]:
    doc = open(os.path.join(SITE_ROOT, path), encoding="utf-8").read()
    # 標題用檔名（去掉序號），和左欄目錄一致；有些原頁的 <title> 沿用了別頁的名稱
    title = re.sub(r"^(?:\d+[-_]\d+[.、]?|[\d_-]+[.、])\s*", "", os.path.basename(path)).removesuffix(".html")
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", doc, re.S))
    body = re.search(r"<body[^>]*>(.*)</body>", doc, re.S).group(1).strip()
    return title, css, body


PAGE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="lineage">
<title>傳承流變總圖</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root{--ground:#D8D6CE;--paper:#EEEDE4;--ink:#1C1C18;--muted:#5E5C50;--cinnabar:#8A3226;--gold:#6D5A1E;--rule:#BEBCA8}
  *{box-sizing:border-box}
  html{scroll-behavior:smooth}
  body{margin:0;background:var(--ground);color:var(--ink);
    font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;line-height:1.8;-webkit-font-smoothing:antialiased}
  .pg{max-width:1160px;margin:0 auto;padding:48px 20px 96px}
  .pg-head{border-bottom:1px solid var(--rule);padding-bottom:24px;margin-bottom:28px}
  .pg-eyebrow{font-family:"Noto Serif TC",serif;font-size:13px;color:var(--cinnabar);letter-spacing:.3em;margin:0 0 10px}
  .pg-title{font-family:"Noto Serif TC",serif;font-weight:700;font-size:clamp(30px,5vw,42px);letter-spacing:.16em;margin:0 0 12px;line-height:1.3}
  .pg-lede{margin:0;color:var(--muted);font-size:15px;max-width:70ch}
  .pg-toc{background:var(--paper);border:1px solid var(--rule);padding:16px 20px;margin-bottom:40px;
    display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:6px 28px}
  .pg-toc b{display:block;font-family:"Noto Serif TC",serif;font-size:14px;letter-spacing:.2em;color:var(--cinnabar);margin:4px 0 2px}
  .pg-toc a{display:block;font-size:13.5px;color:var(--ink);text-decoration:none;padding:1px 0}
  .pg-toc a:hover{color:var(--cinnabar);text-decoration:underline}
  .pg-group{font-family:"Noto Serif TC",serif;font-size:24px;letter-spacing:.2em;color:var(--cinnabar);
    margin:56px 0 18px;padding-bottom:6px;border-bottom:2px solid var(--cinnabar);scroll-margin-top:12px}
  .pg-item{margin:0 0 36px;scroll-margin-top:12px}
  .pg-bar{display:flex;justify-content:space-between;align-items:baseline;gap:12px;font-size:13px;color:var(--muted);margin:0 0 6px}
  .pg-bar strong{font-family:"Noto Serif TC",serif;font-size:16px;color:var(--ink);letter-spacing:.06em}
  .pg-bar a{color:var(--gold);text-decoration:none;white-space:nowrap}
  .pg-bar a:hover{text-decoration:underline}
  .dg{border:1px solid var(--rule);border-radius:6px;overflow:hidden}
  .pg-foot{border-top:1px solid var(--rule);padding-top:20px;color:var(--muted);font-size:12.5px}
__SCOPED__
</style>
</head>
<body>
<div class="pg">
<header class="pg-head">
  <p class="pg-eyebrow">宗派人物 · 傳承流變</p>
  <div class="pg-title">傳承流變總圖</div>
  <p class="pg-lede">本站「傳承流變」分類的 __COUNT__ 張流變圖集中在同一頁，依目錄的分組排列，從印度文明、印度佛教、印度大乘到漢傳佛教。點目錄可直接跳到該圖，每張圖右上角可開啟原頁。</p>
</header>
<nav class="pg-toc">__TOC__</nav>
__BODY__
<footer class="pg-foot">本頁由各流變圖原頁自動整合產生；修改請改原頁。</footer>
</div>
__TOTOP__
</body>
</html>
"""


def main() -> None:
    groups = tree_order()
    toc, body, scoped = [], [], []
    n = 0
    for gi, (gname, paths) in enumerate(groups, 1):
        toc.append(f'<div><b><a href="#g{gi}">{html.escape(gname)}</a></b>')
        body.append(f'<h2 class="pg-group" id="g{gi}">{html.escape(gname)}</h2>')
        for path in paths:
            n += 1
            sid = f"d{n}"
            title, css, content = read_page(path)
            scoped.append(scope_css(css, "#" + sid))
            link = "/#f=" + urllib.parse.quote(path, safe="")
            toc.append(f'<a href="#{sid}">{html.escape(title)}</a>')
            body.append(f'<section class="pg-item"><div class="pg-bar"><strong>{html.escape(title)}</strong>'
                        f'<a href="{link}" target="_top">開啟原頁 ↗</a></div>'
                        f'<div class="dg" id="{sid}">\n{content}\n</div></section>')
        toc.append("</div>")
    page = (PAGE.replace("__SCOPED__", "\n".join(scoped)).replace("__TOC__", "\n".join(toc))
            .replace("__BODY__", "\n".join(body)).replace("__COUNT__", str(n)).replace("__TOTOP__", TO_TOP))
    out = os.path.join(SITE_ROOT, OUT)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"{OUT}  （{n} 張圖，{len(page) // 1024} KB）")


if __name__ == "__main__":
    main()
