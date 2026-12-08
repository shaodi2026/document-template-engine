"""Template parser: converts template text into an AST.

Supported syntax:
    {{ name }}                 variable substitution (dotted paths allowed)
    {{ name | upper }}         filters: upper, lower, title, strip,
                               length, default:"fallback"
    {% if expr %}...{% elif expr %}...{% else %}...{% endif %}
    {% for item in items %}...{% endfor %}
    {# comment #}              comments are dropped
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


class TemplateSyntaxError(ValueError):
    """Raised when a template cannot be parsed."""


@dataclass
class TextNode:
    text: str


@dataclass
class VarNode:
    expr: str
    filters: list[tuple[str, str | None]] = field(default_factory=list)


@dataclass
class IfNode:
    # branches: list of (condition_expr_or_None_for_else, body_nodes)
    branches: list[tuple[str | None, list]] = field(default_factory=list)


@dataclass
class ForNode:
    var_name: str
    iterable_expr: str
    body: list = field(default_factory=list)


_TOKEN_RE = re.compile(r"(\{\{.*?\}\}|\{%.*?%\}|\{#.*?#\})", re.DOTALL)
_FILTER_RE = re.compile(r'^\s*(\w+)(?:\s*:\s*(?:"([^"]*)"|\'([^\']*)\'|(\S+)))?\s*$')
_FOR_RE = re.compile(r"^for\s+([A-Za-z_]\w*)\s+in\s+(.+)$")


def _parse_var(inner: str) -> VarNode:
    parts = inner.split("|")
    expr = parts[0].strip()
    if not expr:
        raise TemplateSyntaxError("empty variable expression in {{ }}")
    filters: list[tuple[str, str | None]] = []
    for raw in parts[1:]:
        match = _FILTER_RE.match(raw)
        if match is None:
            raise TemplateSyntaxError(f"invalid filter syntax: {raw!r}")
        name = match.group(1)
        arg = match.group(2)
        if arg is None:
            arg = match.group(3)
        if arg is None:
            arg = match.group(4)
        filters.append((name, arg))
    return VarNode(expr=expr, filters=filters)


def parse(template: str) -> list:
    """Parse template text into a list of AST nodes."""
    tokens = _TOKEN_RE.split(template)
    root: list = []
    # Stack entries: (kind, node, current_body_list)
    stack: list[tuple[str, object, list]] = [("root", None, root)]

    def current_body() -> list:
        return stack[-1][2]

    for token in tokens:
        if token == "":
            continue
        if token.startswith("{#"):
            continue
        if token.startswith("{{"):
            inner = token[2:-2].strip()
            current_body().append(_parse_var(inner))
            continue
        if token.startswith("{%"):
            inner = token[2:-2].strip()
            if inner.startswith("if "):
                cond = inner[3:].strip()
                if not cond:
                    raise TemplateSyntaxError("if tag requires a condition")
                node = IfNode(branches=[(cond, [])])
                current_body().append(node)
                stack.append(("if", node, node.branches[0][1]))
            elif inner.startswith("elif "):
                kind, node, _body = stack[-1]
                if kind != "if" or not isinstance(node, IfNode):
                    raise TemplateSyntaxError("elif without matching if")
                if node.branches[-1][0] is None:
                    raise TemplateSyntaxError("elif after else")
                cond = inner[5:].strip()
                if not cond:
                    raise TemplateSyntaxError("elif tag requires a condition")
                node.branches.append((cond, []))
                stack[-1] = ("if", node, node.branches[-1][1])
            elif inner == "else":
                kind, node, _body = stack[-1]
                if kind != "if" or not isinstance(node, IfNode):
                    raise TemplateSyntaxError("else without matching if")
                if node.branches[-1][0] is None:
                    raise TemplateSyntaxError("duplicate else in if block")
                node.branches.append((None, []))
                stack[-1] = ("if", node, node.branches[-1][1])
            elif inner == "endif":
                kind, _node, _body = stack[-1]
                if kind != "if":
                    raise TemplateSyntaxError("endif without matching if")
                stack.pop()
            elif inner.startswith("for "):
                match = _FOR_RE.match(inner)
                if match is None:
                    raise TemplateSyntaxError(f"invalid for tag: {inner!r}")
                node = ForNode(var_name=match.group(1), iterable_expr=match.group(2).strip())
                current_body().append(node)
                stack.append(("for", node, node.body))
            elif inner == "endfor":
                kind, _node, _body = stack[-1]
                if kind != "for":
                    raise TemplateSyntaxError("endfor without matching for")
                stack.pop()
            else:
                raise TemplateSyntaxError(f"unknown tag: {inner!r}")
            continue
        current_body().append(TextNode(text=token))

    if len(stack) != 1:
        kind = stack[-1][0]
        raise TemplateSyntaxError(f"unclosed {kind} block at end of template")
    return root


def extract_expressions(nodes: list) -> list[str]:
    """Collect every variable/condition/iterable expression in the AST."""
    found: list[str] = []
    for node in nodes:
        if isinstance(node, VarNode):
            found.append(node.expr)
        elif isinstance(node, IfNode):
            for cond, body in node.branches:
                if cond is not None:
                    found.append(cond)
                found.extend(extract_expressions(body))
        elif isinstance(node, ForNode):
            found.append(node.iterable_expr)
            found.extend(extract_expressions(node.body))
    return found
