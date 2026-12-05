"""把 md/佛經原典 的經文（純文字 Markdown）轉成適合誦讀的單檔 HTML，風格與 md2html 產生的頁面一致。

用法：python tools/sutra2html.py <輸入.md> <輸出.html> [眉標文字]
例：python tools/sutra2html.py "md/佛經原典/摩訶般若波羅蜜多心經(玄奘譯).md" "html/4.佛學經典/佛經原典/摩訶般若波羅蜜多心經(玄奘譯).html" "Prajñāpāramitā Hṛdaya Sūtra"

輸入格式：第一個非空行是經名（可帶 # ），其後每一行是一句經文，空行分段。
經文照原檔逐字輸出，不做任何校改。檔名括號內的文字（如「玄奘譯」）當作譯者標示。
轉完記得執行 node build.js 更新左欄目錄（或直接 push，讓 Cloudflare 建置時執行）。
"""
import html
import os
import re
import sys

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="sutra2html">
<title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root{{
    --ground:#D8D6CE;--paper:#EEEDE4;--ink:#1C1C18;--muted:#5E5C50;
    --ink-black:#28261E;--cinnabar:#8A3226;--gold:#6D5A1E;--rule:#BEBCA8;
  }}
  *{{box-sizing:border-box}}
  body{{margin:0;background:var(--ground);color:var(--ink);
    font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;
    line-height:1.8;-webkit-font-smoothing:antialiased}}
  .wrap{{max-width:760px;margin:0 auto;padding:56px 24px 96px}}
  header{{border-bottom:1px solid var(--rule);padding-bottom:24px;margin-bottom:28px;text-align:center}}
  .eyebrow{{font-family:"Noto Serif TC",serif;font-size:13px;color:var(--cinnabar);
    letter-spacing:.3em;margin:0 0 10px}}
  h1{{font-family:"Noto Serif TC",serif;font-weight:700;
    font-size:clamp(26px,5vw,38px);letter-spacing:.18em;margin:0 0 10px}}
  .by{{margin:0;color:var(--muted);font-family:"Noto Serif TC",serif;font-size:15px;letter-spacing:.3em}}
  .tools{{display:flex;justify-content:center;gap:8px;margin:0 0 24px}}
  .tools button{{font:inherit;font-size:12.5px;color:var(--ink-black);background:var(--paper);
    border:1px solid var(--rule);padding:3px 12px;cursor:pointer;letter-spacing:.1em}}
  .tools button:hover{{color:var(--cinnabar);border-color:var(--cinnabar)}}
  .sutra{{background:var(--paper);border:1px solid var(--rule);padding:36px 32px;
    font-family:"Noto Serif TC",serif;font-size:21px;line-height:2.2;letter-spacing:.14em;
    color:var(--ink-black)}}
  .sutra p{{margin:0 0 1.1em}}
  .sutra p:last-child{{margin-bottom:0}}
  .sutra .ln{{display:block}}
  .sutra .mantra{{color:var(--cinnabar)}}
  /* 直排：由右至左，一句一行 */
  body.vert .sutra{{writing-mode:vertical-rl;width:100%;height:min(78vh,640px);overflow-x:auto;
    padding:32px 28px;line-height:2.3}}
  body.vert .sutra p{{margin:0 0 0 1.1em}}
  footer{{border-top:1px solid var(--rule);margin-top:32px;padding-top:16px;color:var(--muted);
    font-size:12.5px;text-align:center}}
  @media (max-width:600px){{ .wrap{{padding:36px 14px 72px}}
    .sutra{{padding:24px 18px;font-size:18.5px;letter-spacing:.1em}} }}
</style>
</head>
<body>
<div class="wrap">

<header>
  {eyebrow}<h1>{title}</h1>
  {by}
</header>

<div class="tools">
  <button type="button" id="dir">直排閱讀</button>
</div>

<article class="sutra">
{body}
</article>

<footer>經文依原檔逐字收錄，共 {count} 字（不計標點）。</footer>

</div>
<script>
  // 直排／橫排切換，記住上次的選擇
  (function(){{
    var b = document.getElementById('dir'), k = 'sutra.vert';
    function set(v){{ document.body.classList.toggle('vert', v);
      b.textContent = v ? '橫排閱讀' : '直排閱讀';
      try{{ localStorage.setItem(k, v ? '1' : '0'); }}catch(e){{}} }}
    var v = false; try{{ v = localStorage.getItem(k) === '1'; }}catch(e){{}}
    set(v);
    b.onclick = function(){{ set(!document.body.classList.contains('vert')); }};
  }})();
</script>
</body>
</html>
"""


def convert(src: str, eyebrow: str) -> str:
    with open(src, encoding="utf-8-sig") as f:
        lines = [ln.rstrip() for ln in f.read().splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    title = lines.pop(0).lstrip("#").strip()

    # 經名下一行若是「……譯」（如「姚秦天竺三藏鳩摩羅什譯」），當作譯者標示，不算經文
    byline = ""
    rest = [ln for ln in lines if ln.strip()]
    if rest and re.fullmatch(r"[^。，]{2,30}譯", rest[0].strip()):
        byline = rest[0].strip()
        lines.remove(rest[0])

    # 空行分段；每一行是一句，獨立成行顯示
    paras: list[list[str]] = [[]]
    for ln in lines:
        if ln.strip():
            # 複製經文時夾帶的半形空白：緊鄰標點的刪掉，其餘（如咒語分句）改成全形空白
            t = re.sub(r"\s+(?=[。，、；：！？])|(?<=[。，、；：！？])\s+", "", ln.strip())
            paras[-1].append(re.sub(r"\s+", "　", t))
        elif paras[-1]:
            paras.append([])
    paras = [p for p in paras if p]

    # 「即說咒曰」之後的咒語用朱色標出（咒語和「即說咒曰」在同一行時，只標後半）
    trigger = re.compile(r"(即說咒曰|即說呪曰|說咒曰|說呪曰|即說咒|即說呪)[：:。]?")
    out, in_mantra, count = [], False, 0
    for p in paras:
        spans = []
        for ln in p:
            count += len(re.sub(r"[\s。，、；：！？「」『』（）()．·]", "", ln))
            m = None if in_mantra else trigger.search(ln)
            if m and ln[m.end():].strip("　 "):
                spans.append(f'<span class="ln">{html.escape(ln[:m.end()])}'
                             f'<span class="mantra">{html.escape(ln[m.end():])}</span></span>')
            else:
                cls = "ln mantra" if in_mantra else "ln"
                spans.append(f'<span class="{cls}">{html.escape(ln)}</span>')
            if m:
                in_mantra = True
        out.append("<p>" + "".join(spans) + "</p>")

    m = re.search(r"[（(]([^()（）]+)[)）]\s*$", os.path.splitext(os.path.basename(src))[0])
    by = ""
    who = byline or (m.group(1) if m else "")
    if who:
        who = re.sub(r"\s+", "　", re.sub(r"譯$", "", who).strip())
        by = f'<p class="by">{html.escape(who)}　譯</p>'
    eb = f'<p class="eyebrow">{html.escape(eyebrow)}</p>\n  ' if eyebrow else ""
    return TEMPLATE.format(title=html.escape(title), eyebrow=eb, by=by,
                           body="\n".join(out), count=count)


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    eyebrow = sys.argv[3] if len(sys.argv) > 3 else ""
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(convert(src, eyebrow))
    print("已輸出：" + dst)


if __name__ == "__main__":
    main()
