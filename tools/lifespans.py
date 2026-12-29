"""從〈宗派人物總表〉產生「人物年表」頁：每位人物一條生卒年橫條，可依類別或時代排列、標示同時代的人。

用法：python tools/lifespans.py [總表.html] [輸出.html]
預設讀 html/1.佛學總論/2.分類總表/3-1.宗派人物總表.html，輸出 html/1.佛學總論/5.時間軸/5-2.宗派人物年表.html。
總表有增減人物時，先用 md2html 重轉總表，再執行本程式，最後 node build.js。

年代欄的寫法：
  「602—664」「約前563—前483」：生卒年（約＝推估）
  「約2世紀」「約4—5世紀」「約前3世紀」：只知道世紀，畫成淡色漸層條
  「約127—150在位」：在位期間
  「佛陀時代」：約前560—前480
  「1935—」：仍在世
  空白或無法解讀的列（宗派、傳承、群體）不列入。
"""
import html
import json
import os
import re
import sys

SITE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(SITE_ROOT, "html", "1.佛學總論", "2.分類總表", "3-1.宗派人物總表.html")
OUT = os.path.join(SITE_ROOT, "html", "1.佛學總論", "5.時間軸", "5-2.宗派人物年表.html")

# 總表的段落 → 年表的類別（沒列出的段落不收）
GROUPS = {
    "原始佛教": "原始佛教",
    "印度：部派與大乘": "印度：部派與大乘",
    "漢傳佛教：人物": "漢傳佛教",
    "南傳佛教": "南傳佛教",
    "藏傳佛教": "藏傳佛教",
    "現代佛學": "現代佛學",
}
# 群體或傳承，不是單一人物
SKIP = {"五比丘", "十大論師", "班禪喇嘛"}

YEAR = r"(前)?(\d+)"


def to_year(bc: str | None, n: str) -> int:
    return -int(n) if bc else int(n)


def century(bc: str | None, n: str, end: bool) -> int:
    """第 n 世紀的起訖年；西元前 3 世紀＝前300—前201。"""
    c = int(n)
    if bc:
        return -(c - 1) * 100 - 1 if end else -c * 100
    return c * 100 if end else (c - 1) * 100 + 1


def parse_years(text: str) -> dict | None:
    t = text.replace("–", "—").replace("~", "—").strip()
    approx = t.startswith("約")
    t = t.removeprefix("約")
    if t == "佛陀時代":
        return {"s": -560, "e": -480, "kind": "era", "label": "佛陀時代"}
    m = re.fullmatch(YEAR + r"(?:—" + YEAR + r")?世紀", t)
    if m:
        s = century(m.group(1), m.group(2), False)
        e = century(m.group(3) or m.group(1), m.group(4) or m.group(2), True)
        return {"s": s, "e": e, "kind": "century", "label": ("約" if approx else "") + text.removeprefix("約")}
    m = re.fullmatch(YEAR + "—" + YEAR + "在位", t)
    if m:
        return {"s": to_year(m.group(1), m.group(2)), "e": to_year(m.group(3), m.group(4)),
                "kind": "reign", "approx": approx}
    m = re.fullmatch(YEAR + "—(?:" + YEAR + ")?", t)
    if m:
        s = to_year(m.group(1), m.group(2))
        if m.group(4) is None:
            return {"s": s, "e": None, "kind": "alive", "approx": approx}
        return {"s": s, "e": to_year(m.group(3), m.group(4)), "kind": "life", "approx": approx}
    return None


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def read_people(src: str) -> list[dict]:
    doc = open(src, encoding="utf-8").read()
    people = []
    for sec in re.findall(r"<section[^>]*><h2>(.*?)</h2>(.*?)</section>", doc, re.S):
        group = GROUPS.get(strip_tags(sec[0]))
        if not group:
            continue
        for row in re.findall(r"<tr>(.*?)</tr>", sec[1], re.S):
            cells = re.findall(r"<td>(.*?)</td>", row, re.S)
            if len(cells) < 3:
                continue
            name = strip_tags(cells[0])
            link = re.search(r'href="([^"]+)"', cells[0])
            years = parse_years(strip_tags(cells[1]))
            if name in SKIP or not years:
                continue
            people.append({"n": name, "h": html.unescape(link.group(1)) if link else "",
                           "g": group, "y": strip_tags(cells[1]), "d": strip_tags(cells[2]), **years})
    return people


PAGE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="lifespans">
<title>宗派人物年表</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600;700&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
<style>
  :root{
    --ground:#D8D6CE;--paper:#EEEDE4;--ink:#1C1C18;--muted:#5E5C50;
    --cinnabar:#8A3226;--gold:#6D5A1E;--rule:#BEBCA8;--grid:rgba(94,92,80,.16);
    --namew:150px;--rowh:30px;
  }
  *{box-sizing:border-box}
  html,body{height:100%}
  body{margin:0;background:var(--ground);color:var(--ink);display:flex;flex-direction:column;
    font-family:"Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;-webkit-font-smoothing:antialiased}
  header{padding:18px 24px 14px;border-bottom:1px solid var(--rule);display:flex;flex-wrap:wrap;
    align-items:flex-end;gap:10px 24px}
  .eyebrow{font-family:"Noto Serif TC",serif;font-size:12px;color:var(--cinnabar);letter-spacing:.3em;margin:0 0 4px}
  h1{font-family:"Noto Serif TC",serif;font-weight:700;font-size:28px;letter-spacing:.14em;margin:0}
  h1 small{font-family:"Noto Sans TC",sans-serif;font-size:14px;font-weight:400;color:var(--muted);letter-spacing:.05em;margin-left:8px}
  .bar-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-left:auto}
  .seg{display:inline-flex;border:1px solid var(--rule);border-radius:6px;overflow:hidden;background:var(--paper)}
  .seg button,.btn{font:inherit;font-size:13.5px;border:0;background:var(--paper);color:var(--ink);padding:5px 12px;cursor:pointer}
  .seg button+button{border-left:1px solid var(--rule)}
  .seg button.on{background:var(--cinnabar);color:#fff}
  .btn{border:1px solid var(--rule);border-radius:6px}
  .btn:hover,.seg button:not(.on):hover{background:#E4E2D6}
  .btn.on{background:var(--gold);border-color:var(--gold);color:#fff}
  #coInfo{font-size:13.5px;color:var(--muted);display:none;align-items:center;gap:8px}
  #coInfo b{color:var(--cinnabar)}
  .note{flex-basis:100%;margin:0;font-size:12.5px;color:var(--muted)}
  .note i{display:inline-block;width:26px;height:9px;border-radius:2px;vertical-align:middle;margin:0 4px 0 10px}

  #tl{flex:1;overflow:auto;position:relative;background:var(--paper)}
  #inner{position:relative;min-height:100%}
  .row{display:flex;height:var(--rowh);align-items:stretch}
  .lab{position:sticky;left:0;z-index:3;width:var(--namew);flex:none;background:var(--paper);
    border-right:1px solid var(--rule);display:flex;align-items:center;gap:6px;padding:0 8px;font-size:14px;white-space:nowrap;overflow:hidden}
  .trk{position:relative;flex:none}
  .grid{background-image:repeating-linear-gradient(to right,var(--grid) 0 1px,transparent 1px var(--step))}
  .hd{position:sticky;top:0;z-index:5;background:var(--paper);border-bottom:1px solid var(--rule)}
  .hd .row{height:26px}
  .hd .lab{font-size:12.5px;color:var(--muted)}
  .tick{position:absolute;top:5px;font-size:11.5px;color:var(--muted);transform:translateX(-50%);white-space:nowrap}
  .tick.major{color:var(--ink);font-weight:600}
  .band{position:absolute;top:3px;bottom:3px;border-radius:3px;font-size:11.5px;line-height:20px;
    padding:0 5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center}
  .band.cn{background:#F3DDC2;color:#6A4A1E}
  .band.cn:nth-child(even){background:#EAD0B0}
  .band.in{background:#D6E3CF;color:#3D5634}
  .band.in:nth-child(even){background:#C7D8BE}
  .gh{position:sticky;left:0;z-index:3;display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 10px;
    font-family:"Noto Serif TC",serif;font-weight:700;font-size:15px;cursor:pointer;user-select:none;background:var(--paper)}
  .gh small{font-family:"Noto Sans TC",sans-serif;font-weight:400;color:var(--muted);font-size:12.5px}
  .gh .arr{display:inline-block;font-size:10px;transition:transform .15s;color:var(--muted)}
  .grp.closed .arr{transform:rotate(-90deg)}
  .grp.closed .rows{display:none}
  .grp{border-top:1px solid var(--rule)}
  .ghrow{height:36px}
  .lab a{color:var(--ink);text-decoration:none;overflow:hidden;text-overflow:ellipsis}
  .lab a:hover{color:var(--cinnabar);text-decoration:underline}
  .ct{flex:none;width:13px;height:13px;border-radius:50%;border:1.5px solid var(--rule);background:transparent;padding:0;cursor:pointer}
  .ct:hover{border-color:var(--cinnabar)}
  .row.sel .lab{background:#E9E0EE}
  .row.sel .ct{background:var(--cinnabar);border-color:var(--cinnabar)}
  .seg-bar{position:absolute;top:5px;height:calc(var(--rowh) - 10px);border-radius:4px;cursor:default}
  .seg-bar.approx{opacity:.72;outline:1.5px dashed rgba(255,255,255,.75);outline-offset:-3px}
  .seg-bar.fuzzy{opacity:.85}
  .seg-bar.reign{background-image:repeating-linear-gradient(135deg,rgba(255,255,255,.28) 0 5px,transparent 5px 10px)!important}
  .tx{position:absolute;top:0;line-height:var(--rowh);font-size:12px;white-space:nowrap;color:var(--muted);pointer-events:none}
  .tx.in{color:#fff;padding-left:6px}
  .row.dim .seg-bar,.row.dim .tx{opacity:.18}
  .row.dim .lab a{color:#A8A69A}
  body.only .row.dim{display:none}
  body.only .grp.empty{display:none}
  #selBand{position:absolute;top:0;bottom:0;z-index:1;background:rgba(122,80,160,.10);
    border-left:1.5px dashed #C0392B;border-right:1.5px dashed #C0392B;pointer-events:none;display:none}
  .row,.grp{position:relative;z-index:2}
  #tip{position:fixed;z-index:20;max-width:320px;background:var(--ink);color:#F4F2E8;font-size:12.5px;line-height:1.6;
    padding:8px 10px;border-radius:6px;pointer-events:none;display:none;box-shadow:0 4px 14px rgba(0,0,0,.25)}
  #tip b{font-size:13.5px}
  @media (max-width:640px){:root{--namew:96px}.lab{font-size:13px}header{padding:12px}}
</style>
</head>
<body>
<header>
  <div>
    <p class="eyebrow">宗派人物 · 年表</p>
    <h1>人物年表<small id="count"></small></h1>
  </div>
  <div class="bar-tools">
    <div class="seg" role="group" aria-label="排列方式">
      <button type="button" data-g="cat" class="on">依類別</button><button type="button" data-g="era">依時代</button>
    </div>
    <span id="coInfo"><span>與 <b id="coName"></b> 同時代：<span id="coNum"></span> 人</span>
      <button type="button" class="btn" id="onlyCo">只看同時代</button>
      <button type="button" class="btn" id="clearCo" title="取消標示">✕</button></span>
    <button type="button" class="btn" id="openAll">全部展開</button>
    <button type="button" class="btn" id="closeAll">全部收合</button>
    <div class="seg" role="group" aria-label="縮放">
      <button type="button" id="zoomOut" title="縮小">−</button><button type="button" id="zoomIn" title="放大">＋</button>
    </div>
  </div>
  <p class="note">點名字開啟人物頁，點名字前的圓圈標示生存年代重疊的人。
    <i style="background:#777"></i>生卒年 <i style="background:#777;opacity:.72;outline:1.5px dashed #fff;outline-offset:-3px"></i>推估年代
    <i style="background:linear-gradient(to right,transparent,#777 30%,#777 70%,transparent)"></i>只知世紀
    <i style="background:#777 repeating-linear-gradient(135deg,rgba(255,255,255,.35) 0 5px,transparent 5px 10px)"></i>在位期間</p>
</header>
<div id="tl"><div id="inner"><div id="selBand"></div></div></div>
<div id="tip"></div>
<script>
const PEOPLE = __DATA__;
const COLORS = {'原始佛教':'#8A3226','印度：部派與大乘':'#B8621B','漢傳佛教':'#2E6688',
  '南傳佛教':'#B08A16','藏傳佛教':'#7B2D5C','現代佛學':'#3D7A3A'};
// 參考列：中國朝代與印度王朝（年代取通行說法，供對照）
const CN = [[-770,-256,'東周'],[-221,-207,'秦'],[-202,8,'西漢'],[9,23,'新'],[25,220,'東漢'],[220,265,'三國'],
  [266,316,'西晉'],[317,420,'東晉'],[420,589,'南北朝'],[581,618,'隋'],[618,907,'唐'],[907,960,'五代十國'],
  [960,1127,'北宋'],[1127,1279,'南宋'],[1279,1368,'元'],[1368,1644,'明'],[1644,1912,'清'],[1912,2030,'民國以後']];
const IN = [[-600,-322,'十六大國'],[-322,-185,'孔雀王朝'],[-185,-73,'巽伽王朝'],[30,240,'貴霜帝國'],
  [320,550,'笈多王朝'],[606,647,'戒日王朝'],[750,1161,'波羅王朝'],[1206,1526,'德里蘇丹國'],
  [1526,1857,'蒙兀兒帝國'],[1858,1947,'英屬印度'],[1947,2030,'印度共和國']];
const MIN = -600, MAX = 2030, NOW = new Date().getFullYear();
const ZOOMS = [0.3, 0.45, 0.65, 0.9, 1.3, 1.8, 2.6, 3.6];
let zi = 3, mode = 'cat', sel = null;
const closed = new Set();

const fy = (y) => y < 0 ? '前' + (-y) : String(y);
const end = (p) => p.e == null ? NOW : p.e;
// 西元前後之間沒有 0 年，年齡要少算一年
const age = (p) => end(p) - p.s - (p.s < 0 && end(p) > 0 ? 1 : 0);
function label(p) {
  if (p.kind === 'era' || p.kind === 'century') return p.label;
  const a = p.approx ? '約' : '';
  if (p.kind === 'reign') return a + fy(p.s) + '–' + fy(p.e) + '（在位）';
  if (p.kind === 'alive') return a + fy(p.s) + '–（' + age(p) + '歲，在世）';
  return a + fy(p.s) + '–' + fy(p.e) + '（' + age(p) + '歲）';
}
const overlap = (a, b) => a.s <= end(b) && b.s <= end(a);
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));

const tl = document.getElementById('tl'), inner = document.getElementById('inner');
PEOPLE.forEach((p, i) => p.i = i);

function render() {
  const px = ZOOMS[zi], W = Math.round((MAX - MIN) * px), X = (y) => (y - MIN) * px;
  const step = px >= 2.5 ? 25 : px >= 1.2 ? 50 : px >= 0.6 ? 100 : 200;
  inner.style.width = 'calc(var(--namew) + ' + W + 'px)';
  inner.style.setProperty('--step', step * px + 'px');
  const trk = (cls, body) => '<div class="trk ' + cls + '" style="width:' + W + 'px">' + body + '</div>';
  let ticks = '';
  for (let y = MIN + step; y <= MAX; y += step)  // 最左邊的刻度會被名字欄擋住，從第二格開始
    ticks += '<span class="tick' + (y % (step * 2) === 0 ? ' major' : '') + '" style="left:' + X(y) + 'px">' + (y === 0 ? '0' : fy(y)) + '</span>';
  const bands = (list, cls) => list.map(([s, e, n]) =>
    '<span class="band ' + cls + '" style="left:' + X(Math.max(s, MIN)) + 'px;width:' + (X(e) - X(Math.max(s, MIN)) - 2) + 'px" title="' +
    n + '（' + fy(s) + '–' + (e >= MAX ? '' : fy(e)) + '）">' + n + '</span>').join('');
  let h = '<div class="hd"><div class="row"><div class="lab">人物</div>' + trk('', ticks) + '</div>' +
    '<div class="row"><div class="lab">中國朝代</div>' + trk('', bands(CN, 'cn')) + '</div>' +
    '<div class="row"><div class="lab">印度王朝</div>' + trk('', bands(IN, 'in')) + '</div></div>';

  const groups = mode === 'cat' ? Object.keys(COLORS).map((g) => [g, PEOPLE.filter((p) => p.g === g)])
    : eras().map(([n, s, e]) => [n, PEOPLE.filter((p) => p.s >= s && p.s < e).sort((a, b) => a.s - b.s)]);
  for (const [g, list] of groups) {
    if (!list.length) continue;
    const vis = sel ? list.filter((p) => overlap(p, sel)).length : list.length;
    h += '<div class="grp' + (closed.has(mode + g) ? ' closed' : '') + (sel && !vis ? ' empty' : '') + '" data-g="' + esc(g) + '">' +
      '<div class="ghrow"><span class="gh"><span class="arr">▼</span>' + esc(g) + '<small>' + list.length + '</small></span></div><div class="rows">';
    for (const p of list) {
      const x1 = X(p.s), w = Math.max(X(end(p)) - x1, 4), c = COLORS[p.g], t = label(p);
      const fit = w > t.length * 11 + 14;
      const bg = p.kind === 'century' || p.kind === 'era'
        ? 'linear-gradient(to right,transparent,' + c + ' 22%,' + c + ' 78%,transparent)' : c;
      const cls = (p.kind === 'century' || p.kind === 'era') ? ' fuzzy' : p.kind === 'reign' ? ' reign' : p.approx ? ' approx' : '';
      const dim = sel && !overlap(p, sel) ? ' dim' : '';
      h += '<div class="row' + dim + (sel === p ? ' sel' : '') + '" data-i="' + p.i + '"><div class="lab">' +
        '<button class="ct" type="button" title="標示同時代的人" aria-label="標示與' + esc(p.n) + '同時代的人"></button>' +
        (p.h ? '<a href="' + esc(p.h) + '" target="_top">' + esc(p.n) + '</a>' : esc(p.n)) + '</div>' +
        '<div class="trk grid" style="width:' + W + 'px"><div class="seg-bar' + cls + '" style="left:' + x1 + 'px;width:' + w + 'px;background:' + bg + '"></div>' +
        '<span class="tx' + (fit ? ' in' : '') + '" style="left:' + (fit ? x1 : x1 + w + 6) + 'px">' + esc(t) + '</span></div></div>';
    }
    h += '</div></div>';
  }
  inner.innerHTML = '<div id="selBand"></div>' + h;
  const b = document.getElementById('selBand');
  if (sel) {
    b.style.display = 'block';
    b.style.left = 'calc(var(--namew) + ' + X(sel.s) + 'px)';
    b.style.width = (X(end(sel)) - X(sel.s)) + 'px';
  }
  document.getElementById('count').textContent = PEOPLE.length + ' 人';
}

// 依時代排列時的分段
function eras() {
  return [['佛陀時代與部派（前6—前1世紀）', -9999, 1], ['西元1—5世紀', 1, 500], ['6—10世紀', 500, 1000],
    ['11—18世紀', 1000, 1800], ['近現代（19世紀以後）', 1800, 9999]];
}

function select(p) {
  sel = sel === p ? null : p;
  document.getElementById('coInfo').style.display = sel ? 'inline-flex' : 'none';
  if (!sel) document.body.classList.remove('only'), document.getElementById('onlyCo').classList.remove('on');
  else {
    document.getElementById('coName').textContent = sel.n;
    document.getElementById('coNum').textContent = PEOPLE.filter((q) => q !== sel && overlap(q, sel)).length;
  }
  render();
}

// 縮放時維持畫面中央的年份
function zoom(d) {
  const nz = Math.min(ZOOMS.length - 1, Math.max(0, zi + d));
  if (nz === zi) return;
  const nameW = tl.querySelector('.lab').offsetWidth;
  const mid = MIN + (tl.scrollLeft + (tl.clientWidth - nameW) / 2) / ZOOMS[zi];
  zi = nz; render();
  tl.scrollLeft = (mid - MIN) * ZOOMS[zi] - (tl.clientWidth - nameW) / 2;
}

document.querySelectorAll('[data-g]').forEach((b) => b.tagName === 'BUTTON' && (b.onclick = () => {
  mode = b.dataset.g;
  document.querySelectorAll('.seg button[data-g]').forEach((x) => x.classList.toggle('on', x === b));
  render();
}));
document.getElementById('zoomIn').onclick = () => zoom(1);
document.getElementById('zoomOut').onclick = () => zoom(-1);
document.getElementById('openAll').onclick = () => { closed.clear(); render(); };
document.getElementById('closeAll').onclick = () => {
  inner.querySelectorAll('.grp').forEach((g) => closed.add(mode + g.dataset.g)); render();
};
document.getElementById('clearCo').onclick = () => sel && select(sel);
document.getElementById('onlyCo').onclick = (e) => {
  e.currentTarget.classList.toggle('on', document.body.classList.toggle('only'));
};
inner.addEventListener('click', (e) => {
  const gh = e.target.closest('.gh');
  if (gh) {
    const k = mode + gh.closest('.grp').dataset.g;
    closed.has(k) ? closed.delete(k) : closed.add(k);
    gh.closest('.grp').classList.toggle('closed');
    return;
  }
  if (e.target.closest('.ct')) select(PEOPLE[e.target.closest('.row').dataset.i]);
});

const tip = document.getElementById('tip');
inner.addEventListener('mousemove', (e) => {
  const bar = e.target.closest('.seg-bar');
  if (!bar) { tip.style.display = 'none'; return; }
  const p = PEOPLE[bar.closest('.row').dataset.i];
  tip.innerHTML = '<b>' + esc(p.n) + '</b>　' + esc(p.y) + '<br>' + esc(p.d);
  tip.style.display = 'block';
  tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px';
  tip.style.top = (e.clientY + 16 + tip.offsetHeight > innerHeight ? e.clientY - tip.offsetHeight - 10 : e.clientY + 16) + 'px';
});
inner.addEventListener('mouseleave', () => tip.style.display = 'none');

render();
</script>
</body>
</html>
"""


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else SRC
    out = sys.argv[2] if len(sys.argv) > 2 else OUT
    people = read_people(src)
    data = json.dumps(people, ensure_ascii=False).replace("</", "<\\/")
    with open(out, "w", encoding="utf-8") as f:
        f.write(PAGE.replace("__DATA__", data))
    print(f"{os.path.relpath(out, SITE_ROOT)}  （{len(people)} 人）")


if __name__ == "__main__":
    main()
