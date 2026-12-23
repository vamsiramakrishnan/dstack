"""Read and validate the ``skill.toml`` manifest that sits next to each ``SKILL.md``.

The manifest records what a reader of the skill's documents cannot see: the one line that the README
and the website say about it, which sibling skills it needs, which files are read by tools rather than
linked from a document, what the installer leaves out, how large its documents may grow, which
command-line tools it documents, and where its media came from. ``scripts/install_skills.py``,
``scripts/skill_audit.py`` and ``scripts/sync_docs.py`` read it.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

MANIFEST = "skill.toml"
SOURCES = ("original", "generated", "archive", "third-party", "unknown")
STATUSES = ("verified", "unverified")

_SCHEMA: dict[str, set[str]] = {
    "skill": {"name", "summary"},
    "dependencies": {"requires", "optional"},
    "budget": {"skill_md_kb", "doc_kb"},
    "package": {"exclude"},
    "files": {"tool_loaded", "unlinked"},
    "cli": {"name", "sources", "define", "mention"},
    "provenance": {"files", "source", "status", "license", "generator", "origin", "note"},
}


class ManifestError(ValueError):
    pass


@dataclass
class Cli:
    name: str
    sources: list[str]
    define: re.Pattern[str]
    mention: re.Pattern[str]


@dataclass
class Provenance:
    files: str
    source: str
    status: str
    license: str | None = None
    generator: str | None = None
    origin: str | None = None
    note: str | None = None


@dataclass
class Manifest:
    name: str
    path: Path
    summary: str
    requires: list[str] = field(default_factory=list)
    optional: list[str] = field(default_factory=list)
    skill_md_kb: float = 10.0
    doc_kb: float = 25.0
    exclude: list[str] = field(default_factory=list)
    tool_loaded: dict[str, str] = field(default_factory=dict)
    unlinked: dict[str, str] = field(default_factory=dict)
    clis: list[Cli] = field(default_factory=list)
    provenance: list[Provenance] = field(default_factory=list)

    def excluded(self, relpath: str) -> bool:
        return any(glob_match(pattern, relpath) for pattern in self.exclude)


def glob_match(pattern: str, relpath: str) -> bool:
    """Match a POSIX path, or any of its parent directories, against a glob with ``**`` support."""
    regex = _glob_regex(pattern)
    parts = PurePosixPath(relpath).parts
    return any(regex.fullmatch("/".join(parts[:i])) for i in range(1, len(parts) + 1))


def _glob_regex(pattern: str) -> re.Pattern[str]:
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out))


def _strings(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ManifestError(f"{where} must be a list of strings")
    return value


def _str(table: dict, key: str, where: str, *, required: bool = True) -> str | None:
    value = table.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value:
        raise ManifestError(f"{where}.{key} must be a non-empty string")
    return value


def _regex(table: dict, key: str, where: str) -> re.Pattern[str]:
    try:
        return re.compile(_str(table, key, where))
    except re.error as exc:
        raise ManifestError(f"{where}.{key} is not a valid regular expression: {exc}") from None


def load(skill_dir: Path) -> Manifest:
    path = skill_dir / MANIFEST
    if not path.is_file():
        raise ManifestError(f"{skill_dir.name}: missing {MANIFEST}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ManifestError(f"{skill_dir.name}/{MANIFEST}: {exc}") from None
    where = f"{skill_dir.name}/{MANIFEST}"
    unknown = set(data) - set(_SCHEMA)
    if unknown:
        raise ManifestError(f"{where}: unknown table(s) {sorted(unknown)}")
    for table, keys in _SCHEMA.items():
        entries = data.get(table, {})
        for entry in entries if isinstance(entries, list) else [entries]:
            if not isinstance(entry, dict):
                raise ManifestError(f"{where}: [{table}] must be a table")
            extra = set(entry) - keys
            if extra:
                raise ManifestError(f"{where}: unknown key(s) {sorted(extra)} in [{table}]")

    name, summary = (_str(data.get("skill", {}), key, f"{where} [skill]") for key in ("name", "summary"))
    deps, budget, package, files = (data.get(k, {}) for k in ("dependencies", "budget", "package", "files"))
    manifest = Manifest(name=name, path=path, summary=summary)
    manifest.requires = _strings(deps.get("requires", []), f"{where} dependencies.requires")
    manifest.optional = _strings(deps.get("optional", []), f"{where} dependencies.optional")
    for key in ("skill_md_kb", "doc_kb"):
        if key in budget:
            if not isinstance(budget[key], int | float) or budget[key] <= 0:
                raise ManifestError(f"{where} budget.{key} must be a positive number")
            setattr(manifest, key, float(budget[key]))
    manifest.exclude = _strings(package.get("exclude", []), f"{where} package.exclude")
    for key, meaning in (("tool_loaded", "what reads them"), ("unlinked", "why nothing references them yet")):
        table = files.get(key, {})
        if not isinstance(table, dict) or not all(isinstance(v, str) and v for v in table.values()):
            raise ManifestError(f"{where} files.{key} must map globs to a note on {meaning}")
        setattr(manifest, key, table)

    clis = data.get("cli", [])
    if not isinstance(clis, list):
        raise ManifestError(f"{where}: use [[cli]] for command-line tools")
    for i, cli in enumerate(clis):
        w = f"{where} cli[{i}]"
        manifest.clis.append(
            Cli(
                name=_str(cli, "name", w),
                sources=_strings(cli.get("sources"), f"{w}.sources"),
                define=_regex(cli, "define", w),
                mention=_regex(cli, "mention", w),
            )
        )

    entries = data.get("provenance", [])
    if not isinstance(entries, list):
        raise ManifestError(f"{where}: use [[provenance]] entries")
    for i, entry in enumerate(entries):
        w = f"{where} provenance[{i}]"
        record = Provenance(
            files=_str(entry, "files", w),
            source=_str(entry, "source", w),
            status=_str(entry, "status", w),
            **{k: _str(entry, k, w, required=False) for k in ("license", "generator", "origin", "note")},
        )
        if record.source not in SOURCES:
            raise ManifestError(f"{w}.source must be one of {SOURCES}")
        if record.status not in STATUSES:
            raise ManifestError(f"{w}.status must be one of {STATUSES}")
        manifest.provenance.append(record)
    return manifest


def load_all(skills_dir: Path) -> dict[str, Manifest]:
    """Load every skill's manifest and check that names and dependencies are consistent."""
    manifests: dict[str, Manifest] = {}
    for skill_dir in sorted(p for p in skills_dir.iterdir() if (p / "SKILL.md").is_file()):
        manifest = load(skill_dir)
        if manifest.name != skill_dir.name:
            raise ManifestError(f"{skill_dir.name}/{MANIFEST}: name {manifest.name!r} does not match its directory")
        manifests[manifest.name] = manifest
    for manifest in manifests.values():
        for dep in manifest.requires + manifest.optional:
            if dep not in manifests:
                raise ManifestError(f"{manifest.name}/{MANIFEST}: depends on unknown skill {dep!r}")
            if dep == manifest.name:
                raise ManifestError(f"{manifest.name}/{MANIFEST}: depends on itself")
    _check_cycles(manifests)
    return manifests


def _check_cycles(manifests: dict[str, Manifest]) -> None:
    state: dict[str, int] = {}

    def visit(name: str, chain: list[str]) -> None:
        if state.get(name) == 1:
            raise ManifestError(f"dependency cycle: {' -> '.join(chain + [name])}")
        if state.get(name) == 2:
            return
        state[name] = 1
        for dep in manifests[name].requires:
            visit(dep, chain + [name])
        state[name] = 2

    for name in manifests:
        visit(name, [])
