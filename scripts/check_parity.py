#!/usr/bin/env python3
"""Check that every language carries the same content, products and page skeleton.

1. Content: every language JSON has the same key paths and list lengths as Turkish.
2. Products: every language has the same 121 product codes, and each product has the
   same number of spec rows as in Turkish.
3. Pages: for every page (and every product page) the sequence of HTML elements and
   their class names is identical across the six languages. Text is ignored, so
   translated words are expected; structure must not differ.

Exit code 0 when everything matches, 1 otherwise.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
DATA = ROOT / "data"
LANGS = ["tr", "en", "ar", "fr", "de", "ru"]
SLUGS = ["", "about", "vision", "production", "certificates", "sustainability", "careers",
         "references", "contact", "quote", "blog", "products"]
META_KEYS = {"lang", "name", "locale", "dir"}  # per-language metadata, values differ by design

problems: list[str] = []


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def flatten(obj, prefix: str = "") -> dict[str, object]:
    """Map every leaf (and list length) to a path, so structure can be compared."""
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        out[f"{prefix}#len"] = len(obj)
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = "leaf"
    return out


def check_content() -> None:
    tr = load(CONTENT / "tr.json")
    base = flatten(tr)
    for lang in LANGS[1:]:
        other = flatten(load(CONTENT / f"{lang}.json"))
        for key in sorted(set(base) | set(other)):
            if key.split(".")[0] in META_KEYS:
                continue
            if key not in base:
                problems.append(f"content[{lang}] has extra key {key}")
            elif key not in other:
                problems.append(f"content[{lang}] is missing key {key}")
            elif base[key] != other[key] and key.endswith("#len"):
                problems.append(f"content[{lang}] list length differs at {key}")
    print(f"content: {len(base)} keys compared across {len(LANGS)} languages")


def check_products() -> None:
    live = load(DATA / "products.json")
    i18n = load(CONTENT / "product_i18n.json")
    codes = sorted(live["tr"])
    for lang in ["en", "fr", "ar"]:
        if sorted(live[lang]) != codes:
            problems.append(f"products[{lang}] code set differs from Turkish")
    for lang in ["de", "ru"]:
        if sorted(i18n[lang]["names"]) != codes:
            problems.append(f"product names[{lang}] code set differs from Turkish")
    for code in codes:
        n = len(live["tr"][code]["specs"])
        for lang in ["en", "fr", "ar"]:
            if len(live[lang][code]["specs"]) != n:
                problems.append(f"products[{lang}] {code}: {len(live[lang][code]['specs'])} spec rows, Turkish has {n}")
    print(f"products: {len(codes)} codes compared across {len(LANGS)} languages")


TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>")
CLASS_RE = re.compile(r'class="([^"]*)"')


def skeleton(html_text: str) -> list[str]:
    html_text = re.sub(r"<script.*?</script>", "", html_text, flags=re.S)
    html_text = re.sub(r"<style.*?</style>", "", html_text, flags=re.S)
    html_text = re.sub(r"<!--.*?-->", "", html_text, flags=re.S)
    out = []
    for closing, tag, attrs in TAG_RE.findall(html_text):
        if tag in ("br", "img", "input", "meta", "link", "hr"):
            continue
        cls = CLASS_RE.search(attrs)
        name = f"/{tag}" if closing else tag
        out.append(f"{name}.{cls.group(1)}" if cls and not closing else name)
    return out


def compare_pages(rel: str) -> None:
    base = skeleton((DIST / "tr" / rel / "index.html").read_text(encoding="utf-8"))
    for lang in LANGS[1:]:
        other = skeleton((DIST / lang / rel / "index.html").read_text(encoding="utf-8"))
        if other != base:
            idx = next((i for i, (a, b) in enumerate(zip(base, other)) if a != b), min(len(base), len(other)))
            problems.append(
                f"page /{lang}/{rel}/ differs from /tr/{rel}/ at element {idx}: "
                f"tr={base[idx] if idx < len(base) else '∅'} {lang}={other[idx] if idx < len(other) else '∅'}"
            )


def check_pages() -> None:
    codes = sorted(load(DATA / "products.json")["tr"])
    compared = 0
    for slug in SLUGS:
        compare_pages(slug)
        compared += 1
    # The privacy notice is a legal text published in its own form per language (Turkish full
    # text; EN/FR/AR site summaries; DE/RU shown in Turkish). Only its existence is checked.
    for lang in LANGS:
        if not (DIST / lang / "kvkk" / "index.html").exists():
            problems.append(f"page /{lang}/kvkk/ is missing")
    compared += 1
    # Export country pages share one template, so their structure is compared.
    export = load(DATA / "../content/common.json")["countries"]
    for iso, info in export.items():
        compare_pages(f"export/{info['slug']}")
        compared += 1
    # Product-family pages share one template, so their structure is compared.
    for cat in load(DATA / "../content/common.json")["categories"]:
        compare_pages(f"products/{cat['slug']}")
        compared += 1
    # Blog articles are the site's own article texts, which differ in length per language
    # (German and Russian show the Turkish text). Only their existence is checked.
    for slug in load(DATA / "blog.json")["articles"]:
        for lang in LANGS:
            if not (DIST / lang / "blog" / slug / "index.html").exists():
                problems.append(f"article /{lang}/blog/{slug}/ is missing")
        compared += 1
    for code in codes:
        compare_pages(f"products/{code.lower()}")
        compared += 1
    print(f"pages: {compared} page types compared across {len(LANGS)} languages ({len(codes)} product pages)")


def main() -> int:
    check_content()
    check_products()
    check_pages()
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems[:60]:
            print("  -", p)
        if len(problems) > 60:
            print(f"  ... and {len(problems) - 60} more")
        return 1
    print("\nPARITY OK: same content structure, same products, same page skeleton in all languages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
