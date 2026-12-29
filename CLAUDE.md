# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 專案概要

「佛學導覽」：公開的純靜態網站，把 `html/` 底下的佛學筆記頁面（各自獨立、自帶樣式的單檔 HTML）放進一個有左欄目錄、多分頁、搜尋、縮放、深色模式的外框（`index.html`）裡閱讀。介面沿用 `D:\Notes-Italy`（義大利導覽）的設計。

- GitHub：`chad-liu/Buddhism`（public），分支 `main`
- 網站：https://buddhism.liu-happy123.workers.dev
- 與使用者溝通一律用繁體中文（台灣用語）。

## 常用指令

```powershell
node build.js                 # 重建左欄目錄（改寫 index.html 裡 `var TREE = ...;` 那一行）
python tools/relink.py        # 搬移／改名 html/ 檔案後，修正頁面之間失效的站內連結
python -m http.server 8765    # 本機預覽（需 http，iframe 縮放與深色模式在 file:// 下無效）
```

在 Claude 桌面版可用 `.claude/launch.json` 的 `buddhism` 設定開預覽；8765 被占用時會自動換埠，以工具回傳的埠號為準。

轉檔工具（輸出到 `html/`，轉完要跑 `node build.js`）：

```powershell
python tools/md2html.py <輸入.md> <輸出.html> [眉標]       # wiki／ChatGPT 的 Markdown 條目 → 網站風格頁面
python tools/sutra2html.py <輸入.md> <輸出.html> [眉標]    # md/佛經原典 的經文 → 誦讀用頁面
python tools/cbeta_sutra.py <經號> <檔名> <眉標> [...]     # 從 CBETA 取經文 → md → 頁面（需 beautifulsoup4 與 curl）
```

各工具的完整參數寫在檔頭 docstring。沒有測試或 lint。

`md/` 的子資料夾就是原稿來源（如 `md/心得筆記/` → `html/9.心得筆記/`，眉標用「心得筆記」，與同資料夾既有頁面一致）。修改工具產生的頁面時，改原稿再重新轉檔，不要直接改 HTML，否則下次轉檔會被蓋掉。

## 部署

Cloudflare Workers Builds 連著 GitHub：**push 到 `main` 就會自動部署**（建置指令 `node build.js`，約 1 分鐘上線）。`wrangler.jsonc` 把整個 repo 根目錄當成靜態資源，`.assetsignore` 排除 `build.js`、`tools`、`wrangler.jsonc` 等非網站檔案。不需要在本機 `wrangler deploy`。

確認上線：用 `curl` 抓線上檔案並加 `?v=<亂數>` 避開快取，比對新內容是否出現。Cloudflare 會把 `/x.html` 轉址到 `/x`，抓內容頁要加 `-L`。

依使用者全域規則：只有在使用者要求時才 commit／push。工作區常有其他 session 正在處理、尚未加入 git 的新頁面，commit 時只加入這次相關的檔案，不要 `git add -A`。

## 架構重點

**目錄是由資料夾結構產生的。** `build.js` 遞迴掃描 `html/<分類>/...`，把檔案樹寫成 JSON 內嵌進 `index.html`。所以：
- 新增、搬移、改名頁面只要動檔案，不要手改 `TREE` 那一行。
- 資料夾名稱前綴（`1.`、`2-1.`、`A.`）只用來排序，顯示時由 `build.js` 的 `label()` 和 `index.html` 的路徑列去掉。
- 部分分類的檔名序號（如 `01.`）也只用來排序，要隱藏的分類列在 `index.html` 的 `HIDE_NUM` 正規式；新增需要這種排序的分類時要一併加進去。
- `findItem()` 會把序號拿掉、改用檔名比對，舊的分享連結（`#f=<路徑>`）在檔案搬移或加序號後仍能開啟。

**外框與內容頁分離。** 內容頁以同源 iframe 載入；外框會注入樣式做深色模式（整頁反色、圖片再反色回來）與 `zoom` 縮放。內容頁本身不需要知道外框存在；`md2html` 產生的頁面例外，會偵測是否在外框內，決定是否顯示自己的「回頁首」按鈕。

**頁面來源有兩種：** 手工製作的 HTML，以及 `tools/` 產生的頁面（帶 `<meta name="generator" content="md2html">` 或 `sutra2html`）。`md2html` 會把 `[[名稱]]` 連到網站上同名的頁面（同名時優先連到產生出來的頁面）；`relink.py` 只修正產生頁面裡的連結。`md/` 是轉檔用的 Markdown 原稿，已被 `.gitignore` 排除，只留在本機。

**左欄目錄的細節**（都在 `index.html`）：
- 子分組的 `<ul>` 包在父分組 `<li>` 裡，左內距會累加，所以 `buildItem()` 設的是「相對父層」的縮排，改縮排時要以實際量到的位置為準。
- 分類與分組預設全部收合，只記住使用者展開過的分類（localStorage `bd.fold`；所有 key 都以 `bd.` 開頭）。
- 第一層用 `--accent2`（赭紅），第二層以下的分組用 `--lv2`（藍灰），淺色／深色模式各有一組值。

**名詞索引**（`html/1.佛學總論/2.分類總表/0.名詞索引.html`）：內容由 `build.js` 產生的 `search/terms.json` 提供，不要手改。詞條取自頁面名稱（與 `index.html` 的 `buildTerms()` 共用），例外、別名、沒有專頁的補充詞與防誤判規則設在 `tools/index_terms.js`。

**簡報索引**（`html/1.佛學總論/3.簡報/0.簡報索引.html`）：`build.js` 從檔名帶「（簡報／初階）」「（簡報／進階）」的頁面抽出封面圖與每頁標題，寫成 `search/decks.json`。簡報每頁是一個 `<section>`，第一個是封面；新簡報沿用這個結構就會自動列入。

**影片**（`html/1.佛學總論/4.影片動畫/`）：影片檔放 `media/`，單檔不可超過 Cloudflare 的 25 MiB 上限。Workers 靜態資源不支援分段下載（Range），直接用 `<video src>` 會無法拖曳進度，所以播放頁先用 `fetch` 下載整個檔案再播放。影片的原始檔與產生頁面的 `page.py` 在本機 `md/影片製作/`，頁面不要手改。

**`player.html`**：從 file:// 直接開啟的頁面無法嵌入 YouTube（錯誤 153），所以頁面改嵌網站上的 `player.html?v=<影片ID>`，再由它嵌入 YouTube。

## 版權內容

- `html/A.書籍文獻/` 放的是整本有版權的書，`.gitignore` 預設忽略整個資料夾，只用 `!` 逐一放行自己寫的整理頁；`build.js` 也把這個分類排除在目錄外，並跳過所有被 gitignore 的檔案，讓書名不會出現在公開的 `index.html`。這些書另外放在私人書庫（細節見本機的 `CLAUDE.local.md`）。
- 新的全文書不要推到 GitHub 或公開網站；放在 `A.書籍文獻` 以外的整本書，先問使用者。
- 例外：`html/6.書籍網路/3.聖嚴法師/聖嚴_學佛三書.html`（《學佛三書》全文閱讀器）是使用者在 2026-12-06 明確決定公開的，不要當成問題回報。
- 這個檔案和 `README.md` 都公開在 GitHub 上，不要寫進私人書庫的網址或路徑。
