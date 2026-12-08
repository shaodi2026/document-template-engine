# document-template-engine

A zero-dependency Python 3.11+ document template engine for office-scale
batch document generation: offer letters, invoices, certificates, reports,
contracts, and any document produced many times from structured data.

## Use cases

- HR and operations teams generating hundreds of offer letters, onboarding
  packs, or certificates from a spreadsheet export.
- Freelancers and agencies offering document automation services: turn a
  client's CSV plus one approved template into a folder of finished files,
  with a generation log proving which rows succeeded and which were skipped.
- Internal tools that need versioned templates: save every revision, see
  who changed what, and roll back to an earlier approved version without
  losing history.
- Report pipelines that render Markdown for review and HTML for delivery
  from the same template and data.

## Features

- Variables: `{{ name }}`, dotted paths `{{ user.address.city }}`, list
  indexes `{{ items.1 }}`, filters `upper`, `lower`, `title`, `strip`,
  `length`, and `default:"fallback"`.
- Conditions: `{% if %}`, `{% elif %}`, `{% else %}` with `==`, `!=`,
  `>`, `<`, `>=`, `<=`, plus `and` / `or` / `not`. Conditions are parsed
  by a small safe evaluator, never `eval()`.
- Loops: `{% for item in items %}...{% endfor %}` with `loop.index`,
  `loop.index0`, `loop.first`, `loop.last`, `loop.length`. Blocks nest.
- Validation: discover required variables, report missing and unused
  variables (empty CSV cells count as missing), and surface syntax errors
  before any file is written.
- Batch generation: one document per CSV row. Values are coerced
  automatically: numbers become int/float, `yes`/`no` become booleans, and
  semicolon-separated cells become lists for loops. Filenames come from a
  filename template such as `{{ name }}_offer.md`. Every run produces a
  JSON generation log with per-row status.
- Template versions: a file-backed store with save, list, get, rollback
  (append-only, so history is never rewritten), SHA-256 fingerprints, and
  line-level diff summaries.
- Output: Markdown passthrough, or HTML via a small Markdown-subset
  converter (headings, bold, inline code, unordered lists, paragraphs)
  with full HTML escaping.

## Install

No third-party dependencies. Python 3.11 or newer.

```bash
git clone <this-repo>
cd document-template-engine
pip install .
```

Or run straight from the source tree without installing:

```bash
PYTHONPATH=src:. python3 examples/demo.py
```

## Quick start

```python
from document_template_engine import Template, BatchGenerator, validate_template

template = """# Offer Letter for {{ name | title }}

Dear {{ name }}, welcome to the {{ team }} team in {{ city }}.

{% if vip %}You are enrolled in the **priority onboarding** track.
{% else %}Your onboarding starts on day one with your buddy.
{% endif %}
Your first-week tasks:
{% for task in tasks %}- {{ loop.index }}. {{ task }}
{% endfor %}"""

print(validate_template(template, {"name": "ada"}).summary())
print(Template(template).render({
    "name": "ada", "team": "Data", "city": "Hangzhou",
    "vip": True, "tasks": ["setup laptop", "meet mentor"],
}))

generator = BatchGenerator(template, "out", filename_template="{{ name }}_offer.md")
result = generator.generate_from_csv("staff.csv")
print(result.summary())          # total=N ok=X failed=Y
generator.write_log(result)      # out/generation-log.json
```

## Real example

The full demo (`examples/demo.py`) renders one document, validates an
incomplete context, batch-generates from CSV (one row is skipped in strict
mode because its city cell is empty), exercises template versioning with a
rollback, and exports HTML. Its actual output, captured verbatim:

```text
=== 1. Single document render ===
# Offer Letter for Ada

Dear ada, welcome to the Data team in Hangzhou.

You are enrolled in the **priority onboarding** track.

Your first-week tasks:
- 1. setup laptop
- 2. meet mentor

Starting salary band: Band 5.

=== 2. Validation (missing variable check) ===
not ok variables=5 missing=['city', 'tasks', 'vip'] unused=[]
missing: ['city', 'tasks', 'vip']
=== 3. Batch generation from CSV ===
total=3 ok=2 failed=1
row 1: status=ok file=ada_offer.md missing=[]
row 2: status=ok file=bo_offer.md missing=[]
row 3: status=missing file=- missing=['city']
--- ada_offer.md (first 4 lines) ---
# Offer Letter for Ada

Dear ada, welcome to the Data team in Hangzhou.

=== 4. Template version management ===
v1: initial by dee at 2026-12-09T02:51:00+00:00
v2: friendlier by dee at 2026-12-09T02:51:00+00:00
v3: rollback to v1 by dee at 2026-12-09T02:51:00+00:00
after rollback, current text: Dear {{ name }}, welcome.
rollback created version: 3
=== 5. HTML export ===
<h1>Welcome</h1>
<p>Dear <strong>ada</strong>, your tasks:</p>
<ul><li>setup laptop</li><li>meet mentor</li></ul>
```

## Template versioning

```python
from document_template_engine import VersionStore

store = VersionStore("template-store")
store.save("offer", "Dear {{ name }}, welcome.", message="initial", author="dee")
store.save("offer", "Dear {{ name }}, welcome aboard!", message="friendlier", author="dee")
store.rollback("offer", 1, author="dee")   # appends v3 equal to v1
print(store.get("offer"))                  # Dear {{ name }}, welcome.
print([v.version for v in store.list_versions("offer")])  # [1, 2, 3]
```

## Tests

```bash
PYTHONPATH=src:. python3 -m unittest discover -s tests
```

The suite covers the engine, parser, validation, batch generation, the
version store, and HTML output. It also includes seeded randomized
comparison tests: 300 randomly generated templates (variables, if/else
branches, loops, occasionally missing data) are rendered by this engine
and by a small independent reference renderer, and the outputs must match
exactly.

## Limitations

- The template language is intentionally small: no function calls, no
  arithmetic, no template inheritance or includes, and conditions support
  one comparison per atom joined by `and`/`or` (no parentheses).
- HTML conversion covers a Markdown subset only (headings, bold, inline
  code, unordered lists, paragraphs). Tables, links, and images are not
  converted; they pass through as escaped text.
- CSV list fields use semicolons; a cell that legitimately contains a
  semicolon as punctuation will be split into a list.
- The version store is file-backed and single-process. Concurrent writers
  to the same store directory are not coordinated.
- Output formats are Markdown and HTML. PDF/DOCX generation is out of
  scope; feed the HTML or Markdown into your existing converter.

## Monetization: document automation services

This library is the engine behind a sellable document-automation service:

- Setup service: design a client's template (offer letters, invoices,
  certificates, compliance letters), wire it to their CSV/Excel export,
  and deliver a repeatable batch pipeline with validation and logs.
- Per-batch processing: charge per generated document or per batch run;
  the JSON generation log doubles as the delivery receipt and audit trail.
- Template governance retainer: version history, rollback, and diff
  summaries give clients an approval trail for legally sensitive wording.
- Hosted variant: wrap `BatchGenerator` in a small web service where
  clients upload a CSV and download a zip of documents plus the log.

Because the engine has zero dependencies and no network calls, it drops
into client environments where installing packages is restricted, and the
strict-mode missing-variable checks prevent half-finished documents from
reaching customers.

## Roadmap

- Template inheritance and includes for shared headers/footers.
- More filters (date and currency formatting, join, truncate).
- Excel (.xlsx) input alongside CSV, and zip packaging of batch output.
- Markdown tables and links in the HTML converter.
- A small command-line interface wrapping render, batch, and version
  commands.

## License

MIT. See [LICENSE](LICENSE).
