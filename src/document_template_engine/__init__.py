"""Document template engine: variables, conditions, loops, batch, versions."""
from .batch import BatchEntry, BatchGenerator, BatchResult, coerce_row, read_csv_rows
from .engine import MissingVariableError, RenderError, RenderResult, Template, TemplateEngine
from .output import markdown_to_html, render_output, wrap_html_document
from .parser import TemplateSyntaxError
from .validate import ValidationReport, required_variables, validate_batch_rows, validate_template
from .versions import VersionInfo, VersionStore, VersionStoreError

__version__ = "1.0.0"

__all__ = [
    "BatchEntry",
    "BatchGenerator",
    "BatchResult",
    "MissingVariableError",
    "RenderError",
    "RenderResult",
    "Template",
    "TemplateEngine",
    "TemplateSyntaxError",
    "ValidationReport",
    "VersionInfo",
    "VersionStore",
    "VersionStoreError",
    "coerce_row",
    "markdown_to_html",
    "read_csv_rows",
    "render_output",
    "required_variables",
    "validate_batch_rows",
    "validate_template",
    "wrap_html_document",
]
