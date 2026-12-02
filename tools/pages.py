"""Pages and blocks built from content/ data: home blocks, header/menu/lead-form lists, /uslugi and /uslugi/<slug>.
Imported by build.py (which registers itself as the `build` module first) and reuses its helpers."""
import json
import re

from build import CONTENT, SITE, esc, faq_items, img_files, img_tag, load, md, pic, read

USLUGI = "/uslugi"
MAX_BTN = ('<a class="btn btn--primary" href="{{s.max}}" target="_blank" rel="noopener noreferrer" data-max>'
           '[[i max]]Написать в MAX</a>')


def lead_btn(slug="", cls="btn--glass"):
    attr = f' data-dir="{esc(slug)}"' if slug else ""
    return f'<button class="btn {cls}" type="button" data-lead{attr}>Заполнить заявку</button>'


def directions():
    out = []
    for p in (CONTENT / "uslugi").glob("*.json"):
        d = json.loads(read(p))
        # the file name is the URL: the CMS does not rename files when the slug field is edited
        assert re.fullmatch(r"[a-z0-9-]+", p.stem), f"{p.name}: file name must be a-z, 0-9, -"
        d["slug"] = p.stem
        out.append(d)
    out.sort(key=lambda d: int(d["order"]))
    slugs = {d["slug"] for d in out}
    for d in out:
        bad = set(d.get("related") or []) - slugs
        assert not bad, f'{d["slug"]}: unknown related {bad}'
        assert d["slug"] not in (d.get("related") or []), f'{d["slug"]}: lists itself in related'
    return out


def image(path, alt, sizes, cls="", mode=""):
    """Our optimised sets get srcset (+ eager/defer modes); CMS uploads fall back to pic()."""
    m = re.fullmatch(r"/assets/img/([\w-]+)-\d+\.webp", path)
    if m and img_files(m.group(1)):
        return img_tag(m.group(1), alt, sizes, cls, mode)
    return pic(path, alt, sizes)


# ---------- price table (home tabs + direction pages) ----------
def ptable(t):
    small = lambda note: f"<small>{esc(note)}</small>" if note else ""  # noqa: E731
    head = "".join(f'<th scope="col">{esc(c["label"])}{small(c.get("note"))}</th>' for c in t["columns"])
    rows = "\n".join(
        f'<tr><th scope="row">{esc(r["name"])}{small(r.get("note"))}</th>'
        + "".join('<td class="na">нет</td>' if p == "нет" else f"<td>{esc(p)}</td>" for p in r["prices"]) + "</tr>"
        for r in t["rows"])
    return (f'<table class="ptable"><caption class="vh">{esc(t["caption"])}</caption>\n'
            f"<thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table>")


# ---------- content blocks: {{name}} in pages ----------
def blocks(partials):
    def first(i):  # the first tab/panel starts selected
        return ("true", ' class="is-on"') if i == 1 else ("false", "")

    prices, tabs, panels = load("prices.json"), [], []
    for i, t in enumerate(prices["tabs"], 1):
        sel, on = first(i)
        tabs.append(f'<button class="tab" type="button" role="tab" id="tab-p{i}" aria-controls="panel-p{i}" '
                    f'aria-selected="{sel}">{esc(t["tab"])}</button>')
        panels.append(f'<div{on} role="tabpanel" id="panel-p{i}" aria-labelledby="tab-p{i}" tabindex="0">{ptable(t)}</div>')

    revs = load("otzyvy.json")["items"]
    rev_panels = "\n".join(
        f'<div{first(i)[1]} role="tabpanel" id="rev-{i}" aria-labelledby="tab-r{i}" tabindex="0">'
        f'<blockquote class="quote"><p>{esc(r["text"])}</p><footer><b>{esc(r["name"])}</b>, {esc(r["topic"])}</footer>'
        f"</blockquote></div>" for i, r in enumerate(revs, 1))
    rev_tabs = "\n".join(
        f'<button class="rev__tab" type="button" role="tab" id="tab-r{i}" aria-controls="rev-{i}" aria-selected='
        f'"{first(i)[0]}"><b>{esc(r["name"])}</b><small>{esc(r["topic"])}</small></button>'
        for i, r in enumerate(revs, 1))

    maket = partials["maket"] + '<p><a class="tlink" href="/kak-sdelat-zakaz">Подробнее [[i arrow]]</a></p>'
    faq = "\n".join(
        f'<details class="faq__item"><summary>{esc(f["q"])}</summary><div class="faq__a">{md(f.get("a"))}'
        f'{maket if f.get("maket") else ""}</div></details>' for f in load("faq.json")["items"])

    nums = "\n".join(f'<li><span class="nums__n" data-odo>{esc(n["value"])}</span><span class="nums__l">'
                     f'{esc(n["label"])}</span></li>' for n in load("numbers.json")["items"])

    def client(c):
        size = f' width="{int(c["width"])}" height="{int(c["height"])}"' if c.get("width") and c.get("height") else ""
        assert c["logo"].startswith("/assets/"), c["logo"]
        return f'<li><img src="{esc(c["logo"])}"{size} alt="{esc(c["name"])}" loading="lazy"></li>'
    clients = "\n".join(client(c) for c in load("clients.json")["items"])

    projects = [json.loads(read(p)) for p in sorted((CONTENT / "proekty").glob("*.json"))]
    home = sorted((p for p in projects if int(p.get("home") or 0) > 0), key=lambda p: int(p["home"]))
    proj_home = "\n".join(
        f'<li><figure><div class="proj__frame crop crop--hover"><div class="proj__img">'
        f'{pic(p["image"], p["alt"], "(min-width: 1024px) 45vw, 92vw" if i == 0 else "(min-width: 1024px) 22vw, 46vw")}'
        f'</div></div><figcaption>{esc(p["caption"])}</figcaption></figure></li>' for i, p in enumerate(home))
    proj_keis = gallery(sorted(projects, key=lambda p: int(p["order"])))

    dirs = directions()
    win = "\n".join(image(d["hero"], "", "(min-width: 1024px) 38vw, 1px", "is-on" if i == 0 else "", "" if i == 0 else "defer")
                    for i, d in enumerate(dirs))
    rows = "\n".join(
        f'<li class="svc__row{" is-on" if i == 0 else ""}" id="{d["slug"]}"><span class="svc__thumb">'
        f'{image(d["hero"], d["hero_alt"], "(min-width: 640px) 45vw, 92vw")}</span>'
        f'<h3><a href="{USLUGI}/{d["slug"]}">{esc(d["title"])}</a></h3><p>{esc(d["short"])}</p>'
        f'<span class="svc__arr" aria-hidden="true">[[i arrow]]</span></li>' for i, d in enumerate(dirs))

    return {"prices_tabs": "\n".join(tabs), "prices_note": esc(prices["note"]), "prices_panels": "\n".join(panels),
            "reviews_panels": rev_panels, "reviews_tabs": rev_tabs, "faq": faq, "numbers": nums,
            "clients": clients, "projects_home": proj_home, "projects_keis": proj_keis,
            "services_win": win, "services_rows": rows}


def gallery(items):
    """Lightbox gallery: items with image, alt, caption (projects, direction examples)."""
    return "\n".join(
        f'<li><figure><button type="button" data-lbox="{esc(p["image"])}" data-cap="{esc(p["caption"])}">'
        f'<span class="frame">{pic(p["image"], p["alt"], "(min-width: 640px) 46vw, 92vw")}</span>'
        f'<span class="vh">Открыть фото</span></button><figcaption>{esc(p["caption"])}</figcaption></figure></li>'
        for p in items)


def prepare(partials):
    """Fill the data-driven lists in the shared chrome: «Услуги» drop + mobile menu, lead form select."""
    dirs = directions()
    links = "\n".join(f'<li><a href="{USLUGI}/{d["slug"]}">{esc(d["title"])}</a></li>' for d in dirs)
    links += f'\n<li class="sub__all"><a href="{USLUGI}">Все услуги [[i arrow]]</a></li>'
    options = "".join(f'<option value="{d["slug"]}">{esc(d["title"])}</option>' for d in dirs)
    return {k: v.replace("{{uslugi_links}}", links).replace("{{lead_options}}", options) for k, v in partials.items()}


def vt_css():
    """Per-direction view-transition names: home service image / service card -> the direction hero (motion.css).
    Names must be unique per page: the home preview names only its visible (.is-on) image, the thumbs only below 1024px."""
    rules = []
    for i, d in enumerate(directions(), 1):
        s = d["slug"]
        rules.append(f'.ucard[href="{USLUGI}/{s}"] .ucard__img img,.uhero:has([data-dir="{s}"]) .uhero__media img'
                     f'{{view-transition-name:vt-{s}}}'
                     f'@media (max-width:1023px){{[id="{s}"] .svc__thumb img{{view-transition-name:vt-{s}}}}}'
                     f'@media (min-width:1024px){{.svc__win img:nth-of-type({i}).is-on{{view-transition-name:vt-{s}}}}}')
    sel = ".svc__thumb img,.svc__win img,.ucard__img img,.uhero__media img"
    return ("@media (prefers-reduced-motion:no-preference){" + "".join(rules) +
            f"{sel}{{view-transition-class:vt-img}}}}")


# ---------- /uslugi and /uslugi/<slug> ----------
def card(d):
    return (f'<li><a class="ucard" href="{USLUGI}/{d["slug"]}"><span class="ucard__img">'
            f'{image(d["hero"], d["hero_alt"], "(min-width: 1024px) 30vw, (min-width: 640px) 46vw, 92vw")}</span>'
            f'<span class="ucard__t">{esc(d["title"])}[[i arrow]]</span><span class="ucard__s">{esc(d["short"])}</span></a></li>')


def cta_band(title, slug=""):
    return (f'<section class="wrap sec cta" aria-labelledby="cta-title"><div class="cta__sheet">'
            f'<div><h2 class="cta__title" id="cta-title">{title}</h2>'
            f'<p class="cta__text">Напишите в MAX или оставьте заявку: подскажем по материалам, срокам и стоимости.</p></div>'
            f'<div class="cta__actions">{MAX_BTN}{lead_btn(slug)}</div></div></section>\n')


def section(sid, title, inner, cls=""):
    return (f'<section class="wrap sec{cls}" aria-labelledby="{sid}"><div class="sec__head">'
            f'<h2 class="h2" id="{sid}">{title}</h2></div>\n{inner}\n</section>\n')


def direction_body(d, by_slug, price_tabs, partials):
    slug, title = d["slug"], esc(d["title"])
    hero = image(d["hero"], d["hero_alt"], "(min-width: 1024px) 40vw, calc(100vw - 56px)", "", "eager")
    out = [f'<div class="wrap phead uhero"><div class="uhero__text">\n{{{{crumbs}}}}\n'
           f'<h1>{title} в&nbsp;Краснодаре</h1>\n<p class="lead">{esc(d["lead"])}</p>\n'
           f'<div class="btns uhero__cta">{MAX_BTN.replace("btn--primary", "btn--primary metal")}{lead_btn(slug, "btn--glass metal")}</div></div>\n'
           f'<div class="uhero__media crop"><div class="frame">{hero}</div></div></div>\n']
    if d.get("offers"):
        items = "".join(f'<li class="offer"><span class="offer__n">{i:02d}</span><h3>{esc(o["title"])}</h3>'
                        f'<p>{esc(o["text"])}</p></li>' for i, o in enumerate(d["offers"], 1))
        out.append(section("u-offers", "Что делаем", f'<ul class="offers">{items}</ul>'))
    chips = "".join(f'<li class="chip chip--mono">{esc(m)}</li>' for m in d.get("materials") or [])
    if d.get("body") or chips:
        aside = (f'<aside class="ubody__aside" aria-label="Материалы и технологии"><p class="eyebrow">Материалы и технологии</p>'
                 f'<ul class="chips">{chips}</ul></aside>') if chips else ""
        text = md(d.get("body"))
        if not text.startswith("<h2"):
            text = f'<h2>О направлении</h2>{text}'
        out.append(f'<section class="wrap sec" aria-label="О направлении"><div class="ubody">'
                   f'<div class="ubody__text prose">{text}</div>{aside}</div></section>\n')
    if d.get("examples"):
        out.append(section("u-examples", "Примеры работ", f'<ul class="masonry">\n{gallery(d["examples"])}\n</ul>'))
    if d.get("prices"):
        t = price_tabs[d["prices"]]
        out.append(f'<section class="wrap sec" aria-labelledby="u-prices"><div class="prices">'
                   f'<div class="prices__aside"><p class="eyebrow">Стоимость</p><h2 class="h2" id="u-prices">{esc(t["tab"])}: цены</h2>'
                   f'<p class="prices__note">{esc(load("prices.json")["note"])}</p>{lead_btn(slug, "btn--primary")}</div>'
                   f'<div class="prices__main"><div class="ptable-scroll" tabindex="0" role="region" aria-labelledby="u-prices">'
                   f'{ptable(t)}</div></div></div></section>\n')
    out.append(partials["steps"])
    if d.get("faq"):
        items = "\n".join(f'<details class="faq__item"><summary>{esc(f["q"])}</summary><div class="faq__a">{md(f["a"])}</div>'
                          f'</details>' for f in d["faq"])
        out.append(f'<section class="wrap sec" aria-labelledby="u-faq"><div class="faq"><div class="faq__head">'
                   f'<h2 class="h2" id="u-faq">Частые вопросы</h2><p class="lead">Не нашли ответ? Напишите нам или оставьте заявку.</p>'
                   f'</div><div class="faq__list">\n{items}\n</div></div></section>\n')
    rel = [by_slug[s] for s in d.get("related") or []]
    if rel:
        out.append(section("u-related", "Смежные направления", f'<ul class="ucards">{"".join(card(r) for r in rel)}</ul>'))
    out.append(cta_band("Обсудим ваш заказ", slug))
    if d.get("examples"):
        out.append(partials["lbox"])
    return "".join(out)


def direction_ld(d, body, url):
    crumbs = [("Главная", SITE + "/"), ("Услуги", SITE + USLUGI), (d["title"], url)]
    graph = [{"@type": "Service", "@id": url + "#service", "name": d["title"], "serviceType": d["title"],
              "description": d["seo_description"], "url": url, "image": SITE + d["hero"],
              "areaServed": {"@type": "City", "name": "Краснодар"}, "provider": {"@id": SITE + "/#org"}},
             {"@type": "BreadcrumbList", "itemListElement": [
                 {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(crumbs, 1)]}]
    faq = faq_items(body)
    if faq:
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": faq})
    return {"@context": "https://schema.org", "@graph": graph}


def build_all(render, partials, content, settings):
    """Render /uslugi and every direction page with build.render(); returns its (path, dest, size) tuples."""
    dirs = directions()
    by_slug = {d["slug"]: d for d in dirs}
    price_tabs = {t["id"]: t for t in load("prices.json")["tabs"]}
    built = []
    index = ('<div class="wrap phead">\n{{crumbs}}\n<h1>Услуги</h1>\n<p class="lead">Печать, наружная реклама, '
             'сувенирная продукция, 3D-печать и сайты для бизнеса в Краснодаре. Выберите направление, '
             'чтобы посмотреть примеры работ, материалы и ответы на частые вопросы.</p></div>\n'
             f'<section class="wrap sec" aria-label="Направления"><ul class="ucards ucards--all">'
             f'{"".join(card(d) for d in dirs)}</ul></section>\n' + partials["steps"] + cta_band("Не нашли нужную услугу?"))
    meta = {"title": "Услуги типографии и рекламы в Краснодаре | Бари Принт",
            "description": "Услуги Бари Принт в Краснодаре: широкоформатная, интерьерная, офсетная и УФ-печать, наружная реклама, "
                           "фасады, сувениры, шрифт Брайля, 3D-печать и сайты.",
            "path": USLUGI, "crumb": "Услуги"}
    built.append(render(meta, index, partials, content, settings))
    for d in dirs:
        assert d.get("lead") and d.get("hero"), f'{d["slug"]}: lead and hero are required'
        assert not d.get("prices") or d["prices"] in price_tabs, f'{d["slug"]}: unknown price tab {d["prices"]}'
        path = f'{USLUGI}/{d["slug"]}'
        body = direction_body(d, by_slug, price_tabs, partials)
        m = re.fullmatch(r"/assets/img/([\w-]+)-\d+\.webp", d["hero"])
        meta = {"title": d["seo_title"], "description": d["seo_description"], "path": path, "crumb": d["title"],
                "parent": f"Услуги|{USLUGI}", "page": "usluga",
                "ld": direction_ld(d, body, SITE + path)}
        if m and img_files(m.group(1)):
            meta["preload"] = f'{m.group(1)} | (min-width: 1024px) 40vw, calc(100vw - 56px)'
        built.append(render(meta, body, partials, content, settings))
    return built
