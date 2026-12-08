import unittest

from document_template_engine import markdown_to_html, render_output, wrap_html_document


class TestOutput(unittest.TestCase):
    def test_heading_and_paragraph(self):
        html = markdown_to_html("# Title\n\nHello **world**")
        self.assertEqual(html, "<h1>Title</h1>\n<p>Hello <strong>world</strong></p>")

    def test_list_conversion(self):
        html = markdown_to_html("- one\n- two")
        self.assertEqual(html, "<ul><li>one</li><li>two</li></ul>")

    def test_html_escaping(self):
        html = markdown_to_html("<script>alert(1)</script>")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_inline_code(self):
        self.assertEqual(markdown_to_html("use `pip` now"), "<p>use <code>pip</code> now</p>")

    def test_wrap_document(self):
        doc = wrap_html_document("<p>x</p>", title="My <Doc>")
        self.assertIn("<title>My &lt;Doc&gt;</title>", doc)
        self.assertIn("<p>x</p>", doc)

    def test_render_output_markdown_passthrough(self):
        self.assertEqual(render_output("# A", fmt="markdown"), "# A")

    def test_render_output_html_fragment(self):
        self.assertEqual(render_output("## Sub", fmt="html-fragment"), "<h2>Sub</h2>")

    def test_render_output_unknown_format_raises(self):
        with self.assertRaises(ValueError):
            render_output("x", fmt="pdf")


if __name__ == "__main__":
    unittest.main()
