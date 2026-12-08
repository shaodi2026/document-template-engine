# Changelog

## 1.0.0 — 2026-12-09

Initial release.

- Template engine: `{{ var }}` substitution with dotted paths, list indexes,
  and filters (`upper`, `lower`, `title`, `strip`, `length`, `default`).
- Condition blocks: `{% if %}` / `{% elif %}` / `{% else %}` with
  comparisons, `and` / `or` / `not`, evaluated without `eval()`.
- Loops: `{% for item in items %}` with `loop.index`, `loop.first`,
  `loop.last`, `loop.length`; nesting supported.
- Validation: required-variable discovery, missing/unused variable reports,
  syntax error reporting, per-row batch validation.
- Batch generation: CSV-driven (file or text), automatic type coercion
  (numbers, booleans, semicolon lists), filename templates, strict/lenient
  missing-variable handling, JSON generation log.
- Template version store: save, list, get, rollback (append-only history),
  SHA-256 fingerprints, line-level diff summaries.
- Output: Markdown passthrough and a Markdown-subset-to-HTML converter with
  full HTML escaping.
- Test suite: 62 unittest cases including seeded randomized comparison
  tests against an independent reference renderer.
