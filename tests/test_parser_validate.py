import unittest

from document_template_engine import (
    TemplateSyntaxError,
    required_variables,
    validate_batch_rows,
    validate_template,
)
from document_template_engine.parser import ForNode, IfNode, TextNode, VarNode, parse


class TestParser(unittest.TestCase):
    def test_parse_mixed_nodes(self):
        nodes = parse("Hi {{ name }}{% if ok %}yes{% endif %}")
        self.assertIsInstance(nodes[0], TextNode)
        self.assertIsInstance(nodes[1], VarNode)
        self.assertIsInstance(nodes[2], IfNode)

    def test_parse_for_node(self):
        nodes = parse("{% for i in items %}{{ i }}{% endfor %}")
        self.assertIsInstance(nodes[0], ForNode)
        self.assertEqual(nodes[0].var_name, "i")
        self.assertEqual(nodes[0].iterable_expr, "items")

    def test_unclosed_if_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{% if x %}never closed")

    def test_endif_without_if_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{% endif %}")

    def test_unknown_tag_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{% include 'x' %}")

    def test_empty_variable_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{{ }}")

    def test_elif_after_else_raises(self):
        with self.assertRaises(TemplateSyntaxError):
            parse("{% if a %}1{% else %}2{% elif b %}3{% endif %}")


class TestValidate(unittest.TestCase):
    def test_required_variables_excludes_loop_var(self):
        source = "{% for u in users %}{{ u.name }} {{ title }}{% endfor %}"
        self.assertEqual(required_variables(source), ["title", "users"])

    def test_required_variables_excludes_default_filtered(self):
        source = '{{ nick | default:"x" }} {{ name }}'
        self.assertEqual(required_variables(source), ["name"])

    def test_required_variables_from_condition(self):
        source = "{% if score >= 60 %}pass{% endif %}"
        self.assertEqual(required_variables(source), ["score"])

    def test_validate_ok(self):
        report = validate_template("{{ a }} {{ b }}", {"a": 1, "b": 2})
        self.assertTrue(report.ok)
        self.assertEqual(report.missing, [])

    def test_validate_missing_and_unused(self):
        report = validate_template("{{ a }} {{ b }}", {"a": 1, "extra": 9})
        self.assertFalse(report.ok)
        self.assertEqual(report.missing, ["b"])
        self.assertEqual(report.unused, ["extra"])

    def test_validate_syntax_error(self):
        report = validate_template("{% if %}", {})
        self.assertFalse(report.ok)
        self.assertIsNotNone(report.syntax_error)

    def test_validate_without_context(self):
        report = validate_template("{{ a }}")
        self.assertTrue(report.ok)
        self.assertEqual(report.variables, ["a"])

    def test_validate_batch_rows(self):
        reports = validate_batch_rows("{{ name }}", [{"name": "A"}, {}])
        self.assertTrue(reports[0].ok)
        self.assertEqual(reports[1].missing, ["name"])


if __name__ == "__main__":
    unittest.main()
