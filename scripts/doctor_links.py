"""Extract static local Markdown dependencies without filesystem access."""

from __future__ import annotations

import re
from pathlib import PureWindowsPath
from urllib.parse import unquote


_FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})")
_LINK = re.compile(
    r"\]\(\s*(?:<([^>\r\n]{1,2048})>|((?:[^\s()]|\([^()\s]{0,256}\)){1,2048}))"
    r"""(?:\s+["'][^"'\r\n]{0,1024}["'])?\s*\)"""
)
_REFERENCE = re.compile(r"^ {0,3}\[[^\]\r\n]{1,512}\]:\s*(?:<([^>]+)>|(\S+))")
_CODE = re.compile(r"(?<!\x60)\x60([^\x60\r\n]{1,2048})\x60(?!\x60)")
# Bare filenames such as AGENTS.md usually illustrate the subject of an audit.
_RESOURCE = re.compile(r"^(?:\.\.?/)*(?:references|scripts|assets|agents)/", re.I)
_URI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def local_paths(text: str, *, inline=None) -> list[str]:
    """Keep absolute local paths so validation can reject them without I/O."""
    seen = {}
    explicit = set()
    fence = ""
    for line in text.splitlines():
        marker = _FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not line[marker.end():].strip():
                fence = ""
            continue
        if marker:
            fence = marker[1]
            continue
        links = [m[1] or m[2] for m in _LINK.finditer(line)]
        if match := _REFERENCE.match(line):
            links.append(match[1] or match[2])
        if inline is not None:
            for link in links:
                key = link.split("#", 1)[0].split("?", 1)[0].strip()
                explicit.add(unquote(key).replace(chr(92), "/"))
        for match in _CODE.finditer(line):
            literal = match[1].strip().replace("\\", "/")
            if (_RESOURCE.match(literal) or literal.startswith(("./", "../"))) and not any(
                c in literal for c in "*{}<>|"
            ) and "." in literal.rsplit("/", 1)[-1].split("#", 1)[0]:
                if inline is not None and literal.startswith("references/"):
                    inline.add(unquote(literal.split("#", 1)[0].split("?", 1)[0]))
                links.append(literal)
        for link in links:
            raw = link.split("#", 1)[0].split("?", 1)[0].strip()
            if not raw or raw.startswith("//"):
                continue
            if _URI.match(raw) and not PureWindowsPath(raw).drive and not raw.lower().startswith("file:"):
                continue
            seen[unquote(raw).replace("\\", "/")] = None
    if inline is not None:
        inline.difference_update(explicit)
    return list(seen)


def targets(text: str, *, inline=None) -> list[str]:
    """Return relative targets. Callers still check containment and links."""
    return [
        value for value in local_paths(text, inline=inline)
        if not PureWindowsPath(value).anchor and ":" not in value and "\x00" not in value
    ]
