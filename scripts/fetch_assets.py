"""Fetch assets that exist on the public decoiz.com.tr site, for the presentation site.

- Product photos: the first gallery image of each Turkish product page
  -> assets/img/products/<code>.webp
- Certificate PDFs linked from the quality-certificates page
  -> assets/docs/<file>.pdf
- KVKK (privacy notice) text blocks in each language the site publishes
  -> content/kvkk/<lang>.json   (German and Russian have no published version)

Only publicly visible files are downloaded. Downloaded files are data; nothing here runs them.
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
IMG_DIR = ROOT / "assets" / "img" / "products"
DOC_DIR = ROOT / "assets" / "docs"
KVKK_DIR = ROOT / "content" / "kvkk"

CERT_FILES = {
    "decoiz-iso-9001.pdf": "iso9001",
    "decoiz-iso-14001.pdf": "iso14001",
    "decoiz-iso-45001.pdf": "iso45001",
    "decoiz-en-iso-3834-2.pdf": "en3834",
    "decoiz-en-40-5.pdf": "en40-5",
    "decoiz-en-40-6.pdf": "en40-6",
    "decoiz-tse-k-425.pdf": "tse",
}
KVKK_PAGES = {
    "tr": "/kvkk/",
    "en": "/en/privacy-policy/",
    "ar": "/ar/privacy-policy/",
    "fr": "/fr/politique-de-confidentialite/",
}


def get(url: str, retries: int = 3) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 404:
                break
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:  # network hiccup
            last = exc
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def product_photo(code: str, url: str) -> tuple[str, str | None]:
    page = get(url).decode("utf-8", errors="replace")
    paths = re.findall(r'src="(/urun/[^"?]+\.webp)(?:\?[^"]*)?"', page)
    # Prefer the "-1-k" gallery image; skip lit/night variants (-g) and the card scenes.
    preferred = [p for p in paths if re.search(r"-1-k\.webp$", p)] or [p for p in paths if "-k" in p] or paths
    if not preferred:
        return code, None
    data = get(BASE + preferred[0])
    if not data[:4] == b"RIFF":
        raise RuntimeError(f"{code}: not a webp image")
    out = IMG_DIR / f"{code.lower()}.webp"
    out.write_bytes(data)
    return code, f"assets/img/products/{out.name}"


BREADCRUMB_PREFIX = {
    "tr": None,
    "en": r"^.*?Legal Privacy policy\s*",
    "fr": r"^.*?Mentions légales Politique de confidentialité\s*",
    "ar": r"^.*?قانوني سياسة الخصوصية\s*",
}


def kvkk_blocks(lang: str, path: str) -> list[list[str]]:
    page = get(BASE + path).decode("utf-8", errors="replace")
    main = re.search(r"<main.*?</main>", page, flags=re.S)
    text = main.group(0) if main else page
    text = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", text, flags=re.S)
    blocks = []
    for tag, inner in re.findall(r"<(h1|h2|h3|p|li)[^>]*>(.*?)</\1>", text, flags=re.S):
        value = html.unescape(re.sub(r"<[^>]+>", " ", inner))
        value = re.sub(r"\s+", " ", value).strip()
        # The site hides the contact address behind an e-mail obfuscator; it decodes to info@.
        value = value.replace("[email protected]", "info@decoiz.com.tr")
        if value:
            blocks.append([tag, value])
    # The first block mixes a breadcrumb ("Home / Privacy policy Legal ...") with the intro sentence.
    # Turkish: the first block is only breadcrumb + heading, so it is dropped.
    # Other languages: strip the breadcrumb prefix and keep the intro sentence.
    prefix = BREADCRUMB_PREFIX.get(lang)
    if not blocks:
        return blocks
    if prefix is None:
        return blocks[1:]
    tag, first = blocks[0]
    rest = re.sub(prefix, "", first, count=1).strip()
    return ([[tag, rest]] if rest else []) + blocks[1:]


def main() -> int:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    KVKK_DIR.mkdir(parents=True, exist_ok=True)

    products = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))["tr"]
    photos: dict[str, str | None] = {}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(product_photo, code, rec["url"]): code for code, rec in products.items()}
        for fut in cf.as_completed(futures):
            code = futures[fut]
            try:
                _, rel = fut.result()
            except Exception as exc:
                print(f"photo failed {code}: {exc}", file=sys.stderr)
                rel = None
            photos[code] = rel
    missing = sorted(c for c, p in photos.items() if not p)
    print(f"product photos: {sum(1 for p in photos.values() if p)} saved, {len(missing)} missing {missing[:10]}")

    cert_page = get(BASE + "/kalite-belgelerimiz/").decode("utf-8", errors="replace")
    pdf_paths = sorted(set(re.findall(r'href="(/belgeler/[^"]+\.pdf)"', cert_page)))
    docs: dict[str, str] = {}
    for path in pdf_paths:
        name = path.rsplit("/", 1)[-1]
        data = get(BASE + path)
        if not data.startswith(b"%PDF"):
            print(f"not a PDF, skipped: {name}", file=sys.stderr)
            continue
        (DOC_DIR / name).write_bytes(data)
        docs[name] = f"assets/docs/{name}"
    print(f"certificate PDFs: {len(docs)} saved -> {sorted(docs)}")
    unknown = sorted(set(docs) - set(CERT_FILES))
    if unknown:
        print("PDFs not mapped to a certificate:", unknown, file=sys.stderr)

    kvkk: dict[str, list[list[str]]] = {}
    for lang, path in KVKK_PAGES.items():
        kvkk[lang] = kvkk_blocks(lang, path)  # uses the language-specific breadcrumb rule
        print(f"kvkk {lang}: {len(kvkk[lang])} blocks from {path}")
    for lang, blocks in kvkk.items():
        (KVKK_DIR / f"{lang}.json").write_text(
            json.dumps({"source": BASE + KVKK_PAGES[lang], "blocks": blocks}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    mapping = {
        "products": {code: rel for code, rel in photos.items() if rel},
        "certificates": {CERT_FILES[name]: f"assets/docs/{name}" for name in docs if name in CERT_FILES},
    }
    (ROOT / "data" / "assets.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote data/assets.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
