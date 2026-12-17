"""List the Python constructs our notebook uses that no course notebook uses.

The course notebooks (tutorials 1, 2, 6, 7, 11 and the reference project) define
what "taught" code looks like. This script parses every code cell with ast and
collects: syntax node types, imported modules and names, and called functions
and methods. Anything in our notebook that is missing from all course notebooks
is printed with the cell number, so it can be checked by hand.

Usage:
    python3 -I tools/taught_constructs.py our_notebook.ipynb
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSE = [
    ROOT / "docs/course_summaries/tutorials/original/tutorial01_python_review.ipynb",
    ROOT / "docs/course_summaries/tutorials/original/tutorial02_oop_python.ipynb",
    ROOT / "docs/course_summaries/tutorials/original/tutorial06_event_programming.ipynb",
    ROOT / "docs/course_summaries/tutorials/original/tutorial07_event_programming2.ipynb",
    ROOT / "docs/course_summaries/tutorials/original/tutorial11_H1_H3.ipynb",
    ROOT / "docs/reference_example.ipynb",
]

# node types that say nothing about style
IGNORE = {"Module", "Load", "Store", "Del", "Name", "Constant", "Expr", "arguments",
          "arg", "keyword", "alias", "Attribute", "Call", "Assign", "Return",
          "FunctionDef", "ClassDef", "If", "For", "While", "Compare", "BinOp",
          "UnaryOp", "BoolOp", "Subscript", "List", "Tuple", "Import", "ImportFrom"}


def code_cells(path):
    nb = json.load(open(path, encoding="utf-8"))
    for i, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            src = "".join(cell["source"])
            # drop colab shell and magic lines
            src = "\n".join(l for l in src.splitlines() if not re.match(r"\s*[!%]", l))
            yield i, src


def features(src):
    found = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return found
    for node in ast.walk(tree):
        kind = type(node).__name__
        if kind not in IGNORE:
            found.add("syntax: " + kind)
        if isinstance(node, ast.Import):
            for a in node.names:
                found.add("import: " + a.name)
        if isinstance(node, ast.ImportFrom):
            for a in node.names:
                found.add(f"import: {node.module}.{a.name}")
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name):
                found.add("call: " + f.id)
            elif isinstance(f, ast.Attribute):
                found.add("method: ." + f.attr)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            for d in node.decorator_list:
                found.add("decorator: " + ast.unparse(d))
        if isinstance(node, ast.FunctionDef) and (node.returns or any(a.annotation for a in node.args.args)):
            found.add("syntax: type hints")
    return found


def main(ours):
    taught = set()
    for p in COURSE:
        for _, src in code_cells(p):
            taught |= features(src)
    # names we define ourselves are not constructs
    own_names = set()
    for _, src in code_cells(ours):
        try:
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                    own_names.add(node.name)
        except SyntaxError:
            pass
    report = {}
    for i, src in code_cells(ours):
        for feat in features(src) - taught:
            name = feat.split(": ", 1)[1].lstrip(".")
            if name in own_names:
                continue
            report.setdefault(feat, []).append(i)
    print(f"constructs in {ours} that no course notebook uses:")
    for feat in sorted(report):
        print(f"  {feat:45s} cells {report[feat]}")


if __name__ == "__main__":
    main(sys.argv[1])
