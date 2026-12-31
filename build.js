// 掃描 html/ 底下的分類資料夾，把檔案樹寫進 index.html 的 `var TREE = ...;` 那一行。
// 並把各頁內文抽成 search/*.json，供左欄的「內文」搜尋使用（不進 git，部署時重新產生）。
// 新增／移除 HTML 後執行：node build.js（Cloudflare 從 GitHub 自動部署時也會執行）
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const ROOT = __dirname;
const CONTENT = 'html';
const INDEX = path.join(ROOT, 'index.html');

// 被 .gitignore 排除的檔案（例如有版權的整本書）不列入目錄，書名才不會出現在公開的 index.html
let ignored = new Set();
try {
  const out = execSync('git ls-files --others --ignored --exclude-standard -z ' + CONTENT,
    { cwd: ROOT, encoding: 'utf8' });
  ignored = new Set(out.split('\0').filter(Boolean));
} catch (e) { /* 沒有 git 時（如部署環境）照常掃描；被忽略的檔案本來就不在那裡 */ }

// 資料夾名稱前面的「1.」「2-1.」「A.」只用來排序，顯示時拿掉
const label = (name) => name.replace(/^(?:[\d-]+|[A-Za-z])[-.]\s*/, '');
// 「EP01.」這類集數編號照數字排序，排在沒有編號的檔案之前（和「01.」一樣）
const sortKey = (name) => name.replace(/^EP(?=\d)/, '');
// 檔名帶「（影片）」的排在同一個資料夾的最前面
const isVideo = (name) => name.includes('（影片）');
const byNumber = (a, b) => isVideo(b) - isVideo(a) || sortKey(a).localeCompare(sortKey(b), 'zh-Hant', { numeric: true });

function subDirs(dir) {
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
    .map((d) => d.name)
    .sort(byNumber);
}

// 每頁的來源性質（顯示在網站的工具列與搜尋結果；五類的說明在 index.html 的 SRC）：
//   原典 sutra、書籍 book、網路資源 web、AI 整理 ai、心得 note
// 由上往下比對路徑，第一個符合的為準；都不符合就是 AI 整理。新增整本原書時，要在 book 那幾條補上路徑
const SOURCES = [
  ['sutra', /^html\/4\.佛學經典\/0\.佛經原典\//],
  ['sutra', /^html\/4\.佛學經典\/9\.其他\/玄奘《謝高昌王送沙彌及國書綾絹等啟》\.html$/],   // 玄奘的書信原文，取自維基文庫
  ['ai', /^html\/9\.心得筆記\/(?:\d+\.)?從網站看我的學佛方法與態度/],          // 由 AI 分析網站寫成
  ['note', /^html\/9\.心得筆記\//],
  ['note', /^html\/1\.佛學總論\/4\.影片動畫\/1\.影片\/1\.網站製作說明/],   // 由作者的心得改成影片
  ['book', /^html\/6\.書籍網路\/1\.印順\/\d+\.印順_[^/]+\.html$/],   // 佛法概論、唯識學探源
  ['book', /^html\/6\.書籍網路\/1\.印順\/[^/]+\/\d+\./],            // 有編號的是原書章節，沒編號的是整理條目
  ['book', /^html\/6\.書籍網路\/4\.劉紀璐_中國哲學導論\//],
  ['book', /^html\/6\.書籍網路\/3\.聖嚴法師\/聖嚴_學佛三書\.html$/],
  ['web', /^html\/6\.書籍網路\/30\.其他\/01\.傅佩榮_/],              // 臺大開放式課程
  ['web', /^html\/6\.書籍網路\/16\.王利杰\//],
  ['web', /^html\/2\.歷史演進\/2-2\.原始佛教\/印度佛教史地理圖略/],   // 莊春江網站的地圖與地名表
  ['web', /^html\/6\.書籍網路\/21\.耿侃唯識\/駁斥耿侃/],              // 轉載網路文章
  ['web', /^html\/2\.歷史演進\/2-8\.現代佛學\/(?:淨空法師：|南懷瑾是)/],            // 「清涼境」影片逐字稿
];
function sourceOf(rel, file) {
  const rule = SOURCES.find((r) => r[1].test(rel));
  if (rule) return rule[0];
  // 影片整理的頁面開頭都有「影片來源：…」
  return rel.startsWith('html/6.書籍網路/') && fs.readFileSync(file, 'utf8').includes('影片來源') ? 'web' : 'ai';
}

// 遞迴讀取一個資料夾：先列 HTML 檔，再列子資料夾（分組，可多層）；沒有檔案的資料夾略過
function readDir(dir, relDir) {
  const files = fs.readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isFile() && d.name.toLowerCase().endsWith('.html')
      && !ignored.has(relDir + '/' + d.name))
    .map((d) => d.name)
    .sort(byNumber)
    .map((name) => ({
      n: name,
      p: relDir + '/' + name,
      s: fs.statSync(path.join(dir, name)).size,
      k: sourceOf(relDir + '/' + name, path.join(dir, name)),
    }));
  for (const sub of subDirs(dir)) {
    const children = readDir(path.join(dir, sub), relDir + '/' + sub);
    const total = count(children);
    if (total) files.push({ group: true, n: label(sub), total, children });
  }
  return files;
}

const count = (items) => items.reduce((sum, f) => sum + (f.group ? f.total : 1), 0);

// 不列在左邊目錄的分類（書籍文獻只留在私人書庫）
const HIDDEN = new Set(['A.書籍文獻']);

const tree = [];
for (const top of subDirs(path.join(ROOT, CONTENT)).filter((d) => !HIDDEN.has(d))) {
  const files = readDir(path.join(ROOT, CONTENT, top), CONTENT + '/' + top);
  const total = count(files);
  if (total) tree.push({ name: label(top), total, files });
}

const html = fs.readFileSync(INDEX, 'utf8');
const line = 'var TREE = ' + JSON.stringify(tree) + ';';
const next = html.replace(/^var TREE = .*;$/m, () => line);
if (!next.includes(line)) {
  throw new Error('index.html 找不到 `var TREE = ...;` 這一行');
}
fs.writeFileSync(INDEX, next);
console.log('已更新 index.html：' + tree.length + ' 個分類，' + count(tree.map((f) => ({ group: true, total: f.total }))) + ' 個頁面');

/* ---------- 全文搜尋索引 ---------- */
// 分成固定幾塊讓瀏覽器平行下載；塊數要和 index.html 的 FULL_N 一致
const FULL_N = 8;
const SEARCH = path.join(ROOT, 'search');
const ENTITY = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', middot: '·',
  mdash: '—', ndash: '–', hellip: '…', laquo: '«', raquo: '»', times: '×', rarr: '→', larr: '←' };
const INLINE = /<\/?(?:a|abbr|b|bdi|cite|code|em|font|i|mark|q|ruby|s|small|span|strong|sub|sup|tspan|u|wbr)\b[^>]*>/gi;

// HTML → 純文字：行內標籤直接拿掉（詞才不會被切斷），其他標籤當成換行
function plainText(html) {
  // 閱讀器格式的書把各章 HTML 放在 `const chapters = {...};`，改抽那裡的內文
  const book = html.match(/^const chapters = (\{.*\});\r?$/m);
  if (book) html = Object.values(JSON.parse(book[1])).join('\n');
  return html
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<(script|style|head|noscript)\b[\s\S]*?<\/\1\s*>/gi, '\n')
    .replace(INLINE, '')
    .replace(/<[^>]+>/g, '\n')
    .replace(/&(?:#(\d+)|#x([\da-f]+)|([a-z]+));/gi, (all, dec, hex, name) =>
      dec ? String.fromCodePoint(+dec) : hex ? String.fromCodePoint(parseInt(hex, 16)) : ENTITY[name] || all)
    .replace(/[^\S\n]+/g, ' ')
    .replace(/ ?\n[\n ]*/g, '\n')
    .trim();
}

const pages = [];
(function walk(items) {
  for (const f of items) {
    if (f.group) walk(f.children);
    else pages.push([f.p, plainText(fs.readFileSync(path.join(ROOT, f.p), 'utf8'))]);
  }
})(tree.flatMap((t) => t.files));

// 由大到小依序放進目前最小的一塊，讓各塊大小接近
const chunks = Array.from({ length: FULL_N }, () => ({ size: 0, pages: [] }));
for (const p of pages.sort((a, b) => b[1].length - a[1].length)) {
  const c = chunks.reduce((min, x) => (x.size < min.size ? x : min));
  c.pages.push(p);
  c.size += p[1].length;
}
fs.mkdirSync(SEARCH, { recursive: true });
fs.writeFileSync(path.join(SEARCH, '.gitignore'), '*\n');
chunks.forEach((c, i) => fs.writeFileSync(path.join(SEARCH, i + '.json'), JSON.stringify(c.pages)));
console.log('已產生全文索引：' + (pages.reduce((n, p) => n + p[1].length, 0) / 10000).toFixed(0) + ' 萬字');

/* ---------- 名詞索引 ---------- */
// 產生 search/terms.json，給「名詞索引」頁使用：每個詞的筆畫、類別、專頁，以及內文談到它的頁面。詞條設定在 tools/index_terms.js
const MIN = 3;   // 一頁至少出現幾次才算「談到」
const T = require('./tools/index_terms.js');
const kinds = Object.fromEntries((function flat(items) {
  return items.flatMap((f) => (f.group ? flat(f.children) : [[f.p, f.k]]));
})(tree.flatMap((t) => t.files)));

// 詞表與防誤判規則和 index.html 的自動連結共用同一份，直接取出那段程式執行
const shared = next.slice(next.indexOf('var ALIAS'), next.indexOf('function autoLink'));
const { termOf, STRICT } = new Function('srcOf', shared + '; buildTerms(); return { termOf: termOf, STRICT: STRICT };')(kinds);

const entries = new Map();   // 詞條 → { cat, own:專頁, v:其他寫法 }
const mainOf = {};           // 任何寫法 → 詞條
for (const [name, v] of Object.entries(T.VARIANTS)) {
  for (const w of v.split(' ').filter(Boolean)) mainOf[w] = name;
}
const entry = (w) => {
  const name = mainOf[w] || w;
  if (!entries.has(name)) entries.set(name, { cat: '', own: [], v: (T.VARIANTS[name] || '').split(' ').filter(Boolean) });
  return [name, entries.get(name)];
};
for (const [w, t] of Object.entries(termOf)) {
  if (T.DROP.test(w)) continue;
  const [name, e] = entry(w);
  const own = t.all.filter((p) => !p.includes('（簡報'));
  if (!own.length) { if (!e.own.length && !e.cat) entries.delete(name); continue; }
  e.own = [...new Set(name === w ? [...own, ...e.own] : [...e.own, ...own])];
  e.cat = T.CAT_FIX[name] || T.CATS.find((c) => c[1].test(e.own[0]))[0];
}
for (const [cat, list] of Object.entries(T.EXTRA)) {
  for (const w of list) { const e = entry(w)[1]; e.cat = e.cat || cat; }
}

const forms = [...entries].flatMap(([name, e]) => [name, ...e.v].map((w) => { mainOf[w] = name; return w; }));
const formRe = new RegExp([...new Set(forms)].sort((a, b) => b.length - a.length)
  .map((w) => T.STRICT[w] || STRICT[w] || w).join('|'), 'g');
const found = {};            // 詞條 → [[路徑, 次數, 密度]]；原典裡名詞次數天生很多，降低比重讓解說頁排前面
for (const [p, text] of pages) {
  if (/\/2\.分類總表\/|宗派人物年表/.test(p)) continue;   // 總表、年表什麼詞都有，列出來沒有意義
  const n = {};
  for (const m of text.matchAll(formRe)) n[mainOf[m[0]]] = (n[mainOf[m[0]]] || 0) + 1;
  for (const w in n) if (n[w] >= MIN) (found[w] = found[w] || []).push([p, n[w], n[w] / Math.sqrt(text.length + 2000) * (kinds[p] === 'sutra' ? 0.1 : 1)]);
}

// 筆畫數取自排序資料裡的分組標記（U+FDD0 加上 U+2800 + 筆畫數）
const byStroke = new Intl.Collator('zh-Hant-u-co-stroke');
const strokes = (ch) => {
  let n = 0;
  for (let i = 1; i < 49; i++) if (byStroke.compare('\uFDD0' + String.fromCharCode(0x2800 + i), ch) <= 0) n = i;
  return n;
};
const paths = [];
const id = (p) => (paths.includes(p) ? paths.indexOf(p) : paths.push(p) - 1);
const terms = [...entries].map(([name, e]) => [name, e, (found[name] || []).filter((x) => !e.own.includes(x[0]))])
  .filter(([, e, hits]) => e.own.length || hits.length)
  .sort((a, b) => strokes(a[0][0]) - strokes(b[0][0]) || byStroke.compare(a[0], b[0]))
  .map(([name, e, hits]) => ({ t: name, s: strokes(name[0]), c: e.cat, v: e.v, own: e.own.map(id),
    in: hits.sort((a, b) => b[2] - a[2]).map((x) => [id(x[0]), x[1]]) }));
fs.writeFileSync(path.join(SEARCH, 'terms.json'), JSON.stringify({ pages: paths.map((p) => [p, kinds[p]]), terms }));
console.log('已產生名詞索引：' + terms.length + ' 個詞');

/* ---------- 簡報索引 ---------- */
// 產生 search/decks.json，給「簡報索引」頁使用。檔名有「（簡報／初階）」「（簡報／進階）」的頁面都會收進來，
// 封面圖、標題和每頁標題直接從簡報的 <section> 抽出，新增簡報不必另外登記
const oneLine = (h) => plainText(h.replace(/<br\s*\/?>/gi, '')).replace(/\s+/g, ' ');
const decks = [];
for (const t of tree) {
  (function walk(items, group) {
    for (const f of items) {
      if (f.group) { walk(f.children, group ? group + ' › ' + f.n : f.n); continue; }
      const m = f.n.match(/^(.*)（簡報／(.+)）\.html$/);
      if (!m) continue;
      const src = fs.readFileSync(path.join(ROOT, f.p), 'utf8');
      const slides = (src.match(/<section[\s\S]*?<\/section>/g) || [])
        .map((x) => x.replace(/<aside[\s\S]*?<\/aside>/g, ''));
      const [cover] = slides;
      const art = (cover.match(/<svg[\s\S]*?<\/svg>/) || [''])[0];
      const text = cover.replace(art, '');
      const [, style, h1] = text.match(/<h1([^>]*)>([\s\S]*?)<\/h1>/);
      const px = (k, d) => +(style.match(new RegExp('[";]' + k + ':(\\d+)px')) || [0, d])[1];
      const ps = [...text.matchAll(/<p[^>]*>([\s\S]*?)<\/p>/g)].map((x) => oneLine(x[1]));
      decks.push({
        p: f.p, n: m[1].replace(/^\d+[.、]\s*/, ''), lv: m[2], top: t.name, group,
        h: h1.split(/<br\s*\/?>/).map(oneLine), x: px('left', 128), y: px('top', 320), size: px('font-size', 112),
        bg: (src.match(/section\.dark\{[^}]*background:(#\w+)/) || [0, '#12303A'])[1],
        art: art.replace(/^<svg[^>]*>/, '').replace(/<\/svg>$/, ''),
        sub: ps.slice(1),                              // 第一行固定是「給…的人」
        // 每頁的標題；沒有標題的引文頁改用襯線大字那一段
        s: slides.map((x) => oneLine((x.match(/<h[12][^>]*>([\s\S]*?)<\/h[12]>/)
          || x.match(/<p[^>]*Noto Serif[^>]*>([\s\S]*?)<\/p>/) || ['', ''])[1])),
      });
    }
  })(t.files, '');
}
fs.writeFileSync(path.join(SEARCH, 'decks.json'), JSON.stringify(decks));
console.log('已產生簡報索引：' + decks.length + ' 份');

/* ---------- 心智圖總複習 ---------- */
// 產生 search/mindmaps.json，給「心智圖總複習」頁使用。檔名有「（心智圖）」的頁面都會收進來，
// 題目直接取自頁面裡的 `const MAP = {...}`，新增或修改心智圖不必另外登記
const maps = pages.map((p) => p[0]).filter((p) => p.endsWith('（心智圖）.html')).sort(byNumber).map((p) => {
  const [, code] = fs.readFileSync(path.join(ROOT, p), 'utf8').match(/<script>([\s\S]*?const MAP = [\s\S]*?)\/\* ===== 程式/);
  const M = new Function(code + '; return MAP;')();
  const nodes = [];
  (function walk(kids, up, c) {
    for (const n of kids) {
      nodes.push({ t: n.t, q: n.q, o: n.o, d: n.d, r: n.r, to: n.to, c: n.c || c, up });
      walk(n.kids || [], [...up, n.t], n.c || c);
    }
  })(M.kids, [], '');
  return { p, id: M.id, t: M.t, d: M.d, nodes };
});
fs.writeFileSync(path.join(SEARCH, 'mindmaps.json'), JSON.stringify(maps));
console.log('已產生心智圖題目：' + maps.length + ' 張，' + maps.reduce((n, m) => n + m.nodes.length, 0) + ' 題');
