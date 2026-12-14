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
        return ["缺少 PyYAML，无法完成校验。请检查 requirements.txt。"]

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
        return ["YAML 无效、字段重复、嵌套过深或含不支持的别名。"]
    if not isinstance(data, dict):
        return ["YAML 须为字段映射。"]
    issues = []
    name = data.get("name")
    if not (isinstance(name, str) and len(name) <= 64 and
            re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name)):
        issues.append("name 须为 1–64 位小写字母或数字，可用单个连字符分段。")
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        issues.append("description 须为 1–1024 个字符的非空文本。")
    if "compatibility" in data:
        value = data["compatibility"]
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            issues.append("compatibility 须为 1–500 个字符的文本。")
    if "metadata" in data and not isinstance(data["metadata"], dict):
        issues.append("metadata 须为字段映射。")
    if name != folder:
        issues.append("name 和目录名不一致。")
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
        return "路径不安全或越界"
    candidate = root
    try:
        for part in parts:
            if part in ("", "."):
                continue
            candidate = candidate / part
            if _is_link(candidate.lstat()):
                return "跳过链接或重解析点"
        if not candidate.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
            return "路径越界"
    except (OSError, ValueError, RuntimeError):
        return "缺失或不可访问"
    return ""


def inspect_skill(root: Path) -> tuple[list[str], list[str]]:
    root = root.absolute()
    try:
        if os.name == "nt" and any(_is_link(parent.lstat()) for parent in reversed(root.parents)):
            return ["根目录的上级包含链接或重解析点，未检查。"], []
        if _is_link(root.lstat()):
            return ["根目录为链接或重解析点，未检查。"], []
        if problem := _check_path(root, "SKILL.md"):
            return ["SKILL.md " + problem], []
        skill_file = root / "SKILL.md"
        if not skill_file.is_file():
            return ["SKILL.md 须为普通文件。"], []
        with skill_file.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return ["SKILL.md 超过 2 MiB，未检查。"], []
        text = raw.decode("utf-8-sig")
    except (OSError, UnicodeError, ValueError):
        return ["无法读取 UTF-8 格式的 SKILL.md。"], []

    lines = text.splitlines()
    notes = ["SKILL.md 超过建议的 500 行，请评估按需加载。"] if len(lines) > 500 else []
    if not lines or lines[0].rstrip() != "---":
        return ["SKILL.md 须以 YAML 头开始。"], notes
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip() == "---"), None)
    if end is None:
        return ["YAML 头缺少结束标记。"], notes
    errors = _metadata("\n".join(lines[1:end]), root.name)
    paths = local_paths("\n".join(lines[end + 1:]))
    if len(paths) > MAX_LINKS:
        errors.append("本地引用超过 2048 个，未完成校验。")
    for number, value in enumerate(paths[:MAX_LINKS], 1):
        if issue := _check_path(root, value):
            errors.append(f"本地引用 #{number} {issue}。")
    return errors, notes


def validate(root: Path) -> list[str]:
    return inspect_skill(root)[0]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="检查技能 YAML 和本地静态引用。")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    errors, notes = inspect_skill(Path(args.root))
    for note in notes:
        print("建议", note)
    print("VALIDATION FAILED" if errors else "VALIDATION PASSED")
    for error in errors:
        print("-", error)
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
