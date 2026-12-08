import json
import tempfile
import unittest
from pathlib import Path

from document_template_engine import (
    BatchGenerator,
    VersionStore,
    VersionStoreError,
    coerce_row,
    read_csv_rows,
)

FIXED_TIME = "2026-12-09T02:51:00+00:00"


def fixed_clock():
    return FIXED_TIME


class TestBatch(unittest.TestCase):
    def test_coerce_row_types(self):
        row = coerce_row({"n": "42", "price": "3.5", "vip": "yes", "tags": "a;b;c", "name": "Ada"})
        self.assertEqual(row["n"], 42)
        self.assertEqual(row["price"], 3.5)
        self.assertEqual(row["vip"], True)
        self.assertEqual(row["tags"], ["a", "b", "c"])
        self.assertEqual(row["name"], "Ada")

    def test_read_csv_text(self):
        rows = read_csv_rows("name,score\nAda,95\nBo,40\n")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["score"], 95)

    def test_batch_generates_files_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator(
                "# Offer for {{ name }}\nScore: {{ score }}",
                tmp,
                filename_template="{{ name }}_offer.md",
                clock=fixed_clock,
            )
            result = gen.generate([{"name": "Ada", "score": 95}, {"name": "Bo", "score": 40}])
            self.assertEqual(result.summary(), "total=2 ok=2 failed=0")
            self.assertTrue((Path(tmp) / "Ada_offer.md").exists())
            log_path = gen.write_log(result)
            log = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(log[0]["status"], "ok")
            self.assertEqual(log[0]["created_at"], FIXED_TIME)

    def test_batch_strict_skips_missing_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator("Hi {{ name }}", tmp, clock=fixed_clock)
            result = gen.generate([{"name": "Ada"}, {}])
            self.assertEqual(result.total, 2)
            self.assertEqual(result.succeeded, 1)
            self.assertEqual(result.entries[1].status, "missing")
            self.assertEqual(result.entries[1].missing, ["name"])
            self.assertEqual(result.entries[1].output_path, "")

    def test_batch_lenient_still_writes_but_flags_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator("Hi {{ name }}!", tmp, strict=False, clock=fixed_clock)
            result = gen.generate([{}])
            self.assertEqual(result.entries[0].status, "missing")
            self.assertNotEqual(result.entries[0].output_path, "")
            self.assertEqual(Path(result.entries[0].output_path).read_text(encoding="utf-8"), "Hi !")

    def test_batch_html_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator("# Hi {{ name }}", tmp, output_format="html", clock=fixed_clock)
            result = gen.generate([{"name": "Ada"}])
            content = Path(result.entries[0].output_path).read_text(encoding="utf-8")
            self.assertIn("<h1>Hi Ada</h1>", content)
            self.assertIn("<!DOCTYPE html>", content)

    def test_batch_from_csv_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "data.csv"
            csv_path.write_text("name,city\nAda,Hangzhou\n", encoding="utf-8")
            gen = BatchGenerator("{{ name }} of {{ city }}", Path(tmp) / "out", clock=fixed_clock)
            result = gen.generate_from_csv(csv_path)
            self.assertEqual(result.succeeded, 1)

    def test_batch_csv_mixed_string_and_list_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator(
                "{{ name }}: {% for s in skills %}{{ s }} {% endfor %}", tmp, clock=fixed_clock
            )
            result = gen.generate_from_csv("name,skills\nAda,python;sql\n")
            self.assertEqual(result.succeeded, 1)
            content = Path(result.entries[0].output_path).read_text(encoding="utf-8")
            self.assertEqual(content, "Ada: python sql ")

    def test_batch_loop_over_csv_list_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = BatchGenerator(
                "{% for s in skills %}- {{ s }}\n{% endfor %}", tmp, clock=fixed_clock
            )
            result = gen.generate_from_csv("skills\npython;sql;excel\n")
            content = Path(result.entries[0].output_path).read_text(encoding="utf-8")
            self.assertEqual(content, "- python\n- sql\n- excel\n")


class TestVersions(unittest.TestCase):
    def test_save_list_get(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            first = store.save("offer", "v1 text", message="init", author="dee")
            second = store.save("offer", "v2 text", message="revise", author="dee")
            self.assertEqual((first.version, second.version), (1, 2))
            self.assertEqual(store.get("offer"), "v2 text")
            self.assertEqual(store.get("offer", 1), "v1 text")
            versions = store.list_versions("offer")
            self.assertEqual(len(versions), 2)
            self.assertEqual(versions[0].created_at, FIXED_TIME)
            self.assertEqual(store.list_templates(), ["offer"])
            self.assertEqual(store.latest_version("offer"), 2)

    def test_rollback_appends_new_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            store.save("offer", "original")
            store.save("offer", "changed")
            rolled = store.rollback("offer", 1, author="dee")
            self.assertEqual(rolled.version, 3)
            self.assertEqual(store.get("offer"), "original")
            self.assertEqual(store.get("offer", 2), "changed")
            self.assertEqual(rolled.message, "rollback to v1")

    def test_diff_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            store.save("t", "line1\nline2")
            store.save("t", "line1\nline3")
            diff = store.diff_summary("t", 1, 2)
            self.assertEqual(diff["added_lines"], ["line3"])
            self.assertEqual(diff["removed_lines"], ["line2"])
            self.assertFalse(diff["identical"])

    def test_unknown_template_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            with self.assertRaises(VersionStoreError):
                store.get("nope")

    def test_invalid_name_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            with self.assertRaises(VersionStoreError):
                store.save("../escape", "x")

    def test_sha_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = VersionStore(tmp, clock=fixed_clock)
            info = store.save("t", "abc")
            self.assertEqual(len(info.sha256), 64)
            self.assertEqual(info.size, 3)


if __name__ == "__main__":
    unittest.main()
