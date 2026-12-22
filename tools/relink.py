"""檔案搬移後，修正 md2html 產生頁面裡指向舊路徑的站內連結（依檔名找新位置）。

用法（在 repo 根目錄）：python tools/relink.py
手動搬移或改名 html/ 底下的檔案後，依序執行：
  node build.js            重建左欄目錄
  python tools/relink.py   修正頁面之間失效的連結
"""
import os
import re
import sys
import urllib.parse

GENERATOR = '<meta name="generator" content="md2html">'


def bare(name: str) -> str:
    """去掉排序序號（01.）、生卒年（(602~664)、(約1世紀)、(約2~3世紀)）與書名號（《》），檔名加了這些之後舊連結仍找得到。"""
    return re.sub(r"^(?:\d+[-_]\d+[.、]?|[\d_-]+[.、])\s*|\((?:約)?前?\d+(?:世紀(?:前期|中期|後期)?|~(?:約)?(?:前?\d+)?(?:世紀)?)\)|[《》]", "", name)


def scan(root: str) -> tuple[dict[str, str], list[str]]:
    """回傳（檔名 → 站內路徑，同名優先 md2html 產生的頁面）與所有產生頁面清單。"""
    pages: dict[str, str] = {}
    gen_names: set[str] = set()
    gen_files: list[str] = []
    for d, _, files in os.walk(os.path.join(root, "html")):
        for f in files:
            if not f.endswith(".html"):
                continue
            full = os.path.join(d, f)
            rel = os.path.relpath(full, root).replace("\\", "/")
            with open(full, encoding="utf-8", errors="ignore") as fh:
                generated = GENERATOR in fh.read(2000)
            if f not in pages or (generated and f not in gen_names):
                pages[f] = rel
            if generated:
                gen_names.add(f)
                gen_files.append(full)
            pages.setdefault(bare(f), rel)
    return pages, gen_files


def main(root: str) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    pages, gen_files = scan(root)
    fixed, broken, touched = 0, set(), 0
    for full in gen_files:
        s = open(full, encoding="utf-8").read()

        def fix(m: re.Match) -> str:
            nonlocal fixed
            path = urllib.parse.unquote(m.group(1))
            if os.path.exists(os.path.join(root, path)):
                return m.group(0)
            name = os.path.basename(path)
            # 找不到時，試試加上／去掉書名號的版本（例如 阿含經.html ↔ 《阿含經》.html）
            new = (pages.get(name) or pages.get("《" + name[:-5] + "》.html")
                   or pages.get(name.replace("《", "").replace("》", ""))
                   or pages.get(bare(name)))
            if not new:
                broken.add(path)
                return m.group(0)
            fixed += 1
            return 'href="/#f=' + urllib.parse.quote(new, safe="") + '"'

        t = re.sub(r'href="/#f=([^"]+)"', fix, s)
        if t != s:
            touched += 1
            open(full, "w", encoding="utf-8", newline="\n").write(t)
    print(f"修正 {fixed} 個連結，涉及 {touched} 個頁面")
    for b in sorted(broken):
        print("找不到新位置：", b)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
