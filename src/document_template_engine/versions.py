"""File-backed template version store: save, list, get, rollback."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class VersionStoreError(ValueError):
    """Raised for invalid names or unknown templates/versions."""


@dataclass
class VersionInfo:
    template: str
    version: int
    message: str
    author: str
    created_at: str
    sha256: str
    size: int

    def to_dict(self) -> dict:
        return {
            "template": self.template,
            "version": self.version,
            "message": self.message,
            "author": self.author,
            "created_at": self.created_at,
            "sha256": self.sha256,
            "size": self.size,
        }


def _default_clock() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class VersionStore:
    """Store template versions under ``root/<name>/v<N>.tpl`` plus metadata.

    Rollback never rewrites history: it appends a new version whose content
    equals the target version, so the full audit trail is preserved.
    """

    def __init__(self, root: str | Path, clock: Callable[[], str] | None = None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._clock = clock or _default_clock

    def _check_name(self, name: str) -> None:
        if not _NAME_RE.match(name) or ".." in name:
            raise VersionStoreError(f"invalid template name: {name!r}")

    def _dir(self, name: str) -> Path:
        self._check_name(name)
        return self.root / name

    def _meta_path(self, name: str) -> Path:
        return self._dir(name) / "versions.json"

    def _load_meta(self, name: str) -> list[dict]:
        path = self._meta_path(name)
        if not path.exists():
            return []
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_meta(self, name: str, meta: list[dict]) -> None:
        self._dir(name).mkdir(parents=True, exist_ok=True)
        self._meta_path(name).write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def save(self, name: str, content: str, message: str = "", author: str = "") -> VersionInfo:
        meta = self._load_meta(name)
        version = len(meta) + 1
        info = VersionInfo(
            template=name,
            version=version,
            message=message,
            author=author,
            created_at=self._clock(),
            sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            size=len(content.encode("utf-8")),
        )
        self._dir(name).mkdir(parents=True, exist_ok=True)
        (self._dir(name) / f"v{version}.tpl").write_text(content, encoding="utf-8")
        meta.append(info.to_dict())
        self._save_meta(name, meta)
        return info

    def list_versions(self, name: str) -> list[VersionInfo]:
        self._check_name(name)
        return [VersionInfo(**item) for item in self._load_meta(name)]

    def list_templates(self) -> list[str]:
        if not self.root.exists():
            return []
        return sorted(
            entry.name
            for entry in self.root.iterdir()
            if entry.is_dir() and (entry / "versions.json").exists()
        )

    def get(self, name: str, version: int | None = None) -> str:
        versions = self.list_versions(name)
        if not versions:
            raise VersionStoreError(f"unknown template: {name}")
        target = version if version is not None else versions[-1].version
        path = self._dir(name) / f"v{target}.tpl"
        if not path.exists():
            raise VersionStoreError(f"template {name} has no version {target}")
        return path.read_text(encoding="utf-8")

    def latest_version(self, name: str) -> int:
        versions = self.list_versions(name)
        if not versions:
            raise VersionStoreError(f"unknown template: {name}")
        return versions[-1].version

    def rollback(self, name: str, version: int, author: str = "") -> VersionInfo:
        content = self.get(name, version)
        return self.save(
            name,
            content,
            message=f"rollback to v{version}",
            author=author,
        )

    def diff_summary(self, name: str, version_a: int, version_b: int) -> dict:
        text_a = self.get(name, version_a)
        text_b = self.get(name, version_b)
        lines_a = text_a.splitlines()
        lines_b = text_b.splitlines()
        set_a, set_b = set(lines_a), set(lines_b)
        return {
            "template": name,
            "from": version_a,
            "to": version_b,
            "lines_from": len(lines_a),
            "lines_to": len(lines_b),
            "added_lines": sorted(set_b - set_a),
            "removed_lines": sorted(set_a - set_b),
            "identical": text_a == text_b,
        }
