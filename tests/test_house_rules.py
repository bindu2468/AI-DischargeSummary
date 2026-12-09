# =============================================================================
#  Filename: test_house_rules.py
#
#  Short Description: Gate for the house rules Ruff does not check: file headers,
#                     keyword-only parameters, script end markers, and Google
#                     docstring sections.
#
#  Creation date: 2026-11-27
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""House-rule gate for checks that Ruff does not express.

Ruff already checks imports, nesting, complexity, line length, print, and the
shape of a Google docstring. This module checks the rest:

- the file header names the file
- parameters are keyword-only, unless the comment above the definition says
  "positional by" and names the protocol that requires it
- a runnable script ends with the dashed marker, and a library module does not
- a public docstring in ``src/`` that already uses Args, Returns, or Raises
  includes each of those sections the signature needs

``NotImplementedError`` is the drill's stub, not an API error, so it does not
by itself require a Raises section.
"""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class Finding:
    """One house-rule violation."""

    path: Path
    line: int
    rule: str
    message: str


class HouseRules:
    """Checks the house rules that Ruff does not express."""

    MAX_WIDTH = 100
    # The end-scripts rule's marker: a hash and 99 dashes, 100 characters.
    MARKER = "#" + ("-" * 99)
    SECTIONS = ("Args:", "Returns:", "Yields:", "Raises:")
    NO_VALUE = frozenset({"None", "NoReturn", "Never"})
    SKIPPED_PARTS = frozenset({".venv", "__pycache__", ".pytest_cache"})
    FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)

    def _header_findings(self, *, path: Path, lines: list[str]) -> list[Finding]:
        """The file must open with the standard header naming it."""
        expected = f"#  Filename: {path.name}"
        if len(lines) >= 2 and lines[0].startswith("# ====") and lines[1].strip() == expected:
            return []
        return [Finding(path=path, line=1, rule="header", message="missing or wrong file header")]

    def _width_findings(self, *, path: Path, lines: list[str]) -> list[Finding]:
        """Lines over 100 characters, other than the script marker or an E501 noqa."""
        findings: list[Finding] = []
        for index, text in enumerate(lines, start=1):
            allowed = len(text) <= self.MAX_WIDTH or text == self.MARKER or "noqa: E501" in text
            if allowed:
                continue
            message = f"{len(text)} characters"
            findings.append(Finding(path=path, line=index, rule="width", message=message))
        return findings

    def _compares_name_to_main(self, *, test: ast.Compare) -> bool:
        """Whether a comparison is ``__name__ == "__main__"``."""
        if not isinstance(test.left, ast.Name) or test.left.id != "__name__":
            return False
        if len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
            return False
        if len(test.comparators) != 1:
            return False
        compared = test.comparators[0]
        return isinstance(compared, ast.Constant) and compared.value == "__main__"

    def _is_main_guard(self, *, node: ast.stmt) -> bool:
        """Whether a statement is the script entry guard."""
        if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
            return False
        return self._compares_name_to_main(test=node.test)

    def _marker_findings(self, *, path: Path, text: str, tree: ast.Module) -> list[Finding]:
        """Runnable scripts end with the marker; library modules do not carry it."""
        lines = text.splitlines()
        runnable = any(self._is_main_guard(node=node) for node in tree.body)
        last = lines[-1] if lines else ""
        ends = last == self.MARKER and text.endswith(self.MARKER + "\n")
        if runnable and not ends:
            line = max(len(lines), 1)
            return [Finding(path=path, line=line, rule="marker", message="no end marker")]
        if not runnable and self.MARKER in lines:
            message = "marker on a module"
            return [Finding(path=path, line=len(lines), rule="marker", message=message)]
        return []

    def _positional(self, *, node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
        """Positional parameter names, without a leading self or cls."""
        names = [arg.arg for arg in [*node.args.posonlyargs, *node.args.args]]
        if names and names[0] in {"self", "cls"}:
            return names[1:]
        return names

    def _justified(self, *, node: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str]) -> bool:
        """Whether the comment above the definition names the protocol."""
        first = node.lineno
        for decorator in node.decorator_list:
            first = min(first, decorator.lineno)
        if first < 2:
            return False
        above = lines[first - 2].strip()
        return above.startswith("#") and "positional by" in above.lower()

    def _keyword_findings(self, *, path: Path, tree: ast.AST, lines: list[str]) -> list[Finding]:
        """Functions that still take positional parameters."""
        findings: list[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, self.FUNCTION) or node.name.startswith("__"):
                continue
            names = self._positional(node=node)
            if not names or self._justified(node=node, lines=lines):
                continue
            message = f"{node.name}() takes positional {', '.join(names)}"
            findings.append(Finding(path=path, line=node.lineno, rule="keyword", message=message))
        return findings

    def _own_nodes(self, *, node: ast.AST) -> Iterator[ast.AST]:
        """Nodes in a function body, not entering nested functions or classes."""
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (*self.FUNCTION, ast.ClassDef, ast.Lambda)):
                continue
            yield child
            yield from self._own_nodes(node=child)

    def _is_placeholder_raise(self, *, node: ast.Raise) -> bool:
        """Whether the statement is the NotImplementedError stub."""
        exc: ast.expr | None = node.exc
        if isinstance(exc, ast.Call):
            exc = exc.func
        return isinstance(exc, ast.Name) and exc.id == "NotImplementedError"

    def _raises_api_error(self, *, node: ast.AST) -> bool:
        """Whether the function body raises something other than the drill stub."""
        for child in self._own_nodes(node=node):
            if isinstance(child, ast.Raise) and not self._is_placeholder_raise(node=child):
                return True
        return False

    def _is_exempt(self, *, node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
        """Private, dunder, test, and property functions are not public API docs."""
        if node.name.startswith("_") or node.name.startswith("test_"):
            return True
        names = {
            getattr(decorator, "id", getattr(decorator, "attr", ""))
            for decorator in node.decorator_list
        }
        return bool(names & {"property", "cached_property", "setter", "fixture"})

    def _structured(self, *, doc: str) -> bool:
        """Whether the docstring has already started a Google section."""
        return any(section in doc for section in self.SECTIONS)

    def _missing_sections(
        self, *, node: ast.FunctionDef | ast.AsyncFunctionDef, doc: str
    ) -> list[str]:
        """Google sections a structured public docstring still needs."""
        if not self._structured(doc=doc):
            return []
        params = self._positional(node=node) + [arg.arg for arg in node.args.kwonlyargs]
        returns_value = node.returns is not None and ast.unparse(node.returns) not in self.NO_VALUE
        needed = [
            ("Args:", bool(params)),
            ("Returns:", returns_value and "Yields:" not in doc),
            ("Raises:", self._raises_api_error(node=node)),
        ]
        return [name for name, need in needed if need and name not in doc]

    def _docstring_findings(self, *, path: Path, tree: ast.AST) -> list[Finding]:
        """Public src functions whose structured docstring is missing a section."""
        if "tests" in path.parts:
            return []
        findings: list[Finding] = []
        for node in ast.walk(tree):
            if not isinstance(node, self.FUNCTION) or self._is_exempt(node=node):
                continue
            doc = ast.get_docstring(node)
            missing = self._missing_sections(node=node, doc=doc) if doc else []
            if not missing:
                continue
            message = f"{node.name}() docstring lacks {', '.join(missing)}"
            findings.append(Finding(path=path, line=node.lineno, rule="docstring", message=message))
        return findings

    def _kept(self, *, path: Path) -> bool:
        """Whether a path is a Python file outside caches and virtual environments."""
        return path.suffix == ".py" and not (self.SKIPPED_PARTS & set(path.parts))

    def python_files(self, *, paths: list[Path]) -> list[Path]:
        """The Python files under the given files and folders.

        Args:
            paths: Files and folders to scan.

        Returns:
            The files, sorted.
        """
        found: set[Path] = set()
        for path in paths:
            candidates = [path] if path.is_file() else path.rglob("*")
            found.update(candidate for candidate in candidates if self._kept(path=candidate))
        return sorted(found)

    def check_file(self, *, path: Path) -> list[Finding]:
        """Every finding in one file.

        Args:
            path: A Python file.

        Returns:
            The findings, header first.
        """
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        try:
            tree = ast.parse(text, filename=str(path))
        except SyntaxError as error:
            line = error.lineno or 1
            return [Finding(path=path, line=line, rule="syntax", message="file does not parse")]
        return [
            *self._header_findings(path=path, lines=lines),
            *self._width_findings(path=path, lines=lines),
            *self._marker_findings(path=path, text=text, tree=tree),
            *self._keyword_findings(path=path, tree=tree, lines=lines),
            *self._docstring_findings(path=path, tree=tree),
        ]

    def check_tree(self, *, paths: list[Path]) -> list[Finding]:
        """Every finding under the given files and folders.

        Args:
            paths: Files and folders to scan.

        Returns:
            The findings, in file order.
        """
        findings: list[Finding] = []
        for path in self.python_files(paths=paths):
            findings.extend(self.check_file(path=path))
        return findings


def test_sources_follow_the_house_rules() -> None:
    """Src and tests follow the house rules Ruff does not check."""
    root = Path(__file__).resolve().parents[1]
    findings = HouseRules().check_tree(paths=[root / "src", root / "tests"])
    rendered = "\n".join(
        f"{item.path}:{item.line} {item.rule}: {item.message}" for item in findings
    )
    assert not findings, rendered
