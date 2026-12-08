"""Template validation: variable discovery and missing-variable checks."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .engine import _MISSING, resolve_path
from .parser import ForNode, IfNode, TemplateSyntaxError, VarNode, parse

_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*")
_KEYWORDS = {"and", "or", "not", "true", "false", "yes", "no", "none", "null", "loop"}


@dataclass
class ValidationReport:
    ok: bool
    syntax_error: str | None = None
    variables: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    unused: list[str] = field(default_factory=list)

    def summary(self) -> str:
        if self.syntax_error:
            return f"syntax error: {self.syntax_error}"
        bits = [f"variables={len(self.variables)}"]
        bits.append(f"missing={self.missing}")
        bits.append(f"unused={self.unused}")
        return "ok " + " ".join(bits) if self.ok else "not ok " + " ".join(bits)


def _root_names(expr: str) -> list[str]:
    names: list[str] = []
    for token in _IDENTIFIER_RE.findall(expr):
        root = token.split(".")[0]
        if root.lower() in _KEYWORDS:
            continue
        names.append(token)
    return names


def required_variables(template_source: str) -> list[str]:
    """Return sorted dotted variable paths a template needs from context.

    Loop variables and the implicit ``loop`` helper are excluded, as are
    variables guarded by a ``default`` filter.
    """
    nodes = parse(template_source)
    found: set[str] = set()

    def walk(items: list, local_names: set[str]) -> None:
        for node in items:
            if isinstance(node, VarNode):
                has_default = any(name == "default" for name, _arg in node.filters)
                root = node.expr.split(".")[0]
                if not has_default and root not in local_names and root != "loop":
                    found.add(node.expr)
            elif isinstance(node, IfNode):
                for cond, body in node.branches:
                    if cond is not None:
                        for name in _root_names(cond):
                            if name.split(".")[0] not in local_names:
                                found.add(name)
                    walk(body, local_names)
            elif isinstance(node, ForNode):
                for name in _root_names(node.iterable_expr):
                    if name.split(".")[0] not in local_names:
                        found.add(name)
                walk(node.body, local_names | {node.var_name})

    walk(nodes, set())
    return sorted(found)


def validate_template(template_source: str, context: dict | None = None) -> ValidationReport:
    """Validate syntax and, when a context is given, variable coverage."""
    try:
        variables = required_variables(template_source)
    except TemplateSyntaxError as exc:
        return ValidationReport(ok=False, syntax_error=str(exc))
    if context is None:
        return ValidationReport(ok=True, variables=variables)
    def _is_missing(name: str) -> bool:
        value = resolve_path(name, context)
        return value is _MISSING or value == ""

    missing = [name for name in variables if _is_missing(name)]
    used_roots = {name.split(".")[0] for name in variables}
    unused = sorted(key for key in context if key not in used_roots)
    return ValidationReport(
        ok=not missing,
        variables=variables,
        missing=missing,
        unused=unused,
    )


def validate_batch_rows(template_source: str, rows: list[dict]) -> list[ValidationReport]:
    """Validate one template against many data rows (e.g. CSV records)."""
    return [validate_template(template_source, row) for row in rows]
