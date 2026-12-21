#!/usr/bin/env python3
"""Build the Decoiz multilingual presentation site (static HTML, stdlib only).

Inputs : content/common.json, content/<lang>.json, content/product_i18n.json,
         data/products.json, data/raw/countries.geojson
Output : dist/index.html            language-choice entry page with the world map
         dist/<lang>/<page>/...     one complete site per language, same page set
         dist/assets/               stylesheet and script

Every language is rendered by the same functions from the same structure, so the
page set, the section order and the element skeleton are identical; check_parity.py
verifies that after the build.
"""
from __future__ import annotations

import html
import json
import math
import os
import re
import shutil
import sys
from urllib.parse import quote
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"

LANGS = ["tr", "en", "ar", "fr", "de", "ru"]
FAMILY_ORDER = [
    "Dekoratif Tasarım Direkler",
    "Tedaş Tip Onaylı Direkler",
    "Yol ve Refüj Direkleri",
    "Irak Tip Direkler",
    "Park ve Bahçe Direkleri",
    "Alüminyum Profil Direkler",
    "Bolard ve Aydınlatmalı Bank",
]
HOME_FAMILIES = ["Dekoratif Tasarım Direkler", "Tedaş Tip Onaylı Direkler", "Yol ve Refüj Direkleri", "Park ve Bahçe Direkleri"]

# Country -> site language. Countries not listed fall back to English and show as "pending".
COUNTRY_LANG = {
    "TR": "tr",
    "SA": "ar", "AE": "ar", "QA": "ar", "KW": "ar", "BH": "ar", "OM": "ar", "YE": "ar", "IQ": "ar", "JO": "ar",
    "LB": "ar", "SY": "ar", "EG": "ar", "LY": "ar", "DZ": "ar", "MA": "ar", "TN": "ar", "SD": "ar", "PS": "ar",
    "FR": "fr", "BE": "fr", "LU": "fr", "MC": "fr", "SN": "fr", "CI": "fr", "CM": "fr", "MG": "fr", "ML": "fr",
    "BF": "fr", "NE": "fr", "TD": "fr", "GN": "fr", "CD": "fr", "CG": "fr", "HT": "fr", "GA": "fr", "BJ": "fr",
    "TG": "fr", "RW": "fr", "BI": "fr", "DJ": "fr", "KM": "fr", "CF": "fr",
    "DE": "de", "AT": "de", "LI": "de", "CH": "de",
    "RU": "ru", "BY": "ru", "KZ": "ru", "KG": "ru",
    "GB": "en", "US": "en", "IE": "en", "CA": "en", "AU": "en", "NZ": "en", "IN": "en", "PK": "en", "NG": "en",
    "GH": "en", "KE": "en", "UG": "en", "TZ": "en", "ZA": "en", "ZM": "en", "ZW": "en", "MW": "en", "SL": "en",
    "LR": "en", "GM": "en", "SG": "en", "MY": "en", "PH": "en", "HK": "en", "JM": "en", "TT": "en", "BS": "en",
    "BB": "en", "BZ": "en", "GY": "en", "MT": "en", "CY": "en", "NA": "en", "BW": "en", "LS": "en", "SZ": "en",
}
SKIP_ISO = {"AQ"}  # Antarctica is left out of the map

MISSING: list[str] = []


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


COMMON = load(CONTENT / "common.json")
CONTENTS = {lang: load(CONTENT / f"{lang}.json") for lang in LANGS}
PRODUCTS_LIVE = load(DATA / "products.json")          # tr, en, fr, ar (from the live site)
PRODUCT_I18N = load(CONTENT / "product_i18n.json")    # de, ru (translated here)
CERT_META = {c["id"]: c for c in COMMON["certificates"]}
ASSET_MAP = load(DATA / "assets.json")          # written by scripts/fetch_assets.py
PHOTOS: dict[str, str] = ASSET_MAP["products"]  # product code -> assets/img/products/<code>.webp
CERT_DOCS: dict[str, str] = ASSET_MAP["certificates"]  # certificate id -> assets/docs/<file>.pdf
MEDIA = load(DATA / "media.json")               # written by scripts/fetch_media.py
CUT: dict[str, str] = MEDIA["cut"]              # transparent product renders
SCENE: dict[str, str] = MEDIA["scene"]          # product-in-street photos (640 px)
SCENE_XL: dict[str, str] = MEDIA["scene_xl"]    # the same scenes at ~1600 px, for large placements
# Municipality logos, in the order of the references list: the full-colour originals from the
# municipalities' own sites (data/ref_logos.json), else the monochrome copies from decoiz.com.tr.
REF_LOGOS: list[str] = (load(DATA / "ref_logos.json")["logos"] if (DATA / "ref_logos.json").exists()
                        else MEDIA["refs"])
HERO_CODE = "DCZ-23640"                         # the boulevard scene on the home page and entry page
BAND_CODE = "DCZ-23430"                         # the scene behind the closing band
FAMILY_REP = {
    "Dekoratif Tasarım Direkler": "DCZ-261128",
    "Tedaş Tip Onaylı Direkler": "DCZ-22180",
    "Yol ve Refüj Direkleri": "DCZ-23540",
    "Park ve Bahçe Direkleri": "DCZ-23311",
}
CUT_BBOX: dict = load(DATA / "cut_bbox.json")   # visible box of each render, for exact cropping
HERO_SLIDES = ["DCZ-23640", "DCZ-23270", "DCZ-23812", "DCZ-22390", "DCZ-23540"]  # home slider scenes
# Lamp heads in each slider photo, in image pixels: (x, y, size), one list per pole from the
# nearest to the farthest. The heads of one pole light together, then the next pole, and so on.
HERO_LAMPS: dict[str, dict] = {
    "DCZ-23640": {"size": (1536, 1024), "poles": [
        [(590, 50, 1), (1218, 58, 1)], [(438, 387, .55), (694, 389, .55)], [(393, 487, .4), (520, 488, .4)],
        [(373, 531, .3)], [(355, 557, .24)], [(343, 576, .2)],
        [(333, 590, .16), (325, 601, .14), (318, 611, .12), (312, 620, .1)]]},
    "DCZ-23270": {"size": (1492, 1054), "poles": [
        [(902, 95, 1), (428, 368, .9)], [(827, 437, .45), (657, 537, .4)], [(808, 538, .36)], [(803, 590, .26)],
        [(797, 618, .2)], [(792, 640, .15), (787, 656, .12)]]},
    "DCZ-23812": {"size": (1536, 1024), "poles": [
        [(857, 48, 1), (443, 258, .75)], [(905, 316, .5), (705, 421, .42)], [(947, 430, .38)],
        [(835, 487, .3), (1002, 494, .28)], [(930, 528, .22), (1030, 532, .22)], [(1008, 553, .16), (1045, 535, .16)]]},
    "DCZ-22390": {"size": (1491, 1055), "poles": [
        [(530, 157, .8)], [(873, 103, .8)], [(657, 283, .6)], [(925, 250, .65)],
        [(558, 633, .18), (610, 632, .18)], [(703, 670, .14), (810, 687, .12)]]},
    "DCZ-23540": {"size": (1600, 893), "poles": [
        [(793, 64, 1), (1110, 64, 1)], [(683, 236, .55), (830, 236, .55)], [(643, 303, .4), (733, 303, .4)],
        [(785, 344, .3), (823, 344, .28)], [(843, 353, .24), (877, 353, .22)], [(897, 358, .18), (920, 358, .16)],
        [(944, 365, .14), (976, 368, .12), (996, 373, .1)]]},
}
# Elevation drawing on the home page: one pole of each family, drawn at its real height.
ELEV_POLES = [
    ("Dekoratif Tasarım Direkler", "DCZ-23270"),
    ("Tedaş Tip Onaylı Direkler", "DCZ-006"),
    ("Yol ve Refüj Direkleri", "DCZ-23900"),
    ("Park ve Bahçe Direkleri", "DCZ-B2393"),
]
LINE_CODE = "DCZ-261128"                        # the pole that is "built" in the production line
ELEV_MAX_M = 13.0                               # height of the elevation drawing, in metres
ANKARA = (32.86, 39.93)                         # Kahramankazan / Ankara (lon, lat)
KVKK = {lang: load(CONTENT / "kvkk" / f"{lang}.json") for lang in ("tr", "en", "fr", "ar")}
BLOG = load(DATA / "blog.json")["articles"]     # slug -> article in every language it exists in
EXPORT = COMMON["countries"]                   # export countries: slug, region, names per language
EXPORT_SLUG = {iso: v["slug"] for iso, v in EXPORT.items()}
# Canonical domain for canonical, hreflang, sitemap and structured data. Set DECOIZ_SITE_URL
# to the address the site will really be published on.
SITE_URL = os.environ.get("DECOIZ_SITE_URL", "https://www.decoiz.com.tr").rstrip("/")
# GitHub Pages serves a project site under /<repository>/. DECOIZ_BASE_PATH (for example
# "/decoiz-demo") is put in front of every root-relative link when a page is written. Leave it
# empty for a site at the root of its domain.
_base = os.environ.get("DECOIZ_BASE_PATH", "").strip("/")
BASE_PATH = f"/{_base}" if _base else ""
# DECOIZ_DEMO=1 marks the build as the proposal demo: search engines are kept out (noindex,
# robots.txt) and the footer says that this is a design proposal, not the company's own site.
DEMO = os.environ.get("DECOIZ_DEMO", "").lower() not in ("", "0", "false", "no")
TR_CODES = sorted(PRODUCTS_LIVE["tr"])
# Product-family pages (/<lang>/products/<slug>/): the same four groups as the category pages of the
# live decoiz.com.tr, so each old category address has a page with the same products to move to.
CATEGORIES: list[dict] = COMMON["categories"]
CATEGORY_OF_FAMILY = {fam: cat for cat in CATEGORIES for fam in cat["families"]}


def e(value) -> str:
    return html.escape(str(value), quote=True)


def href(lang: str, slug: str = "") -> str:
    return f"/{lang}/{slug}/" if slug else f"/{lang}/"


def product_slug(code: str) -> str:
    return f"products/{code.lower()}"


def product(lang: str, code: str) -> dict:
    """Name and spec rows for one product in one language (same spec order everywhere)."""
    tr = PRODUCTS_LIVE["tr"][code]
    if lang in PRODUCTS_LIVE:
        src = PRODUCTS_LIVE[lang].get(code)
        if src is None:
            MISSING.append(f"{lang}:{code} product missing")
            src = tr
        return {"code": code, "name": src["name"], "specs": [tuple(s) for s in src["specs"]], "tr": tr}
    dic = PRODUCT_I18N[lang]
    name = dic["names"].get(code)
    if name is None:
        MISSING.append(f"{lang}:{code} name")
        name = tr["name"]
    specs = []
    for label, value in tr["specs"]:
        if label not in dic["labels"]:
            MISSING.append(f"{lang}: label '{label}'")
        if value not in dic["values"]:
            MISSING.append(f"{lang}: value '{value}' ({code})")
        specs.append((dic["labels"].get(label, label), dic["values"].get(value, value)))
    return {"code": code, "name": name, "specs": specs, "tr": tr}


def height_of(p: dict) -> str:
    """Value of the 'Boy' (height) row, taken by position from the Turkish record."""
    for idx, (label, _) in enumerate(p["tr"]["specs"]):
        if label == "Boy":
            return p["specs"][idx][1]
    return ""


def metres(code: str) -> tuple[float, float]:
    """(lowest, highest) height in metres from the Turkish 'Boy' value, e.g. '6-10 Metre' -> (6, 10)."""
    nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", height_of(product("tr", code)))]
    if not nums:
        return (0.0, 0.0)
    return (min(nums), max(nums))


def cut_crop(code: str, cls: str = "crop", alt: str = "", lazy: bool = True) -> str:
    """The transparent render cropped to the pole itself, so its height can be drawn to scale.
    The box keeps the visible part's aspect ratio; the image is placed inside it in percentages."""
    src = CUT.get(code)
    box = CUT_BBOX.get(code.lower())
    if not src or not box:
        return ""
    w, h, x0, y0, x1, y1 = box
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    style = (f"width:{w / bw * 100:.3f}%;inset-inline-start:auto;left:{-x0 / bw * 100:.3f}%;"
             f"top:{-y0 / bh * 100:.3f}%")
    loading = ' loading="lazy"' if lazy else ""
    return (f'<span class="{cls}" style="aspect-ratio:{bw}/{bh}">'
            f'<img src="/{src}" alt="{e(alt)}"{loading} style="{style}"></span>')


def family_of(lang: str, code: str) -> str:
    return PRODUCTS_LIVE["tr"][code]["family"]


def family_info(lang: str, fam_tr: str) -> dict:
    return CONTENTS[lang]["families"][fam_tr]


def category_slug(cat: dict) -> str:
    return "products/" + cat["slug"]


def category_codes(cat: dict) -> list[str]:
    """The products of a category, family by family in the category's order."""
    return [code for fam in cat["families"] for code in TR_CODES if PRODUCTS_LIVE["tr"][code]["family"] == fam]


def family_href(lang: str, fam_tr: str) -> str:
    """The category page that holds a family, else the product list filtered to it."""
    cat = CATEGORY_OF_FAMILY.get(fam_tr)
    if cat:
        return href(lang, category_slug(cat))
    return f'{href(lang, "products")}?family={family_info(lang, fam_tr)["id"]}'


def category_facts(lang: str, cat: dict) -> list[str]:
    """['46 model', '3–12 m boy']: number of models and the height range of the poles in metres
    (bollards and benches, measured in millimetres, are left out of the range)."""
    ui = CONTENTS[lang]["categories"]["ui"]
    codes = category_codes(cat)
    spans = [metres(x) for x in codes
             if "Metre" in height_of(product("tr", x)) and family_of(lang, x) != "Bolard ve Aydınlatmalı Bank"]
    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
    return [ui["count"].replace("{n}", str(len(codes))),
            ui["height"].replace("{lo}", f"{lo:g}").replace("{hi}", f"{hi:g}")]


def category_desc(lang: str, cat: dict) -> str:
    ui = CONTENTS[lang]["categories"]["ui"]
    return CONTENTS[lang]["categories"][cat["key"]]["desc"].replace("{facts}", ui["sep"].join(category_facts(lang, cat)))


def lamp_pole(x: float, base: float, top: float, arms: int = 1, delay: float = 0.0, arm_len: float = 46) -> str:
    """One decorative lighting pole as inline SVG (viewBox coordinates)."""
    parts = [
        f'<g class="lp" style="--d:{delay:.2f}s">',
        f'<path class="shaft" d="M{x-4:.1f} {base:.1f} L{x-2.2:.1f} {top:.1f} L{x+2.2:.1f} {top:.1f} L{x+4:.1f} {base:.1f} Z"/>',
        f'<rect class="foot" x="{x-9:.1f}" y="{base-6:.1f}" width="18" height="6" rx="2"/>',
    ]
    heads = [(x, top - 6)]
    sides = [1] if arms == 1 else [-1, 1]
    for s in sides:
        ay = top + 16
        ex = x + s * arm_len
        parts.append(f'<path class="arm" d="M{x:.1f} {ay:.1f} L{ex:.1f} {ay:.1f}"/>')
        heads.append((ex, ay - 6))
    for hx, hy in heads:
        parts.append(f'<circle class="glow" cx="{hx:.1f}" cy="{hy:.1f}" r="15"/>')
        parts.append(f'<ellipse class="bulb" cx="{hx:.1f}" cy="{hy:.1f}" rx="6.5" ry="3.8"/>')
    parts.append("</g>")
    return "".join(parts)


def lamp_row(width: int, height: int, xs, tops, arms_list, delays, base: float, arm_len: float, label: str) -> str:
    poles = "".join(lamp_pole(x, base, t, a, d, arm_len) for x, t, a, d in zip(xs, tops, arms_list, delays))
    ground = f'<path class="ground" d="M0 {base:.1f} H{width}"/>'
    return (
        f'<svg class="lamps-svg" viewBox="0 0 {width} {height}" role="img" aria-label="{e(label)}">'
        f"{ground}{poles}</svg>"
    )


def intro_svg() -> str:
    xs = [70, 170, 270, 370, 470, 570, 670]
    tops = [170, 140, 160, 128, 156, 142, 170]
    arms = [1, 2, 1, 2, 1, 2, 1]
    delays = [0.25 + i * 0.22 for i in range(7)]
    return lamp_row(740, 320, xs, tops, arms, delays, base=300, arm_len=40, label="")


def hero_svg() -> str:
    xs = [70, 190, 320, 450, 570]
    tops = [150, 118, 132, 110, 146]
    arms = [2, 1, 2, 1, 2]
    delays = [0.9, 1.05, 1.2, 1.35, 1.5]
    return lamp_row(640, 420, xs, tops, arms, delays, base=400, arm_len=56, label="")


def product_svg(name_en: str) -> str:
    low = name_en.lower()
    arms = 2 if ("double" in low or "twin" in low or "median" in low) else 1
    body = lamp_row(300, 360, [150], [70], [arms], [0.2], base=332, arm_len=62, label="")
    return body


def night_scene(good: bool) -> str:
    """Two small scenes: light pointed down (good) or spilling to the sky (bad)."""
    if good:
        beams = '<path class="beam good" d="M60 40 L20 150 L100 150 Z"/>'
    else:
        beams = '<path class="beam bad" d="M60 40 L-10 10 L-10 -10 L130 -10 L130 10 Z"/>'
    return (
        f'<svg class="scene" viewBox="0 0 160 160" aria-hidden="true">{beams}'
        '<circle class="bulb" cx="60" cy="40" r="6"/><path class="ground" d="M0 150 H160"/></svg>'
    )


# The Decoiz logo and favicon, copied from the live site (assets/brand/).
LOGO_SVG = '<img class="logo" src="/assets/brand/decoiz-logo.svg" width="146" height="42" alt="DECOİZ">'
ICON_HREF = "/assets/brand/favicon.svg"


def _star(cx: float, cy: float, r: float, rot: float = -90.0) -> str:
    pts = []
    for i in range(10):
        ang = math.radians(rot + i * 36)
        rad = r if i % 2 == 0 else r * 0.382
        pts.append(f"{cx + rad * math.cos(ang):.2f},{cy + rad * math.sin(ang):.2f}")
    return " ".join(pts)


def _stripes(colors: list[str], vertical: bool) -> str:
    n = len(colors)
    if vertical:
        parts = "".join(f'<rect x="{i * 30 / n:.2f}" width="{30 / n + 0.05:.2f}" height="20" fill="{c}"/>' for i, c in enumerate(colors))
    else:
        parts = "".join(f'<rect y="{i * 20 / n:.2f}" width="30" height="{20 / n + 0.05:.2f}" fill="{c}"/>' for i, c in enumerate(colors))
    return f'<svg class="flag" viewBox="0 0 30 20" preserveAspectRatio="none" aria-hidden="true">{parts}</svg>'


# One flag per site language (English: United Kingdom, Arabic: Saudi Arabia).
FLAGS = {
    "tr": ('<svg class="flag" viewBox="0 0 30 20" preserveAspectRatio="none" aria-hidden="true">'
           '<rect width="30" height="20" fill="#e30a17"/><circle cx="11" cy="10" r="5" fill="#fff"/>'
           '<circle cx="12.3" cy="10" r="4" fill="#e30a17"/>'
           f'<polygon points="{_star(17.3, 10, 2.2, 180)}" fill="#fff"/></svg>'),
    "en": ('<svg class="flag" viewBox="0 0 60 30" preserveAspectRatio="none" aria-hidden="true">'
           '<rect width="60" height="30" fill="#012169"/>'
           '<path d="M0 0L60 30M60 0L0 30" stroke="#fff" stroke-width="6"/>'
           '<path d="M0 0L60 30M60 0L0 30" stroke="#c8102e" stroke-width="2.4"/>'
           '<path d="M30 0V30M0 15H60" stroke="#fff" stroke-width="10"/>'
           '<path d="M30 0V30M0 15H60" stroke="#c8102e" stroke-width="6"/></svg>'),
    "ar": ('<svg class="flag" viewBox="0 0 30 20" preserveAspectRatio="none" aria-hidden="true">'
           '<rect width="30" height="20" fill="#006c35"/>'
           '<rect x="8" y="6.4" width="14" height="2.6" rx="1" fill="#fff"/>'
           '<rect x="9" y="12" width="12" height="1.2" fill="#fff"/></svg>'),
    "fr": _stripes(["#0055a4", "#ffffff", "#ef4135"], vertical=True),
    "de": _stripes(["#000000", "#dd0000", "#ffce00"], vertical=False),
    "ru": _stripes(["#ffffff", "#0039a6", "#d52b1e"], vertical=False),
}


# Flags are written as files (assets/flags/<lang>.svg) and used as <img>, so the page markup is the
# same in every language and the files are cached once.
FLAG_SVG = FLAGS
FLAGS = {l: f'<img class="flag" src="/assets/flags/{l}.svg" alt="" width="22" height="15">' for l in FLAG_SVG}


def sec_head(num: str, eyebrow: str, title: str, lead: str = "") -> str:
    lead_html = f'<p class="sec-lead">{e(lead)}</p>' if lead else ""
    return (f'<header class="sec-head"><p class="sec-num"><b>{e(num)}</b>{e(eyebrow)}</p>'
            f'<h2>{e(title)}</h2>{lead_html}</header>')


def intro(lang: str, i18n: bool = False) -> str:
    text = CONTENTS[lang]["pages"]["entry"]["intro"]
    attr = ' data-i18n="entry.intro"' if i18n else ""
    return (f'<div class="intro" data-intro aria-hidden="true"><div class="intro-inner">'
            f'{LOGO_SVG}<span class="intro-bar"></span><p{attr}>{e(text)}</p></div></div>')


def build_header(lang: str, slug: str) -> str:
    c = CONTENTS[lang]
    nav = c["ui"]["nav"]
    corporate = [("about", nav["about"]), ("vision", nav["vision"]), ("production", nav["production"]),
                 ("certificates", nav["certificates"]), ("sustainability", nav["sustainability"]), ("careers", nav["careers"])]
    dd_links = "".join(f'<a href="{href(lang, s)}">{e(label)}</a>' for s, label in corporate)
    lang_items = []
    for other in LANGS:
        current = ' aria-current="page"' if other == lang else ""
        lang_items.append(
            f'<li><a href="{href(other, slug)}" lang="{other}" hreflang="{other}"{current}>'
            f'{FLAGS[other]}<span>{e(CONTENTS[other]["name"])}</span></a></li>'
        )
    lang_links = "".join(lang_items)
    return f'''<header class="site-header" data-header>
  <div class="hdr">
    <a class="brand" href="{href(lang)}" aria-label="Decoiz">{LOGO_SVG}<span>decoiz</span></a>
    <nav id="site-nav" class="nav" aria-label="{e(nav["menu"])}">
      <a href="{href(lang, "products")}">{e(nav["products"])}</a>
      <details class="dd"><summary>{e(nav["corporate"])}</summary><div class="dd-menu">{dd_links}</div></details>
      <a href="{href(lang, "references")}">{e(nav["references"])}</a>
      <a href="{href(lang, "blog")}">{e(nav["blog"])}</a>
      <a href="{href(lang, "contact")}">{e(nav["contact"])}</a>
    </nav>
    <div class="hdr-tools">
      <details class="lang">
        <summary>{FLAGS[lang]}<span class="lang-word">{e(nav["language"])}</span></summary>
        <div class="lang-menu"><p class="lang-head">{e(nav["language"])}</p><ul>{lang_links}</ul></div>
      </details>
      <a class="hdr-cta" href="{href(lang, "quote")}">{e(nav["quote"])}<span class="count" data-quote-count>0</span></a>
      <button class="burger" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="{e(nav["menu"])}" data-menu><span></span><span></span></button>
    </div>
  </div>
</header>'''


WA_NUMBER = "905324894421"   # the WhatsApp line in the contact list (+90 532 489 44 21)
# WhatsApp mark drawn for this site: a speech bubble with a handset.
WA_SVG = ('<svg viewBox="0 0 32 32" aria-hidden="true" focusable="false">'
          '<path d="M16 3.6A12.4 12.4 0 0 0 5.3 22.3L3.7 28.3l6.2-1.6A12.4 12.4 0 1 0 16 3.6z" fill="none" '
          'stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/>'
          '<path d="M11.7 9.7c.4-.4 1-.4 1.3.1l1.3 2.2c.3.5.2 1-.2 1.4l-.8.8c.8 1.7 2.2 3.1 3.9 3.9l.8-.8c.4-.4 1-.5 '
          '1.4-.2l2.2 1.3c.5.3.5.9.1 1.3l-1 1c-.9.9-2.3 1.1-3.4.5-2.9-1.5-5.2-3.8-6.7-6.7-.6-1.1-.4-2.5.5-3.4z" '
          'fill="currentColor"/></svg>')


def wa_url(text: str) -> str:
    return f"https://wa.me/{WA_NUMBER}?text={quote(text)}"


def contact_link(lang: str, value: str) -> tuple[str, str, str]:
    """(href, kind, extra attributes) for one contact line: e-mail, WhatsApp or telephone."""
    digits = re.sub(r"\D", "", value)
    if "@" in value:
        return f"mailto:{value}", "mail", ""
    if digits == WA_NUMBER:
        return wa_url(CONTENTS[lang]["ui"]["wa"]["msg"]), "wa", ' target="_blank" rel="noopener"'
    return f"tel:+{digits}", "call", ""


def wa_lamp(lang: str) -> str:
    """The WhatsApp lamp that hangs in the corner of every page and swings as the page scrolls.
    site.js fills in the message: the product on a product page, the quote list when it has items."""
    ui = CONTENTS[lang]["ui"]
    w = ui["wa"]
    data = " ".join(f'data-{k.replace("_", "-")}="{e(v)}"' for k, v in w.items())
    return (f'<a class="wa-lamp" href="{e(wa_url(w["msg"]))}" target="_blank" rel="noopener" data-wa {data} '
            f'aria-label="{e(ui["cta"]["whatsapp"])}">'
            '<span class="wa-cord" aria-hidden="true"></span>'
            f'<span class="wa-bulb">{WA_SVG}<b class="wa-count" data-wa-count hidden>0</b></span>'
            f'<span class="wa-text"><b>{e(ui["cta"]["whatsapp"])}</b><small data-wa-hint>{e(w["hint"])}</small></span></a>')


def build_footer(lang: str) -> str:
    c = CONTENTS[lang]
    ui, pages = c["ui"], c["pages"]
    f = ui["footer"]
    contact = pages["contact"]
    lines = ""
    for x in contact["lines"][:4]:
        link, _, extra = contact_link(lang, x["v"])
        lines += f'<li><span>{e(x["l"])}</span><a href="{e(link)}"{extra} dir="ltr">{e(x["v"])}</a></li>'
    quick = [("products", ui["nav"]["products"]), ("about", ui["nav"]["about"]), ("certificates", ui["nav"]["certificates"]),
             ("references", ui["nav"]["references"]), ("blog", ui["nav"]["blog"]), ("contact", ui["nav"]["contact"])]
    quick_links = "".join(f'<li><a href="{href(lang, s)}">{e(label)}</a></li>' for s, label in quick)
    return f'''<footer class="site-footer">
  <div class="container foot-grid">
    <div>
      <a class="brand" href="{href(lang)}" aria-label="Decoiz">{LOGO_SVG}<span>decoiz</span></a>
      <p class="muted">{e(contact["address"])}</p>
    </div>
    <div>
      <h4>{e(f["quick"])}</h4>
      <ul class="plain">{quick_links}</ul>
    </div>
    <div>
      <h4>{e(f["contact_label"])}</h4>
      <ul class="plain">{lines}</ul>
    </div>
  </div>
  <div class="container foot-mark"><img src="/assets/brand/decoiz-logo.svg" alt="" loading="lazy"></div>
  <div class="container foot-rights"><span>{e(f["rights"])}</span><a href="{href(lang, "kvkk")}">KVKK</a></div>
  {demo_note(f["demo"])}
</footer>'''


def demo_note(text: str, i18n: str = "") -> str:
    """One line under the footer of the proposal demo, saying that it is not the company's site."""
    if not DEMO:
        return ""
    attr = f' data-i18n="{i18n}"' if i18n else ""
    return f'<div class="container foot-demo"><p class="mono"{attr}>{e(text)}</p></div>'


def head_extra() -> str:
    """The demo is kept out of search engines; the real site is indexed."""
    return '<meta name="robots" content="noindex, nofollow">\n' if DEMO else ""


def render_page(lang: str, slug: str, title: str, desc: str, body: str, jsonld: str = "") -> str:
    c = CONTENTS[lang]
    if c["dir"] == "rtl":
        body = body.replace("→", "←")  # arrows point in the reading direction
    return f'''<!DOCTYPE html>
<html lang="{lang}" dir="{c["dir"]}" data-base="{BASE_PATH}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{head_extra()}<link rel="icon" href="{ICON_HREF}">
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-800.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-ext-800.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-ext-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/archivo-latin-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/archivo-latin-ext-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css">
{seo_head(lang, slug, title, desc, jsonld)}
</head>
<body data-lang="{lang}" data-page="{e(slug)}">
<a class="skip" href="#main">{e(c["ui"]["skip"])}</a>
{intro(lang)}
{build_header(lang, slug)}
<main id="main">
{body}
</main>
{build_footer(lang)}
{wa_lamp(lang)}
<script src="/assets/site.js" defer></script>
</body>
</html>
'''


def hero(eyebrow: str, title: str, lead: str, extra: str = "", variant: str = "") -> str:
    """Inner page head: the drawing sheet (cream paper, hairline grid). variant "long" = smaller title."""
    cls = f"page-head {variant}".strip()
    return f'''<section class="{cls}">
  <div class="container">
    <p class="sec-num"><b>§</b>{e(eyebrow)}</p>
    <h1>{e(title)}</h1>
    <p class="page-lead">{e(lead)}</p>{extra}
  </div>
</section>'''


def cta_band(lang: str) -> str:
    c = CONTENTS[lang]
    home = c["home"]
    img = SCENE_XL.get(BAND_CODE) or next(iter(SCENE_XL.values()), "")
    img_html = f'<img class="band-img" src="/{img}" alt="" loading="lazy">' if img else ""
    return f'''<section class="cta-band">
  {img_html}
  <div class="container cta-grid">
    <div>
      <p class="sec-num"><b>→</b>{e(c["ui"]["nav"]["quote"])}</p>
      <h2>{e(home["cta_title"])}</h2>
      <p class="lead">{e(home["cta_text"])}</p>
    </div>
    <div class="cta-actions">
      <a class="btn" href="{href(lang, "quote")}">{e(c["ui"]["cta"]["quote"])}</a>
      <a class="btn btn-ghost" href="{href(lang, "contact")}">{e(c["ui"]["cta"]["contact"])}</a>
    </div>
  </div>
</section>'''


def product_card(lang: str, code: str) -> str:
    p = product(lang, code)
    fam = family_info(lang, family_of(lang, code))
    img = CUT.get(code) or PHOTOS.get(code)
    height = height_of(p)
    fig = f'<img class="sc-img" src="/{img}" alt="" loading="lazy">' if img else ""
    dim = f'<span class="sc-dim" aria-hidden="true"><i></i><b>{e(height)}</b></span>' if height else ""
    return f'''<a class="sheet-card" href="{href(lang, product_slug(code))}" data-family="{fam["id"]}">
  <span class="sc-code"><b>{e(code)}</b><span>{e(fam["label"])}</span></span>
  <span class="sc-fig">{fig}{dim}</span>
  <h3 class="sc-name">{e(p["name"])}</h3>
</a>'''


PERSON_SVG = ('<svg viewBox="0 0 30 100" aria-hidden="true" focusable="false"><circle cx="15" cy="8" r="6.5"/>'
              '<path d="M8 18Q15 15 22 18L25 50 21.5 51 19.5 31V97H16L15.5 58H14.5L14 97H10.5V31L8.5 51 5 50Z"/></svg>')

# RAL colours named in the production text, with screen approximations.
RAL = (("9006", "#a5a8a6"), ("7016", "#383e42"), ("1003", "#f9a800"), ("9005", "#0a0a0a"))


def ref_logo(name: str, logo: str) -> str:
    """One reference tile: dark like a street at night until its lamp comes on (hover, or in
    turn as the grid scrolls into view on touch screens; see site.js), then the logo in colour."""
    img = f'<img src="/{logo}" alt="" loading="lazy">' if logo else ""
    return f'<li><i class="ref-lamp" aria-hidden="true"></i>{img}<span>{e(name)}</span></li>'


def legend(ui: dict) -> str:
    return (f'<ul class="legend"><li><i class="sw ex"></i>{e(ui["legend_export"])}</li>'
            f'<li><i class="sw full"></i>{e(ui["legend_full"])}</li>'
            f'<li><i class="sw pend"></i>{e(ui["legend_pending"])}</li></ul>')


def globe_canvas(ui: dict, mode: str) -> str:
    """Night globe made of light points (drawn by site.js from assets/globe.json)."""
    return (f'<div class="globe-wrap" data-globe data-mode="{mode}" data-label-full="{e(ui["legend_full"])}" '
            f'data-label-pending="{e(ui["legend_pending"])}" data-label-export="{e(ui["legend_export"])}">'
            f'<canvas class="globe" role="img" aria-label="{e(ui["title"])}"></canvas>'
            '<p class="globe-tip mono" data-globe-tip hidden></p></div>')


def hero_slider(lang: str) -> str:
    """Full-screen night scenes that change like street lights coming on, one product after another."""
    c = CONTENTS[lang]
    h, ui = c["home"], c["ui"]
    stats = "".join(f'<div class="stat"><span>{e(s["l"])}</span><strong>{e(s["v"])}</strong></div>' for s in h["stats"])
    slides, index = [], []
    codes = [x for x in HERO_SLIDES if x in SCENE_XL]
    for i, code in enumerate(codes):
        name = product(lang, code)["name"]
        on = " is-active" if i == 0 else ""
        load_attr = 'fetchpriority="high"' if i == 0 else 'loading="lazy" decoding="async"'
        spec = HERO_LAMPS.get(code, {"size": (3, 2), "poles": []})
        iw, ih = spec["size"]
        last = len(spec["poles"]) - 1
        lamps = "".join(
            f'<i class="lamp" style="--x:{x / iw * 100:.2f}%;--y:{y / ih * 100:.2f}%;--s:{s:g};'
            f'--d:{340 + k * 190}ms;--od:{(last - k) * 70}ms"></i>'
            for k, pole in enumerate(spec["poles"]) for x, y, s in pole)
        slides.append(f'<figure class="hero-slide{on}" data-slide><span class="hero-frame" style="--ar:{iw / ih:.4f}">'
                      f'<img class="hero-img" src="/{SCENE_XL[code]}" alt="{e(name)}" width="{iw}" height="{ih}" {load_attr}>'
                      f'<span class="hero-lamps" aria-hidden="true">{lamps}</span></span></figure>')
        index.append(f'<li class="hi-item{on}" data-go="{i}"><button type="button" class="hi-btn" aria-label="{e(name)}">'
                     f'<span class="mono">{i + 1:02d}</span><b>{e(code)}</b><i class="hi-bar"><i></i></i></button>'
                     f'<a class="hi-link" href="{href(lang, product_slug(code))}">{e(name)} →</a></li>')
    return f'''
<section class="hero-night hero-slider" data-hero data-slider>
  <div class="hero-slides">{"".join(slides)}</div>
  <div class="hero-shade" aria-hidden="true"></div>
  <div class="container hero-content">
    <p class="hero-coord mono">{e(h["eyebrow"])} · 40.20° N 32.68° E</p>
    <h1 class="hero-title">{e(h["title"])}</h1>
    <p class="hero-lead">{e(h["lead"])}</p>
    <div class="hero-actions">
      <a class="btn" href="{href(lang, "quote")}">{e(ui["cta"]["quote"])}</a>
      <a class="btn btn-ghost" href="{href(lang, "products")}">{e(ui["cta"]["products"])} →</a>
    </div>
  </div>
  <div class="hero-index">
    <ol>{"".join(index)}</ol>
    <button type="button" class="hi-light" data-light data-label-off="{e(ui["slider"]["lights_off"])}" data-label-on="{e(ui["slider"]["lights_on"])}">
      <svg class="hl-icon" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><path class="hl-beam" d="M19.5 9.5h7l4 13h-15z"/><path class="hl-pole" d="M7 31V7.5Q7 4 10.5 4H19"/><rect class="hl-head" x="18" y="6.4" width="10" height="3.4" rx="1.2"/><path class="hl-base" d="M4 31h6"/></svg>
      <span class="hl-text">{e(ui["slider"]["lights_off"])}</span>
    </button>
  </div>
  <div class="container hero-stats">{stats}</div>
</section>'''


def elevation(lang: str, head: str = "") -> str:
    """One pole of each family drawn at its real height next to a person, like an elevation sheet.
    `head` (the section heading) goes inside the block that stays on screen on phones."""
    c = CONTENTS[lang]
    h, ui = c["home"], c["ui"]
    counts: dict[str, int] = {}
    for code in TR_CODES:
        counts[family_of(lang, code)] = counts.get(family_of(lang, code), 0) + 1
    rows, poles, now = [], [], []
    for i, (fam_tr, code) in enumerate(ELEV_POLES):
        f = family_info(lang, fam_tr)
        lo, hi = metres(code)
        link = family_href(lang, fam_tr)
        rows.append(
            f'<li><a class="elev-row" href="{link}" data-elev-key="{i}"><span class="elev-no mono">{i + 1:02d}</span>'
            f'<span class="elev-name">{e(f["label"])}</span><span class="elev-text">{e(f["text"])}</span>'
            f'<span class="elev-count mono">{counts.get(fam_tr, 0)} {e(ui["product"]["count"])} →</span></a></li>')
        poles.append(
            f'<a class="elev-pole" href="{link}" data-elev-key="{i}" style="--h:{hi:g};--lo:{lo / hi:.3f}" '
            f'aria-label="{e(f["label"])}" tabindex="-1">'
            f'<span class="elev-fig">{cut_crop(code)}<i class="elev-glow"></i></span>'
            f'<span class="elev-dim"><b>{e(height_of(product(lang, code)))}</b></span>'
            f'<span class="elev-tag mono">{i + 1:02d} · {e(code)}</span></a>')
        now.append(f'<span class="elev-now-item" data-now="{i}"><b>{e(height_of(product(lang, code)))}</b></span>')
        if i == len(ELEV_POLES) - 1:
            poles.append(f'<span class="elev-person" style="--h:1.75">{PERSON_SVG}<b class="mono">{e(h["elev_person"])}</b></span>')
    ticks = "".join(f'<span class="elev-tick" style="--m:{m}">{"<b>" + str(m) + "</b>" if m % 2 == 0 else ""}</span>'
                    for m in range(0, int(ELEV_MAX_M)))
    pips = "".join(f'<i data-pip="{i}"></i>' for i in range(len(ELEV_POLES)))
    # On phones the sheet stays on screen while the page scrolls past it, and each stretch of
    # scrolling brings the next family's pole to the middle (see site.js).
    return f'''<div class="elev-track" data-elev-track style="--n:{len(ELEV_POLES)}"><div class="elev-stick">
  {head}
  <div class="elev" data-elev>
  <div class="elev-side">
    <ol class="elev-rows">{"".join(rows)}</ol>
    <p class="elev-pips" aria-hidden="true">{pips}</p>
  </div>
  <div class="elev-sheet">
    <p class="elev-label mono"><span>{e(h["elev_label"])}</span><span class="elev-hint">{e(h["elev_hint"])}</span></p>
    <p class="elev-now" aria-hidden="true">{"".join(now)}</p>
    <div class="elev-draw" style="--max:{ELEV_MAX_M:g}">
      <div class="elev-ruler" aria-hidden="true">{ticks}<span class="elev-unit mono">{e(h["elev_unit"])}</span></div>
      <div class="elev-poles">{"".join(poles)}</div>
      <i class="elev-ground" aria-hidden="true"></i>
    </div>
  </div>
  </div>
</div></div>'''


def manifest(lang: str) -> str:
    """Export manifest: a globe of light points turns from Ankara to each export country as you scroll."""
    c = CONTENTS[lang]
    h, ui = c["home"], c["ui"]
    m = ui["map"]
    items = "".join(
        f'<li data-manifest-item="{iso}" data-region-name="{e(COMMON["regions"][EXPORT[iso]["region"]][lang])}">'
        f'<a href="{href(lang, "export/" + EXPORT_SLUG[iso])}">{e(export_name(lang, iso))}</a></li>'
        for iso in COMMON["export_codes"])
    total = len(COMMON["export_codes"])
    return f'''
<section class="manifest night" data-manifest>
  <div class="manifest-sticky">
    <div class="container manifest-grid">
      <div class="manifest-globe">
        {globe_canvas(m, "scroll")}
        <p class="map-status" data-map-status aria-live="polite">{e(m["hint"])}</p>
        <div class="map-note" data-map-note hidden>{e(m["pending_note"])} <a href="/en/">English</a></div>
        {legend(m)}
      </div>
      <aside class="manifest-side">
        <p class="sec-num"><b>03</b>{e(m["title"])}</p>
        <h2>{e(h["world_title"])}</h2>
        <div class="waybill">
          <p class="wb-count"><span data-count>00</span><span class="wb-of">/ {total}</span></p>
          <dl class="wb-rows">
            <div><dt>{e(m["from"])}</dt><dd>{e(m["from_place"])}</dd></div>
            <div><dt>{e(m["dest"])}</dt><dd data-dest>—</dd></div>
            <div><dt>{e(m["region"])}</dt><dd data-region>—</dd></div>
            <div><dt>{e(m["distance"])}</dt><dd><span data-km>—</span> {e(m["km"])}</dd></div>
          </dl>
        </div>
        <ol class="manifest-list">{items}</ol>
      </aside>
    </div>
  </div>
</section>'''


def pole_line(lang: str, num: str, title: str) -> str:
    """Production line: scrolling builds one pole from drawing to steel, zinc, paint and light."""
    c = CONTENTS[lang]
    p = c["pages"]["production"]
    steps = "".join(
        f'<li class="line-step" data-step="{i}"><span class="num">{i + 1:02d}</span>'
        f'<div><h3>{e(s["t"])}</h3><p>{e(s["x"])}</p></div></li>'
        for i, s in enumerate(p["steps"]))
    code = LINE_CODE
    pr = product(lang, code)
    w, hh, x0, y0, x1, y1 = CUT_BBOX[code.lower()]
    layers = "".join(cut_crop(code, f"crop {cls}") for cls in ("ls-draw", "ls-steel", "ls-zinc", "ls-paint"))
    sparks = "".join(f'<i class="ls-spark" style="--x:{x}%;--y:{y}%"></i>' for x, y in ((84, 95), (80, 62), (79, 33), (66, 8)))
    ral = "".join(f'<i style="--c:{hexv}"><b>RAL {n}</b></i>' for n, hexv in RAL)
    return f'''
<section class="line" data-line>
  <svg class="defs" width="0" height="0" aria-hidden="true" focusable="false"><filter id="f-outline" x="-5%" y="-5%" width="110%" height="110%" color-interpolation-filters="sRGB"><feMorphology in="SourceAlpha" operator="dilate" radius="1.3" result="d"/><feComposite in="d" in2="SourceAlpha" operator="out" result="o"/><feFlood flood-color="#0e0d0b"/><feComposite in2="o" operator="in"/></filter></svg>
  <div class="line-sticky">
    <div class="container line-grid">
      <div class="line-text">
        <p class="sec-num"><b>{e(num)}</b>{e(c["ui"]["nav"]["production"])}</p>
        <h2>{e(title)}</h2>
        <ol class="line-steps">{steps}</ol>
      </div>
      <figure class="line-stage" aria-hidden="true">
        <span class="ls-pole" style="aspect-ratio:{x1 - x0 + 1}/{y1 - y0 + 1}">{layers}<i class="ls-glow"></i>{sparks}
          <span class="ls-dim"><b>{e(height_of(pr))}</b></span></span>
        <span class="ls-ral">{ral}</span>
        <span class="ls-stamp"><b>✓</b><span>{e(p["steps"][-1]["t"])}</span><small>{e(code)}</small></span>
        <figcaption class="mono">{e(code)} · {e(pr["name"])}</figcaption>
      </figure>
    </div>
  </div>
</section>'''


def cert_plate(lang: str) -> str:
    """The certificates as a riveted manufacturer plate, like the one on every pole's service door."""
    c = CONTENTS[lang]
    p = c["pages"]["certificates"]
    cells = []
    for item in p["items"]:
        meta = CERT_META[item["id"]]
        cells.append(
            f'<li><a href="{href(lang, "certificates")}#{item["id"]}"><b>{e(meta["std"])}</b>'
            f'<span>{e(item["t"])}</span><small>{e(p["no_label"])} · {e(meta["no"] or "—")}</small>'
            f'<small>{e(p["valid_label"])} · {e(meta["valid"] or "—")}</small></a></li>')
    rivets = '<i class="rivet"></i>' * 4
    return f'''<div class="plate" data-plate>
  <div class="plate-face">
    <div class="plate-head"><img class="plate-logo" src="/assets/brand/decoiz-logo.svg" alt="DECOİZ" width="146" height="42" loading="lazy"><span class="mono">{e(c["home"]["plate_label"])}</span></div>
    <ul class="plate-grid">{"".join(cells)}</ul>
    <p class="plate-foot mono"><span>decoiz.com.tr</span><span>40.20° N 32.68° E</span></p>
  </div>
  {rivets}
</div>'''


def article_register(lang: str, limit: int | None = None, excerpt: bool = False) -> str:
    """Articles as a drawing register; pointing at a row shows a scene that follows the cursor."""
    slugs = sorted(BLOG, key=lambda s: BLOG[s]["dt"], reverse=True)
    if limit:
        slugs = slugs[:limit]
    scenes = sorted(SCENE)
    rows = []
    for i, slug in enumerate(slugs):
        img = SCENE[scenes[(i * 7 + 3) % len(scenes)]]
        ex = f'<span class="reg-ex">{e(article_excerpt(slug, lang))}</span>' if excerpt else ""
        rows.append(
            f'<li><a class="reg-row" href="{href(lang, "blog/" + slug)}" data-preview="/{img}">'
            f'<span class="reg-no mono">{i + 1:02d}</span><img class="reg-thumb" src="/{img}" alt="" loading="lazy">'
            f'<span class="reg-main"><span class="reg-kind mono">{e(article_text(slug, lang, "kind"))}</span>'
            f'<span class="reg-title">{e(article_text(slug, lang, "title"))}</span>{ex}</span>'
            f'<time class="reg-date mono" datetime="{BLOG[slug]["dt"]}">{e(article_text(slug, lang, "date"))}</time>'
            f'<span class="reg-go" aria-hidden="true">→</span></a></li>')
    return (f'<div class="register-wrap" data-register><ol class="register">{"".join(rows)}</ol>'
            '<figure class="reg-preview" aria-hidden="true"><img alt=""></figure></div>')


# ---------------------------------------------------------------- pages

def page_home(lang: str) -> str:
    c = CONTENTS[lang]
    h, ui = c["home"], c["ui"]
    nav = ui["nav"]
    featured = "".join(product_card(lang, code) for code in COMMON["featured_codes"])
    refs = []
    for name, logo in zip(c["pages"]["references"]["munis"], REF_LOGOS):
        refs.append(ref_logo(name, logo))
    return hero_slider(lang) + f'''
<section class="section paper elev-sec">
  <div class="container">
    {elevation(lang, sec_head("01", nav["products"], h["families_title"]))}
  </div>
</section>

<section class="section paper featured-sec">
  <div class="container">
    {sec_head("02", nav["products"], h["featured_title"])}
    <div class="strip">{featured}</div>
    <p class="cta-inline"><a class="btn" href="{href(lang, "products")}">{e(ui["cta"]["products"])}</a></p>
  </div>
</section>
{manifest(lang)}
{pole_line(lang, "04", h["process_title"])}

<section class="section night">
  <div class="container">
    {sec_head("05", nav["references"], h["refs_title"])}
    <ul class="ref-logos" data-ref-logos>{"".join(refs)}</ul>
  </div>
</section>

<section class="section paper plate-sec">
  <div class="container">
    {sec_head("06", nav["certificates"], h["certs_title"])}
    {cert_plate(lang)}
    <p class="cta-inline"><a class="btn btn-ghost" href="{href(lang, "certificates")}">{e(nav["certificates"])} →</a></p>
  </div>
</section>

<section class="section paper">
  <div class="container">
    {sec_head("07", nav["blog"], h["blog_title"])}
    {article_register(lang, limit=5)}
    <p class="cta-inline"><a class="btn btn-ghost" href="{href(lang, "blog")}">{e(nav["blog"])} →</a></p>
  </div>
</section>

{cta_band(lang)}
'''


def scene_band(lang: str, code: str) -> str:
    """Full-width night scene of one product, with its code and name."""
    img = SCENE_XL.get(code)
    if not img:
        return ""
    name = product(lang, code)["name"]
    return (f'<section class="scene-band"><img src="/{img}" alt="{e(name)}" loading="lazy">'
            f'<div class="container"><p class="mono">{e(code)} · {e(name)}</p></div></section>')


def row_items(items: list[tuple[str, str, str]]) -> str:
    """Numbered editorial rows: (title, body html, small tag)."""
    rows = []
    for i, (title, body, tag) in enumerate(items, 1):
        tag_html = f'<span class="tag">{e(tag)}</span>' if tag else ""
        rows.append(f'<li class="row-item"><span class="num">{i:02d}</span>'
                    f'<div><h3>{e(title)}</h3>{tag_html}</div><div class="row-body">{body}</div></li>')
    return f'<ol class="rows">{"".join(rows)}</ol>'


def page_about(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["about"]
    body_paras = "".join(f"<p>{e(x)}</p>" for x in p["about_body"])
    facts = "".join(f'<div class="fact"><strong>{e(x["v"])}</strong><span>{e(x["l"])}</span></div>' for x in p["facts"])
    groups = row_items([(g["t"], f"<p>{e(g['x'])}</p>", "") for g in p["groups"]])
    m = p["manager"]
    return hero(p["eyebrow"], p["title"], p["lead"]) + scene_band(lang, "DCZ-22390") + f'''
<section class="section light">
  <div class="container split">
    <div>
      <h2>{e(p["about_title"])}</h2>
      {body_paras}
      <figure class="manager"><span class="manager-mark">{e(m["name"][0])}</span><figcaption><strong>{e(m["name"])}</strong><span>{e(m["role"])}</span></figcaption></figure>
    </div>
    <div class="facts">{facts}</div>
  </div>
</section>
<section class="section night">
  <div class="container">
    {sec_head("02", p["eyebrow"], p["groups_title"], p["groups_lead"])}
    {groups}
  </div>
</section>
{cta_band(lang)}
'''


def page_vision(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["vision"]
    values = row_items([(v["t"], f"<p>{e(v['x'])}</p>", "") for v in p["values"]])
    return hero(p["eyebrow"], p["title"], p["lead"]) + scene_band(lang, "DCZ-23270") + f'''
<section class="section light">
  <div class="container grid-2">
    <article class="card big"><p class="eyebrow dark">{e(p["vision_label"])}</p><p class="statement">{e(p["vision"])}</p></article>
    <article class="card big dark"><p class="eyebrow">{e(p["mission_label"])}</p><p class="statement">{e(p["mission"])}</p></article>
  </div>
</section>
<section class="section paper">
  <div class="container">
    {sec_head("02", p["eyebrow"], p["values_title"])}
    {values}
  </div>
</section>
{cta_band(lang)}
'''


def page_production(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["production"]
    facts = "".join(f'<div class="fact"><strong>{e(x["v"])}</strong><span>{e(x["l"])}</span></div>' for x in p["facts"])
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container split">
    <div class="pole-card">{production_figure()}</div>
    <div class="facts facts-text">{facts}</div>
  </div>
</section>
{scene_band(lang, "DCZ-22180")}
{pole_line(lang, "02", p["steps_title"])}
{cta_band(lang)}
'''


def page_certificates(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["certificates"]
    ui = c["ui"]["cta"]
    labels = p
    cards = []
    for item in p["items"]:
        meta = CERT_META[item["id"]]
        no = meta["no"] or "—"
        body = meta["body"] or "—"
        valid = meta["valid"] or "—"
        doc = CERT_DOCS.get(item["id"])
        button = (f'<a class="btn btn-ghost btn-block" href="/{doc}" target="_blank" rel="noopener">{e(ui["pdf"])}</a>'
                  if doc else "")
        cards.append(f'''<article class="card cert" id="{item["id"]}">
  <p class="cert-std">{e(meta["std"])}</p>
  <h3>{e(item["t"])}</h3>
  <p>{e(item["x"])}</p>
  <dl class="cert-meta">
    <div><dt>{e(labels["no_label"])}</dt><dd>{e(no)}</dd></div>
    <div><dt>{e(labels["body_label"])}</dt><dd>{e(body)}</dd></div>
    <div><dt>{e(labels["valid_label"])}</dt><dd>{e(valid)}</dd></div>
  </dl>
  {button}
</article>''')
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container">
    <div class="grid-3">{"".join(cards)}</div>
  </div>
</section>
<section class="section night">
  <div class="container split">
    <div>
      <h2>{e(p["request_title"])}</h2>
      <p class="lead">{e(p["request_text"])}</p>
    </div>
    <div class="cta-actions"><a class="btn" href="{href(lang, "contact")}">{e(p["request_cta"])}</a></div>
  </div>
</section>
{cta_band(lang)}
'''


def page_sustainability(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["sustainability"]
    pillars = row_items([
        (x["t"], '<ul class="plain-list">' + "".join(f"<li>{e(b)}</li>" for b in x["x"]) + "</ul>", x["tag"])
        for x in p["pillars"]
    ])
    return hero(p["eyebrow"], p["title"], p["lead"]) + scene_band(lang, "DCZ-23311") + f'''
<section class="section light">
  <div class="container">{pillars}</div>
</section>
<section class="section night dark-block">
  <div class="container split">
    <div>
      <h2>{e(p["dark_title"])}</h2>
      <p class="lead">{e(p["dark_text"])}</p>
    </div>
    <div class="scenes">
      <figure>{night_scene(True)}<figcaption>{e(p["dark_correct"])}</figcaption></figure>
      <figure>{night_scene(False)}<figcaption>{e(p["dark_wrong"])}</figcaption></figure>
    </div>
  </div>
</section>
{cta_band(lang)}
'''


def page_references(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["references"]
    munis = []
    for name, logo in zip(p["munis"], REF_LOGOS):
        munis.append(ref_logo(name, logo))
    countries = "".join(export_link_item(lang, iso) for iso in COMMON["export_codes"])
    return hero(p["eyebrow"], p["title"], p["lead"]) + scene_band(lang, "DCZ-23540") + f'''
<section class="section light">
  <div class="container">
    {sec_head("01", p["eyebrow"], p["munis_title"])}
    <ul class="ref-logos" data-ref-logos>{"".join(munis)}</ul>
  </div>
</section>
<section class="section night">
  <div class="container">
    {sec_head("02", p["eyebrow"], p["export_title"], p["export_lead"])}
    <ol class="countries numbered">{countries}</ol>
  </div>
</section>
{cta_band(lang)}
'''


def page_contact(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["contact"]
    f = c["ui"]["form"]
    act = CONTENTS[lang]["ui"]["act"]
    lines = ""
    for x in p["lines"]:
        link, kind, extra = contact_link(lang, x["v"])
        lines += (f'<div><dt>{e(x["l"])}</dt><dd><a class="cline cline-{kind}" href="{e(link)}"{extra}>'
                  f'<span class="cline-v" dir="ltr">{e(x["v"])}</span><span class="cline-act">{e(act[kind])} →</span></a></dd></div>')
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container split">
    <div>
      <h2>{e(p["address_label"])}</h2>
      <p class="lead">{e(p["address"])}</p>
      <dl class="contact-lines">{lines}</dl>
    </div>
    <div class="card">
      <h2>{e(p["form_title"])}</h2>
      {form_fields(f, kind="contact")}
      <button class="btn" type="submit" form="form-contact">{e(p["form_submit"])}</button>
    </div>
  </div>
</section>
'''


def form_fields(f: dict, kind: str, select_label: str | None = None, select_options: list | None = None) -> str:
    """Form markup per kind (contact, quote, careers); the skeleton is the same in every language."""
    def field(label: str, name: str, typ: str = "text", auto: str = "", required: bool = False, full: bool = False) -> str:
        attrs = (f' type="{typ}"' if typ != "text" else "") + (f' autocomplete="{auto}"' if auto else "")
        attrs += " required" if required else ""
        cls = ' class="full"' if full else ""
        return f'<label{cls}>{e(label)}<input name="{name}"{attrs}></label>'

    opts = "".join(f"<option>{e(o)}</option>" for o in (select_options or f["topic_options"]))
    select = f'<label>{e(select_label or f["topic"])}<select name="topic">{opts}</select></label>'
    note = f'<label class="full">{e(f["note"])}<textarea name="note" rows="4"></textarea></label>'
    name = field(f["name"], "name", auto="name", required=True)
    company = field(f["company"], "company", auto="organization")
    email = field(f["email"], "email", "email", "email", True)
    phone = field(f["phone"], "phone", "tel", "tel")
    if kind == "quote":
        rows = [name, company, email, phone, field(f["code"], "code"), field(f["qty"], "qty", "number"),
                field(f["place"], "place", full=True), note]
    elif kind == "careers":
        rows = [name, email, phone, select, note]
    else:
        rows = [name, company, email, phone, select, note]
    return (f'<form id="form-{kind}" class="form" data-demo="{e(f["demo"])}">' + "".join(rows)
            + f'<label class="check full"><input type="checkbox" required> <span>{e(f["kvkk"])}</span></label>'
            + '<p class="form-msg" hidden role="status"></p></form>')


def page_quote(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["quote"]
    ui = c["ui"]
    f = ui["form"]
    prod = ui["product"]
    catalog = {}
    for code in TR_CODES:
        pr = product(lang, code)
        img = CUT.get(code) or PHOTOS.get(code) or ""
        catalog[code] = {"name": pr["name"], "url": href(lang, product_slug(code)),
                         "family": family_info(lang, family_of(lang, code))["label"], "img": f"/{img}" if img else ""}
    catalog_json = json.dumps(catalog, ensure_ascii=False).replace("</", "<\\/")
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container split quote-grid">
    <div class="card">
      <h2>{e(p["form_title"])}</h2>
      {form_fields(f, kind="quote")}
      <button class="btn" type="submit" form="form-quote">{e(p["form_submit"])}</button>
    </div>
    <div>
      <div class="card" data-quote-panel>
        <h2>{e(prod["quote_title"])}</h2>
        <ul class="quote-list" data-quote-list data-remove-label="{e(ui["cta"]["remove"])}"></ul>
        <p class="muted" data-quote-empty>{e(prod["quote_empty"])}</p>
      </div>
      <h3>{e(p["direct_title"])}</h3>
      <p>{e(p["direct_export"])}</p>
    </div>
  </div>
</section>
<script type="application/json" id="catalog">{catalog_json}</script>
'''


def page_careers(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["careers"]
    f = c["ui"]["form"]
    depts = row_items([(d, "", "") for d in p["depts"]])
    return hero(p["eyebrow"], p["title"], p["lead"]) + scene_band(lang, "DCZ-23600") + f'''
<section class="section light">
  <div class="container split">
    <div>
      {sec_head("01", p["eyebrow"], p["depts_title"])}
      {depts}
      <p class="note">{e(p["cv_note"])}</p>
    </div>
    <div class="card">
      <h2>{e(p["form_title"])}</h2>
      {form_fields(f, kind="careers", select_label=p["depts_title"], select_options=p["depts"])}
      <button class="btn" type="submit" form="form-careers">{e(p["form_submit"])}</button>
    </div>
  </div>
</section>
'''


def page_products(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["products"]
    ui = c["ui"]
    prod = ui["product"]
    counts: dict[str, int] = {}
    for code in TR_CODES:
        fam = family_of(lang, code)
        counts[fam] = counts.get(fam, 0) + 1
    chips = [f'<button class="chip" type="button" data-filter="all" aria-pressed="true">{e(ui["cta"]["all"])} <span>{len(TR_CODES)}</span></button>']
    for fam_tr in FAMILY_ORDER:
        f = family_info(lang, fam_tr)
        chips.append(
            f'<button class="chip" type="button" data-filter="{f["id"]}" aria-pressed="false">{e(f["label"])} <span>{counts.get(fam_tr, 0)}</span></button>'
        )
    cards = "".join(product_card(lang, code) for code in TR_CODES)
    cats = "".join(f'<a href="{href(lang, category_slug(cat))}">{e(c["categories"][cat["key"]]["title"])}'
                   f'<span>{len(category_codes(cat))}</span></a>' for cat in CATEGORIES)
    cat_nav = f'<nav class="cat-nav" aria-label="{e(c["home"]["families_title"])}">{cats}</nav>'
    return hero(p["eyebrow"], p["title"], p["lead"], cat_nav) + f'''
<section class="section light">
  <div class="container">
    <div class="chips filters" role="group" aria-label="{e(prod["family"])}">{"".join(chips)}</div>
    <div class="grid-5 product-grid" data-product-grid>{cards}</div>
  </div>
</section>
{cta_band(lang)}
'''


def page_product(lang: str, code: str) -> str:
    c = CONTENTS[lang]
    ui = c["ui"]
    prod = ui["product"]
    p = product(lang, code)
    fam_tr = family_of(lang, code)
    fam = family_info(lang, fam_tr)
    specs = "".join(f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>" for label, value in p["specs"])
    related = [x for x in TR_CODES if family_of(lang, x) == fam_tr and x != code][:4]
    related_cards = "".join(product_card(lang, x) for x in related)
    add_label = ui["cta"]["add"]
    added_label = ui["cta"]["added"]
    cat = CATEGORY_OF_FAMILY.get(fam_tr)
    fam_name = c["categories"][cat["key"]]["title"] if cat else fam["label"]
    crumbs = (f'<a href="{href(lang, "products")}">{e(ui["nav"]["products"])}</a> / '
              f'<a href="{family_href(lang, fam_tr)}">{e(fam_name)}</a> / <span>{e(code)}</span>')
    height = height_of(p)
    dim = f'<span class="sc-dim" aria-hidden="true"><i></i><b>{e(height)}</b></span>' if height else ""
    in_family = [x for x in TR_CODES if family_of(lang, x) == fam_tr]
    sheet_no = f"{in_family.index(code) + 1:02d} / {len(in_family):02d}"
    scene = SCENE.get(code)
    scene_html = (
        f'<section class="section paper"><div class="container">'
        f'<figure class="pd-scene"><img src="/{scene}" alt="{e(p["name"])}" loading="lazy">'
        f'<figcaption class="mono">{e(code)} · {e(fam["label"])}</figcaption></figure></div></section>'
    ) if scene else ""
    return f'''
<section class="section paper pd">
  <div class="container">
    <nav class="crumbs" aria-label="breadcrumb">{crumbs}</nav>
    <div class="pd-grid">
      <figure class="pd-sheet">{product_media(code, p["name"])}{dim}<figcaption><span>{e(code)}</span><span>{sheet_no}</span></figcaption></figure>
      <div class="pd-info">
        <p class="eyebrow">{e(fam["label"])}</p>
        <h1>{e(p["name"])}</h1>
        <p class="lead">{e(fam["text"])}</p>
        <dl class="specs">{specs}</dl>
        <div class="pd-actions">
          <button class="btn" type="button" data-add="{e(code)}" data-label="{e(add_label)}" data-added="{e(added_label)}" aria-pressed="false">{e(add_label)}</button>
          <a class="btn btn-ghost" href="{href(lang, "quote")}">{e(prod["quote_goto"])} →</a>
        </div>
      </div>
    </div>
  </div>
</section>
{scene_html}
<section class="section paper">
  <div class="container">
    {sec_head("→", fam["label"], prod["related"])}
    <div class="product-grid grid-4">{related_cards}</div>
    <p class="cta-inline"><a class="btn btn-ghost" href="{href(lang, "products")}">{e(ui["cta"]["back"])} →</a></p>
  </div>
</section>
'''


def page_category(lang: str, cat: dict) -> str:
    """One product-family page: what the family is for, all of its models (grouped by sub-family
    when it has several), how to choose, related articles and the other families."""
    c = CONTENTS[lang]
    ui = c["ui"]
    cu = c["categories"]["ui"]
    t = c["categories"][cat["key"]]
    facts = "".join(f'<span class="chip-static">{e(x)}</span>' for x in category_facts(lang, cat))
    crumbs = f'<a href="{href(lang, "products")}">{e(ui["nav"]["products"])}</a> / <span>{e(t["title"])}</span>'
    groups = []
    for fam_tr in cat["families"]:
        codes = [x for x in category_codes(cat) if family_of(lang, x) == fam_tr]
        head = ""
        if len(cat["families"]) > 1:
            head = f'<h3 class="cat-sub">{e(family_info(lang, fam_tr)["label"])}<span>{len(codes)}</span></h3>'
        groups.append(f'{head}<div class="grid-5 product-grid">{"".join(product_card(lang, x) for x in codes)}</div>')
    points = row_items([(p["t"], f'<p>{e(p["x"])}</p>', "") for p in t["points"]])
    articles = "".join(f'<li><a href="{href(lang, "blog/" + s)}">{e(article_text(s, lang, "title"))}</a></li>'
                       for s in cat["articles"])
    others = "".join(f'<li><a href="{href(lang, category_slug(o))}">{e(c["categories"][o["key"]]["title"])}</a></li>'
                     for o in CATEGORIES if o is not cat)
    others += f'<li><a href="{href(lang, "products")}">{e(ui["cta"]["back"])}</a></li>'
    return hero(ui["nav"]["products"], t["title"], t["lead"], f'<p class="cat-facts">{facts}</p>', "long") + f'''
<section class="section light">
  <div class="container">
    <nav class="crumbs" aria-label="breadcrumb">{crumbs}</nav>
    {sec_head("01", t["title"], cu["models"])}
    {"".join(groups)}
  </div>
</section>
{scene_band(lang, cat["scene"])}
<section class="section paper">
  <div class="container">
    {sec_head("02", t["title"], cu["points_title"])}
    {points}
  </div>
</section>
<section class="section light">
  <div class="container split">
    <div>
      <h2>{e(cu["articles"])}</h2>
      <ul class="list">{articles}</ul>
    </div>
    <div class="card">
      <h2>{e(cu["others"])}</h2>
      <ul class="list">{others}</ul>
    </div>
  </div>
</section>
{cta_band(lang)}
'''


def export_name(lang: str, iso: str) -> str:
    return EXPORT[iso]["names"][lang]


def export_link_item(lang: str, iso: str) -> str:
    return f'<li><a href="{href(lang, "export/" + EXPORT_SLUG[iso])}">{e(export_name(lang, iso))}</a></li>'


def article_text(slug: str, lang: str, field: str) -> str:
    """Text in the given language; German and Russian fall back to Turkish (no published version)."""
    values = BLOG[slug][field]
    return values.get(lang) or values["tr"]


def article_blocks(slug: str, lang: str) -> list:
    blocks = BLOG[slug]["body"].get(lang)
    return blocks if blocks else BLOG[slug]["body"]["tr"]


def article_excerpt(slug: str, lang: str) -> str:
    for tag, text in article_blocks(slug, lang):
        if tag == "p":
            return text
    return ""


def article_cards(lang: str, limit: int | None = None) -> str:
    slugs = sorted(BLOG, key=lambda s: BLOG[s]["dt"], reverse=True)
    if limit:
        slugs = slugs[:limit]
    cards = []
    for slug in slugs:
        cards.append(
            f'<a class="card post" href="{href(lang, "blog/" + slug)}">'
            f'<p class="post-kind">{e(article_text(slug, lang, "kind"))} · '
            f'<time datetime="{BLOG[slug]["dt"]}">{e(article_text(slug, lang, "date"))}</time></p>'
            f'<h3>{e(article_text(slug, lang, "title"))}</h3>'
            f'<p>{e(article_excerpt(slug, lang))}</p>'
            f'<span class="arrow">{e(CONTENTS[lang]["ui"]["cta"]["read"])} →</span></a>'
        )
    return "".join(cards)


def page_blog(lang: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["blog"]
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container">
    <p class="note-box"{"" if p["note"] else " hidden"}>{e(p["note"])}</p>
    {article_register(lang, excerpt=True)}
  </div>
</section>
{cta_band(lang)}
'''


def blocks_html(blocks: list) -> str:
    out: list[str] = []
    items: list[str] = []

    def flush() -> None:
        if items:
            out.append('<ul class="plain-list">' + "".join(f"<li>{e(t)}</li>" for t in items) + "</ul>")
            items.clear()

    for tag, text in blocks:
        if tag == "li":
            items.append(text)
            continue
        flush()
        if tag == "h2":
            out.append(f"<h2>{e(text)}</h2>")
        elif tag == "h3":
            out.append(f"<h3>{e(text)}</h3>")
        else:
            out.append(f"<p>{e(text)}</p>")
    flush()
    return "".join(out)


def page_article(lang: str, slug: str) -> str:
    c = CONTENTS[lang]
    blocks = list(article_blocks(slug, lang))
    lead = article_excerpt(slug, lang)
    if blocks and blocks[0][0] == "p" and blocks[0][1] == lead:
        blocks = blocks[1:]  # the short answer is already the lead
    title = article_text(slug, lang, "title")
    kind = article_text(slug, lang, "kind")
    date = article_text(slug, lang, "date")
    note = c["pages"]["blog"]["note"]
    crumbs = (f'<a href="{href(lang)}">decoiz</a> / <a href="{href(lang, "blog")}">{e(c["ui"]["nav"]["blog"])}</a> / '
              f'<span>{e(title)}</span>')
    return hero(kind, title, lead, variant="long") + f'''
<section class="section light">
  <div class="container narrow">
    <nav class="crumbs" aria-label="breadcrumb">{crumbs}</nav>
    <p class="meta"><time datetime="{BLOG[slug]["dt"]}">{e(date)}</time></p>
    <p class="note-box"{"" if note else " hidden"}>{e(note)}</p>
    <article class="article-body">{blocks_html(blocks)}</article>
  </div>
</section>
{cta_band(lang)}
'''


def page_export(lang: str, iso: str) -> str:
    c = CONTENTS[lang]
    p = c["pages"]["export"]
    name = export_name(lang, iso)
    region = COMMON["regions"][EXPORT[iso]["region"]][lang]
    title = p["title"].replace("{country}", name)
    lead = p["lead"].replace("{country}", name)
    body = "".join(f"<p>{e(t)}</p>" for t in p["body"])
    others = "".join(export_link_item(lang, x) for x in COMMON["export_codes"] if x != iso)
    return hero(p["eyebrow"], title, lead) + f'''
<section class="section light">
  <div class="container split">
    <div>
      <p><span class="chip-static">{e(p["region_label"])}: {e(region)}</span></p>
      {body}
      <p class="cta-inline"><a class="btn" href="{href(lang, "quote")}">{e(p["cta"])}</a></p>
    </div>
    <div class="card">
      <h2>{e(c["pages"]["references"]["export_title"])}</h2>
      <ul class="list">{others}</ul>
    </div>
  </div>
</section>
{cta_band(lang)}
'''


def description_for(lang: str, slug: str) -> str:
    c = CONTENTS[lang]
    text = c["home"]["lead"] if slug == "" else c["pages"][slug]["lead"]
    return text[:160]


def canonical_url(lang: str, slug: str) -> str:
    return SITE_URL + href(lang, slug)


def jsonld_block(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def org_obj(lang: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "DECOİZ Dekoratif Aydınlatma Direkleri Sanayi Ticaret A.Ş.",
        "alternateName": "Decoiz",
        "url": SITE_URL + href(lang),
        "email": "info@decoiz.com.tr",
        "telephone": "+908503050329",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Saray Mahallesi 688. Cadde No: 6/A",
            "addressLocality": "Kahramankazan",
            "addressRegion": "Ankara",
            "addressCountry": "TR",
        },
        "contactPoint": {
            "@type": "ContactPoint",
            "telephone": "+908503050329",
            "contactType": "sales",
            "availableLanguage": ["Turkish", "English", "Arabic", "French", "German", "Russian"],
        },
    }


def product_obj(lang: str, code: str) -> dict:
    p = product(lang, code)
    fam = family_info(lang, family_of(lang, code))
    obj = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": p["name"],
        "sku": code,
        "description": f'{p["name"]}. {fam["text"]}',
        "brand": {"@type": "Brand", "name": "Decoiz"},
        "category": fam["label"],
        "url": canonical_url(lang, product_slug(code)),
        "inLanguage": lang,
    }
    if PHOTOS.get(code):
        obj["image"] = f"{SITE_URL}/{PHOTOS[code]}"
    return obj


def category_obj(lang: str, cat: dict) -> dict:
    """CollectionPage with the list of its products, and the breadcrumb trail."""
    c = CONTENTS[lang]
    t = c["categories"][cat["key"]]
    url = canonical_url(lang, category_slug(cat))
    items = [{"@type": "ListItem", "position": i, "url": canonical_url(lang, product_slug(code)),
              "name": product(lang, code)["name"]} for i, code in enumerate(category_codes(cat), 1)]
    return {
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "name": t["title"], "description": t["lead"], "url": url, "inLanguage": lang,
             "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Decoiz", "item": canonical_url(lang, "")},
                {"@type": "ListItem", "position": 2, "name": c["ui"]["nav"]["products"], "item": canonical_url(lang, "products")},
                {"@type": "ListItem", "position": 3, "name": t["title"], "item": url}]},
        ],
    }


def article_obj(lang: str, slug: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": article_text(slug, lang, "title"),
        "datePublished": BLOG[slug]["dt"],
        "inLanguage": lang,
        "author": {"@type": "Organization", "name": "Decoiz"},
        "publisher": {"@type": "Organization", "name": "Decoiz"},
        "mainEntityOfPage": canonical_url(lang, "blog/" + slug),
    }


def seo_head(lang: str, slug: str, title: str, desc: str, jsonld: str) -> str:
    """Canonical, hreflang alternates for all six languages, Open Graph and structured data."""
    c = CONTENTS[lang]
    url = canonical_url(lang, slug)
    alternates = "".join(
        f'<link rel="alternate" hreflang="{other}" href="{e(canonical_url(other, slug))}">' for other in LANGS
    )
    alternates += f'<link rel="alternate" hreflang="x-default" href="{e(SITE_URL + "/")}">'
    og = (
        f'<meta property="og:title" content="{e(title)}">'
        f'<meta property="og:description" content="{e(desc)}">'
        '<meta property="og:type" content="website">'
        f'<meta property="og:url" content="{e(url)}">'
        '<meta property="og:site_name" content="Decoiz">'
        f'<meta property="og:locale" content="{e(c["locale"].replace("-", "_"))}">'
    )
    script = f'<script type="application/ld+json">{jsonld}</script>' if jsonld else ""
    return f'<link rel="canonical" href="{e(url)}">\n{alternates}\n{og}\n{script}'


def write_sitemap(urls: list[str]) -> None:
    entries = "\n".join(f"  <url><loc>{e(u)}</loc></url>" for u in urls)
    write(DIST / "sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{entries}\n</urlset>\n')
    if DEMO:
        write(DIST / "robots.txt", "User-agent: *\nDisallow: /\n")
    else:
        write(DIST / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")


# ---------------------------------------------------------------- map

def build_globe_data() -> tuple[dict, list[str]]:
    """Land as a grid of light points for the globe (site.js draws it on a canvas).
    Every point carries its country; export countries get a finer grid so they glow as a patch.
    Output is compact: d = [lon*10, lat*10, country index, ...]."""
    gj = load(ROOT / "data" / "raw" / "countries.geojson")
    shapes: list[tuple[str, tuple[float, float, float, float], list]] = []
    for feat in gj["features"]:
        props = feat["properties"]
        iso = next((props[k] for k in ("ISO_A2", "ISO_A2_EH", "WB_A2") if props.get(k) not in (None, "", "-99")), "")
        if not iso or iso in SKIP_ISO:
            continue
        geom = feat["geometry"]
        polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
        for rings in polys:
            xs = [p[0] for p in rings[0]]
            ys = [p[1] for p in rings[0]]
            shapes.append((iso, (min(xs), min(ys), max(xs), max(ys)), rings))
    bands: dict[int, list] = {}
    for shape in shapes:
        _, (bx0, by0, bx1, by1), _ = shape
        for b in range(math.floor(by0 / 10), math.floor(by1 / 10) + 1):
            bands.setdefault(b, []).append(shape)

    def inside(lon: float, lat: float, rings: list) -> bool:
        hit = False
        for ring in rings:
            j = len(ring) - 1
            for i in range(len(ring)):
                xi, yi = ring[i][0], ring[i][1]
                xj, yj = ring[j][0], ring[j][1]
                if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                    hit = not hit
                j = i
        return hit

    def country_at(lon: float, lat: float, only: str = "") -> str:
        for iso, (bx0, by0, bx1, by1), rings in bands.get(math.floor(lat / 10), []):
            if only and iso != only:
                continue
            if bx0 <= lon <= bx1 and by0 <= lat <= by1 and inside(lon, lat, rings):
                return iso
        return ""

    export = set(COMMON["export_codes"])
    dots: list[tuple[float, float, str]] = []
    step = 1.7
    lat = -56 + step / 2
    while lat < 84:
        n = max(1, round(360 * math.cos(math.radians(lat)) / step))
        for k in range(n):
            lon = -180 + (k + 0.5) * 360 / n
            iso = country_at(lon, lat)
            if iso and iso not in export:
                dots.append((lon, lat, iso))
        lat += step
    centroids: dict[str, list[float]] = {}
    missing = []
    for iso in COMMON["export_codes"]:
        boxes = [bb for s_iso, bb, _ in shapes if s_iso == iso]
        if not boxes:
            missing.append(iso)
            continue
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        found: list[tuple[float, float]] = []
        for fine in (0.95, 0.5, 0.25):          # small countries (Kosovo, Qatar) need a finer grid
            found = []
            la = y0 + fine / 2
            while la < y1:
                lo = x0 + fine / 2
                while lo < x1:
                    if country_at(lo, la, only=iso):
                        found.append((lo, la))
                    lo += fine
                la += fine
            if len(found) >= 8:
                break
        if not found:
            found = [((x0 + x1) / 2, (y0 + y1) / 2)]
        dots.extend((lo, la, iso) for lo, la in found)
        centroids[iso] = [round(sum(p[0] for p in found) / len(found), 2), round(sum(p[1] for p in found) / len(found), 2)]
    isos = sorted({d[2] for d in dots})
    index = {iso: i for i, iso in enumerate(isos)}
    flat: list[int] = []
    for lon, lat, iso in dots:
        flat.extend((round(lon * 10), round(lat * 10), index[iso]))
    data = {
        "isos": isos,
        "lang": [COUNTRY_LANG.get(iso, "") for iso in isos],
        "ex": COMMON["export_codes"],
        "pages": {iso: f"export/{EXPORT_SLUG[iso]}/" for iso in COMMON["export_codes"]},
        "c": centroids,
        "o": list(ANKARA),
        "d": flat,
    }
    return data, missing


# ---------------------------------------------------------------- entry page (language choice)

def page_entry() -> str:
    dict_all = {}
    for lang in LANGS:
        c = CONTENTS[lang]
        dict_all[lang] = {
            "dir": c["dir"],
            "name": c["name"],
            "entry": c["pages"]["entry"],
            "map": c["ui"]["map"],
            "cta": {"start": c["ui"]["cta"]["start"]},
            "site_title": c["site_title"],
            "site_description": c["site_description"],
            "footer": {"demo": c["ui"]["footer"]["demo"]},
        }
    data_json = json.dumps(dict_all, ensure_ascii=False).replace("</", "<\\/")
    lang_btns = "".join(
        f'<li><a class="lang-btn" href="/{l}/" data-choose="{l}" lang="{l}">{FLAGS[l]}<span>{e(CONTENTS[l]["name"])}</span></a></li>'
        for l in LANGS
    )
    hero_img = SCENE_XL.get(HERO_CODE, "")
    body = f'''
<section class="hero-night entry-hero" data-hero>
  <img class="hero-img" src="/{hero_img}" alt="" fetchpriority="high">
  <div class="hero-shade" aria-hidden="true"></div>
  <div class="container hero-content">
    <p class="hero-coord mono" data-i18n="entry.eyebrow"></p>
    <h1 class="hero-title" data-i18n="entry.title"></h1>
    <p class="hero-lead" data-i18n="entry.lead"></p>
    <p class="sec-num" data-i18n="entry.list_title"></p>
    <ul class="lang-grid">{lang_btns}</ul>
  </div>
</section>
<section class="section night entry-globe">
  <div class="container entry-globe-grid">
    <div class="entry-globe-text">
      <h2 data-i18n="map.title"></h2>
      <p class="lead" data-i18n="map.drag"></p>
      <ul class="legend">
        <li><i class="sw ex"></i><span data-i18n="map.legend_export"></span></li>
        <li><i class="sw full"></i><span data-i18n="map.legend_full"></span></li>
        <li><i class="sw pend"></i><span data-i18n="map.legend_pending"></span></li>
      </ul>
      <p class="map-status" data-map-status aria-live="polite"></p>
      <div class="map-note" data-map-note hidden><span data-i18n="map.pending_note"></span> <a href="/en/">English</a></div>
    </div>
    <div class="globe-wrap globe-free" data-globe data-mode="free" data-label-full="" data-label-pending="" data-label-export="">
      <canvas class="globe" role="img" aria-label="Globe"></canvas>
      <p class="globe-tip mono" data-globe-tip hidden></p>
    </div>
  </div>
</section>
<script type="application/json" id="entry-i18n">{data_json}</script>
'''
    return f'''<!DOCTYPE html>
<html lang="tr" dir="ltr" data-base="{BASE_PATH}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Decoiz · Dekoratif aydınlatma direkleri</title>
<meta name="description" content="Decoiz · Dekoratif aydınlatma direkleri">
{head_extra()}<link rel="icon" href="{ICON_HREF}">
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-800.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-ext-800.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/barlow-condensed-latin-ext-700.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/archivo-latin-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/archivo-latin-ext-400.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css">
</head>
<body data-lang="tr" data-page="entry" data-entry>
<a class="skip" href="#main">İçeriğe geç</a>
{intro("tr", i18n=True)}
<header class="site-header" data-header>
  <div class="hdr">
    <a class="brand" href="/" aria-label="Decoiz">{LOGO_SVG}<span>decoiz</span></a>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="site-footer"><div class="container foot-rights"><span>© Decoiz</span></div>{demo_note(CONTENTS["tr"]["ui"]["footer"]["demo"], "footer.demo")}</footer>
<script src="/assets/site.js" defer></script>
</body>
</html>
'''


# ---------------------------------------------------------------- build

# href="/…", src="/…", and "url": "/…" in embedded JSON; data-base already holds the base itself
ROOT_LINK = re.compile(r'(?<!data-base)(=|":\s?)"/(?!/)')


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if BASE_PATH and path.suffix == ".html":
        text = ROOT_LINK.sub(lambda m: f'{m.group(1)}"{BASE_PATH}/', text)
    path.write_text(text, encoding="utf-8")


def product_media(code: str, name: str) -> str:
    """Transparent render from the live site; the plain photo, then the drawn pole, are fallbacks."""
    cut = CUT.get(code)
    if cut:
        return f'<img class="pd-cut" src="/{cut}" alt="{e(name)}">'
    photo = PHOTOS.get(code)
    if photo:
        return f'<img class="pd-cut" src="/{photo}" alt="{e(name)}">'
    return product_svg(PRODUCTS_LIVE["en"][code]["name"])


def production_figure() -> str:
    cut = CUT.get("DCZ-22390") or next(iter(CUT.values()), "")
    return f'<img src="/{cut}" alt="" loading="lazy">' if cut else product_svg("single arm")


def page_kvkk(lang: str) -> str:
    """Privacy notice as published on the site. Turkish is the full text; EN, FR and AR are the
    site's own (shorter) versions; German and Russian have no published version, so the Turkish
    text is shown with a note in that language."""
    c = CONTENTS[lang]
    p = c["pages"]["kvkk"]
    own = lang in KVKK
    source = KVKK[lang] if own else KVKK["tr"]
    note = f'<div class="note-box">{e(p["note"])}</div>' if (not own and p["note"]) else ""
    rows = []
    for tag, text in source["blocks"]:
        if tag in ("h1", "h2", "h3"):
            rows.append(f'<h3 class="kvkk-h">{e(text)}</h3>')
        else:
            rows.append(f'<p>{e(text)}</p>')
    return hero(p["eyebrow"], p["title"], p["lead"]) + f'''
<section class="section light">
  <div class="container narrow kvkk">
    {note}
    <p class="src"><a href="{e(source["source"])}" rel="noopener">{e(source["source"])}</a></p>
    {"".join(rows)}
  </div>
</section>
{cta_band(lang)}
'''


def page_list():
    """(slug, builder, title key) for every per-language page. Same list for every language."""
    return [
        ("", page_home),
        ("about", page_about),
        ("vision", page_vision),
        ("production", page_production),
        ("certificates", page_certificates),
        ("sustainability", page_sustainability),
        ("careers", page_careers),
        ("references", page_references),
        ("contact", page_contact),
        ("quote", page_quote),
        ("blog", page_blog),
        ("products", page_products),
        ("kvkk", page_kvkk),
    ]


def build() -> None:
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ASSETS, DIST / "assets")
    for code, svg in FLAG_SVG.items():
        write(DIST / "assets" / "flags" / f"{code}.svg",
              svg.replace('<svg class="flag" ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    globe, globe_missing = build_globe_data()
    write(DIST / "assets" / "globe.json", json.dumps(globe, ensure_ascii=False, separators=(",", ":")))

    write(DIST / "index.html", page_entry())
    # GitHub Pages: an unknown address goes back to the entry page; .nojekyll serves files as they are.
    write(DIST / "404.html",
          '<!DOCTYPE html>\n<html lang="tr"><head><meta charset="utf-8"><title>Decoiz</title>'
          f'{head_extra().strip()}<meta http-equiv="refresh" content="0; url={BASE_PATH}/"></head>'
          '<body><p><a href="/">Decoiz</a></p></body></html>\n')   # write() adds the base to href
    write(DIST / ".nojekyll", "")

    urls = [SITE_URL + "/"]
    pages_written = 0
    for lang in LANGS:
        c = CONTENTS[lang]
        for slug, builder in page_list():
            body = builder(lang)
            title = c["site_title"] if not slug else f'{c["pages"][slug]["title"]} · {c["site_title"]}'
            desc = description_for(lang, slug)
            jsonld = jsonld_block(org_obj(lang)) if slug in ("", "contact") else ""
            write(DIST / lang / slug / "index.html", render_page(lang, slug, title, desc, body, jsonld))
            urls.append(canonical_url(lang, slug))
            pages_written += 1
        for slug in sorted(BLOG, key=lambda s: BLOG[s]["dt"], reverse=True):
            path = "blog/" + slug
            title = f'{article_text(slug, lang, "title")} · {c["site_title"]}'
            desc = article_excerpt(slug, lang)[:160]
            write(DIST / lang / "blog" / slug / "index.html",
                  render_page(lang, path, title, desc, page_article(lang, slug), jsonld_block(article_obj(lang, slug))))
            urls.append(canonical_url(lang, path))
            pages_written += 1
        for iso in COMMON["export_codes"]:
            name = export_name(lang, iso)
            path = "export/" + EXPORT_SLUG[iso]
            title = c["pages"]["export"]["title"].replace("{country}", name) + " · " + c["site_title"]
            desc = c["pages"]["export"]["lead"].replace("{country}", name)[:160]
            write(DIST / lang / "export" / EXPORT_SLUG[iso] / "index.html",
                  render_page(lang, path, title, desc, page_export(lang, iso)))
            urls.append(canonical_url(lang, path))
            pages_written += 1
        for cat in CATEGORIES:
            slug = category_slug(cat)
            title = f'{c["categories"][cat["key"]]["title"]} · {c["site_title"]}'
            write(DIST / lang / slug / "index.html",
                  render_page(lang, slug, title, category_desc(lang, cat), page_category(lang, cat),
                              jsonld_block(category_obj(lang, cat))))
            urls.append(canonical_url(lang, slug))
            pages_written += 1
        for code in TR_CODES:
            slug = product_slug(code)
            body = page_product(lang, code)
            p = product(lang, code)
            title = f'{p["name"]} · {c["site_title"]}'
            desc = product_obj(lang, code)["description"][:160]
            write(DIST / lang / slug / "index.html",
                  render_page(lang, slug, title, desc, body, jsonld_block(product_obj(lang, code))))
            urls.append(canonical_url(lang, slug))
            pages_written += 1

    write_sitemap(urls)
    if MISSING:
        print("Translation gaps:", file=sys.stderr)
        for m in sorted(set(MISSING)):
            print("  -", m, file=sys.stderr)
        sys.exit(1)
    if globe_missing:
        print("Export countries missing from the globe data:", globe_missing, file=sys.stderr)
    print(f"built {pages_written} pages for {len(LANGS)} languages -> {DIST}")


if __name__ == "__main__":
    build()
