"""Randomized comparison tests.

A seeded generator builds random templates from a well-defined subset
(variables, if/else, for loops). Each generated template is rendered both
by the engine and by a small independent reference renderer written only
for this test file; the outputs must match exactly.
"""
import random
import re
import unittest

from document_template_engine import Template

TOKEN_RE = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})", re.DOTALL)


def reference_resolve(expr, ctx):
    value = ctx
    for part in expr.strip().split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            return ""
    return value


def reference_condition(expr, ctx):
    expr = expr.strip()
    if expr.startswith("not "):
        return not reference_condition(expr[4:], ctx)
    for op in (">=", "<=", "==", "!=", ">", "<"):
        if op in expr:
            left_raw, right_raw = [side.strip() for side in expr.split(op, 1)]
            left = reference_resolve(left_raw, ctx)
            if right_raw.isdigit():
                right = int(right_raw)
            elif right_raw.startswith("'"):
                right = right_raw.strip("'")
            else:
                right = reference_resolve(right_raw, ctx)
            if op == ">=":
                return left >= right
            if op == "<=":
                return left <= right
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == ">":
                return left > right
            return left < right
    return bool(reference_resolve(expr, ctx))


def reference_render(template, ctx):
    tokens = [tok for tok in TOKEN_RE.split(template) if tok != ""]

    def render_range(start, stop_tags, local_ctx):
        out = []
        index = start
        while index < len(tokens):
            token = tokens[index]
            if token.startswith("{%"):
                tag = token[2:-2].strip()
                head = tag.split(" ")[0]
                if head in stop_tags:
                    return "".join(out), index, tag
                if head == "if":
                    cond = tag[3:].strip()
                    body, index, stopper = render_range(index + 1, {"else", "endif"}, local_ctx)
                    else_body = ""
                    if stopper == "else":
                        else_body, index, stopper = render_range(index + 1, {"endif"}, local_ctx)
                    out.append(body if reference_condition(cond, local_ctx) else else_body)
                    index += 1
                    continue
                if head == "for":
                    match = re.match(r"for\s+(\w+)\s+in\s+(\S+)", tag)
                    var_name, iterable_name = match.group(1), match.group(2)
                    # First locate the matching endfor to capture the body range.
                    depth = 0
                    scan = index + 1
                    while scan < len(tokens):
                        inner = tokens[scan]
                        if inner.startswith("{%"):
                            inner_head = inner[2:-2].strip().split(" ")[0]
                            if inner_head == "for":
                                depth += 1
                            elif inner_head == "endfor":
                                if depth == 0:
                                    break
                                depth -= 1
                        scan += 1
                    body_template = "".join(tokens[index + 1:scan])
                    items = reference_resolve(iterable_name, local_ctx)
                    if not isinstance(items, list):
                        items = []
                    for position, item in enumerate(items):
                        child = dict(local_ctx)
                        child[var_name] = item
                        child["loop"] = {"index": position + 1}
                        out.append(reference_render(body_template, child))
                    index = scan + 1
                    continue
                raise AssertionError(f"reference renderer met unknown tag {tag!r}")
            elif token.startswith("{{"):
                expr = token[2:-2].strip()
                out.append(str(reference_resolve(expr, local_ctx)))
                index += 1
            else:
                out.append(token)
                index += 1
        return "".join(out), index, ""

    text, _index, _stopper = render_range(0, set(), dict(ctx))
    return text


TEXT_POOL = ["Report: ", " | ", "Dear ", ", welcome. ", "Score=", "City: ", "\n", " -- ", "End."]
NAME_POOL = ["Ada", "Bo", "Chen", "Dana", "Eli"]
CITY_POOL = ["Hangzhou", "Nanjing", "Suzhou", "Wuhan"]
ITEM_POOL = ["python", "sql", "excel", "writing", "design"]


def generate_case(rng):
    ctx = {
        "name": rng.choice(NAME_POOL),
        "city": rng.choice(CITY_POOL),
        "score": rng.randint(0, 100),
        "vip": rng.choice([True, False]),
        "items": rng.sample(ITEM_POOL, rng.randint(0, 4)),
    }
    if rng.random() < 0.15:
        del ctx["city"]  # exercise missing-variable rendering in both engines

    def fragment(depth):
        roll = rng.random()
        if depth < 2 and roll < 0.20:
            condition = rng.choice(
                ["vip", "not vip", f"score >= {rng.randint(30, 90)}",
                 f"score < {rng.randint(30, 90)}", f"name == '{rng.choice(NAME_POOL)}'"]
            )
            return (
                f"{{% if {condition} %}}{fragment(depth + 1)}"
                f"{{% else %}}{fragment(depth + 1)}{{% endif %}}"
            )
        if depth < 2 and roll < 0.35:
            return "{% for it in items %}{{ loop.index }}.{{ it }};{% endfor %}"
        if roll < 0.65:
            return "{{ " + rng.choice(["name", "city", "score"]) + " }}"
        return rng.choice(TEXT_POOL)

    template = "".join(fragment(0) for _ in range(rng.randint(2, 6)))
    return template, ctx


class TestRandomCompare(unittest.TestCase):
    def test_random_templates_match_reference(self):
        rng = random.Random(20261209)
        for case_number in range(200):
            template, ctx = generate_case(rng)
            expected = reference_render(template, ctx)
            actual = Template(template).render(ctx)
            self.assertEqual(
                actual,
                expected,
                msg=f"case {case_number} template={template!r} ctx={ctx!r}",
            )

    def test_random_templates_second_seed(self):
        rng = random.Random(424242)
        for case_number in range(100):
            template, ctx = generate_case(rng)
            self.assertEqual(
                Template(template).render(ctx),
                reference_render(template, ctx),
                msg=f"seed2 case {case_number} template={template!r}",
            )


if __name__ == "__main__":
    unittest.main()
