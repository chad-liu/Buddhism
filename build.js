// 掃描 html/ 底下的分類資料夾，把檔案樹寫進 index.html 的 `var TREE = ...;` 那一行。
// 新增／移除 HTML 後執行：node build.js（Cloudflare 從 GitHub 自動部署時也會執行）
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const CONTENT = 'html';
const INDEX = path.join(ROOT, 'index.html');

// 資料夾名稱前面的「1.」「2-1.」只用來排序，顯示時拿掉
const label = (name) => name.replace(/^[\d-]+[-.]\s*/, '');
const byNumber = (a, b) => a.localeCompare(b, 'zh-Hant', { numeric: true });

function subDirs(dir) {
  return fs.readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isDirectory() && !d.name.startsWith('.'))
    .map((d) => d.name)
    .sort(byNumber);
}

// 遞迴讀取一個資料夾：先列 HTML 檔，再列子資料夾（分組，可多層）；沒有檔案的資料夾略過
function readDir(dir, relDir) {
  const files = fs.readdirSync(dir, { withFileTypes: true })
    .filter((d) => d.isFile() && d.name.toLowerCase().endsWith('.html'))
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

const tree = [];
for (const top of subDirs(path.join(ROOT, CONTENT))) {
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
