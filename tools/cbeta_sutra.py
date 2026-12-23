"""從 CBETA 取經文，轉成 md/佛經原典 的經文 md，再用 sutra2html 產生佛經原典頁面。

用法：python tools/cbeta_sutra.py <經號> <檔名> <眉標> [品名前要拿掉的經名] [--verses-only] [--juan-heads] [--keep-preface]
例：python tools/cbeta_sutra.py T0262 7.妙法蓮華經 "Saddharmapuṇḍarīka Sūtra" 妙法蓮華經

- 經號：CBETA 的經號，如 T0262（大正藏第 262 經）。卷數自動偵測。
- 檔名：輸出到 html/4.佛學經典/0.佛經原典/<檔名>.html，可帶分類資料夾（如「1.早期經典/雜阿含經」）；
  開頭的排序序號（如「7.」）與資料夾不帶進 md 檔名。
- 品名前要拿掉的經名：有些經每品標題前都冠上經名（「妙法蓮華經方便品第二」），給了就拿掉。
- --verses-only：只收偈頌，不收長行（如《中論》只收龍樹的頌，不收青目的解釋），經名後加「頌」。
- --juan-heads：經文本身不分品時（如《成唯識論》），用「卷第一」等卷次當章節與目錄；
  經文自己的分節（如《雜阿含經》的「（一）」經次）降為小節標題，不列入目錄。
- --keep-preface：序本身就是正文時收錄（如《大毘婆沙論》第一卷整卷是論主自己的序論）；預設不收序。

經文來源是 CBETA 的 cbdata API（https://cbdata.dila.edu.tw），授權為「歡迎自由流通，禁止營利使用」。
取回的原始資料暫存在系統暫存資料夾的 cbeta_cache，重跑同一部經不會再下載。
只收經文本身：經前的序、經後的附錄與題記、原書目錄、CBETA 的校勘註記與版權資訊都不收。
需要 beautifulsoup4 與 curl（Python 3.14 的嚴格憑證檢查不接受 CBETA 的憑證，所以用 curl 下載）。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(tempfile.gettempdir(), "cbeta_cache")
MD = os.path.join(ROOT, "md", "佛經原典")
HTML = os.path.join(ROOT, "html", "4.佛學經典", "0.佛經原典")
DROP = {"lb", "noteAnchor", "star", "lineInfo", "facsimile", "footnote", "line_space"}  # 行號、註記符號等
SKIP_DIV = {"div-xu", "div-w"}  # 序、題記、附錄：不是經文本身
END_PUNC = "，。、；：！？"


def fetch(work: str) -> list[str]:
    """逐卷下載，直到 API 回報沒有下一卷。"""
    os.makedirs(CACHE, exist_ok=True)
    pages, j = [], 1
    while True:
        f = os.path.join(CACHE, f"{work}_{j}.json")
        if not os.path.exists(f):
            url = f"https://cbdata.dila.edu.tw/stable/juans?edition=CBETA&work={work}&juan={j}"
            while True:
                data = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True,
                                      check=True).stdout.decode("utf-8")
                # 流量限制是每分鐘 60 次：超過一百卷的經會被擋（429），等一分鐘再抓同一卷
                if json.loads(data).get("error", {}).get("code") != 429:
                    break
                time.sleep(61)
            if json.loads(data).get("num_found", 0) == 0:
                break
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(data)
        with open(f, encoding="utf-8") as fh:
            pages.append(json.load(fh)["results"][0])
        j += 1
    return pages


def text(el: Tag) -> str:
    """元素的經文文字：去掉行號與註記符號，夾注（咒語的音注、句次）放進括號。"""
    out = []
    for c in el.descendants:
        if isinstance(c, NavigableString):
            p = c.parent
            if any(set(a.get("class") or []) & DROP for a in [p, *p.parents] if isinstance(a, Tag)):
                continue
            out.append(f"（{c}）" if p.find_parent("small") else str(c))
    return re.sub(r"[ \t\r\n◎]+", "", "".join(out))  # ◎ 是大正藏的版面分段符號，不是經文


def verse(lg: Tag) -> list[str]:
    """偈頌：句子依序串起來，以句號類標點斷成一偈，句尾標點拿掉、句間全形空白；超過四句的每四句一行。"""
    lines, cur = [], []
    for cell in lg.select(".lg-cell"):
        t = text(cell)
        if not t:
            continue
        end = t[-1] in "。？！" or t.endswith(("。」", "？」", "！」", "。』"))
        cur.append(t.rstrip(END_PUNC))
        if end and len(cur) >= 2:
            lines += ["　".join(cur[i:i + 4]) for i in range(0, len(cur), 4)]
            cur = []
    if cur:
        lines += ["　".join(cur[i:i + 4]) for i in range(0, len(cur), 4)]
    return ["> " + ln for ln in lines]


def toc_div(a: Tag) -> bool:
    """經前自帶的目錄（如《壇經》的「六祖大師法寶壇經目錄」）：頁面會自動產生目錄，原本的不收。"""
    h = a.find("p", class_="head") if "div-other" in (a.get("class") or []) else None
    return bool(h and text(h).endswith("目錄"))


def skipped(el: Tag, keep_preface: bool = False) -> bool:
    skip = SKIP_DIV - {"div-xu"} if keep_preface else SKIP_DIV
    return any(isinstance(a, Tag) and (set(a.get("class") or []) & skip
                                       or a.get("id") == "cbeta-copyright" or toc_div(a))
               for a in el.parents)


def chinese_number(n: int) -> str:
    d = "〇一二三四五六七八九"
    tens = (("" if n < 20 else d[n // 10]) + "十") if n >= 10 else ""
    return tens + (d[n % 10] if n % 10 else "")


def convert(pages: list[str], title_strip: str, verses_only: bool = False,
            juan_heads: bool = False, keep_preface: bool = False) -> tuple[str, str, list[str]]:
    """回傳（經名, 作者譯者行, md 內文行）。品名成「## 」，偈頌成「> 」，段落之間空一行。"""
    body: list[str] = []
    title, bylines, notes, seen, vols = None, [], [], set(), set()
    for h in pages:
        soup = BeautifulSoup(h, "html.parser")
        for el in soup.find_all(["p", "div"]):
            cls = el.get("class") or []
            if skipped(el, keep_preface) or el.find_parent("div", class_="lg") or el.find_parent("p"):
                continue
            if el.name == "p" and "juan" in cls:  # 卷首卷尾的「某某經卷第一」：只取第一次當經名
                # 《瑜伽師地論》的卷首把作者譯者行和本卷所屬的分、地包在同一段裡：
                # 包在裡面的作者譯者行（子段落）不算，卷次之後剩下的文字是本卷的分節標題
                inner = [c for c in el.find_all("p") if c is not el]
                for c in inner:
                    c.extract()
                t = text(el)
                if title is None:
                    title = re.sub(r"（[^）]*）|卷[上中下第一二三四五六七八九十百]+$|一卷$", "", t)
                vol = re.search(r"卷[上中下第一二三四五六七八九十百]+", t)
                if vol and vol.group(0) not in vols:  # 卷首卷尾各有一次，只取卷首
                    vols.add(vol.group(0))
                    if juan_heads:
                        body += ["", "## " + vol.group(0), ""]
                    rest = re.sub(r"^[◎　]+", "", t[vol.end():])
                    if inner and rest:
                        body += ["", ("### " if juan_heads else "## ") + rest, ""]
                continue
            if el.name == "p" and "byline" in cls:
                # 經文開始前的作者、譯者、編者（可能有好幾行；《中論》的在第一品標題之後）
                if not any(x and not x.startswith("## ") for x in body) and len(bylines) < 3:
                    b = text(el)
                    if verses_only:  # 只收頌時，造頌者之後的釋論者（「龍樹菩薩造梵志青目釋」）不列
                        b = re.sub(r"(?<=造).+釋$", "", b)
                    bylines.append(b)
                continue
            if el.name == "p" and "head" in cls:
                t = re.sub(r"^◎+", "", text(el)).replace("）（", "")  # 「（六十九）（頌）」併成「（六十九頌）」
                # 《法句經》的品名夾著經名和章數（「教學品法句經第二二十有九章」）：整理成「教學品第二」
                if "品" in t and t.endswith("章"):
                    n = sum(1 for x in body if x.startswith("## ")) + 1
                    t = t.split("品")[0] + "品第" + chinese_number(n)
                if title_strip:
                    # 經次括號之後的經名也拿掉（《中阿含經》「（一）中阿含七法品善法經第一」）
                    t = re.sub(rf"^((?:（[^）]*）)?){re.escape(title_strip)}", r"\1", t)
                if t:  # 以卷次當章節時，經文自己的分節（如《雜阿含經》的「（一）」）降一級，不列入目錄
                    body += ["", ("### " if juan_heads else "## ") + t, ""]
            elif el.name == "p" and (not cls or "dharani" in cls):
                if verses_only:
                    continue
                t = text(el)
                # 每卷開頭列出本卷各篇篇名的原書目錄（如《百喻經》）：頁面會自動產生目錄，不收
                if "div-other" in (el.parent.get("class") or []) and "。" not in t and t.count("　") >= 5:
                    continue
                if t:
                    body += [t, ""]
            elif el.name == "div" and "lg" in cls:
                v = verse(el)
                if verses_only:  # 釋論會加引號再引一次本頌（如青目釋《中論》）：重複的不收
                    key = re.sub(r"[「」『』。，！？\s>　]", "", "".join(v))
                    if key in seen:
                        continue
                    seen.add(key)
                    # 單獨列出時，引號和句末標點（釋論引用時加的）都拿掉；本頌一律四句一行，
                    # 不依問號斷行（「滅法何能緣？故無次第緣。」會斷成三句加一句）
                    ph = [re.sub(r"[。？！，、；：]+$", "", re.sub(r"[「」『』]", "", p))
                          for ln in v for p in ln[2:].split("　")]
                    v = ["> " + "　".join(ph[i:i + 4]) for i in range(0, len(ph), 4)]
                body += v + [""]
            elif el.name == "p":
                notes.append(f"p.{'.'.join(cls)}：{text(el)[:30]}")
    for n in notes:
        print("　未處理", n)
    return title or "", "\n".join(bylines), body


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    work, name, eyebrow = sys.argv[1:4]
    pages = fetch(work)
    flags = {a for a in sys.argv[4:] if a.startswith("--")}
    rest = [a for a in sys.argv[4:] if not a.startswith("--")]
    title, byline, body = convert(pages, rest[0] if rest else "", "--verses-only" in flags,
                                  "--juan-heads" in flags, "--keep-preface" in flags)
    if "--verses-only" in flags and not title.endswith("頌"):
        title += "頌"
    md = re.sub(r"\n{3,}", "\n\n", "\n".join([f"# {title}", "", byline, ""] + body)).strip() + "\n"
    os.makedirs(MD, exist_ok=True)
    src = os.path.join(MD, re.sub(r"^[\d-]+[.、]\s*|[《》]", "", os.path.basename(name)) + ".md")
    with open(src, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    dst = os.path.join(HTML, name + ".html")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "sutra2html.py"), src, dst, eyebrow],
                   check=True, stdout=subprocess.DEVNULL)
    with open(dst, encoding="utf-8") as fh:
        page = fh.read()
    print(f"{work} {name}：{len(pages)} 卷　經名「{title}」　作者譯者「{byline.replace(chr(10), '／')}」　"
          f"品 {md.count(chr(10) + '## ')}　偈 {md.count(chr(10) + '> ')} 行　"
          f"{re.search(r'全文共 (\d+) 字', page).group(1)} 字")
    print("轉完記得執行 node build.js 更新左欄目錄")


if __name__ == "__main__":
    main()
