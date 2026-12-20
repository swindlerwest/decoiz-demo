"""Fetch the blog articles that the public decoiz.com.tr site publishes in Turkish, English,
French and Arabic, and pair them up by publication date.

Output: data/blog.json
  {"articles": {<slug>: {"dt": "2026-11-14",
                         "kind":  {lang: "Enerji · 2 dk okuma"},
                         "title": {lang: "..."},
                         "date":  {lang: "14 Kasım 2026"},
                         "body":  {lang: [[tag, text], ...]},
                         "source": {lang: url}}}}

The slug is the English URL slug of the article, used for every language so the page
addresses are the same in all languages. German and Russian have no published articles.
Article images are deliberately not downloaded (their licence is not known).
"""
from __future__ import annotations

import concurrent.futures as cf
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.decoiz.com.tr"
UA = "Mozilla/5.0 (compatible; site-audit/1.0)"
SITEMAP = ROOT / "data" / "raw" / "sitemap.xml"
OUT = ROOT / "data" / "blog.json"
PATTERNS = {
    "tr": r"https://www\.decoiz\.com\.tr/blog/[^/<\s?#]+/",
    "en": r"https://www\.decoiz\.com\.tr/en/blog/[^/<\s?#]+/",
    "fr": r"https://www\.decoiz\.com\.tr/fr/blog/[^/<\s?#]+/",
    "ar": r"https://www\.decoiz\.com\.tr/ar/blog/[^/<\s?#]+/",
}


SHORT_SLUG = {
    "how-to-choose-park-and-garden-lighting-poles": "choose-park-garden-poles",
    "lighting-pole-ral-colours-and-powder-coating": "ral-colours-powder-coating",
    "lighting-pole-tender-technical-specification": "tender-technical-specification",
    "lighting-pole-foundation-and-installation": "foundation-and-installation",
    "where-are-decorative-lighting-poles-used": "decorative-pole-uses",
    "light-pollution-and-responsible-lighting": "light-pollution-responsible-lighting",
    "lighting-pole-maintenance-and-lifespan": "maintenance-and-lifespan",
    "city-identity-and-decorative-lighting": "city-identity-decorative-lighting",
}


def get(url: str) -> str:
    last: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 404:
                break
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def clean(fragment: str) -> str:
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return re.sub(r"\s+", " ", text).strip()


def parse_article(page: str) -> dict:
    main = re.search(r"<main.*?</main>", page, flags=re.S)
    text = main.group(0) if main else page
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", text, flags=re.S)
    kind = re.search(r'<span class="etiket"[^>]*>(.*?)</span>', text, flags=re.S)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", text, flags=re.S)
    dt = re.search(r'<time dateTime="([0-9-]+)"[^>]*>(.*?)</time>', text, flags=re.S)
    article = re.search(r'<article class="dcz-metin[^"]*"[^>]*>(.*?)</article>', text, flags=re.S)
    body = article.group(1) if article else ""
    body = body.split('<ul class="dcz-etiketler"')[0]  # tags, related links and CTA follow it
    blocks = []
    for tag, inner in re.findall(r"<(h2|h3|p|li)[^>]*>(.*?)</\1>", body, flags=re.S):
        value = clean(inner)
        if value:
            blocks.append([tag, value])
    return {
        "kind": clean(kind.group(1)) if kind else "",
        "title": clean(h1.group(1)) if h1 else "",
        "dt": dt.group(1) if dt else "",
        "date": clean(dt.group(2)) if dt else "",
        "body": blocks,
    }


def urls_for(lang: str) -> list[str]:
    text = SITEMAP.read_text(encoding="utf-8")
    seen, out = set(), []
    for url in re.findall(PATTERNS[lang], text):
        if url not in seen:
            seen.add(url)
            out.append(url)
    return out


def main() -> int:
    fetched: dict[str, list[tuple[str, dict]]] = {}
    for lang in PATTERNS:
        urls = urls_for(lang)
        with cf.ThreadPoolExecutor(max_workers=6) as pool:
            pages = list(pool.map(get, urls))
        fetched[lang] = [(url, parse_article(page)) for url, page in zip(urls, pages)]
        print(f"{lang}: {len(urls)} articles")

    by_dt: dict[str, dict[str, tuple[str, dict]]] = {}
    for lang, items in fetched.items():
        for url, art in items:
            if not art["dt"]:
                print(f"no date for {url}", file=sys.stderr)
                continue
            by_dt.setdefault(art["dt"], {})[lang] = (url, art)

    articles = {}
    for dt in sorted(by_dt):
        group = by_dt[dt]
        missing = [lang for lang in PATTERNS if lang not in group]
        if missing:
            print(f"{dt}: no {missing} version", file=sys.stderr)
        en_url = group.get("en", (None,))[0]
        tr_url = group.get("tr", (None,))[0]
        raw = (en_url or tr_url).rstrip("/").rsplit("/", 1)[-1]
        # Shorter slugs keep the output file paths under Windows' 260-character limit.
        slug = SHORT_SLUG.get(raw, raw)
        if slug in articles:
            print(f"duplicate slug {slug}", file=sys.stderr)
            continue
        articles[slug] = {
            "dt": dt,
            "kind": {}, "title": {}, "date": {}, "body": {}, "source": {},
        }
        for lang, (url, art) in group.items():
            entry = articles[slug]
            entry["kind"][lang] = art["kind"]
            entry["title"][lang] = art["title"]
            entry["date"][lang] = art["date"]
            entry["body"][lang] = art["body"]
            entry["source"][lang] = url
    OUT.write_text(json.dumps({"articles": articles}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"paired {len(articles)} articles -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
