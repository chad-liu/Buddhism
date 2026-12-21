"""把 md/佛經原典 的經文（純文字 Markdown）轉成適合誦讀的單檔 HTML，風格與 md2html 產生的頁面一致。

用法：python tools/sutra2html.py <輸入.md> <輸出.html> [眉標文字]
例：python tools/sutra2html.py "md/佛經原典/摩訶般若波羅蜜多心經(玄奘譯).md" "html/4.佛學經典/1.佛經原典/1.摩訶般若波羅蜜多心經(玄奘譯).html" "Prajñāpāramitā Hṛdaya Sūtra"

輸入格式：第一個非空行是經名（可帶 # ），其後每一行是一句經文，空行分段。
「## 品名」是分章標題（會列進頁首目錄），「### 」是章之下的小節標題（不列進目錄），「> 」開頭的行是偈頌。
經文照原檔逐字輸出，不做任何校改。檔名括號內的文字（如「玄奘譯」）當作譯者標示。
CBETA 上的經典可以用 tools/cbeta_sutra.py 一次完成取文、轉 md、產生頁面。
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
  /* 長經的章節（品）標題與頁首目錄 */
  .sutra h2{{font-size:19px;font-weight:700;letter-spacing:.3em;color:var(--cinnabar);text-align:center;
    margin:2.2em 0 1.2em;padding-top:1em;border-top:1px solid var(--rule)}}
  .sutra h2:first-child{{margin-top:0;padding-top:0;border-top:0}}
  /* 卷之下的小節（如《雜阿含經》各卷裡的「（一）」經次）：不列入目錄 */
  .sutra h3{{font-size:15px;font-weight:600;letter-spacing:.2em;color:var(--gold);text-align:center;
    margin:1.8em 0 .6em}}
  .sutra h2+h3{{margin-top:0}}
  nav.toc{{background:var(--paper);border:1px solid var(--rule);padding:16px 22px;margin:0 0 24px;
    font-family:"Noto Serif TC",serif;font-size:14.5px;columns:2 14em;column-gap:28px}}
  nav.toc a{{display:block;color:var(--ink-black);text-decoration:none;padding:3px 0;letter-spacing:.08em}}
  nav.toc a:hover{{color:var(--cinnabar)}}
  /* 偈頌：置中；三十頌這類全篇偈頌另加頌次編號 */
  .sutra p.verse{{text-align:center;color:var(--gold)}}
  .sutra p.verse.num{{counter-increment:verse;position:relative}}
  .sutra p.verse.num::before{{content:"第" counter(verse,trad-chinese-informal) "頌";display:block;
    font-size:12px;letter-spacing:.3em;color:var(--muted);line-height:1.6}}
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

{toc}<article class="sutra">
{body}
</article>

<footer>全文共 {count} 字（不計標點）。</footer>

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

    # 經名之後的作者／譯者行：「〈世親菩薩造〉」「姚秦天竺三藏鳩摩羅什譯」這類，不算經文
    bylines: list[str] = []
    while True:
        rest = [ln for ln in lines if ln.strip()]
        if not rest or len(bylines) >= 3:
            break
        t = rest[0].strip()
        if re.fullmatch(r"〈[^〉]+〉", t) or re.fullmatch(r"[^。，]{2,80}(?:[譯造編撰集述釋說]|筆受)", t):
            bylines.append(t.strip("〈〉"))
            lines.remove(rest[0])
        else:
            break

    # 空行分段；每一行是一句，獨立成行顯示
    # 偈頌的辨認：原檔以全形空白開頭的行（如《唯識二十論》的頌），
    # 或整行無標點、正好 20 字的五言四句（如《唯識三十頌》，自動切成四句）
    paras: list[list[str]] = [[]]
    kinds: list[set] = [set()]
    for ln in lines:
        # 長經的分章：「## 序品第一」自成一段，輸出成標題並列入頁首目錄
        # 「### 」是卷之下的小節標題，同樣自成一段，但不列入目錄
        if ln.startswith(("## ", "### ")):
            if paras[-1]:
                paras.append([])
                kinds.append(set())
            sub = ln.startswith("### ")
            paras[-1].append(ln[4 if sub else 3:].strip())
            kinds[-1].add("sub" if sub else "head")
            paras.append([])
            kinds.append(set())
            continue
        # 「> 」開頭的行明確標為偈頌（句間以全形空白分開，如《法華經》的重頌）
        if ln.startswith("> "):
            kinds[-1].add("verse")
            paras[-1].append(ln[2:].strip())
            continue
        if ln.strip():
            raw = ln.replace("\u200b", "")  # 去掉複製時夾帶的零寬空白
            # 從 CBETA 複製時夾帶的校勘註記編號，如「[7]」「[＊]」：註記內容沒有收錄，編號一併去掉
            raw = re.sub(r"\[(?:\d+|＊|\*)\]", "", raw)
            t = raw.strip()
            five =re.fullmatch(r"[^\s。，、；：！？「」]{20}", t)
            if five:
                t = "　".join(t[i:i + 5] for i in range(0, 20, 5))
                if paras[-1]:                 # 每一頌自成一段，才能逐頌編號
                    paras.append([])
                    kinds.append(set())
                kinds[-1].add("num")
            # 複製經文時夾帶的半形空白：緊鄰標點的刪掉，其餘（如咒語分句）改成全形空白
            t = re.sub(r"\s+(?=[。，、；：！？])|(?<=[。，、；：！？])\s+", "", t)
            # 全形空白開頭但含「。」的是段首縮排的散文（如《大乘百法明門論》），不是偈頌
            kinds[-1].add("verse" if (five or (raw.startswith("　") and "。" not in t)) else "prose")
            paras[-1].append(re.sub(r"\s+", "　", t))
            if five:
                paras.append([])
                kinds.append(set())
        elif paras[-1]:
            paras.append([])
            kinds.append(set())
    pairs = [(p, k) for p, k in zip(paras, kinds) if p]

    # 「即說咒曰」之後的咒語用朱色標出（咒語和「即說咒曰」在同一行時，只標後半）
    trigger = re.compile(r"(即說咒曰|即說呪曰|說咒曰|說呪曰|即說咒|即說呪)[：:。]?")
    out, toc, in_mantra, count = [], [], False, 0
    for p, kind in pairs:
        if kind == {"head"}:
            hid = f"s{len(toc) + 1}"
            toc.append(f'<a href="#{hid}">{html.escape(p[0])}</a>')
            out.append(f'<h2 id="{hid}">{html.escape(p[0])}</h2>')
            continue
        if kind == {"sub"}:
            out.append(f'<h3>{html.escape(p[0])}</h3>')
            continue
        spans, said = [], False
        for ln in p:
            count += len(re.sub(r"[\s。，、；：！？?「」『』（）()．·]", "", ln))
            m = None if in_mantra else trigger.search(ln)
            if m and ln[m.end():].strip("　 "):
                spans.append(f'<span class="ln">{html.escape(ln[:m.end()])}'
                             f'<span class="mantra">{html.escape(ln[m.end():])}</span></span>')
            else:
                cls = "ln mantra" if in_mantra else "ln"
                spans.append(f'<span class="{cls}">{html.escape(ln)}</span>')
                said = said or in_mantra
            if m:
                in_mantra = True
                said = said or bool(ln[m.end():].strip("　 "))
        if said:  # 咒語唸完了：之後的經文恢復一般顏色（一部經可能有好幾段咒）
            in_mantra = False
        cls = ""
        if kind == {"verse"} or kind == {"verse", "num"}:
            cls = ' class="verse num"' if "num" in kind else ' class="verse"'
        out.append(f"<p{cls}>" + "".join(spans) + "</p>")

    m = re.search(r"[（(]([^()（）]+)[)）]\s*$", os.path.splitext(os.path.basename(src))[0])
    if not bylines and m:
        bylines = [m.group(1)]
    by_html = []
    for b in bylines:
        if "　" in b:  # 原文已有全形空格（如「奉　詔譯」的抬頭），照原樣顯示
            by_html.append(f'<p class="by">{html.escape(b.strip())}</p>')
            continue
        mm = re.fullmatch(r"(.+?)\s*([譯造編撰集述釋說])", b.strip())
        who, act = (mm.group(1), mm.group(2)) if mm else (b, "")
        who = re.sub(r"\s+", "　", who.strip())
        who = re.sub(r"造(?=.)", "　造　", who)  # 造論者與釋論者同一行（「龍樹菩薩造梵志青目釋」）
        by_html.append(f'<p class="by">{html.escape(who)}{"　" + act if act else ""}</p>')
    by = "\n  ".join(by_html)
    eb = f'<p class="eyebrow">{html.escape(eyebrow)}</p>\n  ' if eyebrow else ""
    toc_html = ('<nav class="toc">\n' + "\n".join(toc) + "\n</nav>\n\n") if toc else ""
    return TEMPLATE.format(title=html.escape(title), eyebrow=eb, by=by, toc=toc_html,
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
