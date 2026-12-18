#!/usr/bin/env python3
"""Validate a local skill without executing it or disclosing its contents."""

from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from pathlib import Path, PureWindowsPath

if __package__:
    from .doctor_links import local_paths
else:
    from doctor_links import local_paths


MAX_BYTES = 2 * 1024 * 1024
MAX_LINKS = 2048


def _metadata(front: str, folder: str) -> list[str]:
    try:
        import yaml
    except ImportError:
        return ["Validation requires PyYAML. Check requirements.txt."]

    class SkillLoader(yaml.SafeLoader):
        # Bound YAML nesting and avoid alias expansion. Duplicate fields must
        # not silently replace a name, description or nested policy value.
        depth = 0

        def compose_node(self, parent, index):
            if self.depth >= 32 or self.check_event(yaml.AliasEvent):
                raise yaml.YAMLError
            self.depth += 1
            try:
                return super().compose_node(parent, index)
            finally:
                self.depth -= 1

        def construct_mapping(self, node, deep=False):
            mapping = super().construct_mapping(node, deep=deep)
            if len(mapping) != len(node.value):
                raise yaml.YAMLError
            return mapping

    try:
        data = yaml.load(front, Loader=SkillLoader)
    except (yaml.YAMLError, TypeError, ValueError, OverflowError, RecursionError):
        return ["Invalid YAML, duplicate fields, excessive nesting, or unsupported aliases."]
    if not isinstance(data, dict):
        return ["YAML must be a mapping."]
    issues = []
    name = data.get("name")
    if not (isinstance(name, str) and len(name) <= 64 and
            re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)):
        issues.append("name must contain 1–64 lowercase letters or digits with optional single hyphens between groups.")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        issues.append("description must be nonblank text of 1–1024 characters.")
    if "compatibility" in data:
        value = data["compatibility"]
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            issues.append("compatibility must be nonblank text of 1–500 characters.")
    if "metadata" in data and not isinstance(data["metadata"], dict):
        issues.append("metadata must be a mapping.")
    if name != folder:
        issues.append("name must match the directory name.")
    return issues


def _reserved(part: str) -> bool:
    if hasattr(os.path, "isreserved"):
        return os.path.isreserved(part)
    return PureWindowsPath(part).is_reserved()


def _is_link(info: os.stat_result) -> bool:
    return bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or stat.S_ISLNK(info.st_mode))


def _check_path(root: Path, value: str) -> str:
    parts = value.split("/")
    if (PureWindowsPath(value).anchor or ":" in value or ".." in parts or
            any(ord(char) < 32 for char in value) or
            any(part not in ("", ".") and (part.endswith((" ", ".")) or
                _reserved(part)) for part in parts)):
        return "uses an unsafe path or escapes the root"
    candidate = root
    try:
        for part in parts:
            if part in ("", "."):
                continue
            candidate = candidate / part
            if _is_link(candidate.lstat()):
                return "was skipped due to a link or reparse point"
        if not candidate.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
            return "escapes the root"
    except (OSError, ValueError, RuntimeError):
        return "is missing or inaccessible"
    return ""


def inspect_skill(root: Path) -> tuple[list[str], list[str]]:
    root = root.absolute()
    try:
        if os.name == "nt" and any(_is_link(parent.lstat()) for parent in reversed(root.parents)):
            return ["Skipped inspection because a parent of the root is a link or reparse point."], []
        if _is_link(root.lstat()):
            return ["Skipped inspection because the root is a link or reparse point."], []
        if problem := _check_path(root, "SKILL.md"):
            return ["SKILL.md " + problem], []
        skill_file = root / "SKILL.md"
        if not skill_file.is_file():
            return ["SKILL.md must be a regular file."], []
        with skill_file.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return ["Skipped inspection because SKILL.md exceeds 2 MiB."], []
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeError, ValueError):
        return ["Cannot read SKILL.md as UTF-8."], []

    lines = text.splitlines()
    notes = ["SKILL.md exceeds the recommended 500 lines. Consider loading references on demand."] if len(lines) > 500 else []
    if not lines or lines[0].rstrip() != "---":
        return ["SKILL.md must begin with YAML front matter."], notes
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    if end is None:
        return ["Missing closing delimiter for YAML front matter."], notes
    errors = _metadata("\n".join(lines[1:end]), root.name)
    paths = local_paths("\n".join(lines[end + 1:]))
    if len(paths) > MAX_LINKS:
        errors.append("More than 2048 local references. Validation is incomplete.")
    for number, value in enumerate(paths[:MAX_LINKS], 1):
        if issue := _check_path(root, value):
            errors.append(f"Local reference #{number} {issue}.")
    return errors, notes


def validate(root: Path) -> list[str]:
    return inspect_skill(root)[0]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Check skill YAML and local static references.")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    errors, notes = inspect_skill(Path(args.root))
    for note in notes:
        print("Advisory", note)
    print("VALIDATION FAILED" if errors else "VALIDATION PASSED")
    for error in errors:
        print("-", error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
