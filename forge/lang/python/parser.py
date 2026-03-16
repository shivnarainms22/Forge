"""Parse Python source files using tree-sitter."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter_python as tspython
from tree_sitter import Language, Parser

PY_LANGUAGE = Language(tspython.language())


@dataclass
class ParsedFunction:
    """A function extracted from Python source."""

    name: str
    params: list[tuple[str, str | None]]  # (name, type_annotation | None)
    return_type: str | None
    docstring: str | None
    body_text: str
    start_line: int  # 1-indexed
    end_line: int    # 1-indexed
    decorators: list[str] = field(default_factory=list)
    source_text: str = ""


class PythonParser:
    """Parse Python files and extract function definitions."""

    def __init__(self):
        self._parser = Parser(PY_LANGUAGE)
        self.last_imports: list[str] = []

    def parse(self, path: Path) -> list[ParsedFunction]:
        source = path.read_bytes()
        tree = self._parser.parse(source)
        self.last_imports = self._extract_imports(tree.root_node)
        return self._extract_functions(tree.root_node, source)

    def _extract_imports(self, root) -> list[str]:
        imports = []
        for child in root.children:
            if child.type == "import_statement":
                name_node = child.child_by_field_name("name")
                if name_node:
                    imports.append(name_node.text.decode())
            elif child.type == "import_from_statement":
                module = child.child_by_field_name("module_name")
                if module:
                    imports.append(module.text.decode())
        return imports

    def _extract_functions(self, root, source: bytes) -> list[ParsedFunction]:
        functions = []
        for child in root.children:
            if child.type == "function_definition":
                fn = self._parse_function(child, source)
                if fn:
                    functions.append(fn)
            elif child.type == "decorated_definition":
                func_node = child.child_by_field_name("definition")
                if func_node and func_node.type == "function_definition":
                    fn = self._parse_function(func_node, source)
                    if fn:
                        fn.decorators = self._extract_decorators(child)
                        functions.append(fn)
        return functions

    def _parse_function(self, node, source: bytes) -> ParsedFunction | None:
        name_node = node.child_by_field_name("name")
        if not name_node:
            return None
        name = name_node.text.decode()

        params = self._extract_params(node)
        return_type = self._extract_return_type(node)
        body_node = node.child_by_field_name("body")
        docstring = self._extract_docstring(body_node) if body_node else None
        body_text = body_node.text.decode() if body_node else ""

        return ParsedFunction(
            name=name,
            params=params,
            return_type=return_type,
            docstring=docstring,
            body_text=body_text,
            start_line=node.start_point[0] + 1,
            end_line=node.end_point[0] + 1,
            source_text=node.text.decode(),
        )

    def _extract_params(self, func_node) -> list[tuple[str, str | None]]:
        params = []
        params_node = func_node.child_by_field_name("parameters")
        if not params_node:
            return params
        for child in params_node.children:
            if child.type == "typed_parameter":
                name = child.children[0].text.decode() if child.children else None
                type_node = child.child_by_field_name("type")
                type_str = type_node.text.decode() if type_node else None
                if name:
                    params.append((name, type_str))
            elif child.type == "identifier":
                params.append((child.text.decode(), None))
        return params

    def _extract_return_type(self, func_node) -> str | None:
        ret_node = func_node.child_by_field_name("return_type")
        if ret_node:
            return ret_node.text.decode()
        return None

    def _extract_docstring(self, body_node) -> str | None:
        if not body_node or not body_node.children:
            return None
        first = body_node.children[0]
        if first.type == "expression_statement":
            expr = first.children[0] if first.children else None
            if expr and expr.type == "string":
                raw = expr.text.decode()
                for q in ('"""', "'''"):
                    if raw.startswith(q) and raw.endswith(q):
                        return raw[3:-3].strip()
                return raw.strip("\"'").strip()
        return None

    def _extract_decorators(self, decorated_node) -> list[str]:
        decorators = []
        for child in decorated_node.children:
            if child.type == "decorator":
                decorators.append(child.text.decode().lstrip("@"))
        return decorators
