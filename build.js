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
const byNumber = (a, b) => sortKey(a).localeCompare(sortKey(b), 'zh-Hant', { numeric: true });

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
  ['sutra', /^html\/4\.佛學經典\/9\.其他\/《百喻經》\.html$/],
  ['ai', /^html\/9\.心得筆記\/從網站看我的學佛方法與態度/],          // 由 AI 分析網站寫成
  ['note', /^html\/9\.心得筆記\//],
  ['book', /^html\/6\.書籍網路\/1\.印順\/\d+\.印順_[^/]+\.html$/],   // 佛法概論、唯識學探源
  ['book', /^html\/6\.書籍網路\/1\.印順\/[^/]+\/\d+\./],            // 有編號的是原書章節，沒編號的是整理條目
  ['book', /^html\/6\.書籍網路\/4\.劉紀璐_中國哲學導論\//],
  ['book', /^html\/6\.書籍網路\/3\.聖嚴法師\/聖嚴_學佛三書\.html$/],
  ['web', /^html\/6\.書籍網路\/30\.其他\/01\.傅佩榮_/],              // 臺大開放式課程
  ['web', /^html\/6\.書籍網路\/16\.王利杰\//],
  ['web', /^html\/2\.歷史演進\/2-2\.原始佛教\/印度佛教史地理圖略/],   // 莊春江網站的地圖與地名表
  ['web', /^html\/6\.書籍網路\/21\.耿侃唯識\/駁斥耿侃/],              // 轉載網路文章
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
