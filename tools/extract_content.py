#!/usr/bin/env python3
"""One-off: read the captured Adobe Portfolio pages and write the site's content files.

Reads   ../capture/pages/*.html  and  ../capture/css/*.css
Writes  src/data/gallery.json        (the project list on the home page)
        src/data/pages/<slug>.json   (one file per page: its modules, in order)

You only need this again if you re-capture the old site. From here on, edit the
JSON files in src/data directly.   Needs:  pip install beautifulsoup4
"""
import json
import os
import re
import sys

from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
CAPTURE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(SITE), "capture")
DATA = os.path.join(SITE, "src", "data")

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
FONTS = {"ftnk": "var(--font)", "fbft": "var(--font)"}


def image_key(url):
    """cdn url -> key used in images.json"""
    name = url.split("?")[0].rsplit("/", 1)[-1]
    uid = re.match(UUID, name).group(0)
    return uid + "-cover" if "_rwc_" in name else uid


def clean_style(style):
    """Keep only complete declarations (Adobe leaves some as 'padding-top: px')."""
    keep = []
    for part in (style or "").split(";"):
        if ":" not in part:
            continue
        prop, value = (s.strip() for s in part.split(":", 1))
        if value and value != "px":
            keep.append(f"{prop}:{value}")
    return ";".join(keep)


def button_looks(css):
    """Per-button colours and type, keyed by the module's data-id."""
    looks = {}
    for mid, state, body in re.findall(
        r"\.project-module-button\[data-id='(\w+)'\] \.button-module(:hover)? \{([^}]*)\}", css
    ):
        decl = dict(
            (k.strip(), v.strip()) for k, v in (d.split(":", 1) for d in body.split(";") if ":" in d)
        )
        look = looks.setdefault(mid, {})
        if state:
            look.setdefault("hoverBackground", decl.get("background-color"))
            look.setdefault("hoverColor", decl.get("color"))
        elif "background-color" in decl and "background" not in look:
            look.update(
                background=decl.get("background-color"),
                color=decl.get("color"),
                radius=decl.get("border-radius"),
                fontFamily=FONTS.get(decl.get("font-family"), decl.get("font-family")),
                fontSize=decl.get("font-size"),
                fontWeight=decl.get("font-weight"),
                border=decl.get("border"),
            )
    return looks


def grid_gutters(css):
    return {
        mid: int(px)
        for mid, px in re.findall(
            r"\.standard-modules \.modules \.project-module-media_collection\[data-id='(\w+)'\]"
            r" \.grid__item-container \{ border-bottom: (\d+)px",
            css,
        )
    }


def rich_text(el):
    html = el.decode_contents().strip()
    for old, new in FONTS.items():
        html = re.sub(rf"font-family:\s*{old}", f"font-family:{new}", html)
    return html


def parse_module(el, looks, gutters):
    classes = el.get("class", [])
    style = clean_style(el.get("style"))
    mid = el.get("data-id")

    if "tree" in classes:
        wrapper = el.select_one(":scope > .tree-wrapper")
        valign = next((c[7:] for c in wrapper.get("class", []) if c.startswith("valign-")), "top")
        columns = []
        for child in wrapper.select(":scope > .tree-child-wrapper"):
            flex = re.search(r"flex:\s*(\d+)", child.get("style", ""))
            columns.append(
                {
                    "flex": int(flex.group(1)) if flex else 1,
                    "modules": [
                        parse_module(m, looks, gutters)
                        for m in child.select(":scope > .project-module")
                    ],
                }
            )
        return {"type": "columns", "valign": valign, "columns": columns, "style": style}

    if "image" in classes:
        img = el.select_one("img")
        box = el.select_one(".js-lightbox")
        link = el.select_one("a[href]")
        out = {
            "type": "image",
            "image": image_key(img["data-src"]),
            "maxWidth": int(img.get("width") or 0) or None,
            "lightbox": box is not None,
            "style": style,
        }
        if link:
            out["href"] = link["href"]
        caption = el.select_one(".module-caption")
        if caption:
            out["caption"] = rich_text(caption)
        return out

    if "media_collection" in classes:
        items = []
        for it in el.select(".grid__item-container"):
            items.append(
                {
                    "image": image_key(it.select_one("img")["data-src"]),
                    "w": int(it["data-width"]),
                    "h": int(it["data-height"]),
                }
            )
        return {"type": "grid", "gutter": gutters.get(mid, 8), "items": items, "style": style}

    if "text" in classes:
        return {"type": "text", "html": rich_text(el.select_one(".rich-text")), "style": style}

    if "button" in classes:
        a = el.select_one("a.button-module")
        return {
            "type": "button",
            "label": a.get_text(),
            "href": a["href"],
            "newTab": a.get("target") == "_blank",
            "look": looks.get(mid, {}),
            "style": style,
        }

    if "embed" in classes:
        frame = el.select_one("iframe")
        dims = el.select_one(".embed-dimensions")
        ratio = el.select_one(".embed-aspect-ratio")
        max_w = re.search(r"max-width:\s*(\d+)px", dims.get("style", "")) if dims else None
        pad = re.search(r"padding-bottom:\s*([\d.]+)%", ratio.get("style", "")) if ratio else None
        return {
            "type": "embed",
            "src": frame["src"],
            "maxWidth": int(max_w.group(1)) if max_w else None,
            "ratio": float(pad.group(1)) if pad else 56.25,
            "style": style,
        }

    if "form" in classes:
        return {"type": "contactForm", "style": style}

    raise SystemExit(f"Unknown module type: {classes}")


def covers(section):
    out = []
    for a in section.select("a.project-cover"):
        item = {
            "slug": a["href"].strip("/"),
            "title": a.select_one(".title").get_text(),
            "cover": image_key(a.select_one("img")["data-src"]),
        }
        for field in ("description", "date"):
            el = a.select_one("." + field)
            if el:
                item[field] = el.get_text()
        out.append(item)
    return out


def main():
    os.makedirs(os.path.join(DATA, "pages"), exist_ok=True)
    pages_dir = os.path.join(CAPTURE, "pages")
    for fname in sorted(os.listdir(pages_dir)):
        slug = fname[:-5]
        html = open(os.path.join(pages_dir, fname), encoding="utf-8").read()
        soup = BeautifulSoup(html, "html.parser")
        main_el = soup.select_one("main")

        if slug == "design":
            gallery = covers(main_el.select_one("section.project-covers"))
            with open(os.path.join(DATA, "gallery.json"), "w") as f:
                json.dump(gallery, f, indent=2, ensure_ascii=False)
            print(f"gallery.json: {len(gallery)} projects")
            continue

        css_name = re.search(r"([0-9a-f]{42}\.css)", html)
        css_path = os.path.join(CAPTURE, "css", css_name.group(1)) if css_name else ""
        css = re.sub(r"\s+", " ", open(css_path, encoding="utf-8").read()) if os.path.exists(css_path) else ""
        if not css:
            print(f"  note: no stylesheet found for {slug}; button colours fall back to defaults")
        looks, gutters = button_looks(css), grid_gutters(css)

        doc_title = soup.title.get_text()
        desc = soup.select_one('meta[name="description"]')
        page = {
            "slug": slug,
            "title": doc_title.split(" - ", 1)[1] if " - " in doc_title else doc_title,
            "docTitle": doc_title,
            "description": desc["content"] if desc else "",
            "modules": [
                parse_module(m, looks, gutters)
                for m in main_el.select("#project-modules > .project-module")
            ],
        }
        header = main_el.select_one(".page-header")
        if header:  # a title block some pages show above their content
            page["header"] = {
                "title": header.select_one(".title").get_text(),
                "description": header.select_one(".description").get_text().strip(),
            }
        other = main_el.select_one("section.other-projects")
        if other:
            page["relatedTitle"] = other.select_one(".other-projects-title").get_text()
            page["related"] = covers(other)
        with open(os.path.join(DATA, "pages", slug + ".json"), "w") as f:
            json.dump(page, f, indent=2, ensure_ascii=False)
        print(f"{slug}.json: {len(page['modules'])} modules" + (f", {len(page['related'])} related" if other else ""))


if __name__ == "__main__":
    main()
