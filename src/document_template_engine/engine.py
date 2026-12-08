"""Rendering engine: evaluates a parsed template against a context dict."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .parser import ForNode, IfNode, TextNode, VarNode, parse


class MissingVariableError(KeyError):
    """Raised in strict mode when a template variable has no value."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name

    def __str__(self) -> str:
        return f"missing variable: {self.name}"


class RenderError(ValueError):
    """Raised when rendering fails for a reason other than a missing variable."""


_MISSING = object()


def resolve_path(expr: str, context: dict) -> Any:
    """Resolve a dotted path like ``user.address.city`` against nested dicts.

    Returns the module-level _MISSING sentinel when any step is absent.
    Numeric path segments index into lists/tuples.
    """
    parts = expr.strip().split(".")
    value: Any = context
    for part in parts:
        if isinstance(value, dict):
            if part not in value:
                return _MISSING
            value = value[part]
        elif isinstance(value, (list, tuple)):
            if not part.isdigit():
                return _MISSING
            index = int(part)
            if index >= len(value):
                return _MISSING
            value = value[index]
        else:
            return _MISSING
    return value


def _parse_literal(token: str) -> Any:
    token = token.strip()
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        return token[1:-1]
    lowered = token.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    if lowered in ("none", "null"):
        return None
    try:
        return int(token)
    except ValueError:
        return _try_float(token)


def _try_float(token: str) -> Any:
    try:
        return float(token)
    except ValueError:
        return _MISSING


_COMPARISONS = ("==", "!=", ">=", "<=", ">", "<")


def _eval_atom(atom: str, context: dict) -> Any:
    atom = atom.strip()
    if atom.startswith("not "):
        return not _truthy(_eval_atom(atom[4:], context))
    for op in _COMPARISONS:
        if op in atom:
            left_raw, right_raw = atom.split(op, 1)
            left = _eval_operand(left_raw.strip(), context)
            right = _eval_operand(right_raw.strip(), context)
            return _compare(left, op, right)
    return _eval_operand(atom, context)


def _eval_operand(token: str, context: dict) -> Any:
    literal = _parse_literal(token)
    if literal is not _MISSING:
        return literal
    value = resolve_path(token, context)
    if value is _MISSING:
        return None
    return value


def _compare(left: Any, op: str, right: Any) -> bool:
    if op == "==":
        return left == right
    if op == "!=":
        return left != right
    if left is None or right is None:
        return False
    try:
        if op == ">":
            return left > right
        if op == "<":
            return left < right
        if op == ">=":
            return left >= right
        return left <= right
    except TypeError:
        return False


def _truthy(value: Any) -> bool:
    if value is _MISSING or value is None:
        return False
    return bool(value)


def evaluate_condition(expr: str, context: dict) -> bool:
    """Evaluate a condition expression without eval().

    Supports ``and`` / ``or`` / ``not`` and comparison operators.
    ``or`` has lower precedence than ``and``.
    """
    expr = expr.strip()
    if " or " in expr:
        return any(evaluate_condition(part, context) for part in expr.split(" or "))
    if " and " in expr:
        return all(evaluate_condition(part, context) for part in expr.split(" and "))
    return _truthy(_eval_atom(expr, context))


def _apply_filter(name: str, arg: str | None, value: Any) -> Any:
    if name == "upper":
        return str(value).upper()
    if name == "lower":
        return str(value).lower()
    if name == "title":
        return str(value).title()
    if name == "strip":
        return str(value).strip()
    if name == "length":
        try:
            return len(value)
        except TypeError:
            return len(str(value))
    if name == "default":
        if value is _MISSING or value is None or value == "":
            return arg if arg is not None else ""
        return value
    raise RenderError(f"unknown filter: {name}")


@dataclass
class RenderResult:
    text: str
    missing: list[str] = field(default_factory=list)


class Template:
    """A compiled template. ``strict=True`` raises on missing variables."""

    def __init__(self, source: str, strict: bool = False):
        self.source = source
        self.strict = strict
        self.nodes = parse(source)

    def render(self, context: dict | None = None) -> str:
        return self.render_with_report(context).text

    def render_with_report(self, context: dict | None = None) -> RenderResult:
        ctx = dict(context or {})
        missing: list[str] = []
        parts: list[str] = []
        self._render_nodes(self.nodes, ctx, missing, parts)
        return RenderResult(text="".join(parts), missing=missing)

    def _render_nodes(self, nodes: list, ctx: dict, missing: list, parts: list) -> None:
        for node in nodes:
            if isinstance(node, TextNode):
                parts.append(node.text)
            elif isinstance(node, VarNode):
                parts.append(self._render_var(node, ctx, missing))
            elif isinstance(node, IfNode):
                for cond, body in node.branches:
                    if cond is None or evaluate_condition(cond, ctx):
                        self._render_nodes(body, ctx, missing, parts)
                        break
            elif isinstance(node, ForNode):
                self._render_for(node, ctx, missing, parts)

    def _render_var(self, node: VarNode, ctx: dict, missing: list) -> str:
        value = resolve_path(node.expr, ctx)
        has_default = any(name == "default" for name, _arg in node.filters)
        if value is _MISSING and not has_default:
            if self.strict:
                raise MissingVariableError(node.expr)
            if node.expr not in missing:
                missing.append(node.expr)
        for name, arg in node.filters:
            value = _apply_filter(name, arg, value)
        if value is _MISSING or value is None:
            return ""
        return str(value)

    def _render_for(self, node: ForNode, ctx: dict, missing: list, parts: list) -> None:
        iterable = resolve_path(node.iterable_expr, ctx)
        if iterable is _MISSING:
            if self.strict:
                raise MissingVariableError(node.iterable_expr)
            if node.iterable_expr not in missing:
                missing.append(node.iterable_expr)
            return
        if isinstance(iterable, (str, bytes)) or not hasattr(iterable, "__iter__"):
            raise RenderError(f"for loop target is not iterable: {node.iterable_expr}")
        items = list(iterable)
        previous_var = ctx.get(node.var_name, _MISSING)
        previous_loop = ctx.get("loop", _MISSING)
        total = len(items)
        for position, item in enumerate(items):
            ctx[node.var_name] = item
            ctx["loop"] = {
                "index": position + 1,
                "index0": position,
                "first": position == 0,
                "last": position == total - 1,
                "length": total,
            }
            self._render_nodes(node.body, ctx, missing, parts)
        if previous_var is _MISSING:
            ctx.pop(node.var_name, None)
        else:
            ctx[node.var_name] = previous_var
        if previous_loop is _MISSING:
            ctx.pop("loop", None)
        else:
            ctx["loop"] = previous_loop


class TemplateEngine:
    """Convenience facade holding a strictness default."""

    def __init__(self, strict: bool = False):
        self.strict = strict

    def compile(self, source: str) -> Template:
        return Template(source, strict=self.strict)

    def render(self, source: str, context: dict | None = None) -> str:
        return self.compile(source).render(context)

    def render_with_report(self, source: str, context: dict | None = None) -> RenderResult:
        return self.compile(source).render_with_report(context)
