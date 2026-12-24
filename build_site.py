#!/usr/bin/env python3
# 把「单文件 15MB 官网」编译成「轻首页 + files/ 独立下载 + 教程默认折叠」
# 用法: python3 build_site.py <源html> [输出=index.html]
import re, base64, os, sys, hashlib

src_path = sys.argv[1]
out_path = sys.argv[2] if len(sys.argv) > 2 else "index.html"
s = open(src_path, encoding="utf-8").read()

# ---------- 1. 取出内嵌文件 ----------
filemap = {  # script id -> (落盘路径, 下载显示名)
    "f-apk":    ("files/SoulForge-v0.1.0beta.apk",        "SoulForge-v0.1.0beta.apk"),
    "f-pc":     ("files/soulforge-pc-v0.1.0beta.zip",     "SoulForge-PC-v0.1.0beta.zip"),
    "f-battle": ("files/battle-template.zip",             "战斗模板.zip"),
    "f-puzzle": ("files/puzzle-template.zip",             "谜题模板.zip"),
}
os.makedirs("files", exist_ok=True)
info = {}
for sid, (path, disp) in filemap.items():
    m = re.search(r'<script type="text/plain" id=[\'"]%s[\'"]>(.*?)</script>\s*' % sid, s, re.S)
    if not m:
        sys.exit("缺少内嵌块: " + sid)
    data = base64.b64decode(re.sub(r"\s+", "", m.group(1)))
    if not data.startswith(b"PK"):
        sys.exit("不是有效 zip: " + sid)
    with open(path, "wb") as f:
        f.write(data)
    info[sid] = (path, disp, len(data), hashlib.sha256(data).hexdigest()[:12])
    s = s[:m.start()] + s[m.end():]

# ---------- 2. 下载按钮 -> 直链 <a download> ----------
key2sid = {"apk": "f-apk", "pc": "f-pc", "battle": "f-battle", "puzzle": "f-puzzle"}
def to_link(line):
    m = re.search(r'data-dl="([a-z]+)"', line)
    if not m or "<button" not in line:
        return line
    path, disp = filemap[key2sid[m.group(1)]][:2]
    line = re.sub(r"<button\b", '<a href="%s" download="%s"' % (path, disp), line, count=1)
    return line.replace("</button>", "</a>")
s = "\n".join(to_link(l) for l in s.split("\n"))

# ---------- 3. 去掉 base64 下载脚本，保留其它脚本 ----------
i, j = s.find("var FILES = {"), s.find("/* ===== QQ")
if i != -1 and j > i:
    s = s[:i] + "// 下载按钮直接指向 files/ 下的文件，无需 JS\n" + s[j:]

# ---------- 4. 教程默认折叠 ----------
if "tutwrap" not in s:
    css = """/* ---------- 教程：默认折叠 ---------- */
.tutwrap{margin:0 0 30px;background:#050506;box-shadow:0 0 0 2px #2a2a33}
.tutwrap>summary{list-style:none;cursor:pointer;display:flex;flex-wrap:wrap;align-items:baseline;gap:10px;
  padding:16px 18px;margin:2px;font-weight:700;letter-spacing:1px;color:var(--yellow);font-size:15px;box-shadow:0 0 0 2px var(--yellow)}
.tutwrap>summary::-webkit-details-marker{display:none}
.tutwrap>summary::before{content:"\\25B8 ";color:var(--yellow)}
.tutwrap>summary:hover{background:var(--yellow);color:#000}
.tutwrap>summary:hover::before{color:#000}
.tutwrap[open]>summary::before{content:"\\25BE ";color:var(--dim)}
.tutwrap[open]>summary{margin-bottom:0;box-shadow:0 0 0 2px #2a2a33;border-bottom:2px dashed #2a2a33}
.tutwrap>summary .hint{color:var(--dim);font-weight:400;font-size:12.5px;letter-spacing:0}
.tutwrap>summary:hover .hint{color:#000}
.tutwrap>article.doc{max-width:900px;padding:24px 18px 30px}
.tutwrap .toc{margin-top:0}

"""
    anchor = "/* ---------- 教程目录 ---------- */"
    s = s.replace(anchor, css + anchor, 1) if anchor in s else s.replace("</style>", css + "</style>", 1)

    old = '<article class="doc">\n'
    if old in s:
        tag = ('<details class="tutwrap" id="tutbox">\n'
               '<summary>\U0001F4D6 \u5c55\u5f00\u5b8c\u6574\u6559\u7a0b \u00b7 27 \u7ae0 '
               '<span class="hint">\u624b\u673a\u7248 / \u7535\u8111\u7248\u5168\u6d41\u7a0b\uff0c'
               '\u4ece\u88c5\u8f6f\u4ef6\u5230\u5bfc\u51fa\u6e38\u620f</span></summary>\n')
        s = s.replace(old, tag + old, 1)
        s = s.replace("    </article>\n  </div>\n</section>",
                      "    </article>\n</details>\n  </div>\n</section>", 1)

    js = """
/* ===== 教程默认折叠：带 #锚点 进入时自动展开 ===== */
function syncTut(){
  var d = document.getElementById('tutbox');
  if (!d || !location.hash) return;
  var t = document.getElementById(location.hash.slice(1));
  if (!t) return;
  if (t === d || d.contains(t) || (t.querySelector && t.querySelector('#tutbox'))) d.open = true;
}
window.addEventListener('hashchange', syncTut);
document.addEventListener('DOMContentLoaded', syncTut);
syncTut();
"""
    k = s.find("<script>\n")
    if k != -1:
        k += len("<script>\n")
        s = s[:k] + js + s[k:]

s = s.replace('<span class="dar">\u76f4\u63a5\u770b</span>', '<span class="dar">\u70b9\u5f00\u770b</span>', 1)

# ---------- 5. 体积文案按实际大小改写 ----------
def mb(n):  return "%.1f MB" % (n / 1048576)
def kb(n):  return "%.1f KB" % (n / 1024)
apk_n = info["f-apk"][2]; pc_n = info["f-pc"][2]
bt_n  = info["f-battle"][2]; pz_n = info["f-puzzle"][2]
s = re.sub(r"(\.apk · )[\d.]+ ?MB", r"\g<1>" + mb(apk_n), s)
s = re.sub(r"(\.zip · )[\d.]+ ?MB", r"\g<1>" + mb(pc_n), s)
s = re.sub(r"(APK · )[\d.]+ ?MB", r"\g<1>" + mb(apk_n), s)
s = re.sub(r"(电脑版 · )[\d.]+ ?MB", r"\g<1>" + mb(pc_n), s)
s = re.sub(r"(战斗模板\.zip · )[\d.]+ ?KB", r"\g<1>" + kb(bt_n), s)
s = re.sub(r"(谜题模板\.zip · )[\d.]+ ?KB", r"\g<1>" + kb(pz_n), s)

open(out_path, "w", encoding="utf-8").write(s)

for sid, (path, disp, n, h) in info.items():
    print("%-9s %-42s %9d B  %s  %s" % (sid, path, n, mb(n) if n > 1048576 else kb(n), h))
print("html: %d chars -> %d chars" % (len(open(src_path, encoding='utf-8').read()), len(s)))
