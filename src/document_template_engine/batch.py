"""Batch document generation driven by CSV rows, with a generation log."""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from .engine import MissingVariableError, Template
from .output import render_output
from .validate import validate_template

_UNSAFE_FILENAME_RE = re.compile(r"[^\w.\-]+", re.UNICODE)


def _default_clock() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def safe_filename(name: str) -> str:
    cleaned = _UNSAFE_FILENAME_RE.sub("_", name.strip())
    cleaned = cleaned.strip("._")
    return cleaned or "document"


@dataclass
class BatchEntry:
    row_index: int
    status: str  # "ok" | "missing" | "error"
    output_path: str = ""
    missing: list[str] = field(default_factory=list)
    error: str = ""
    created_at: str = ""

    def to_dict(self) -> dict:
        return {
            "row_index": self.row_index,
            "status": self.status,
            "output_path": self.output_path,
            "missing": self.missing,
            "error": self.error,
            "created_at": self.created_at,
        }


@dataclass
class BatchResult:
    entries: list[BatchEntry] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.entries)

    @property
    def succeeded(self) -> int:
        return sum(1 for entry in self.entries if entry.output_path)

    @property
    def failed(self) -> int:
        return self.total - self.succeeded

    def summary(self) -> str:
        return f"total={self.total} ok={self.succeeded} failed={self.failed}"

    def to_json(self) -> str:
        return json.dumps([entry.to_dict() for entry in self.entries], ensure_ascii=False, indent=2)


def coerce_row(row: dict) -> dict:
    """Convert CSV string values: numeric strings become int/float, lists split on ';'."""
    coerced: dict = {}
    for key, value in row.items():
        if value is None:
            coerced[key] = ""
            continue
        if not isinstance(value, str):
            coerced[key] = value
            continue
        text = value.strip()
        if ";" in text:
            coerced[key] = [part.strip() for part in text.split(";") if part.strip() != ""]
            continue
        coerced[key] = _coerce_scalar(text)
    return coerced


def _coerce_scalar(text: str):
    lowered = text.lower()
    if lowered in ("true", "yes"):
        return True
    if lowered in ("false", "no"):
        return False
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return text


def read_csv_rows(source: str | Path) -> list[dict]:
    """Read rows from a CSV file path or a CSV text string."""
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8-sig")
    elif "\n" in source or "," in source and not Path(source).exists():
        text = source
    else:
        text = Path(source).read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [coerce_row(row) for row in reader]


class BatchGenerator:
    """Generate one document per data row.

    ``filename_template`` is itself a template, e.g. ``"{{name}}_offer.md"``.
    Rows with missing variables are logged and skipped when ``strict`` is
    true; in lenient mode they still render (missing values become empty)
    but are marked ``missing`` in the log.
    """

    def __init__(
        self,
        template_source: str,
        output_dir: str | Path,
        filename_template: str = "document_{{row_index}}.md",
        output_format: str = "markdown",
        strict: bool = True,
        clock: Callable[[], str] | None = None,
    ):
        self.template = Template(template_source, strict=False)
        self.template_source = template_source
        self.output_dir = Path(output_dir)
        self.filename_template = Template(filename_template, strict=False)
        self.output_format = output_format
        self.strict = strict
        self._clock = clock or _default_clock

    def _filename_for(self, row: dict, row_index: int) -> str:
        context = dict(row)
        context["row_index"] = row_index
        rendered = self.filename_template.render(context)
        return safe_filename(rendered)

    def generate(self, rows: Iterable[dict]) -> BatchResult:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        result = BatchResult()
        for index, raw_row in enumerate(rows, start=1):
            row = coerce_row(raw_row) if _needs_coercion(raw_row) else dict(raw_row)
            entry = BatchEntry(row_index=index, status="ok", created_at=self._clock())
            report = validate_template(self.template_source, row)
            if report.syntax_error:
                entry.status = "error"
                entry.error = report.syntax_error
                result.entries.append(entry)
                continue
            if report.missing:
                entry.missing = report.missing
                if self.strict:
                    entry.status = "missing"
                    result.entries.append(entry)
                    continue
                entry.status = "missing"
            try:
                rendered = self.template.render(row)
                final = render_output(rendered, fmt=self.output_format)
                filename = self._filename_for(row, index)
                path = self.output_dir / filename
                path.write_text(final, encoding="utf-8")
                entry.output_path = str(path)
                if entry.status != "missing":
                    entry.status = "ok"
            except MissingVariableError as exc:
                entry.status = "missing"
                entry.missing = [exc.name]
            except Exception as exc:  # per-row failure must not abort the batch
                entry.status = "error"
                entry.error = str(exc)
            result.entries.append(entry)
        return result

    def generate_from_csv(self, source: str | Path) -> BatchResult:
        return self.generate(read_csv_rows(source))

    def write_log(self, result: BatchResult, log_name: str = "generation-log.json") -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / log_name
        path.write_text(result.to_json(), encoding="utf-8")
        return path


def _needs_coercion(row: dict) -> bool:
    return any(isinstance(value, str) for value in row.values())
