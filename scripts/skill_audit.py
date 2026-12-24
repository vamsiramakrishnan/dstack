#!/usr/bin/env python3
"""Audit the skills under ``skills/`` against their ``skill.toml`` manifests.

Checks, per skill:

- manifest    skill.toml parses, its name matches the directory and SKILL.md, dependencies exist
- frontmatter SKILL.md has a name and a description that says when to use it and when not to
- links       Markdown links resolve inside the skill or a declared sibling, and their #anchors exist
- paths       paths written in code spans resolve; project files are written <project>/..., sibling
              files <sibling-skill>/...
- orphans     every shipped file is reachable from SKILL.md or declared in [files] tool_loaded
              (read by a tool) or unlinked (a known gap, reported as a warning), and every
              declared glob still matches a file
- budget      SKILL.md and every document it reaches stay within [budget]
- commands    every documented subcommand of a declared CLI exists in that CLI's source
- agents      no step relies on a tool or folder that only one coding agent has
- provenance  every media file has a [[provenance]] entry; unknown or unverified entries warn
- examples    fenced blocks tagged ``skill-audit:run`` run successfully from a scratch copy of the
              skill directory (with --run-examples)

Errors exit 1; warnings are reported but pass unless --strict is given.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skill_manifest import Manifest, ManifestError, glob_match, load_all  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {"node_modules", "__pycache__", ".git"}
SKIP_SUFFIXES = {".pyc"}
MEDIA = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".avif",
    ".bmp",
    ".tif",
    ".tiff",
    ".svg",
    ".ico",
    ".mp4",
    ".webm",
    ".mov",
    ".wav",
    ".mp3",
    ".ogg",
    ".flac",
    ".m4a",
    ".glb",
    ".gltf",
    ".hdr",
    ".exr",
    ".ktx2",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
}
# Top-level names that make a written path look like a file inside the skill.
INTERNAL_DIRS = {
    "subskills",
    "references",
    "resources",
    "agents",
    "assets",
    "examples",
    "sdk",
    "scripts",
    "bin",
    "runtime",
    "evals",
    "tests",
    "test",
    "templates",
    "data",
}
PROJECT_PREFIX = "<project>/"
RUN_TAG = "skill-audit:run"
# Tools and folders that only Antigravity has. A step that relies on one fails in every other agent.
ONE_AGENT = re.compile(r"(?:define|invoke)_subagent|image-generator|generate_image|\.gemini/config")
# Tools that Antigravity has dropped. A hook or a step that names only these does nothing there, and says nothing.
RETIRED = re.compile(r"view_file|get_skill_resources|write_to_file|replace_file_content")
CURRENT = re.compile(r"\b(?:read|write|edit)_file\b")

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)|!\[[^\]]*\]\(([^)\s]+)\)")
SPAN_RE = re.compile(r"`([^`\n]+)`")
PATHLIKE_RE = re.compile(r"^(?:<project>/|\.\./|\./)?[\w.@$-]+(?:/[\w.*@{}|-]+)+/?$")
_DIRS = "|".join(sorted(INTERNAL_DIRS))
BARE_RE = re.compile(rf"(?<![\w/.<`-])((?:{_DIRS})/[\w./*-]+\.(?:md|json|html|js|mjs|py))")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(```+|~~~+)(.*)$")


@dataclass
class Finding:
    severity: str  # "error" | "warning"
    rule: str
    skill: str
    file: str
    line: int
    message: str


@dataclass
class Doc:
    """A Markdown file split into prose lines (with line numbers) and fenced code blocks."""

    prose: list[tuple[int, str]]
    blocks: list[tuple[int, str, str]]  # (first line, info string, body)

    @classmethod
    def parse(cls, text: str) -> Doc:
        prose, blocks, fence, info, body, start = [], [], None, "", [], 0
        for n, line in enumerate(text.splitlines(), 1):
            m = FENCE_RE.match(line)
            if fence is None and m:
                fence, info, body, start = m.group(1)[0] * 3, m.group(2).strip(), [], n
            elif fence is not None and line.strip().startswith(fence):
                blocks.append((start, info, "\n".join(body)))
                fence = None
            elif fence is not None:
                body.append(line)
            else:
                prose.append((n, line))
        return cls(prose, blocks)


def heading_slugs(text: str) -> set[str]:
    """GitHub-style anchors for every heading, including -1, -2 suffixes for repeats."""
    seen: dict[str, int] = defaultdict(int)
    slugs = set()
    for _, line in Doc.parse(text).prose:
        m = HEADING_RE.match(line)
        if not m:
            continue
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", m.group(2))
        slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        slugs.add(slug if not seen[slug] else f"{slug}-{seen[slug]}")
        seen[slug] += 1
    return slugs


class SkillAudit:
    def __init__(self, skills_dir: Path, manifests: dict[str, Manifest], run_examples: bool = False):
        self.skills_dir = skills_dir
        self.manifests = manifests
        self.run_examples = run_examples
        self.examples_run = 0
        self.findings: list[Finding] = []
        self.stats: dict[str, dict] = {}
        self._slug_cache: dict[Path, set[str]] = {}
        self._files: dict[str, list[Path]] = {}

    # -- helpers -------------------------------------------------------------------------------
    def add(self, severity: str, rule: str, skill: str, file: str, line: int, message: str) -> None:
        self.findings.append(Finding(severity, rule, skill, file, line, message))

    def files(self, skill: str) -> list[Path]:
        """The skill's files: tracked or new-but-not-ignored in git, or every file outside a git checkout."""
        if skill not in self._files:
            root = self.skills_dir / skill
            listed = self._git_files(root)
            candidates = listed if listed is not None else [p for p in root.rglob("*") if p.is_file()]
            self._files[skill] = sorted(
                p
                for p in candidates
                if p.is_file() and not SKIP_PARTS & set(p.relative_to(root).parts) and p.suffix not in SKIP_SUFFIXES
            )
        return self._files[skill]

    @staticmethod
    def _git_files(root: Path) -> list[Path] | None:
        try:
            out = subprocess.run(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."],
                cwd=root,
                capture_output=True,
                check=True,
            ).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
        return [root / name for name in out.decode().split("\0") if name]

    def rel(self, skill: str, path: Path) -> str:
        return path.relative_to(self.skills_dir / skill).as_posix()

    def slugs(self, path: Path) -> set[str]:
        if path not in self._slug_cache:
            self._slug_cache[path] = heading_slugs(path.read_text(encoding="utf-8", errors="replace"))
        return self._slug_cache[path]

    def owner(self, path: Path) -> str | None:
        try:
            return path.relative_to(self.skills_dir).parts[0]
        except ValueError:
            return None

    # -- resolution ----------------------------------------------------------------------------
    def resolve(self, skill: str, doc: Path, ref: str, *, link: bool) -> tuple[str, list[Path], str]:
        """Classify a reference. Returns (kind, targets, detail).

        kind: internal | sibling | project | ignore | missing | escapes | undeclared
        """
        root = self.skills_dir / skill
        if ref.startswith(PROJECT_PREFIX):
            return "project", [], ""
        if any(tok in ref for tok in ("<", ">", "{", "}", "|", "...", "…", "$")):
            return "ignore", [], ""
        ref = ref.rstrip("/")
        first = ref.split("/")[0]
        siblings = self.manifests[skill].requires + self.manifests[skill].optional
        if not link and first in self.manifests and first != skill:
            if first not in siblings:
                return "undeclared", [], first
            return self._glob_or_path(self.skills_dir, ref, "sibling")
        candidates = [doc.parent / ref] if link else [doc.parent / ref, root / ref]
        if (
            not link
            and first not in INTERNAL_DIRS | {p.name for p in root.iterdir() if p.is_dir()}
            and not ref.startswith("../")
        ):
            return "ignore", [], ""
        for cand in candidates:
            kind, targets, detail = self._glob_or_path(cand.parent, cand.name, "internal")
            if targets:
                resolved = targets[0].resolve()
                owner = self.owner(resolved)
                if owner is None:
                    return "escapes", [], ""
                if owner != skill:
                    if owner not in siblings:
                        return "undeclared", [], owner
                    return "sibling", targets, ""
                return kind, targets, ""
        return "missing", [], ""

    @staticmethod
    def _glob_or_path(base: Path, ref: str, kind: str) -> tuple[str, list[Path], str]:
        if "*" in ref:
            matches = sorted(base.glob(ref))
            return (kind, matches, "") if matches else ("missing", [], "")
        target = base / ref
        return (kind, [target], "") if target.exists() else ("missing", [], "")

    def references(self, doc: Path) -> list[tuple[int, str, bool]]:
        """Every (line, reference, is_link) in a Markdown document's prose."""
        refs = []
        for n, line in Doc.parse(doc.read_text(encoding="utf-8", errors="replace")).prose:
            for m in LINK_RE.finditer(line):
                target = m.group(1) or m.group(2)
                if not re.match(r"^[a-z][a-z0-9+.-]*:", target) and not target.startswith("#"):
                    refs.append((n, unquote(target), True))
                elif target.startswith("#"):
                    refs.append((n, target, True))
            stripped = LINK_RE.sub("", line)
            for m in SPAN_RE.finditer(stripped):
                span = m.group(1).strip()
                if PATHLIKE_RE.match(span):
                    refs.append((n, span, False))
            for m in BARE_RE.finditer(SPAN_RE.sub("", stripped)):
                refs.append((n, m.group(1), False))
        return refs

    # -- rules ---------------------------------------------------------------------------------
    def audit(self) -> None:
        commands = self.collect_commands()
        for skill in self.manifests:
            self.check_frontmatter(skill)
            reached = self.check_references(skill)
            self.check_orphans(skill, reached)
            self.check_budget(skill, reached)
            self.check_provenance(skill)
            self.check_commands(skill, commands)
            self.check_agents(skill)
            self.check_retired_tools(skill)
            if self.run_examples:
                self.check_examples(skill)

    def check_frontmatter(self, skill: str) -> None:
        text = (self.skills_dir / skill / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not m:
            self.add("error", "frontmatter", skill, "SKILL.md", 1, "missing YAML frontmatter")
            return
        fm = m.group(1)
        name = re.search(r"^name:\s*['\"]?([^'\"\n]+)", fm, re.M)
        if not name or name.group(1).strip() != skill:
            self.add("error", "frontmatter", skill, "SKILL.md", 2, f"frontmatter name must be {skill!r}")
        desc = re.search(r"^description:\s*(['\"])(.*)\1\s*$", fm, re.M)
        if not desc:
            self.add("error", "frontmatter", skill, "SKILL.md", 3, "frontmatter needs a quoted description")
            return
        text_ = desc.group(2)
        if len(text_) > 1024:
            self.add("error", "frontmatter", skill, "SKILL.md", 3, f"description is {len(text_)} chars (max 1024)")
        for phrase in ("Use when", "Do not use for"):
            if phrase not in text_:
                self.add("error", "frontmatter", skill, "SKILL.md", 3, f"description should say {phrase!r}")

    def check_references(self, skill: str) -> dict[Path, int]:
        """Validate links and paths while walking the document graph; return reached files and depth."""
        root = self.skills_dir / skill
        entry = root / "SKILL.md"
        reached: dict[Path, int] = {entry: 0}
        queue = [entry]
        while queue:
            doc = queue.pop(0)
            if doc.suffix != ".md":
                continue
            rel_doc = self.rel(skill, doc)
            for line, ref, is_link in self.references(doc):
                path, _, anchor = ref.partition("#") if is_link else (ref, "", "")
                if is_link and not path:
                    if anchor and anchor not in self.slugs(doc):
                        self.add("error", "links", skill, rel_doc, line, f"no heading for anchor #{anchor}")
                    continue
                kind, targets, detail = self.resolve(skill, doc, path, link=is_link)
                rule = "links" if is_link else "paths"
                if kind == "missing":
                    hint = (
                        ""
                        if is_link
                        else (
                            f"; write {PROJECT_PREFIX}{path} for a file in the user's project, "
                            "or <sibling-skill>/... for a file in another skill"
                        )
                    )
                    self.add("error", rule, skill, rel_doc, line, f"{ref} does not exist{hint}")
                elif kind == "escapes":
                    self.add(
                        "error",
                        rule,
                        skill,
                        rel_doc,
                        line,
                        f"{ref} points outside the skills directory and breaks once the skill is installed",
                    )
                elif kind == "undeclared":
                    self.add(
                        "error",
                        rule,
                        skill,
                        rel_doc,
                        line,
                        f"{ref} uses skill {detail!r}, which skill.toml does not list in [dependencies]",
                    )
                if anchor and targets and targets[0].suffix == ".md" and anchor not in self.slugs(targets[0]):
                    self.add("error", "links", skill, rel_doc, line, f"{path} has no heading for anchor #{anchor}")
                if kind != "internal":
                    continue
                for target in targets:
                    files = [target] if target.is_file() else [p for p in self.files(skill) if target in p.parents]
                    for f in files:
                        if f not in reached:
                            reached[f] = reached[doc] + 1
                            queue.append(f)
        return reached

    def check_orphans(self, skill: str, reached: dict[Path, int]) -> None:
        manifest = self.manifests[skill]
        all_files = self.files(skill)
        rels = [self.rel(skill, f) for f in all_files]
        for key in ("tool_loaded", "unlinked"):
            for pattern in getattr(manifest, key):
                if not any(glob_match(pattern, r) for r in rels):
                    self.add("error", "orphans", skill, "skill.toml", 0, f"{key} glob {pattern!r} matches no file")
        for pattern in manifest.exclude:
            if not any(glob_match(pattern, r) for r in rels):
                self.add("warning", "orphans", skill, "skill.toml", 0, f"package.exclude {pattern!r} matches no file")
        for f, rel in zip(all_files, rels):
            if f in reached or rel == "skill.toml" or manifest.excluded(rel):
                continue
            if any(glob_match(pattern, rel) for pattern in manifest.tool_loaded):
                continue
            known = next((note for pattern, note in manifest.unlinked.items() if glob_match(pattern, rel)), None)
            if known is not None:
                self.add("warning", "orphans", skill, rel, 0, f"nothing references this file: {known}")
                continue
            self.add(
                "error",
                "orphans",
                skill,
                rel,
                0,
                "not reachable from SKILL.md and not declared in [files] tool_loaded or unlinked",
            )
        shipped = [f for f, r in zip(all_files, rels) if not manifest.excluded(r)]
        self.stats.setdefault(skill, {}).update(
            files=len(all_files),
            shipped_files=len(shipped),
            shipped_kb=round(sum(f.stat().st_size for f in shipped) / 1024, 1),
            excluded_kb=round(sum(f.stat().st_size for f in all_files if f not in shipped) / 1024, 1),
        )

    def check_budget(self, skill: str, reached: dict[Path, int]) -> None:
        manifest = self.manifests[skill]
        entry = self.skills_dir / skill / "SKILL.md"
        entry_kb = entry.stat().st_size / 1024
        if entry_kb > manifest.skill_md_kb:
            self.add(
                "error",
                "budget",
                skill,
                "SKILL.md",
                0,
                f"SKILL.md is {entry_kb:.1f} KB, over its {manifest.skill_md_kb:g} KB budget",
            )
        docs = [(f.stat().st_size / 1024, f) for f in reached if f.suffix == ".md" and f != entry]
        for kb, f in docs:
            if kb > manifest.doc_kb:
                self.add(
                    "error",
                    "budget",
                    skill,
                    self.rel(skill, f),
                    0,
                    f"{kb:.1f} KB, over the {manifest.doc_kb:g} KB budget for a document SKILL.md reaches",
                )
        largest = max(docs, default=(0, None))
        self.stats.setdefault(skill, {}).update(
            skill_md_kb=round(entry_kb, 1),
            skill_md_tokens=round(entry.stat().st_size / 4),
            reachable_docs=len(docs),
            reachable_docs_kb=round(sum(kb for kb, _ in docs), 1),
            largest_doc=f"{self.rel(skill, largest[1])} ({largest[0]:.1f} KB)" if largest[1] else "-",
        )

    def check_provenance(self, skill: str) -> None:
        manifest = self.manifests[skill]
        used = defaultdict(int)
        for f in self.files(skill):
            rel = self.rel(skill, f)
            if f.suffix.lower() not in MEDIA or manifest.excluded(rel):
                continue
            entries = [p for p in manifest.provenance if glob_match(p.files, rel)]
            if not entries:
                self.add("error", "provenance", skill, rel, 0, "media file has no [[provenance]] entry in skill.toml")
                continue
            for p in entries:
                used[p.files] += 1
            entry = entries[0]
            if entry.source == "unknown" or entry.status == "unverified":
                self.add(
                    "warning",
                    "provenance",
                    skill,
                    rel,
                    0,
                    f"provenance is {entry.source}/{entry.status}" + (f": {entry.note}" if entry.note else ""),
                )
        for p in manifest.provenance:
            matches = [f for f in self.files(skill) if glob_match(p.files, self.rel(skill, f))]
            if not matches:
                self.add("error", "provenance", skill, "skill.toml", 0, f"provenance glob {p.files!r} matches no file")
            elif not used[p.files] and not any(f.suffix.lower() in MEDIA for f in matches):
                if p.source == "unknown" or p.status == "unverified":
                    for f in matches:
                        self.add(
                            "warning",
                            "provenance",
                            skill,
                            self.rel(skill, f),
                            0,
                            f"provenance is {p.source}/{p.status}" + (f": {p.note}" if p.note else ""),
                        )

    def collect_commands(self) -> dict[str, tuple[str, re.Pattern[str], set[str]]]:
        commands: dict[str, tuple[str, re.Pattern[str], set[str]]] = {}
        for skill, manifest in self.manifests.items():
            for cli in manifest.clis:
                names: set[str] = set()
                root = self.skills_dir / skill
                sources = [p for pattern in cli.sources for p in sorted(root.glob(pattern))]
                if not sources:
                    self.add("error", "commands", skill, "skill.toml", 0, f"cli {cli.name!r}: sources match no file")
                for src in sources:
                    for m in cli.define.finditer(src.read_text(encoding="utf-8", errors="replace")):
                        for group in (g for g in m.groups() if g) if m.groups() else [m.group(0)]:
                            quoted = re.findall(r"[\"']([\w-]+)[\"']", group)
                            names.update(quoted or [group])
                if sources and not names:
                    self.add("error", "commands", skill, "skill.toml", 0, f"cli {cli.name!r}: define finds no command")
                commands[cli.name] = (skill, cli.mention, names)
        return commands

    def check_commands(self, skill: str, commands: dict[str, tuple[str, re.Pattern[str], set[str]]]) -> None:
        for doc in (f for f in self.files(skill) if f.suffix == ".md"):
            rel = self.rel(skill, doc)
            if self.manifests[skill].excluded(rel):
                continue
            parsed = Doc.parse(doc.read_text(encoding="utf-8", errors="replace"))
            code = [(n, m.group(1)) for n, line in parsed.prose for m in SPAN_RE.finditer(line)]
            for start, _info, body in parsed.blocks:
                code += [(start + i + 1, line) for i, line in enumerate(body.splitlines())]
            for n, text in code:
                for cli_name, (owner, mention, names) in commands.items():
                    for m in mention.finditer(text):
                        for word in re.split(r"[|,]", m.group(1)):
                            if word and word not in names:
                                self.add(
                                    "error",
                                    "commands",
                                    skill,
                                    rel,
                                    n,
                                    f"{cli_name} has no command {word!r} (defined in {owner})",
                                )

    def check_agents(self, skill: str) -> None:
        for doc in (f for f in self.files(skill) if f.suffix == ".md"):
            for n, line in enumerate(doc.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                found = ONE_AGENT.search(line)
                if found and "Antigravity" not in line:
                    hint = "say what to do in any agent, or name Antigravity on this line"
                    self.add(
                        "error", "agents", skill, self.rel(skill, doc), n, f"only Antigravity has {found[0]}: {hint}"
                    )

    def check_retired_tools(self, skill: str) -> None:
        for doc in self.files(skill):
            if doc.suffix not in {".md", ".json", ".py"} or "tests" in doc.relative_to(self.skills_dir / skill).parts:
                continue
            for n, line in enumerate(doc.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                found = RETIRED.search(line)
                if found and not CURRENT.search(line):
                    hint = (
                        "name read_file, write_file or edit_file (the old name may stay beside it for older versions)"
                    )
                    self.add("error", "agents", skill, self.rel(skill, doc), n, f"no agent has {found[0]} now: {hint}")

    def check_examples(self, skill: str) -> None:
        """Run tagged blocks in a scratch copy of the skill, so they work as written for an installed skill."""
        root = (self.skills_dir / skill).resolve()
        for doc in (f for f in self.files(skill) if f.suffix == ".md"):
            for start, info, body in Doc.parse(doc.read_text(encoding="utf-8", errors="replace")).blocks:
                if RUN_TAG not in info.split():
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    copy = Path(tmp) / skill
                    shutil.copytree(root, copy, ignore=shutil.ignore_patterns(*SKIP_PARTS, "*.pyc"))
                    # The example's python3 is the Python that runs the audit, with the same packages.
                    path = f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '')}"
                    env = {**os.environ, "SKILLS": str(root.parent), "PATH": path, "TMPDIR": tmp}
                    self.examples_run += 1
                    try:
                        proc = subprocess.run(
                            ["bash", "-euo", "pipefail", "-c", body],
                            cwd=copy,
                            env=env,
                            capture_output=True,
                            text=True,
                            timeout=300,
                        )
                    except subprocess.TimeoutExpired:
                        self.add("error", "examples", skill, self.rel(skill, doc), start, "example timed out")
                        continue
                if proc.returncode:
                    tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
                    self.add(
                        "error",
                        "examples",
                        skill,
                        self.rel(skill, doc),
                        start,
                        f"example exited {proc.returncode}: {' | '.join(tail)}",
                    )


# -- reporting ---------------------------------------------------------------------------------
def render_text(audit: SkillAudit) -> str:
    out = []
    for f in sorted(audit.findings, key=lambda f: (f.severity != "error", f.skill, f.file, f.line)):
        loc = f"{f.skill}/{f.file}" + (f":{f.line}" if f.line else "")
        out.append(f"{f.severity:7s} {f.rule:11s} {loc}: {f.message}")
    errors = sum(f.severity == "error" for f in audit.findings)
    warnings = len(audit.findings) - errors
    ran = f", {audit.examples_run} example(s) run" if audit.run_examples else ""
    out.append(f"\n{len(audit.manifests)} skills audited: {errors} error(s), {warnings} warning(s){ran}")
    return "\n".join(out)


def render_markdown(audit: SkillAudit) -> str:
    errors = [f for f in audit.findings if f.severity == "error"]
    warnings = [f for f in audit.findings if f.severity == "warning"]
    lines = [
        "## Skill audit",
        "",
        f"**{len(errors)} error(s), {len(warnings)} warning(s)** across {len(audit.manifests)} skills.",
        "",
        "| Skill | SKILL.md | Docs it reaches | Largest doc | Shipped | Left out of installs |",
        "|---|---|---|---|---|---|",
    ]
    for skill, s in audit.stats.items():
        lines.append(
            f"| {skill} | {s['skill_md_kb']} KB (~{s['skill_md_tokens']} tokens) | {s['reachable_docs']} docs, "
            f"{s['reachable_docs_kb']} KB | {s['largest_doc']} | {s['shipped_files']} files, {s['shipped_kb']} KB "
            f"| {s['excluded_kb']} KB |"
        )
    for title, group in (("Errors", errors), ("Warnings", warnings)):
        if group:
            lines += ["", f"### {title}", ""]
            for f in group:
                loc = f"{f.skill}/{f.file}" + (f":{f.line}" if f.line else "")
                lines.append(f"- `{loc}` ({f.rule}): {f.message}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills", type=Path, default=ROOT / "skills", help="Directory of skills (default: skills/).")
    parser.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    parser.add_argument(
        "--summary",
        type=Path,
        help="Also append a Markdown report to this file (defaults to $GITHUB_STEP_SUMMARY when set).",
    )
    parser.add_argument("--run-examples", action="store_true", help=f"Run fenced blocks tagged {RUN_TAG}.")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings as well as errors.")
    args = parser.parse_args(argv)

    skills_dir = args.skills.resolve()
    try:
        manifests = load_all(skills_dir)
    except ManifestError as exc:
        print(f"error   manifest    {exc}", file=sys.stderr)
        return 1
    audit = SkillAudit(skills_dir, manifests, run_examples=args.run_examples)
    audit.audit()

    if args.format == "json":
        print(json.dumps({"findings": [asdict(f) for f in audit.findings], "stats": audit.stats}, indent=2))
    elif args.format == "markdown":
        print(render_markdown(audit))
    else:
        print(render_text(audit))
    summary = args.summary or (
        Path(os.environ["GITHUB_STEP_SUMMARY"]) if os.environ.get("GITHUB_STEP_SUMMARY") else None
    )
    if summary:
        with summary.open("a", encoding="utf-8") as fh:
            fh.write(render_markdown(audit))

    if args.run_examples and not audit.examples_run:
        print(f"error   examples    no code block is tagged {RUN_TAG}, so no example ran", file=sys.stderr)
        return 1
    failing = {"error", "warning"} if args.strict else {"error"}
    return 1 if any(f.severity in failing for f in audit.findings) else 0


if __name__ == "__main__":
    sys.exit(main())
