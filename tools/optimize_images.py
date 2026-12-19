#!/usr/bin/env python3
"""Turn the captured Adobe Portfolio images into web-ready files.

Reads   ../capture/images/sized   (the largest version Adobe served of each image)
Writes  public/images/            (WebP at several widths, GIFs copied as they are)
        src/data/images.json      (what exists for each image, used by the templates)

Run from the site folder:   python3 tools/optimize_images.py
Needs Pillow:               pip install pillow
Safe to re-run: files that already exist are skipped.
"""
import json
import os
import re
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

Image.MAX_IMAGE_PIXELS = None

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(SITE), "capture", "images", "sized")
OUT = os.path.join(SITE, "public", "images")
MANIFEST = os.path.join(SITE, "src", "data", "images.json")

PAGE_WIDTHS = [600, 1200, 1920, 3840]   # same steps the original site offered
COVER_WIDTHS = [640, 1280]
QUALITY = 90

RW = re.compile(r"^([0-9a-f-]{36})_rw_(\d+)\.(\w+)$")
RWC = re.compile(r"^([0-9a-f-]{36})_rwc_([0-9x]+)x(\d+)\.(\w+)$")
CARW = re.compile(r"^([0-9a-f-]{36})_carw_1x1x(\d+)\.(\w+)$")


def save_webp(im, width, dest):
    if os.path.exists(dest):
        return
    if width != im.width:
        height = round(im.height * width / im.width)
        im = im.resize((width, height), Image.LANCZOS)
    im.save(dest + ".tmp", "WEBP", quality=QUALITY, method=4)
    os.replace(dest + ".tmp", dest)


def process(name):
    path = os.path.join(SRC, name)

    m = CARW.match(name)
    if m:  # favicon / home-screen icon
        size = int(m.group(2))
        dest = "favicon-32.png" if size <= 32 else "apple-touch-icon.png"
        Image.open(path).convert("RGB").save(os.path.join(SITE, "public", dest))
        return None

    m = RWC.match(name)
    if m:  # cropped cover
        uid, width = m.group(1), int(m.group(3))
        im = Image.open(path)
        im.load()
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        if im.width > 2000:  # the big square crop is the social-share image
            og = im.convert("RGB").resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
            og.save(os.path.join(SITE, "public", "og-image.jpg"), quality=88)
            return None
        widths = [w for w in COVER_WIDTHS if w < im.width] + [im.width]
        for w in widths:
            save_webp(im, w, os.path.join(OUT, f"{uid}-cover-{w}.webp"))
        return f"{uid}-cover", {"w": im.width, "h": im.height, "widths": widths, "ext": "webp"}

    m = RW.match(name)
    if m:
        uid, ext = m.group(1), m.group(3).lower()
        if ext == "gif":  # keep animation untouched
            dest = os.path.join(OUT, f"{uid}.gif")
            if not os.path.exists(dest):
                shutil.copyfile(path, dest)
            with Image.open(path) as im:
                return uid, {"w": im.width, "h": im.height, "widths": [], "ext": "gif"}
        im = Image.open(path)
        im.load()
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "A" in im.mode or "transparency" in im.info else "RGB")
        widths = [w for w in PAGE_WIDTHS if w < im.width] + [im.width]
        for w in widths:
            save_webp(im, w, os.path.join(OUT, f"{uid}-{w}.webp"))
        return uid, {"w": im.width, "h": im.height, "widths": widths, "ext": "webp"}

    print("skipped (unrecognised name):", name, file=sys.stderr)
    return None


def main():
    if not os.path.isdir(SRC):
        sys.exit(f"Can't find the captured images at {SRC}")
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    names = sorted(os.listdir(SRC))
    manifest = {}
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as pool:
        for i, result in enumerate(pool.map(process, names), 1):
            print(f"\r{i} of {len(names)}", end="", flush=True)
            if result:
                manifest[result[0]] = result[1]
    print()
    with open(MANIFEST, "w") as f:
        json.dump(dict(sorted(manifest.items())), f, indent=1)
    total = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT))
    print(f"{len(manifest)} images, {len(os.listdir(OUT))} files, {total / 1e6:.0f} MB in public/images")


if __name__ == "__main__":
    main()
