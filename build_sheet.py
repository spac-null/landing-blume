#!/usr/bin/env python3
"""Build the two-plate sheet into dist-sheet/ (English at /, Dutch at /nl/).  Usage: python3 build_sheet.py"""

import copy
import json
import shutil
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).parent
SRC = ROOT / "src" / "sheet"
OUT = ROOT / "dist-sheet"
IMAGES = ROOT / "images"

BLUE = (0x00, 0x50, 0xC0)
PAPER = (0xF5, 0xF5, 0xF1)
SITE = "https://jaschablume.nl/"
DWELL = 1200

UI_EN = {
    "nav_work": "work", "nav_about": "about", "nav_email": "e-mail", "lang_switch": "NL",
    "see_also": "See also", "elsewhere": "Elsewhere", "all_work": "All work", "work_heading": "Work",
    "practice": "Practice", "thinking": "Thinking", "timeline": "Timeline", "email": "E-mail",
    "recognition": "Recognition", "texts": "Texts",
    "not_found_title": "Not on this sheet", "not_found_text": "This page is not on the sheet.",
    "back_to_index": "Back to the index of work",
    "description_front": "Jascha Blume makes images, stories, products and places, between Amsterdam and Bologna.",
}


@dataclass
class Lang:
    code: str
    prefix: str
    ui: dict = field(default_factory=dict)
    bilingual: bool = False

    @property
    def other(self):
        return ("nl", "nl/") if self.code == "en" else ("en", "")


def e(s):
    return escape(s, quote=True)


def stamp(name):
    return int((SRC / name).stat().st_mtime)


def lang_attr(lang, page):
    return f' lang="{lang}"' if lang and lang != page else ""


# ---------- images ----------
# Documentation photos: one ink, continuous tone from blue to paper, fully opaque, so the yellow plate can only
# land around them, never mix into them. Artworks are never re-inked.

def monotone(name, side=1400):
    src = IMAGES / name
    rel = str(Path(name).with_suffix(".jpg"))
    out = OUT / "plates" / rel
    newest = max(src.stat().st_mtime, Path(__file__).stat().st_mtime)
    if not (out.exists() and out.stat().st_mtime > newest):
        gray = ImageOps.exif_transpose(Image.open(src)).convert("L")
        gray.thumbnail((side, side), Image.LANCZOS)
        plate = ImageOps.colorize(ImageOps.autocontrast(gray, cutoff=1), black=BLUE, white=PAPER)
        out.parent.mkdir(parents=True, exist_ok=True)
        plate.save(out, "JPEG", quality=86, optimize=True, progressive=True)
    with Image.open(out) as im:
        return rel, im.width, im.height


def medium(name, side=900):
    src = IMAGES / name
    with Image.open(src) as im:
        if max(im.size) <= side:
            return name, im.width, im.height
        p = Path(name)
        small = str(p.with_name(f"{p.stem}-m{p.suffix}"))
        out = OUT / "images" / small
        if not out.exists():
            im = im.convert("RGB") if p.suffix.lower() in (".jpg", ".jpeg") else im.copy()
            im.thumbnail((side, side), Image.LANCZOS)
            out.parent.mkdir(parents=True, exist_ok=True)
            if p.suffix.lower() in (".jpg", ".jpeg"):
                im.save(out, "JPEG", quality=84, optimize=True, progressive=True)
            else:
                im.save(out, optimize=True)
        with Image.open(out) as m:
            return small, m.width, m.height


# ---------- templates ----------

def person_ld(c):
    a = c["about"]
    langs = next(v for k, v in a["facts"] if k == "Languages")
    awards = next(items for label, items in a.get("recognition", []) if label == "Awards") if a.get("recognition") else []
    data = {
        "@context": "https://schema.org", "@type": "Person", "name": "Jascha Blume", "url": SITE,
        "image": SITE + "og-image.png", "email": "mailto:" + c["email"],
        "description": "Artist, filmmaker, designer and builder working across drawing, film, installation, "
                       "cultural spaces and applied AI systems, between Amsterdam and Bologna.",
        "homeLocation": [{"@type": "Place", "name": "Amsterdam"}, {"@type": "Place", "name": "Bologna"}],
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": "Gerrit Rietveld Academie"},
                     {"@type": "CollegeOrUniversity", "name": "Gallaudet University"}],
        "knowsLanguage": [s.strip() for s in langs.split(",")],
        "award": awards,
        "sameAs": [u for _, u in a.get("links", []) if u.startswith("http")] + c.get("profiles", []),
    }
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>\n"


def head(title, up, desc, path, L, extra=""):
    o_code, o_prefix = L.other
    alternates = (f'<link rel="alternate" hreflang="{L.code}" href="{SITE}{L.prefix}{path}">\n'
                  f'<link rel="alternate" hreflang="{o_code}" href="{SITE}{o_prefix}{path}">\n'
                  f'<link rel="alternate" hreflang="x-default" href="{SITE}{path}">\n') if L.bilingual else ""
    return f"""<!doctype html>
<html lang="{L.code}" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{L.prefix}{path}">
{alternates}<link rel="icon" href="{up}favicon.png">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Jascha Blume">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}{L.prefix}{path}">
<meta property="og:image" content="{SITE}og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="{up}assets/fonts/archivo-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}assets/sheet.css?v={stamp('sheet.css')}">
<script>document.documentElement.className = 'js';</script>
<script src="{up}assets/sheet.js?v={stamp('sheet.js')}" defer onerror="document.documentElement.className = 'no-js'"></script>
{extra}</head>
<body>
"""


def masthead(c, up, here, path, L, front=False):
    tag = "h1" if front else "p"
    home = up + L.prefix or "./"
    o_code, o_prefix = L.other
    cur = lambda k: ' aria-current="page"' if k == here else ""
    ui = L.ui
    switch = (f'\n    <a href="{up}{o_prefix}{path}" hreflang="{o_code}" lang="{o_code}">{e(ui["lang_switch"])}</a>'
              if L.bilingual else "")
    return f"""<header class="masthead">
  <{tag} class="masthead__name"><a href="{home}">Jascha Blume</a></{tag}>
  <p class="masthead__what">{e(c['descriptor'])}</p>
  <p class="masthead__where">{e(c['place'])}</p>
  <nav class="masthead__nav" aria-label="Site">
    <a href="{home}"{cur('work')}>{e(ui['nav_work'])}</a>
    <a href="{home}about/"{cur('about')}>{e(ui['nav_about'])}</a>
    <a href="mailto:{e(c['email'])}">{e(ui['nav_email'])}</a>{switch}
  </nav>
</header>
"""


def poster(c, groups, home, L, current=None, live=False, small=False, labels=None):
    items = []
    for g, group in enumerate(groups):
        if labels:
            items.append(f'<li class="reg-label"{lang_attr("en", L.code)}>{e(labels[g])}</li>')
        for i, slug in enumerate(group):
            items.append(entry(c, slug, home, L, current, first=(g > 0 and i == 0 and not labels),
                               last=(i == len(group) - 1)))
    cls = "poster poster--small" if small else "poster"
    return f'<ol class="{cls}"{" data-live" if live else ""}>\n' + "\n".join(items) + "\n</ol>\n"


def entry(c, slug, home, L, current, first, last):
    w = c["works"][slug]
    attrs = ['class="work"', f'href="{home}work/{slug}/"', f'data-words="{e(w.get("words", ""))}"']
    words_lang = w.get("words_lang", "en")
    if w.get("words") and words_lang != L.code:
        attrs.append(f'data-words-lang="{words_lang}"')
    if "delay" in w:
        attrs.append(f'data-delay="{w["delay"]}"')
    if w.get("plate") == "none":
        attrs.append('data-plate="none"')
    if slug == current:
        attrs.append('aria-current="page"')
    meta = "".join(f"<span>{e(x)}</span>" for x in (w["years"], w["role"]) if x)
    head_words, _, tail = w["title"].rpartition(" ")
    lead = e(head_words) + " " if head_words else ""
    sep = "" if last else '<span class="sep" aria-hidden="true">/</span>'
    li = '<li class="reg-start">' if first else "<li>"
    return (f'{li}<a {" ".join(attrs)}><span class="work__title"{lang_attr(w.get("lang"), L.code)}>{lead}'
            f'<span class="nb">{e(tail)}<span class="work__meta">{meta}</span></span></span></a>{sep}</li>')


def locus(words, L, work=False, hidden=False, lang="en"):
    cls = "locus locus--work" if work else "locus"
    aria = ' aria-hidden="true"' if hidden else ""
    return (f'<section class="{cls}"{aria}>\n'
            f'  <p class="locus__words"><span{lang_attr(lang, L.code)}>{e(words)}</span></p>\n'
            f'  <div class="locus__ink"></div>\n</section>\n')


def facts(rows, L, links=(), extra=""):
    out = ['<dl class="facts">']
    for k, v in rows:
        out.append(f"  <div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>")
    inner = [(t, u) for t, u in links if u.startswith("../")]
    outer = [(t, u) for t, u in links if not u.startswith("../")]
    if inner:
        a = "".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in inner)
        out.append(f'  <div><dt>{e(L.ui["see_also"])}</dt><dd class="links">{a}</dd></div>')
    if outer:
        a = "".join(f'<a href="{e(u)}" rel="noopener">{e(t)}</a>' for t, u in outer)
        out.append(f'  <div><dt>{e(L.ui["elsewhere"])}</dt><dd class="links">{a}</dd></div>')
    out.append(extra + "</dl>")
    return "\n".join(out) + "\n"


def runfoot(c, groups, home, L, current=None):
    return (f'<footer class="runfoot">\n<h2 class="sr-only">{e(L.ui["all_work"])}</h2>\n'
            + poster(c, groups, home, L, current=current, small=True) + "</footer>\n")


TAIL = '</div>\n</body>\n</html>\n'


def photo(name, alt, cap, up, cls="plate-photo"):
    plate, width, height = monotone(name)
    caption = f"\n  <figcaption>{e(cap)}</figcaption>" if cap else ""
    return f"""<figure class="{cls}">
  <a class="plate-photo__frame" href="{up}images/{e(name)}">
    <img src="{up}plates/{e(plate)}" alt="{e(alt)}" width="{width}" height="{height}" loading="lazy">
  </a>{caption}
</figure>"""


def figures(w, up):
    figs = []
    for name, alt, cap in w.get("drawings", []):
        small, width, height = medium(name)
        caption = f"\n  <figcaption>{e(cap)}</figcaption>" if cap else ""
        figs.append(f"""<figure class="drawing">
  <a class="drawing__link" href="{up}images/{e(name)}"><img src="{up}images/{e(small)}" alt="{e(alt)}" width="{width}" height="{height}" loading="lazy"></a>{caption}
</figure>""")
    for name, alt, cap in w.get("photos", []):
        figs.append(photo(name, alt, cap, up))
    if not figs:
        return ""
    cls = "plates plates--drawings" if w.get("drawings") and not w.get("photos") else "plates"
    return f'<div class="{cls}">\n' + "\n".join(figs) + "\n</div>"


def subworks(w, up, L):
    out = []
    for s in w.get("sections", []):
        meta = "".join(f"<span>{e(x)}</span>" for x in (s.get("years"), s.get("medium")) if x)
        text = f'  <p>{e(s["text"])}</p>\n' if s.get("text") else ""
        out.append(f'<section class="subwork">\n  <h2 class="subwork__title"{lang_attr(s.get("lang"), L.code)}>'
                   f'{e(s["title"])}</h2>\n  <p class="subwork__meta">{meta}</p>\n{text}{figures(s, up)}\n</section>')
    return '<div class="subworks">\n' + "\n".join(out) + "\n</div>" if out else ""


def page_front(c, groups, L, ld=""):
    up = "../" if L.prefix else ""
    home = up + L.prefix or "./"
    return (head("Jascha Blume", up, L.ui["description_front"], "", L, ld)
            + f'<div class="sheet" data-delay="{DWELL}">\n'
            + masthead(c, up, "work", "", L, front=True)
            + f'<main id="work">\n<p class="intro">{e(c["intro"])}</p>\n'
            + f'<p class="sr-only"{lang_attr("en", L.code)}>{e(c["front_words"])}</p>\n'
            + f'<h2 class="sr-only">{e(L.ui["work_heading"])}</h2>\n'
            + poster(c, groups, home, L, live=True, labels=c["_labels"]) + "</main>\n"
            + locus(c["front_words"], L, hidden=True)
            + TAIL)


def page_work(c, groups, slug, L):
    w = c["works"][slug]
    up = "../../" + ("../" if L.prefix else "")
    home = up + L.prefix
    path = f"work/{slug}/"
    delay = w.get("delay", DWELL)
    none = w.get("plate") == "none"
    cls = "sheet sheet--register" if delay == 0 else "sheet"
    attrs = f' data-delay="{delay}" data-autoprint' + (' data-plate="none"' if none else "")
    body = ['<main class="work-page">',
            f'<h1 class="work-page__title"{lang_attr(w.get("lang"), L.code)}>{e(w["title"])}</h1>',
            f'<p class="work-page__medium"><span>{e(w["years"])}</span><span>{e(w["medium"])}</span></p>',
            facts(w["facts"], L, w.get("links", []))]
    if w.get("words") and not none:
        body.append(locus(w["words"], L, work=True, lang=w.get("words_lang", "en")))
    story = [p for p in w.get("story", []) if p]
    if story:
        body.append('<div class="story">' + "".join(f"<p>{e(p)}</p>" for p in story) + "</div>")
    body.append(figures(w, up))
    body.append(subworks(w, up, L))
    body.append("</main>\n")
    return (head(f"{w['title']} — Jascha Blume", up, f"{w['title']}, {w['years']}. {w['medium']}.", path, L)
            + f'<div class="{cls}"{attrs}>\n'
            + masthead(c, up, None, path, L)
            + "\n".join(body)
            + runfoot(c, groups, home, L, current=slug)
            + TAIL)


def chapter(key, label, html):
    return (f'<section class="chapter" aria-labelledby="ch-{key}">\n'
            f'  <h2 class="chapter__label" id="ch-{key}">{e(label)}</h2>\n'
            f'  <div class="chapter__body">{html}</div>\n</section>\n')


def timeline(rows, label):
    items = "".join(f'<li><span class="timeline__years">{e(y)}</span><p>{e(t)}</p></li>' for y, t in rows)
    return (f'<section class="chapter chapter--timeline" aria-labelledby="ch-timeline">\n'
            f'  <h2 class="chapter__label" id="ch-timeline">{e(label)}</h2>\n'
            f'  <ol class="timeline">{items}</ol>\n</section>\n')


def page_about(c, groups, L):
    a = c["about"]
    up = "../" + ("../" if L.prefix else "")
    home = up + L.prefix
    mail = e(c["email"])
    contact = f'  <div id="contact"><dt>{e(L.ui["email"])}</dt><dd><a href="mailto:{mail}">{mail}</a></dd></div>\n'
    bio = "".join(f"<p>{e(p)}</p>" for p in a["bio"])
    vocab = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in a["vocabulary"])
    quote = ""
    if a.get("quote"):
        text, note = a["quote"]
        quote = (f'<blockquote class="about-quote"><p{lang_attr("en", L.code)}>{e(text)}</p>'
                 f'<footer>{e(a.get("quote_note", note))}</footer></blockquote>')
    recognition = ""
    if a.get("recognition"):
        groups_html = "".join(f'<div><dt>{e(label)}</dt><dd><ul>' + "".join(f"<li>{e(i)}</li>" for i in items)
                              + "</ul></dd></div>" for label, items in a["recognition"])
        recognition = chapter("recognition", L.ui["recognition"], f'<dl class="recognition">{groups_html}</dl>')
    texts = ""
    if a.get("texts"):
        t = a["texts"]
        rows = "".join(f'<li><a href="mailto:{mail}?subject={e(title)}"{lang_attr("en", L.code)}>{e(title)}</a>'
                       f'<span>{e(note)}</span></li>' for title, note in t["items"])
        texts = chapter("texts", L.ui["texts"], f'<p>{e(t["intro"])}</p><ul class="texts">{rows}</ul>')
    return (head(f"{L.ui['nav_about'].capitalize()} — Jascha Blume", up, a.get("description", a["bio"][0]), "about/", L)
            + f'<div class="sheet" data-delay="{DWELL}" data-autoprint>\n'
            + masthead(c, up, "about", "about/", L)
            + '<main class="work-page">\n'
            + f'<h1 class="work-page__title work-page__title--motto" lang="{a.get("motto_lang", "la")}">{e(a["motto"])}</h1>\n'
            + f'<p class="motto-translation">{e(a["motto_translation"])}</p>\n'
            + f'<div class="bio">{bio}</div>\n'
            + (photo(*a["portrait"], up, cls="plate-photo portrait") + "\n" if a.get("portrait") else "")
            + facts(a["facts"], L, a["links"], contact)
            + locus(a["words"], L, work=True)
            + chapter("practice", L.ui["practice"], "".join(f"<p>{e(p)}</p>" for p in a["practice"]) + quote)
            + chapter("thinking", L.ui["thinking"], "".join(f"<p>{e(p)}</p>" for p in a["thinking"])
                      + f'<dl class="vocab">{vocab}</dl>')
            + recognition
            + texts
            + timeline(a["timeline"], L.ui["timeline"])
            + (f'<p class="colophon">{e(a["colophon"])}</p>\n' if a.get("colophon") else "")
            + "</main>\n"
            + runfoot(c, groups, home, L)
            + TAIL)


def page_404(c, groups, L):
    up = "/"
    return (head(f"{L.ui['not_found_title']} — Jascha Blume", up, L.ui["not_found_text"], "404.html", L)
            + f'<div class="sheet" data-delay="{DWELL}">\n'
            + masthead(c, up, None, "", L)
            + f'<main class="work-page">\n<h1 class="work-page__title">{e(L.ui["not_found_title"])}</h1>\n'
            + f'<p class="bio"><a class="links" href="{up}">{e(L.ui["back_to_index"])}</a></p>\n</main>\n'
            + runfoot(c, groups, up, L)
            + TAIL)


def sitemap(slugs, prefixes):
    urls = [p + u for p in prefixes for u in ["", "about/"] + [f"work/{s}/" for s in slugs]]
    rows = "\n".join(f"  <url><loc>{SITE}{u}</loc></url>" for u in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "\n</urlset>\n")


def llms(c, groups, bilingual):
    a = c["about"]
    out = ["# Jascha Blume", "",
           f"> {c['descriptor'].capitalize()}, between Amsterdam and Bologna.", "",
           a["bio"][0], "",
           f"Motto: {a['motto']} ({a['motto_translation']})", ""]
    for label, group in zip(c["_labels"], groups):
        out.append(f"## {label.capitalize()}")
        for slug in group:
            w = c["works"][slug]
            role = next((v for k, v in w["facts"] if k == "Role"), w["role"])
            years = f" ({w['years']})" if w["years"] else ""
            role_txt = f" {role[0].upper()}{role[1:]}." if role else ""
            out.append(f"- [{w['title']}]({SITE}work/{slug}/){years}: {w['medium']}.{role_txt}")
        out.append("")
    out += ["## Credits to keep",
            "- I Sign, I Live: co-directed with Anja Hiddinga.",
            "- L’Altro Spazio: co-founded with Nunzia Vannuccini.",
            "- TYD / Signio: product design and development in a team; not a founder.", "",
            "## More", f"- About, practice, thinking and timeline: {SITE}about/",
            *([f"- Dutch version: {SITE}nl/"] if bilingual else []),
            f"- Languages: {next(v for k, v in a['facts'] if k == 'Languages')}",
            *[f"- {t}: {u}" for t, u in a["links"] if u.startswith("http")],
            f"- Contact: {c['email']}", ""]
    return "\n".join(out)


ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}sitemap.xml\n"


# ---------- Dutch overrides ----------

def merge_captions(items, overrides):
    if overrides is None:
        return items
    if len(overrides) != len(items):
        raise ValueError("caption list length differs from the English")
    return [[item[0], *o] for item, o in zip(items, overrides)]


def same_len(en, nl, what):
    if len(en) != len(nl):
        raise ValueError(f"{what}: Dutch list has {len(nl)} items, English {len(en)}")
    return nl


def localise(c, nl):
    d = copy.deepcopy(c)
    ui = nl.get("ui", {})
    for k in ("descriptor", "place", "intro", "registers"):
        if k in ui:
            d[k] = ui[k]
    if "colophon" in ui:
        d["about"]["colophon"] = ui["colophon"]
    for slug, o in nl.get("works", {}).items():
        w = d["works"].get(slug)
        if w is None:
            continue
        for k in ("title", "years", "role", "medium"):
            if k in o:
                w[k] = o[k]
        for k in ("facts", "story"):
            if k in o:
                w[k] = same_len(w[k], o[k], f"{slug}.{k}")
        for k in ("photos", "drawings"):
            if k in o:
                w[k] = merge_captions(w[k], o[k])
        for i, so in enumerate(same_len(w.get("sections", []), o.get("sections", w.get("sections", [])), f"{slug}.sections")):
            s = w["sections"][i]
            for k in ("title", "medium", "text", "years"):
                if k in so:
                    s[k] = so[k]
            for k in ("photos", "drawings"):
                if k in so:
                    s[k] = merge_captions(s[k], so[k])
    a, na = d["about"], nl.get("about", {})
    for k in ("motto_translation", "bio", "facts", "practice", "thinking", "vocabulary", "timeline", "recognition"):
        if k in na:
            a[k] = same_len(a[k], na[k], f"about.{k}") if isinstance(a[k], list) else na[k]
    for k in ("texts", "quote_note", "description"):
        if k in na:
            a[k] = na[k]
    if "portrait" in na and a.get("portrait"):
        a["portrait"] = [a["portrait"][0], *na["portrait"]]
    return d, {**UI_EN, **ui}


def main():
    c = json.loads((SRC / "content.json").read_text(encoding="utf-8"))
    projects = json.loads((ROOT / "src" / "data" / "projects.json").read_text(encoding="utf-8"))
    approved = {p["slug"] for p in projects if p.get("approvedForPublication")}
    pairs = [(i, [s for s in g if s in approved]) for i, g in enumerate(c["order"])]
    pairs = [(i, g) for i, g in pairs if g]
    groups = [g for _, g in pairs]
    slugs = [s for g in groups for s in g]
    skipped = [s for g in c["order"] for s in g if s not in approved]

    if OUT.exists():
        for p in OUT.iterdir():
            if p.name != "plates":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    for f in ("sheet.css", "sheet.js"):
        shutil.copy2(SRC / f, OUT / "assets" / f)
    shutil.copytree(SRC / "fonts", OUT / "assets" / "fonts")

    files = [c["about"]["portrait"]] if c["about"].get("portrait") else []
    for slug in slugs:
        w = c["works"][slug]
        for part in [w] + w.get("sections", []):
            files += part.get("photos", []) + part.get("drawings", [])
    for name, *_ in files:
        (OUT / "images" / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(IMAGES / name, OUT / "images" / name)

    def write(rel, html):
        (OUT / rel).parent.mkdir(parents=True, exist_ok=True)
        (OUT / rel).write_text(html, encoding="utf-8")

    nl_file = SRC / "content.nl.json"
    bilingual = nl_file.exists()
    versions = [(Lang("en", "", UI_EN, bilingual), c)]
    if bilingual:
        c_nl, ui_nl = localise(c, json.loads(nl_file.read_text(encoding="utf-8")))
        versions.append((Lang("nl", "nl/", ui_nl, bilingual), c_nl))

    for L, content in versions:
        content["_labels"] = [content["registers"][i] for i, _ in pairs]
        write(f"{L.prefix}index.html", page_front(content, groups, L, person_ld(c)))
        write(f"{L.prefix}about/index.html", page_about(content, groups, L))
        for slug in slugs:
            write(f"{L.prefix}work/{slug}/index.html", page_work(content, groups, slug, L))

    en = versions[0]
    write("404.html", page_404(c, groups, en[0]))
    write("sitemap.xml", sitemap(slugs, [L.prefix for L, _ in versions]))
    write("robots.txt", ROBOTS)
    write("llms.txt", llms(c, groups, bilingual))
    shutil.copy2(ROOT / "CNAME", OUT / "CNAME")
    for name in ("favicon.png", "apple-touch-icon.png", "og-image.png"):
        src = IMAGES / name
        if src.exists():
            shutil.copy2(src, OUT / name)

    langs = "+".join(L.code for L, _ in versions)
    print(f"dist-sheet/ ({langs}): front, about, {len(slugs)} works"
          + (f"; not approved: {skipped}" if skipped else ""))


if __name__ == "__main__":
    main()
