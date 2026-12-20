"""Collect product data (code, name, family, description, spec table) for the
Decoiz pitch site from the public product pages, one set per language.

Source: data/raw/sitemap.xml (public sitemap of decoiz.com.tr).
Output: data/products.json  -> {"tr": {code: record}, "en": {...}, "fr": {...}, "ar": {...}}
"""
import concurrent.futures as cf
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITEMAP = ROOT / "data" / "raw" / "sitemap.xml"
OUT = ROOT / "data" / "products.json"
UA = "Mozilla/5.0 (compatible; site-audit/1.0)"

# language -> URL pattern for product detail pages
PATTERNS = {
    "tr": r"https://www\.decoiz\.com\.tr/urunler/[^<\s?#]+/",
    "en": r"https://www\.decoiz\.com\.tr/en/products/[^<\s?#]+/",
    "fr": r"https://www\.decoiz\.com\.tr/fr/produits/[^<\s?#]+/",
    "ar": r"https://www\.decoiz\.com\.tr/ar/products/[^<\s?#]+/",
}


def fetch(url: str) -> str:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as exc:  # network hiccup: retry
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    return ""


def clean(fragment: str) -> str:
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    fragment = html.unescape(fragment)
    return re.sub(r"\s+", " ", fragment).strip()


def parse_product(page: str) -> dict | None:
    h1 = re.search(r'<h1[^>]*class="[^"]*dcz-urun-h1[^"]*"[^>]*>(.*?)</h1>', page, re.S)
    if not h1:
        return None
    # The page has several <span class="etiket"> labels (navigation too); the
    # product label is the one that carries the DCZ- model code.
    etiket_text, code_match = "", None
    for etiket in re.finditer(r'<span class="etiket">(.*?)</span>', page, re.S):
        text = clean(etiket.group(1))
        code_match = re.search(r"\b(DCZ-[0-9A-Za-z]+)\b", text)
        if code_match:
            etiket_text = text
            break
    if not code_match:
        return None
    code = code_match.group(1)
    family = etiket_text.split("·")[0].strip()

    desc = re.search(r'<p class="giris[^"]*"[^>]*>(.*?)</p>', page, re.S)
    specs = []
    dl = re.search(r'<dl class="kunye[^"]*"[^>]*>(.*?)</dl>', page, re.S)
    if dl:
        for label, value in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", dl.group(1), re.S):
            specs.append([clean(label), clean(value)])

    return {
        "code": code,
        "name": clean(h1.group(1)),
        "family": family,
        "description": clean(desc.group(1)) if desc else "",
        "specs": specs,
    }


def product_urls(sitemap_text: str, pattern: str) -> list[str]:
    seen, urls = set(), []
    for url in re.findall(pattern, sitemap_text):
        if url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def collect(lang: str, urls: list[str]) -> dict:
    result: dict[str, dict] = {}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        for url, page in zip(urls, pool.map(fetch, urls)):
            record = parse_product(page)
            if record is None:
                print(f"  [{lang}] no product data: {url}", file=sys.stderr)
                continue
            record["url"] = url
            result.setdefault(record["code"], record)
    return result


def main() -> None:
    sitemap_text = SITEMAP.read_text(encoding="utf-8")
    data: dict[str, dict] = {}
    for lang, pattern in PATTERNS.items():
        urls = product_urls(sitemap_text, pattern)
        print(f"{lang}: {len(urls)} product URLs")
        data[lang] = collect(lang, urls)
        print(f"{lang}: {len(data[lang])} products parsed")

    tr_codes = set(data["tr"])
    for lang in ("en", "fr", "ar"):
        missing = sorted(tr_codes - set(data[lang]))
        extra = sorted(set(data[lang]) - tr_codes)
        print(f"{lang}: missing vs tr = {len(missing)} {missing[:10]} ; extra = {len(extra)} {extra[:10]}")

    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
