#!/usr/bin/env python3
# 把「单文件大官网」编译成「轻首页 + files/ 独立下载 + 教程默认折叠」
# 用法: python3 build_site.py <源html> [输出=index.html]
import re, base64, os, sys, hashlib

src_path = sys.argv[1]
out_path = sys.argv[2] if len(sys.argv) > 2 else "index.html"
raw = open(src_path, encoding="utf-8").read()
s = raw

# ---------- 0. 读 FILES 表，决定落盘文件名 ----------
block = re.search(r"var FILES\s*=\s*\{(.*?)\};", s, re.S)
if not block:
    sys.exit("找不到 FILES 表")
entries = re.findall(r"(\w+):\s*\{id:'(f-[\w-]+)',\s*name:'([^']+)',\s*type:'([^']+)'", block.group(1))
if not entries:
    sys.exit("FILES 表解析失败")

ascii_name = {          # 中文名改成 ASCII 落盘路径，下载文件名仍用原名
    "战斗模板.zip": "battle-template.zip",
    "谜题模板.zip": "puzzle-template.zip",
    "房间模板.zip": "room-template.zip",
}

os.makedirs("files", exist_ok=True)
info = {}               # key -> dict(path, disp, size, sha)
for key, sid, name, mime in entries:
    path = "files/" + ascii_name.get(name, name)
    m = re.search(r'<script type="text/plain" id=[\'"]%s[\'"]>(.*?)</script>\s*' % sid, s, re.S)
    if not m:
        sys.exit("缺少内嵌块: " + sid)
    data = base64.b64decode(re.sub(r"\s+", "", m.group(1)))
    if not (data.startswith(b"PK") or data.startswith(b"MZ")):
        sys.exit("文件头既不是 zip 也不是 exe: " + sid)
    with open(path, "wb") as f:
        f.write(data)
    info[key] = dict(path=path, disp=name, size=len(data),
                     sha=hashlib.sha256(data).hexdigest())
    s = s[:m.start()] + s[m.end():]

# 清掉不再被引用的旧文件（例如电脑版从 zip 换成 exe）
keep = {v["path"].split("/", 1)[1] for v in info.values()}
for fn in sorted(os.listdir("files")):
    if fn not in keep:
        os.remove("files/" + fn)
        print("删除旧文件:", fn)

# ---------- 1. 下载按钮 -> 直链 <a download> ----------
def to_link(line):
    m = re.search(r'data-dl="([a-z]+)"', line)
    if not m or "<button" not in line:
        return line
    it = info.get(m.group(1))
    if not it:
        return line
    line = re.sub(r"<button\b",
                  '<a href="%s" download="%s"' % (it["path"], it["disp"]),
                  line, count=1)
    return line.replace("</button>", "</a>")
s = "\n".join(to_link(l) for l in s.split("\n"))

# ---------- 2. 去掉 base64 下载脚本，保留其它脚本 ----------
i, j = s.find("var FILES = {"), s.find("/* ===== QQ")
if i != -1 and j > i:
    s = s[:i] + "// 下载按钮直接指向 files/ 下的文件，无需 JS\n" + s[j:]

# ---------- 3. 教程默认折叠 ----------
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

# ---------- 4. 体积文案按实际大小改写 ----------
def human(n):
    return "%.1f MB" % (n / 1048576) if n >= 1048576 else "%.1f KB" % (n / 1024)

apk, pc = info["apk"], info["pc"]
s = re.sub(r"(APK · )[\d.]+ ?[MK]B", lambda m: m.group(1) + human(apk["size"]), s)
s = re.sub(r"(电脑版[^·<]{0,8}· )[\d.]+ ?[MK]B", lambda m: m.group(1) + human(pc["size"]), s)
for key, it in info.items():   # 文件名 + 体积（如「谜题模板.zip · 8.6 KB」）
    s = re.sub(re.escape(it["disp"]) + r"( · )[\d.]+ ?[MK]B",
               lambda m, it=it: it["disp"] + m.group(1) + human(it["size"]), s)
    base = re.sub(r"\.(zip|exe|apk)$", "", it["disp"])   # 按钮上省略后缀的写法
    s = re.sub(re.escape(base) + r"( · )[\d.]+ ?[MK]B",
               lambda m, it=it, base=base: base + m.group(1) + human(it["size"]), s)

# ---------- 5. 校验页面标注的 SHA-256 与真实文件是否一致 ----------
for key, it in info.items():
    if it["sha"] not in s:
        print("提示: 页面未标注或标注不符的 SHA-256 -> %s (%s)" % (it["disp"], it["sha"][:12]))

open(out_path, "w", encoding="utf-8").write(s)

for key, it in info.items():
    print("%-7s %-40s %10d B  %8s  %s" % (key, it["path"], it["size"], human(it["size"]), it["sha"][:12]))
print("html: %d chars -> %d chars" % (len(raw), len(s)))
