import unittest

from document_template_engine import MissingVariableError, Template, TemplateEngine


class TestVariables(unittest.TestCase):
    def test_simple_substitution(self):
        self.assertEqual(Template("Hello {{ name }}!").render({"name": "Ada"}), "Hello Ada!")

    def test_dotted_path(self):
        ctx = {"user": {"address": {"city": "Hangzhou"}}}
        self.assertEqual(Template("{{ user.address.city }}").render(ctx), "Hangzhou")

    def test_list_index(self):
        self.assertEqual(Template("{{ items.1 }}").render({"items": ["a", "b"]}), "b")

    def test_number_rendered(self):
        self.assertEqual(Template("total={{ total }}").render({"total": 42}), "total=42")

    def test_missing_lenient_becomes_empty_and_reported(self):
        result = Template("A{{ x }}B").render_with_report({})
        self.assertEqual(result.text, "AB")
        self.assertEqual(result.missing, ["x"])

    def test_missing_strict_raises(self):
        with self.assertRaises(MissingVariableError):
            Template("{{ x }}", strict=True).render({})

    def test_filters(self):
        tpl = Template("{{ name | upper }} {{ name | lower }} {{ word | title }}")
        self.assertEqual(tpl.render({"name": "Ada", "word": "hello world"}), "ADA ada Hello World")

    def test_default_filter(self):
        tpl = Template('{{ nickname | default:"friend" }}')
        self.assertEqual(tpl.render({}), "friend")
        self.assertEqual(tpl.render({"nickname": "Dee"}), "Dee")

    def test_length_filter(self):
        self.assertEqual(Template("{{ items | length }}").render({"items": [1, 2, 3]}), "3")

    def test_comment_dropped(self):
        self.assertEqual(Template("a{# hidden #}b").render({}), "ab")


class TestConditions(unittest.TestCase):
    def test_if_true(self):
        tpl = Template("{% if vip %}VIP{% else %}guest{% endif %}")
        self.assertEqual(tpl.render({"vip": True}), "VIP")
        self.assertEqual(tpl.render({"vip": False}), "guest")

    def test_elif_chain(self):
        tpl = Template("{% if score >= 90 %}A{% elif score >= 60 %}B{% else %}C{% endif %}")
        self.assertEqual(tpl.render({"score": 95}), "A")
        self.assertEqual(tpl.render({"score": 70}), "B")
        self.assertEqual(tpl.render({"score": 10}), "C")

    def test_equality_with_string(self):
        tpl = Template('{% if status == "paid" %}done{% else %}pending{% endif %}')
        self.assertEqual(tpl.render({"status": "paid"}), "done")
        self.assertEqual(tpl.render({"status": "open"}), "pending")

    def test_not_and_or(self):
        tpl = Template("{% if a and not b %}yes{% else %}no{% endif %}")
        self.assertEqual(tpl.render({"a": True, "b": False}), "yes")
        self.assertEqual(tpl.render({"a": True, "b": True}), "no")
        tpl2 = Template("{% if a or b %}yes{% else %}no{% endif %}")
        self.assertEqual(tpl2.render({"a": False, "b": True}), "yes")

    def test_missing_in_condition_is_falsy(self):
        tpl = Template("{% if absent %}yes{% else %}no{% endif %}")
        self.assertEqual(tpl.render({}), "no")


class TestLoops(unittest.TestCase):
    def test_for_loop_with_loop_helpers(self):
        tpl = Template("{% for x in xs %}{{ loop.index }}:{{ x }};{% endfor %}")
        self.assertEqual(tpl.render({"xs": ["a", "b"]}), "1:a;2:b;")

    def test_loop_first_last(self):
        tpl = Template("{% for x in xs %}{% if loop.first %}[{% endif %}{{ x }}{% if loop.last %}]{% endif %}{% endfor %}")
        self.assertEqual(tpl.render({"xs": [1, 2, 3]}), "[123]")

    def test_nested_for_and_if(self):
        tpl = Template("{% for row in rows %}{% for c in row %}{{ c }},{% endfor %}|{% endfor %}")
        self.assertEqual(tpl.render({"rows": [[1, 2], [3]]}), "1,2,|3,|")

    def test_for_over_dict_items(self):
        tpl = Template("{% for u in users %}{{ u.name }} {% endfor %}")
        self.assertEqual(tpl.render({"users": [{"name": "A"}, {"name": "B"}]}), "A B ")

    def test_missing_iterable_lenient(self):
        result = Template("{% for x in xs %}{{ x }}{% endfor %}").render_with_report({})
        self.assertEqual(result.text, "")
        self.assertEqual(result.missing, ["xs"])

    def test_loop_variable_restored(self):
        tpl = Template("{% for x in xs %}{{ x }}{% endfor %}{{ x }}")
        self.assertEqual(tpl.render({"xs": ["a"], "x": "outer"}), "aouter")


class TestEngineFacade(unittest.TestCase):
    def test_engine_render(self):
        engine = TemplateEngine(strict=True)
        self.assertEqual(engine.render("Hi {{ n }}", {"n": "Bo"}), "Hi Bo")


if __name__ == "__main__":
    unittest.main()
