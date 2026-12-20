"""Download the visual material the public decoiz.com.tr site already publishes:

- cut      transparent product renders (-1-g)        -> assets/img/cut/<code>.webp
- scene    product-in-street photos, 640 px (-5-k)   -> assets/img/scene/<code>.webp
- scene_xl the same scenes at ~1600 px (-5-b), for a few large placements
                                                     -> assets/img/scene-xl/<code>.webp
- refs     municipality logos from the references    -> assets/img/ref/<name>.webp

Writes data/media.json. Missing variants are skipped (not every product has every image).
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.decoiz.com.tr"
UA = "Mozilla/5.0 (compatible; site-audit/1.0)"
IMG = ROOT / "assets" / "img"
SCENE_XL = ["DCZ-23640", "DCZ-22390", "DCZ-23270", "DCZ-006", "DCZ-22180", "DCZ-23540",
            "DCZ-23311", "DCZ-23430", "DCZ-23600", "DCZ-22073A", "DCZ-23171", "DCZ-23812"]
REFS = ["istanbul-bel", "erzurum-bel", "giresun-bel", "malatya-bel", "sivas-belediyesi", "trabzon-bel"]


def get(url: str) -> bytes | None:
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
                return data if data[:4] == b"RIFF" else None
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            time.sleep(1.5 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


def save(kind: str, code: str, variant: str) -> tuple[str, str, str | None]:
    data = get(f"{BASE}/urun/{code.lower()}-{variant}.webp")
    if not data:
        return kind, code, None
    folder = IMG / kind.replace("_", "-")
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{code.lower()}.webp"
    out.write_bytes(data)
    return kind, code, f"assets/img/{folder.name}/{out.name}"


def main() -> int:
    codes = sorted(json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))["tr"])
    jobs = [("cut", c, "1-g") for c in codes] + [("scene", c, "5-k") for c in codes] + \
           [("scene_xl", c, "5-b") for c in SCENE_XL]
    media: dict[str, dict[str, str]] = {"cut": {}, "scene": {}, "scene_xl": {}}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        for kind, code, rel in pool.map(lambda j: save(*j), jobs):
            if rel:
                media[kind][code] = rel
    refs = []
    (IMG / "ref").mkdir(parents=True, exist_ok=True)
    for name in REFS:
        data = get(f"{BASE}/ref/{name}.webp")
        if data:
            (IMG / "ref" / f"{name}.webp").write_bytes(data)
            refs.append(f"assets/img/ref/{name}.webp")
        else:
            refs.append("")
    out = {**media, "refs": refs}
    (ROOT / "data" / "media.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for kind in ("cut", "scene", "scene_xl"):
        print(f"{kind}: {len(media[kind])}")
    print(f"refs: {sum(1 for r in refs if r)}/{len(REFS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
