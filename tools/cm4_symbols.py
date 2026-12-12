"""Read Python symbol locations and source from the current checkout without imports."""

import argparse
import ast
import json
from pathlib import Path
import sys
import tokenize


class SymbolVisitor(ast.NodeVisitor):
    def __init__(self):
        self.scope = []
        self.symbols = []

    def visit_definition(self, node, kind):
        self.scope.append(node.name)
        start = min([node.lineno] + [item.lineno for item in node.decorator_list])
        self.symbols.append({
            "name": ".".join(self.scope),
            "kind": kind,
            "start_line": start,
            "end_line": node.end_lineno,
        })
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node):
        self.visit_definition(node, "class")

    def visit_FunctionDef(self, node):
        self.visit_definition(node, "function")

    def visit_AsyncFunctionDef(self, node):
        self.visit_definition(node, "async_function")


def inspect_symbols(root, relative_path, symbol=None):
    root = Path(root).resolve()
    requested = Path(relative_path)
    if requested.is_absolute():
        raise ValueError("Use a repository-relative Python path")
    path = (root / requested).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Path must stay within the repository")
    if path.suffix != ".py":
        raise ValueError("Path must identify a Python source file (.py)")
    with tokenize.open(path) as stream:
        source = stream.read()
    tree = ast.parse(source, filename=str(path))
    visitor = SymbolVisitor()
    visitor.visit(tree)
    result = {"path": path.relative_to(root).as_posix()}
    if symbol is None:
        return {**result, "symbols": visitor.symbols}
    matches = [item for item in visitor.symbols if item["name"] == symbol]
    if not matches:
        raise ValueError(f"Symbol not found: {symbol}")
    if len(matches) != 1:
        raise ValueError(f"Ambiguous symbol: {symbol} ({len(matches)} definitions)")
    selected = matches[0]
    lines = source.splitlines(keepends=True)
    return {
        **result,
        **selected,
        "source": "".join(lines[selected["start_line"] - 1:selected["end_line"]]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", help="Repository-relative Python source path")
    parser.add_argument("--symbol", help="Exact qualified symbol name from the outline")
    arguments = parser.parse_args()
    try:
        result = inspect_symbols(Path(__file__).resolve().parents[1], arguments.path, arguments.symbol)
    except (OSError, ValueError, SyntaxError, UnicodeError) as exc:
        print(f"cm4_symbols: {exc}", file=sys.stderr)
        return 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
