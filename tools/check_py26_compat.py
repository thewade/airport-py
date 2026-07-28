#!/usr/bin/env python3
"""Conservative static guard for common Python >2.6 constructs.

This is not a substitute for running Python 2.6's parser.
"""

from __future__ import annotations

import ast
import pathlib
import sys


FORBIDDEN_IMPORTS = {
    "argparse",
    "dataclasses",
    "enum",
    "pathlib",
    "typing",
}


class CompatibilityVisitor(ast.NodeVisitor):
    def __init__(self, path):
        self.path = path
        self.errors = []

    def error(self, node, message):
        self.errors.append((getattr(node, "lineno", 0), message))

    def visit_JoinedStr(self, node):
        self.error(node, "f-strings are not available in Python 2.6")
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.error(node, "async functions are not available in Python 2.6")
        self.generic_visit(node)

    def visit_Await(self, node):
        self.error(node, "await is not available in Python 2.6")
        self.generic_visit(node)

    def visit_YieldFrom(self, node):
        self.error(node, "yield from is not available in Python 2.6")
        self.generic_visit(node)

    def visit_DictComp(self, node):
        self.error(node, "dict comprehensions are not available in Python 2.6")
        self.generic_visit(node)

    def visit_SetComp(self, node):
        self.error(node, "set comprehensions are not available in Python 2.6")
        self.generic_visit(node)

    def visit_Set(self, node):
        self.error(node, "set literals are not available in Python 2.6")
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        self.error(node, "variable annotations are not available in Python 2.6")
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.returns is not None:
            self.error(node, "return annotations are not available in Python 2.6")
        args = node.args
        if getattr(args, "kwonlyargs", None):
            self.error(node, "keyword-only arguments are not available in Python 2.6")
        all_args = list(args.args)
        if getattr(args, "posonlyargs", None):
            all_args.extend(args.posonlyargs)
        for argument in all_args:
            if getattr(argument, "annotation", None) is not None:
                self.error(argument, "argument annotations are not available")
        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name.split(".")[0] in FORBIDDEN_IMPORTS:
                self.error(node, "forbidden runtime import: %s" % alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module and node.module.split(".")[0] in FORBIDDEN_IMPORTS:
            self.error(node, "forbidden runtime import: %s" % node.module)
        self.generic_visit(node)


def iter_python_files(paths):
    for raw_path in paths:
        path = pathlib.Path(raw_path)
        if path.is_file() and path.suffix == ".py":
            yield path
        elif path.is_dir():
            for child in sorted(path.rglob("*.py")):
                yield child


def main(argv):
    paths = argv[1:] or ["src/airport_repl"]
    failures = 0
    for path in iter_python_files(paths):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            print("%s:%s: syntax error: %s" % (path, error.lineno, error.msg))
            failures += 1
            continue
        visitor = CompatibilityVisitor(path)
        visitor.visit(tree)
        for line, message in visitor.errors:
            print("%s:%s: %s" % (path, line, message))
            failures += 1
    if failures:
        print("Python 2.6 compatibility guard found %s issue(s)." % failures)
        return 1
    print("Compatibility guard passed; still test with a real Python 2.6 parser.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
