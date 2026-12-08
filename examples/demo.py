"""End-to-end demo: render, validate, batch-generate, version, export HTML.

Run with:  PYTHONPATH=src:. python3 examples/demo.py
Output is deterministic (fixed clock, temp directories) so it can be
quoted verbatim in the README.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from document_template_engine import (  # noqa: E402
    BatchGenerator,
    Template,
    VersionStore,
    markdown_to_html,
    validate_template,
)

FIXED_TIME = "2026-12-09T02:51:00+00:00"


def fixed_clock():
    return FIXED_TIME


OFFER_TEMPLATE = """# Offer Letter for {{ name | title }}

Dear {{ name }}, welcome to the {{ team }} team in {{ city }}.

{% if vip %}You are enrolled in the **priority onboarding** track.
{% else %}Your onboarding starts on day one with your buddy.
{% endif %}
Your first-week tasks:
{% for task in tasks %}- {{ loop.index }}. {{ task }}
{% endfor %}
Starting salary band: {{ band | default:"to be confirmed" }}.
"""

CSV_TEXT = """name,team,city,vip,tasks,band
ada,Data,Hangzhou,yes,setup laptop;meet mentor,Band 5
bo,Design,Nanjing,no,setup laptop;design review,Band 4
chen,Data,,yes,setup laptop;meet mentor,
"""


def main():
    print("=== 1. Single document render ===")
    context = {
        "name": "ada",
        "team": "Data",
        "city": "Hangzhou",
        "vip": True,
        "tasks": ["setup laptop", "meet mentor"],
        "band": "Band 5",
    }
    rendered = Template(OFFER_TEMPLATE).render(context)
    print(rendered)

    print("=== 2. Validation (missing variable check) ===")
    incomplete = {"name": "bo", "team": "Design"}
    report = validate_template(OFFER_TEMPLATE, incomplete)
    print(report.summary())
    print(f"missing: {report.missing}")

    print("=== 3. Batch generation from CSV ===")
    with tempfile.TemporaryDirectory() as tmp:
        generator = BatchGenerator(
            OFFER_TEMPLATE,
            tmp,
            filename_template="{{ name }}_offer.md",
            strict=True,
            clock=fixed_clock,
        )
        result = generator.generate_from_csv(CSV_TEXT)
        print(result.summary())
        for entry in result.entries:
            filename = Path(entry.output_path).name if entry.output_path else "-"
            print(f"row {entry.row_index}: status={entry.status} file={filename} missing={entry.missing}")
        first_file = Path(result.entries[0].output_path)
        print("--- ada_offer.md (first 4 lines) ---")
        print("\n".join(first_file.read_text(encoding="utf-8").splitlines()[:4]))

    print("=== 4. Template version management ===")
    with tempfile.TemporaryDirectory() as tmp:
        store = VersionStore(tmp, clock=fixed_clock)
        store.save("offer", "Dear {{ name }}, welcome.", message="initial", author="dee")
        store.save("offer", "Dear {{ name }}, welcome aboard!", message="friendlier", author="dee")
        rolled = store.rollback("offer", 1, author="dee")
        for info in store.list_versions("offer"):
            print(f"v{info.version}: {info.message} by {info.author} at {info.created_at}")
        print(f"after rollback, current text: {store.get('offer')}")
        print(f"rollback created version: {rolled.version}")

    print("=== 5. HTML export ===")
    print(markdown_to_html("# Welcome\n\nDear **ada**, your tasks:\n\n- setup laptop\n- meet mentor"))


if __name__ == "__main__":
    main()
