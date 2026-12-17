"""Print the cell-by-cell structure of one or two notebooks, side by side.

Used by the project-checker agent to compare our notebook with the course
reference notebook. Embedded images (data:image/... base64) are never printed:
each cell shows only how many images it holds.

Usage:
    python -I tools/notebook_structure.py docs/reference_example.ipynb
    python -I tools/notebook_structure.py docs/reference_example.ipynb our.ipynb
"""
import json
import re
import sys

IMAGE = re.compile(r"data:image/[a-zA-Z+]+;base64,[A-Za-z0-9+/=\s]+")
HEADING = re.compile(r"^\s*(#{1,6})\s*(.+)$", re.M)
TAG = re.compile(r"<[^>]+>")


def clean(text):
    # strip html tags and extra spaces from a heading
    return re.sub(r"\s+", " ", TAG.sub("", text)).strip()


def read_cells(path):
    nb = json.load(open(path, encoding="utf-8"))
    cells = []
    for i, cell in enumerate(nb["cells"]):
        src = "".join(cell["source"])
        images = len(IMAGE.findall(src))
        # attachments and image outputs count as images too
        images += len(cell.get("attachments", {}))
        outputs = cell.get("outputs", [])
        out_images = sum(1 for o in outputs if "image/png" in o.get("data", {}))
        text = IMAGE.sub("<IMG>", src)
        headings = []
        if cell["cell_type"] == "markdown":
            headings = [(len(h), clean(t)) for h, t in HEADING.findall(text)]
        first = next((clean(l) for l in text.splitlines() if clean(l)), "")
        # a cell opens a section when its first line is a level-1 heading
        opens = cell["cell_type"] == "markdown" and re.match(r"#\s", first) is not None
        first = first.lstrip("# ")
        cells.append({
            "i": i,
            "type": cell["cell_type"][:4],
            "chars": len(text),
            "images": images,
            "out_images": out_images,
            "headings": headings,
            "first": first[:70],
            "opens": opens,
        })
    return cells


def sections(cells):
    # group cells under each level-1 heading (like the reference notebook)
    result = []
    current = {"title": "(before first heading)", "cells": []}
    for c in cells:
        if c["opens"]:
            if current["cells"]:
                result.append(current)
            current = {"title": c["first"], "cells": []}
        current["cells"].append(c)
    result.append(current)
    return result


def show(path):
    cells = read_cells(path)
    print(f"\n=== {path}: {len(cells)} cells")
    for s in sections(cells):
        kinds = "".join("M" if c["type"] == "mark" else "C" for c in s["cells"])
        print(f"\n## {s['title']}   [{kinds}]")
        for c in s["cells"]:
            img = f" img={c['images']}" if c["images"] else ""
            out = f" plots={c['out_images']}" if c["out_images"] else ""
            print(f"  {c['i']:>3} {c['type']} {c['chars']:>6}{img}{out}  {c['first']}")
            for level, t in c["headings"]:
                if t[:70] != c["first"]:
                    print(f"        {'#' * level} {t[:70]}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        show(p)
