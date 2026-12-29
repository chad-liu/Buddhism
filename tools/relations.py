"""從〈宗派人物總表〉與各人物頁的內文產生「人物關係圖」頁。

用法：python tools/relations.py [總表.html] [輸出.html]
預設讀 html/1.佛學總論/2.分類總表/3-1.宗派人物總表.html，輸出 html/1.佛學總論/2.分類總表/3-3.宗派人物關係圖.html。
總表或人物頁有增減時，先用 md2html 重轉總表，再執行本程式，最後 node build.js。

關係怎麼算：
  人物：沿用 lifespans.py 從總表讀出的人物（有生卒年的人）；每人的頁面＝總表該列的人物頁＋「另見」頁。
  人物之間：A 的頁面提到 B 的次數＋B 的頁面提到 A 的次數＝連線粗細。
  人物與宗派：人物頁提到某宗派兩次以上，畫一條淡色細線。
  名字可能是一般詞彙的（真諦、護法、法藏……）只在後面接著論師、三藏、譯等字樣時才算，寫在 ALIASES。
"""
import html
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lifespans import SITE_ROOT, read_people  # noqa: E402

SRC = os.path.join(SITE_ROOT, "html", "1.佛學總論", "2.分類總表", "3-1.宗派人物總表.html")
OUT = os.path.join(SITE_ROOT, "html", "1.佛學總論", "2.分類總表", "3-3.宗派人物關係圖.html")

# 別名與比對規則（正規式）；沒列的人只比對總表上的名稱
ALIASES = {
    "佛陀": ["佛陀", "釋迦牟尼", "悉達多", "世尊"],
    "目犍連": ["目犍連(?!子)", "目連"],
    "大迦葉": ["大迦葉", "摩訶迦葉"],
    "摩訶迦旃延": ["迦旃延"],
    "提婆達多": ["提婆達多", "調達"],
    "摩訶波闍波提": ["摩訶波闍波提", "大愛道"],
    "迦膩色伽一世": ["迦膩色伽"],
    "龍樹": ["龍樹", "龍猛"],
    "提婆": ["提婆(?!達多)", "聖天"],
    "清辨": ["清辨", "清辯"],
    "世親": ["世親", "天親"],
    "難陀": ["(?<![阿跋孫])難陀"],
    "護法": [r"護法(?=論師|菩薩|（|\(|一系|系|的見解|之說|正義|為正|、難陀|、安慧|與安慧|與難陀)"],
    "宗密": ["宗密(?![切宗教集])", "圭峰"],
    "法藏": ["法藏(?!比丘|部|菩薩|館|寺|經)", "賢首"],
    "真諦": [r"真諦(?=三藏|（|\(|所譯|譯出|法師|大師|來華|等人|與玄奘|、玄奘)"],
    "廬山慧遠": ["慧遠"],
    "鳩摩羅什": ["鳩摩羅什", "羅什"],
    "竺道生": ["道生"],
    "菩提達摩": ["達摩(?!多羅)"],
    "智顗": ["智顗", "智者大師"],
    "吉藏": ["吉藏", "嘉祥大師"],
    "惠能": ["惠能", "慧能", "六祖"],
    "荷澤神會": ["神會"],
    "馬祖道一": ["馬祖"],
    "百丈懷海": ["百丈"],
    "永明延壽": ["延壽"],
    "第十四世達賴喇嘛": ["達賴"],
    "楊仁山": ["楊仁山", "楊文會"],
    "歐陽竟無": ["歐陽竟無", "歐陽漸"],
    "支婁迦讖": ["支婁迦讖", "支讖"],
    "寂護": ["寂護", "靜命"],
    "蓮華生": ["蓮華生", "蓮花生", "蓮師"],
}

# 宗派節點：名稱、比對規則、連到的頁面
SCHOOLS = [
    ("說一切有部", ["說一切有部", "有部"], "html/2.歷史演進/2-3.部派佛教/說一切有部.html"),
    ("中觀學派", ["中觀"], "html/3.宗派人物/2.印度大乘/中觀/中觀學派深度介紹.html"),
    ("唯識學派", ["瑜伽行", "唯識(?!宗)"], "html/3.宗派人物/2.印度大乘/唯識/唯識學派.html"),
    ("三論宗", ["三論宗"], "html/3.宗派人物/3.漢傳佛教/中國八宗知識圖譜/三論宗.html"),
    ("天台宗", ["天台"], "html/3.宗派人物/3.漢傳佛教/天台宗/天台宗.html"),
    ("華嚴宗", ["華嚴宗"], "html/3.宗派人物/3.漢傳佛教/華嚴宗/華嚴宗.html"),
    ("法相宗", ["法相宗", "法相唯識宗", "唯識宗"], "html/3.宗派人物/3.漢傳佛教/中國八宗知識圖譜/唯識宗.html"),
    ("律宗", ["律宗", "南山律"], "html/3.宗派人物/3.漢傳佛教/中國八宗知識圖譜/律宗.html"),
    ("淨土宗", ["淨土宗", "念佛"], "html/3.宗派人物/3.漢傳佛教/淨土宗/淨土宗.html"),
    ("禪宗", ["禪宗"], "html/3.宗派人物/3.漢傳佛教/禪宗/禪宗.html"),
    ("密宗", ["密宗", "密教", "真言宗"], "html/3.宗派人物/3.漢傳佛教/中國八宗知識圖譜/密宗.html"),
]
SCHOOL_MIN = 2  # 人物頁提到宗派至少幾次才畫線


def page_text(path: str) -> str:
    doc = open(os.path.join(SITE_ROOT, path), encoding="utf-8").read()
    doc = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", doc)
    return html.unescape(re.sub(r"<[^>]+>", " ", doc))


def person_pages(src: str, names: set[str]) -> dict[str, list[str]]:
    """總表每列的人物頁與「另見」頁。"""
    doc = open(src, encoding="utf-8").read()
    pages: dict[str, list[str]] = {}
    for row in re.findall(r"<tr>(.*?)</tr>", doc, re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if not cells:
            continue
        name = html.unescape(re.sub(r"<[^>]+>", "", cells[0])).strip()
        if name in names and name not in pages:
            pages[name] = [urllib.parse.unquote(h.split("#f=", 1)[1])
                           for c in (cells[0], cells[-1]) for h in re.findall(r'href="([^"]+)"', c) if "#f=" in h]
    return pages


def count_mentions(text: str, patterns: list[tuple[str, str]], skip: str) -> dict[str, int]:
    """依長的名稱優先比對；比對到的字先遮掉，「目犍連子帝須」就不會再算成「目犍連」。"""
    counts: dict[str, int] = {}

    def hit(m: re.Match, name: str) -> str:
        if name != skip:
            counts[name] = counts.get(name, 0) + 1
        return "\0" * len(m.group(0))

    for pat, name in patterns:
        text = re.sub(pat, lambda m: hit(m, name), text)
    return counts


def build(src: str) -> tuple[list[dict], list[list]]:
    people = read_people(src)
    names = {p["n"] for p in people}
    pages = person_pages(src, names)
    texts = {n: " ".join(page_text(p) for p in pages.get(n, [])) for n in names}

    aliases = {n: ALIASES.get(n, [n]) for n in names}
    plen = lambda a: len(re.sub(r"\(.*?\)|\\.|[\[\]?!<=]", "", a))  # noqa: E731
    pp = sorted(((a, n) for n, al in aliases.items() for a in al), key=lambda x: -plen(x[0]))
    edges: dict[tuple[str, str], int] = {}
    for n, t in texts.items():
        for m, c in count_mentions(t, pp, n).items():
            k = tuple(sorted((n, m)))
            edges[k] = edges.get(k, 0) + c

    sp = sorted(((a, s[0]) for s in SCHOOLS for a in s[1]), key=lambda x: -plen(x[0]))
    school_edges = []
    for n, t in texts.items():
        for s, c in count_mentions(t, sp, "").items():
            if c >= SCHOOL_MIN:
                school_edges.append([n, s, c, 1])

    nodes = [{"id": p["n"], "g": p["g"], "h": p["h"], "yr": p["y"], "d": p["d"], "s": 0} for p in people]
    used = {e[1] for e in school_edges}
    nodes += [{"id": s[0], "g": "宗派", "h": "/#f=" + urllib.parse.quote(s[2], safe=""), "yr": "", "d": "", "s": 1}
              for s in SCHOOLS if s[0] in used]
    links = [[a, b, w, 0] for (a, b), w in sorted(edges.items())] + school_edges
    return nodes, links


PAGE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="relations">
<title>宗派人物關係圖</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root{--ground:#D8D6CE;--paper:#EEEDE4;--ink:#1C1C18;--muted:#5E5C50;--cinnabar:#8A3226;--gold:#6D5A1E;--rule:#BEBCA8}
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;background:var(--ground);color:var(--ink);display:flex;flex-direction:column;
    font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;-webkit-font-smoothing:antialiased}
  header{padding:12px 20px 10px;border-bottom:1px solid var(--rule)}
  .eyebrow{font-family:"Noto Serif TC",serif;font-size:12px;color:var(--cinnabar);letter-spacing:.3em;margin:0 0 4px}
  h1{font-family:"Noto Serif TC",serif;font-weight:700;font-size:24px;letter-spacing:.14em;margin:0}
  h1 small{font-family:"Noto Sans TC",sans-serif;font-size:14px;font-weight:400;color:var(--muted);letter-spacing:.05em;margin-left:8px}
  .chips,.tools{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:7px}
  .chip,.btn{font:inherit;font-size:13.5px;border:1px solid var(--rule);background:var(--paper);color:var(--ink);
    padding:3px 11px;border-radius:999px;cursor:pointer}
  .chip i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:1px}
  .chip.on{background:var(--cinnabar);border-color:var(--cinnabar);color:#fff}
  .btn{border-radius:6px}
  .btn.on{background:var(--gold);border-color:var(--gold);color:#fff}
  .seg{display:inline-flex}
  .seg .btn{border-radius:0}
  .seg .btn+.btn{border-left:0}
  .seg .btn:first-child{border-radius:6px 0 0 6px}
  .seg .btn:last-child{border-radius:0 6px 6px 0}
  .seg .btn.on{background:var(--cinnabar);border-color:var(--cinnabar)}
  #q{font:inherit;font-size:13.5px;padding:5px 10px;border:1px solid var(--rule);border-radius:6px;background:#fff;min-width:170px}
  .note{margin:6px 0 0;font-size:12px;color:var(--muted)}
  #wrap{flex:1;position:relative;overflow:hidden;background:var(--paper)}
  svg{width:100%;height:100%;display:block;cursor:grab;user-select:none}
  svg.drag{cursor:grabbing}
  .lk{stroke:#8E8A78;stroke-linecap:round}
  .lk.sch{stroke:#B9B39A;stroke-dasharray:4 3}
  .nd{cursor:pointer}
  .nd text{font-size:12px;fill:var(--ink);paint-order:stroke;stroke:var(--paper);stroke-width:3.5px;stroke-linejoin:round;pointer-events:none}
  .nd.big text{font-weight:600}
  .nd circle,.nd rect{stroke:#fff;stroke-width:1.5}
  .dim{opacity:.12}
  .hit circle,.hit rect{stroke:#E0A800;stroke-width:4}
  .on-path{stroke:#C0392B!important;opacity:1!important}
  .sel circle,.sel rect{stroke:var(--ink);stroke-width:3}
  #panel{position:absolute;top:12px;right:12px;width:290px;max-height:calc(100% - 24px);overflow:auto;background:rgba(238,237,228,.97);
    border:1px solid var(--rule);border-radius:8px;padding:12px 14px;font-size:13.5px;line-height:1.65;display:none;box-shadow:0 4px 16px rgba(0,0,0,.12)}
  #panel h2{font-family:"Noto Serif TC",serif;font-size:18px;margin:0 0 2px;letter-spacing:.08em}
  #panel .meta{color:var(--muted);font-size:12.5px}
  #panel a{color:var(--cinnabar)}
  #panel ol{margin:6px 0 0;padding-left:0;list-style:none}
  #panel li{display:flex;justify-content:space-between;gap:8px;padding:2px 0;border-bottom:1px dotted var(--rule);cursor:pointer}
  #panel li:hover{color:var(--cinnabar)}
  #panel li span{color:var(--muted);font-size:12px;white-space:nowrap}
  #panel .x{position:absolute;top:6px;right:8px;border:0;background:none;font-size:18px;cursor:pointer;color:var(--muted)}
  #panel .row{display:flex;gap:6px;margin:8px 0}
  #pathMsg{margin:6px 0;color:var(--cinnabar)}
  @media (max-width:640px){#panel{width:calc(100% - 24px);top:auto;bottom:12px;max-height:45%}}
</style>
</head>
<body>
<header>
  <p class="eyebrow">宗派人物 · 關係圖</p>
  <h1>人物關係圖<small id="count"></small></h1>
  <div class="tools"><span class="chips" id="chips" style="margin:0"></span>
    <button type="button" class="btn" id="cross">只看跨類別</button>
    <span class="seg" id="wseg"></span>
    <input id="q" type="search" placeholder="標示人名…" autocomplete="off">
    <button type="button" class="btn" id="fit">重新置中</button>
  </div>
  <p class="note">滾輪縮放、拖曳移動，節點也可以拖動。點節點看它的連線，也能找出兩人之間的最短路徑。實線＝兩人的頁面互相提到（越粗提到越多），虛線＝人物頁提到的宗派，方塊＝宗派。</p>
</header>
<div id="wrap">
  <svg id="svg"><g id="vp"><g id="gl"></g><g id="gn"></g></g></svg>
  <div id="panel"></div>
</div>
<script>
const NODES = __NODES__;
const LINKS = __LINKS__;
const COLORS = {'原始佛教':'#8A3226','印度：部派與大乘':'#B8621B','漢傳佛教':'#2E6688',
  '南傳佛教':'#B08A16','藏傳佛教':'#7B2D5C','現代佛學':'#3D7A3A','宗派':'#5E5C50'};
const SHORT = {'印度：部派與大乘':'印度'};
const WS = [1, 2, 3, 5, 10];
const NS = 'http://www.w3.org/2000/svg';
const byId = {};
NODES.forEach((n, i) => { n.i = i; byId[n.id] = n; n.adj = []; n.w = 0; });
const L = LINKS.map(([a, b, w, s]) => ({ a: byId[a], b: byId[b], w, s }));
L.forEach((l) => { l.a.adj.push(l); l.b.adj.push(l); if (!l.s) { l.a.w += l.w; l.b.w += l.w; } });
NODES.forEach((n) => n.r = n.s ? 9 : Math.max(6, Math.min(22, 4 + Math.sqrt(n.w) * 1.15)));
const other = (l, n) => l.a === n ? l.b : l.a;
let cat = '全部', minW = 1, cross = false, sel = null, pathFrom = null, path = null;

// ---- 版面：簡單的力導向模擬，同類別的人彼此稍微吸引 ----
function layout() {
  const groups = [...new Set(NODES.map((n) => n.g))];
  NODES.forEach((n, i) => {
    const a = groups.indexOf(n.g) / groups.length * Math.PI * 2 + i * 0.37;
    const r = 260 + (i % 7) * 25;
    n.x = Math.cos(a) * r; n.y = Math.sin(a) * r; n.vx = 0; n.vy = 0;
  });
  for (let t = 0; t < 600; t++) {
    const k = 1 - t / 600;
    for (let i = 0; i < NODES.length; i++) for (let j = i + 1; j < NODES.length; j++) {
      const p = NODES[i], q = NODES[j];
      let dx = q.x - p.x, dy = q.y - p.y, d2 = dx * dx + dy * dy + 0.01;
      const min = p.r + q.r + 26;
      const f = 9000 / d2 + (d2 < min * min ? 2 : 0);
      const d = Math.sqrt(d2); dx /= d; dy /= d;
      p.vx -= dx * f; p.vy -= dy * f; q.vx += dx * f; q.vy += dy * f;
    }
    for (const l of L) {
      const dx = l.b.x - l.a.x, dy = l.b.y - l.a.y, d = Math.sqrt(dx * dx + dy * dy) + 0.01;
      const s = l.s ? 0.002 : 0.003 + Math.min(0.02, Math.log2(l.w + 1) * 0.003);
      const f = (d - 140) * s;
      l.a.vx += dx / d * f; l.a.vy += dy / d * f; l.b.vx -= dx / d * f; l.b.vy -= dy / d * f;
    }
    const cg = {};
    NODES.forEach((n) => { const c = cg[n.g] || (cg[n.g] = { x: 0, y: 0, k: 0 }); c.x += n.x; c.y += n.y; c.k++; });
    NODES.forEach((n) => {
      const c = cg[n.g];
      n.vx += (c.x / c.k - n.x) * 0.006 - n.x * 0.0012;
      n.vy += (c.y / c.k - n.y) * 0.006 - n.y * 0.0012;
      const v = Math.hypot(n.vx, n.vy), cap = 30 * k + 2;
      if (v > cap) { n.vx *= cap / v; n.vy *= cap / v; }
      n.x += n.vx; n.y += n.vy; n.vx *= 0.55; n.vy *= 0.55;
    });
  }
}

// ---- 畫圖 ----
const svg = document.getElementById('svg'), vp = document.getElementById('vp');
const gl = document.getElementById('gl'), gn = document.getElementById('gn');
function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
function draw() {
  L.forEach((l) => {
    l.el = el('line', { class: 'lk' + (l.s ? ' sch' : ''), 'stroke-width': l.s ? 0.9 : Math.min(9, 0.8 + Math.log2(l.w) * 1.1),
      'stroke-opacity': l.s ? 0.6 : Math.min(0.75, 0.28 + l.w / 40) }, gl);
  });
  NODES.forEach((n) => {
    const g = el('g', { class: 'nd' + (n.r >= 12 ? ' big' : ''), 'data-i': n.i }, gn);
    if (n.s) el('rect', { x: -n.r, y: -n.r, width: n.r * 2, height: n.r * 2, rx: 2, fill: COLORS[n.g] }, g);
    else el('circle', { r: n.r, fill: COLORS[n.g] }, g);
    const t = el('text', { x: n.r + 3, y: 4 }, g); t.textContent = n.id;
    const tt = el('title', {}, g); tt.textContent = n.id + (n.yr ? '　' + n.yr : '') + (n.d ? '\n' + n.d : '');
    n.el = g;
  });
  place();
}
function place() {
  L.forEach((l) => { l.el.setAttribute('x1', l.a.x); l.el.setAttribute('y1', l.a.y); l.el.setAttribute('x2', l.b.x); l.el.setAttribute('y2', l.b.y); });
  NODES.forEach((n) => n.el.setAttribute('transform', 'translate(' + n.x + ',' + n.y + ')'));
}

// ---- 篩選與標示 ----
function linkVisible(l) {
  if (l.w < minW && !l.s) return false;
  if (l.s && minW > 2) return false;
  if (cross && (l.s || l.a.g === l.b.g)) return false;
  if (cat !== '全部' && l.a.g !== cat && l.b.g !== cat) return false;
  return true;
}
function update() {
  const vis = new Set();
  L.forEach((l) => { l.vis = linkVisible(l); if (l.vis) { vis.add(l.a); vis.add(l.b); } });
  if (cat !== '全部') NODES.forEach((n) => n.g === cat && vis.add(n));
  if (cat === '全部' && minW === 1 && !cross) NODES.forEach((n) => vis.add(n));
  if (sel) vis.add(sel);
  const near = sel ? new Set([sel, ...sel.adj.filter((l) => l.vis).map((l) => other(l, sel))]) : null;
  const pset = path ? new Set(path) : null;
  const q = document.getElementById('q').value.trim();
  L.forEach((l) => {
    l.el.style.display = l.vis ? '' : 'none';
    const onPath = pset && pset.has(l.a) && pset.has(l.b) && Math.abs(path.indexOf(l.a) - path.indexOf(l.b)) === 1;
    l.el.classList.toggle('on-path', !!onPath);
    l.el.classList.toggle('dim', pset ? !onPath : !!sel && l.a !== sel && l.b !== sel);
  });
  NODES.forEach((n) => {
    n.el.style.display = vis.has(n) ? '' : 'none';
    n.el.classList.toggle('dim', pset ? !pset.has(n) : !!near && !near.has(n));
    n.el.classList.toggle('sel', n === sel);
    n.el.classList.toggle('hit', !!q && n.id.includes(q));
  });
  document.getElementById('count').textContent = NODES.filter((n) => !n.s).length + ' 人 · ' + L.filter((l) => !l.s).length + ' 條關係';
}

// ---- 面板 ----
const panel = document.getElementById('panel');
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function showPanel() {
  if (!sel) { panel.style.display = 'none'; return; }
  const ls = sel.adj.filter((l) => l.vis).sort((a, b) => (a.s - b.s) || (b.w - a.w));
  let h = '<button class="x" title="關閉">×</button><h2>' + esc(sel.id) + '</h2><div class="meta">' +
    esc(SHORT[sel.g] || sel.g) + (sel.yr ? '　' + esc(sel.yr) : '') + '</div>' +
    (sel.d ? '<div>' + esc(sel.d) + '</div>' : '') +
    (sel.h ? '<div><a href="' + esc(sel.h) + '" target="_top">開啟' + (sel.s ? '宗派' : '人物') + '頁 →</a></div>' : '') +
    '<div class="row"><button class="btn' + (pathFrom ? ' on' : '') + '" id="pathBtn">' + (pathFrom ? '請點另一個節點…' : '找最短路徑') + '</button></div>';
  if (path) h += '<div id="pathMsg">最短路徑（' + (path.length - 1) + ' 步）：' + path.map((n) => esc(n.id)).join(' → ') + '</div>';
  else if (path === false) h += '<div id="pathMsg">目前顯示的連線裡，兩人之間沒有路徑。</div>';
  h += '<b>連線 ' + ls.length + '</b><ol>' + ls.map((l) => '<li data-i="' + other(l, sel).i + '">' + esc(other(l, sel).id) +
    '<span>' + (l.s ? '提到 ' + l.w + ' 次' : '互相提到 ' + l.w + ' 次') + '</span></li>').join('') + '</ol>';
  panel.innerHTML = h; panel.style.display = 'block';
}
panel.addEventListener('click', (e) => {
  if (e.target.closest('.x')) { pick(null); return; }
  if (e.target.id === 'pathBtn') { pathFrom = pathFrom ? null : sel; path = null; showPanel(); update(); return; }
  const li = e.target.closest('li');
  if (li) pick(NODES[li.dataset.i]);
});
function bfs(a, b) {
  const prev = new Map([[a, null]]), qu = [a];
  while (qu.length) {
    const n = qu.shift();
    if (n === b) break;
    for (const l of n.adj) if (l.vis && !l.s) {  // 路徑只走人物之間的連線
      const m = other(l, n); if (!prev.has(m)) { prev.set(m, n); qu.push(m); } }
  }
  if (!prev.has(b)) return false;
  const p = []; for (let n = b; n; n = prev.get(n)) p.unshift(n);
  return p;
}
function pick(n) {
  if (pathFrom && n && n !== pathFrom) { path = bfs(pathFrom, n); sel = pathFrom; pathFrom = null; update(); showPanel(); return; }
  sel = n === sel ? null : n; pathFrom = null; path = null;
  update(); showPanel();
}

// ---- 縮放、拖曳 ----
let view = { x: 0, y: 0, k: 1 };
const applyView = () => vp.setAttribute('transform', 'translate(' + view.x + ',' + view.y + ') scale(' + view.k + ')');
function fit() {
  const shown = NODES.filter((n) => n.el.style.display !== 'none');
  const xs = shown.map((n) => n.x), ys = shown.map((n) => n.y);
  const x0 = Math.min(...xs) - 30, x1 = Math.max(...xs) + 90, y0 = Math.min(...ys) - 30, y1 = Math.max(...ys) + 30;
  const W = svg.clientWidth, H = svg.clientHeight;
  view.k = Math.max(0.75, Math.min(W / (x1 - x0), H / (y1 - y0), 2));  // 太小字看不清，寧可讓圖超出畫面再拖曳
  view.x = W / 2 - (x0 + x1) / 2 * view.k; view.y = H / 2 - (y0 + y1) / 2 * view.k;
  applyView();
}
svg.addEventListener('wheel', (e) => {
  e.preventDefault();
  const r = svg.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
  const k = Math.min(6, Math.max(0.2, view.k * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
  view.x = mx - (mx - view.x) * k / view.k; view.y = my - (my - view.y) * k / view.k; view.k = k;
  applyView();
}, { passive: false });
let drag = null;
svg.addEventListener('pointerdown', (e) => {
  const g = e.target.closest('.nd');
  drag = { node: g ? NODES[g.dataset.i] : null, x: e.clientX, y: e.clientY, moved: false };
  svg.setPointerCapture(e.pointerId); svg.classList.add('drag');
});
svg.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
  if (!drag.moved) return;
  if (drag.node) { drag.node.x += dx / view.k; drag.node.y += dy / view.k; place(); }
  else { view.x += dx; view.y += dy; applyView(); }
  drag.x = e.clientX; drag.y = e.clientY;
});
svg.addEventListener('pointerup', () => {
  if (drag && !drag.moved) pick(drag.node);
  drag = null; svg.classList.remove('drag');
});

// ---- 工具列 ----
const chips = document.getElementById('chips');
['全部', ...Object.keys(COLORS)].forEach((g) => {
  if (g !== '全部' && !NODES.some((n) => n.g === g)) return;
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'chip' + (g === cat ? ' on' : '');
  b.innerHTML = (g === '全部' ? '' : '<i style="background:' + COLORS[g] + '"></i>') + (SHORT[g] || g);
  b.onclick = () => { cat = g; chips.querySelectorAll('.chip').forEach((c) => c.classList.toggle('on', c === b)); path = null; update(); showPanel(); fit(); };
  chips.appendChild(b);
});
const wseg = document.getElementById('wseg');
WS.forEach((w) => {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn' + (w === minW ? ' on' : ''); b.textContent = '≥' + w;
  b.title = '只顯示互相提到 ' + w + ' 次以上的關係';
  b.onclick = () => { minW = w; wseg.querySelectorAll('.btn').forEach((c) => c.classList.toggle('on', c === b)); path = null; update(); showPanel(); };
  wseg.appendChild(b);
});
document.getElementById('cross').onclick = (e) => { cross = !cross; e.currentTarget.classList.toggle('on', cross); path = null; update(); showPanel(); };
document.getElementById('fit').onclick = fit;
document.getElementById('q').addEventListener('input', () => {
  update();
  const q = document.getElementById('q').value.trim();
  const n = q && NODES.find((x) => x.id.includes(q));
  if (n) { view.x = svg.clientWidth / 2 - n.x * view.k; view.y = svg.clientHeight / 2 - n.y * view.k; applyView(); }
});
document.getElementById('q').addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  const q = e.target.value.trim(), n = q && NODES.find((x) => x.id.includes(q));
  if (n) pick(n);
});
addEventListener('resize', fit);

layout(); draw(); update(); fit();
</script>
</body>
</html>
"""


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else SRC
    out = sys.argv[2] if len(sys.argv) > 2 else OUT
    nodes, links = build(src)
    dump = lambda x: json.dumps(x, ensure_ascii=False).replace("</", "<\\/")  # noqa: E731
    with open(out, "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__NODES__", dump(nodes)).replace("__LINKS__", dump(links)))
    pp = sum(1 for e in links if not e[3])
    print(f"{os.path.relpath(out, SITE_ROOT)}  （{len(nodes)} 個節點，人物關係 {pp} 條，宗派連線 {len(links) - pp} 條）")


if __name__ == "__main__":
    main()
