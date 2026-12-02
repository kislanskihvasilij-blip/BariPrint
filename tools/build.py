"""BariPrint static site generator (stdlib only): content/*.json (CMS at /admin) + src/ -> dist/.
vercel.json is hand-maintained; the build only verifies that its CSP carries the hash of the boot script.
Run from anywhere:  python -P tools/build.py   (Vercel runs: python3 tools/build.py)"""
import base64
import hashlib
import html
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
IMG = ROOT / "assets" / "img"
STATIC = ["assets", "admin", "robots.txt"]  # copied into dist as-is
SITE = "https://bari-print.ru"
OG_IMAGE = SITE + "/assets/img/og-home.jpg"
LEGAL = {"/politika-konfidenczialnosti", "/soglasie-na-obrabotku-personalnykh-dannykh"}
SITE_CSP_SOURCE, ADMIN_CSP_SOURCE = "/((?!admin).*)", "/admin(.*)"

# The one inline script (CSP-hashed). Home + first visit of the session + no hash/back-forward + motion OK -> intro.
BOOT = ("(function(){var d=document.documentElement;d.className+=' js';try{var n=performance.getEntriesByType"
        "('navigation')[0];if(d.dataset.page==='home'&&!location.hash&&!(n&&n.type==='back_forward')"
        "&&!sessionStorage.getItem('bp-seen')&&!matchMedia('(prefers-reduced-motion: reduce)').matches)"
        "d.className+=' bp-intro'}catch(e){}})();")

ICON = r'<svg class="i" aria-hidden="true"><use href="/assets/img/icons.svg#i-\1"></use></svg>'


def boot_hash():
    return "sha256-" + base64.b64encode(hashlib.sha256(BOOT.encode("utf-8")).digest()).decode()


def read(p):
    return Path(p).read_text(encoding="utf-8")


def load(name):
    return json.loads(read(CONTENT / name))


def esc(s):
    return html.escape(str(s), quote=True)


def parse_page(path):
    """A page = '<!--\\nkey: value\\n...-->' header + main HTML."""
    txt = read(path)
    m = re.match(r"<!--\n(.*?)\n-->\n", txt, re.S)
    assert m, f"{path}: missing meta header"
    meta = dict(line.split(": ", 1) for line in m.group(1).splitlines() if line.strip())
    return meta, txt[m.end():]


# ---------- settings: {{s.key}} / {{s.legal.inn|nospace}} ----------
SVAR = re.compile(r"\{\{s\.([\w.]+)(?:\|(\w+))?\}\}")
FILTERS = {
    "nospace": lambda v: re.sub(r"\s", "", v),
    "bare": lambda v: re.sub(r"^https?://(www\.)?", "", v).rstrip("/"),
    "handle": lambda v: "@" + v.rstrip("/").rsplit("/", 1)[-1],
}


def load_settings():
    s = load("settings.json")
    for k in ("telegram", "max", "vk"):
        assert s[k].startswith("https://"), f"settings.{k} must be an https:// link"
    assert re.fullmatch(r"\+\d{10,15}", s["phone_tel"]), "settings.phone_tel: +7XXXXXXXXXX"
    assert re.fullmatch(r"[^@\s]+@[^@\s]+\.\w+", s["email"]), "settings.email"
    for k in ("lat", "lon"):
        float(s["geo"][k])
    return s


def fill(text, settings, escape=esc):
    def val(m):
        v = settings
        for k in m.group(1).split("."):
            v = v[k]
        v = str(v)
        return escape(FILTERS[m.group(2)](v) if m.group(2) else v)
    return SVAR.sub(val, text)


def json_str(v):
    return json.dumps(v, ensure_ascii=False)[1:-1]


# ---------- Markdown subset (CMS text): ## / ###, - and 1. lists, **b**, *em*, [t](url), line breaks ----------
SAFE_URL = re.compile(r"(https?://|mailto:|tel:|/(?!/)|#)")


def md_inline(s):
    kept = []  # backslash escapes (\* \_ \. ...) as the CMS editor writes them: literal characters

    def keep(m):
        kept.append(m.group(1))
        return f"\x00{len(kept) - 1}\x00"
    s = esc(re.sub(r"\\([\\`*_{}\[\]()#+\-.!<>~|])", keep, s))
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)

    def link(m):
        url = m.group(2)
        return f'<a href="{url}">{m.group(1)}</a>' if SAFE_URL.match(html.unescape(url)) else m.group(1)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    return re.sub(r"\x00(\d+)\x00", lambda m: esc(kept[int(m.group(1))]), s)


def md(text):
    out, para, items, kind = [], [], [], ""

    def flush():
        nonlocal kind
        if para:
            out.append("<p>" + "<br>".join(md_inline(x) for x in para) + "</p>")
        if items:
            out.append(f"<{kind}>" + "".join(f"<li>{md_inline(x)}</li>" for x in items) + f"</{kind}>")
        para.clear(), items.clear()
        kind = ""

    for line in (text or "").replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if s.endswith("\\") and not s.endswith("\\\\"):  # explicit hard break "text\"
            s = s[:-1].rstrip()
        head = re.match(r"(#{2,3})\s+(.+)", s)
        item = re.match(r"(?:([-*])|\d+[.)])\s+(.+)", s)
        if not s:
            flush()
        elif head:
            flush()
            n = len(head.group(1))
            out.append(f"<h{n}>{md_inline(head.group(2))}</h{n}>")
        elif item:
            k = "ul" if item.group(1) else "ol"
            if para or kind != k:
                flush()
            kind = k
            items.append(item.group(2))
        elif items:
            items[-1] += " " + s  # lazy continuation of the list item
        else:
            para.append(s)
    flush()
    return "".join(out)


def md_selftest():
    assert md("") == ""
    assert md('Привет, <b> & "x"') == "<p>Привет, &lt;b&gt; &amp; &quot;x&quot;</p>"
    assert md("a\nb\n\n\nc") == "<p>a<br>b</p><p>c</p>"
    assert md("## Заголовок\n### Под\nтекст") == "<h2>Заголовок</h2><h3>Под</h3><p>текст</p>"
    assert md("- один\n- **два**\n\n1. *три*\n2) [ссылка](/uslugi)") == (
        '<ul><li>один</li><li><strong>два</strong></li></ul>'
        '<ol><li><em>три</em></li><li><a href="/uslugi">ссылка</a></li></ol>')
    assert md("текст\n- пункт\nхвост\n1. раз") == "<p>текст</p><ul><li>пункт хвост</li></ul><ol><li>раз</li></ol>"
    assert md("[a](https://x.ru/?a=1&b=2)") == '<p><a href="https://x.ru/?a=1&amp;b=2">a</a></p>'
    bad = md('[x](javascript:alert(1)) [y](data:text/html,1) [z]("onmouseover=1)')
    assert "<a" not in bad and "href" not in bad, bad
    assert md("2*3*4, snake_case, * звёздочка") == "<p>2*3*4, snake_case, * звёздочка</p>"
    assert md("# не заголовок") == "<p># не заголовок</p>"
    assert md("1\\. не список \\*звёзды\\* a\\\nb") == "<p>1. не список *звёзды* a<br>b</p>"


# ---------- images: [[img name | alt | sizes | class | eager]] -> <img srcset> ----------
def split_img_spec(spec):
    """alt may contain '|': it runs up to the first field that looks like a sizes value (... 10vw / 1px)."""
    raw = spec.split("|")
    i = next((k for k in range(2, len(raw)) if re.search(r"\d(?:vw|px)\b", raw[k])), len(raw))
    return [raw[0].strip(), "|".join(raw[1:i]).strip()] + [p.strip() for p in raw[i:]]


def img_files(name):
    files = [f for f in IMG.glob(f"{name}-[0-9]*.webp") if re.fullmatch(re.escape(name) + r"-\d+", f.stem)]
    return sorted(files, key=lambda f: int(f.stem.rsplit("-", 1)[1]))


def img_tag(name, alt, sizes="", cls="", mode=""):
    files = img_files(name)
    assert files, f"no image files for {name}"
    w, h = webp_size(files[-1])
    srcset = ", ".join(f"/assets/img/{f.name} {f.stem.rsplit('-', 1)[1]}w" for f in files)
    attrs = [f'src="/assets/img/{files[0].name}"', f'srcset="{srcset}"', f'sizes="{sizes or "100vw"}"',
             f'width="{w}"', f'height="{h}"', f'alt="{esc(alt)}"', 'decoding="async"']
    attrs.append('fetchpriority="high"' if mode == "eager" else 'loading="lazy"')
    real = "<img " + " ".join(([f'class="{cls}"'] if cls else []) + attrs) + ">"
    if mode != "defer":
        return real
    # site.js swaps the real sources in on first interaction; <noscript> keeps them for no-JS and crawlers
    attrs[0] = 'src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==" ' \
               f'data-src="/assets/img/{files[0].name}"'
    attrs[1] = f'data-srcset="{srcset}"'
    return "<img " + " ".join(([f'class="{cls}"'] if cls else []) + attrs) + f"><noscript>{real}</noscript>"


def pic(path, alt, sizes):
    """CMS image path -> <img>. Our optimised sets (/assets/img/<name>-<w>.webp) get a srcset."""
    assert path.startswith("/assets/"), f"image must be a site path under /assets/: {path}"
    m = re.fullmatch(r"/assets/img/([\w-]+)-\d+\.webp", path)
    if m and img_files(m.group(1)):
        return img_tag(m.group(1), alt, sizes)
    # shortcut: CMS uploads are served as-is (no resize, no width/height); optimise into assets/img locally later
    return f'<img src="{esc(path)}" alt="{esc(alt)}" loading="lazy" decoding="async">'


def webp_size(path):
    b = path.read_bytes()[:40]
    assert b[:4] == b"RIFF" and b[8:12] == b"WEBP", path
    fmt = b[12:16]
    if fmt == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if fmt == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
    if fmt == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    raise ValueError(path)


# ---------- FAQ JSON-LD from the visible <details class="faq"> markup ----------
class _Text(HTMLParser):
    BLOCK = {"p", "li", "tr", "dt", "dd", "h3", "h4", "div", "td", "th", "table", "ul", "ol"}

    def __init__(self):
        super().__init__()
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.out.append(" ")

    def handle_data(self, data):
        self.out.append(data)

    def text(self):
        lines = (" ".join(l.split()) for l in "".join(self.out).split("\n"))
        return "\n".join(l for l in lines if l)


def to_text(fragment):
    p = _Text()
    p.feed(fragment)
    return p.text()


def faq_items(body):
    items = []
    body = re.sub(r"\[\[i [\w-]+\]\]", "", body)  # icons are substituted later; keep their svg out of the JSON
    for m in re.finditer(r'<details class="faq__item"[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>', body, re.S):
        q, a = to_text(m.group(1)), to_text(m.group(2))
        items.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}})
    return items


def jsonld(meta, body, path, settings):
    if meta.get("page") == "home":
        org = json.loads(fill(read(SRC / "partials" / "org.json"), settings, lambda v: json_str(v.replace(" ", " "))))
        faq = faq_items(body)
        assert len(faq) >= 9, f"FAQ items found: {len(faq)}"
        graph = [org,
                 {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "Бари Принт",
                  "inLanguage": "ru-RU", "publisher": {"@id": SITE + "/#org"}},
                 {"@type": "FAQPage", "@id": SITE + "/#faq", "mainEntity": faq}]
        data = {"@context": "https://schema.org", "@graph": graph}
    elif meta.get("ld"):  # generated pages (tools/pages.py) bring their own graph
        data = meta["ld"]
    elif meta.get("crumb"):
        data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Главная", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": meta["crumb"], "item": SITE + path}]}
    else:
        return ""
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>\n'


# ---------- assembly ----------
def mark_current(chrome, path):
    """aria-current on links to this page (header, menus, footer)."""
    return re.sub(rf'(<a\b[^>]*\shref="{re.escape(path)}")', r'\1 aria-current="page"', chrome) if path != "/" else chrome


def breadcrumb(meta):
    mid = '<li><a href="{1}">{0}</a></li>'.format(*map(html.escape, meta["parent"].split("|"))) if meta.get("parent") else ""
    return ('<nav class="crumbs" aria-label="Хлебные крошки"><ol><li><a href="/">Главная</a></li>' + mid +
            f'<li><span aria-current="page">{html.escape(meta["crumb"])}</span></li></ol></nav>\n')


def build_page(src_path, partials, content, settings):
    return render(*parse_page(src_path), partials, content, settings)


def render(meta, body, partials, content, settings):
    path = meta["path"]
    for name, frag in partials.items():
        body = body.replace("{{> " + name + "}}", frag)
    for name, frag in content.items():
        body = body.replace("{{" + name + "}}", frag)
    body = fill(body, settings)
    body = body.replace("{{crumbs}}", breadcrumb(meta) if meta.get("crumb") else "")
    if "{{toc}}" in body:
        heads = re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)
        items = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in heads)
        body = body.replace("{{toc}}", f'<nav class="toc" aria-label="Содержание"><p>Содержание</p><ol>{items}</ol></nav>')
    body = re.sub(r"\[\[img (.*?)\]\]", lambda m: img_tag(*split_img_spec(m.group(1))), body, flags=re.S)
    canonical = SITE + (path if path != "/" else "/")
    canon_tags = "" if path == "/404" else (f'<link rel="canonical" href="{canonical}">\n'
                                            f'<meta property="og:url" content="{canonical}">\n')
    head = partials["head"]
    preload = ""
    if meta.get("preload"):
        name, sizes = meta["preload"].split(" | ")
        srcset = re.search(r'srcset="([^"]+)"', img_tag(name, "x", sizes)).group(1)
        preload = (f'<link rel="preload" as="image" type="image/webp" imagesrcset="{srcset}" '
                   f'imagesizes="{sizes}" fetchpriority="high">\n')
    values = {
        "title": html.escape(meta["title"]), "description": html.escape(meta["description"]),
        "canonical_tags": canon_tags,
        "html_attrs": f' data-page="{meta["page"]}"' if meta.get("page") else "",
        "robots": '<meta name="robots" content="noindex">\n' if path == "/404" else "",
        "preload": preload, "boot": BOOT, "jsonld": jsonld(meta, body, path, settings), "og_image": OG_IMAGE,
    }
    for k, v in values.items():
        head = head.replace("{{" + k + "}}", v)
    chrome_top = mark_current(partials["header"], path)
    chrome_bottom = mark_current(partials["footer"] + partials["chrome"], path)
    out = head + chrome_top + f'<main id="main" tabindex="-1">\n{body}</main>\n' + chrome_bottom + "</body>\n</html>\n"
    out = fill(out, settings)  # meta values (already escaped), header, footer
    out = re.sub(r"\[\[i ([\w-]+)\]\]", ICON, out)
    check(out, path)
    dest = DIST / ("404.html" if path == "/404" else ("index.html" if path == "/" else path.strip("/") + "/index.html"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(out, encoding="utf-8", newline="\n")
    return path, dest, len(out.encode("utf-8"))


def check(out, path):
    """Definition-of-done guards: fail the build instead of shipping a violation."""
    for left in ("{{", "[["):
        i = out.find(left)
        assert i < 0, f"{path}: unreplaced '{left}' near {out[i:i + 50]!r}"
    for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', out, re.S):
        try:
            json.loads(blob)
        except ValueError as e:
            raise AssertionError(f"{path}: invalid JSON-LD: {e}") from e
    banned = ["tildacdn", "tilda", "jquery", "googleapis", "unsplash.com", 'style="', "onclick", "<style"]
    low = out.lower()
    for b in banned:
        assert b not in low, f"{path}: banned '{b}'"
    for form in re.findall(r"<form\b[^>]*>", low):  # the only form allowed: the lead form, which sends nothing
        assert form == '<form data-form="lead">', f"{path}: form not allowed: {form}"
    scripts = re.findall(r"<script(?![^>]*(?:src=|application/ld\+json))[^>]*>(.*?)</script>", out, re.S)
    assert scripts == [BOOT], f"{path}: inline scripts must be exactly the boot script"
    assert len(re.findall(r"<h1[\s>]", out)) == 1, f"{path}: exactly one h1"
    assert re.search(r"\son[a-z]+=", out) is None, f"{path}: inline handler"
    if path not in LEGAL:
        visible = re.sub(r"<script.*?</script>|<!--.*?-->", "", out.split("<body>", 1)[1], flags=re.S)
        assert "—" not in visible, f"{path}: em-dash in marketing copy"
    for href in re.findall(r'<a\b[^>]*target="_blank"[^>]*>', out):
        assert 'rel="noopener noreferrer"' in href, f"{path}: external link without rel: {href}"
    ids = re.findall(r'\sid="([^"]+)"', out)
    dup = {i for i in ids if ids.count(i) > 1}
    assert not dup, f"{path}: duplicate ids {dup}"


def write_sitemap(paths):
    urls = "".join(f"<url><loc>{SITE}{p if p != '/' else '/'}</loc></url>\n"
                   for p in sorted(paths, key=lambda p: (p != "/", p)) if p != "/404")
    (DIST / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + urls + "</urlset>\n", encoding="utf-8", newline="\n")


def verify_vercel():
    """vercel.json is committed by hand: fail (never rewrite) when its CSPs drift from the build."""
    cfg = json.loads(read(ROOT / "vercel.json"))
    assert cfg.get("outputDirectory") == "dist", "vercel.json: outputDirectory must be dist"
    csp = {}
    for rule in cfg["headers"]:
        for h in rule["headers"]:
            if h["key"] == "Content-Security-Policy":
                assert rule["source"] not in csp, f"vercel.json: two CSPs for {rule['source']}"
                csp[rule["source"]] = h["value"]
    assert set(csp) == {SITE_CSP_SOURCE, ADMIN_CSP_SOURCE}, f"vercel.json: CSP sources must be exactly {SITE_CSP_SOURCE} and {ADMIN_CSP_SOURCE}, got {set(csp)}"
    assert f"'{boot_hash()}'" in csp[SITE_CSP_SOURCE], (
        f"vercel.json: site CSP script-src must contain '{boot_hash()}' (the BOOT script changed)")


def write_css(extra=""):
    """site.css + pages.css + motion.css + generated rules -> dist/assets/css/site.css (one request):
    drop comments, collapse whitespace."""
    css = "\n".join([*(read(SRC / "css" / n) for n in ("site.css", "pages.css", "motion.css")), extra])
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"\s+", " ", css)
    css = re.sub(r" ?([{};,]) ?", r"\1", css).replace(";}", "}").strip()
    out = DIST / "assets" / "css" / "site.css"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(css + "\n", encoding="utf-8", newline="\n")
    return len(css.encode("utf-8"))


def copy_static():
    assert DIST.parent == ROOT and DIST.name == "dist"
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for name in STATIC:
        src = ROOT / name
        if src.is_dir():
            shutil.copytree(src, DIST / name)
        else:
            shutil.copy2(src, DIST / name)


def main():
    md_selftest()
    assert split_img_spec("a | x|y | 10vw | c | eager") == ["a", "x|y", "10vw", "c", "eager"]
    assert split_img_spec("a | | 1px | is-on") == ["a", "", "1px", "is-on"]
    assert fill("{{s.a.b|nospace}} {{s.u|bare}} {{s.u|handle}}", {"a": {"b": "1 2"}, "u": "https://t.me/X"}) == "12 t.me/X @X"
    verify_vercel()
    copy_static()
    settings = load_settings()
    sys.modules.setdefault("build", sys.modules[__name__])  # pages.py imports our helpers from `build`
    sys.path.insert(0, str(ROOT / "tools"))
    import pages
    print(f"{write_css(pages.vt_css()) / 1024:7.1f} KB  assets/css/site.css")
    partials = pages.prepare({p.stem: read(p) for p in sorted((SRC / "partials").glob("*.html"))})
    content = pages.blocks(partials)
    built = [build_page(p, partials, content, settings) for p in sorted((SRC / "pages").glob("*.html"))]
    built += pages.build_all(render, partials, content, settings)
    for path, dest, size in built:
        print(f"{size / 1024:7.1f} KB  {dest.relative_to(ROOT)}")
    write_sitemap([p for p, _, _ in built])
    print("CSP boot hash:", boot_hash(), "(matches vercel.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
