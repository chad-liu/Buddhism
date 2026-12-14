// 掃描 html/ 底下的分類資料夾，把檔案樹寫進 index.html 的 `var TREE = ...;` 那一行。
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
