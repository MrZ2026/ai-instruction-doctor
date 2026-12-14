"""Append-only local audit observations. No prompts, traces or file bodies."""
from __future__ import annotations

import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import tempfile

from doctor_scan import PRIVATE, checked_stat
from doctor_state import exclusive


MAX_BYTES = 8192
MAX_RECORDS = 1000
SKILL = Path(__file__).resolve().parents[1]
FIELDS = {"version", "id", "utc", "scope", "suite", "environment", "skill", "source",
          "model", "effort", "complete", "metrics", "regressions", "fixes"}
CONDITIONS = ("scope", "suite", "environment", "source", "model", "effort")
COUNTS = ("rules", "triggers", "false_triggers", "interventions", "tokens",
          "elapsed_ms", "passed", "total", "trigger_cases", "missed_triggers")
LABEL = re.compile(r"[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*")
RESERVED = re.compile(r"(?:aux|prn|nul|con|com[1-9]|lpt[1-9])(?:\..*)?")


class Invalid(ValueError):
    """Messages must not contain user-supplied strings."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


def label(text):
    require(isinstance(text, str) and 1 <= len(text) <= 32 and LABEL.fullmatch(text)
            and not RESERVED.fullmatch(text) and not text.startswith(("sk-", "ghp-", "eyj", "xox")),
            "invalid non-secret identifier")


def distinct_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def validate_metrics(metrics):
    require(isinstance(metrics, dict) and metrics and set(metrics) <= {*COUNTS, "safe"},
            "unknown or missing metrics")
    require(any(v is not None for v in metrics.values()), "no observation")
    for key in COUNTS:
        value = metrics.get(key)
        require(value is None or type(value) is int and 0 <= value <= 10**15,
                "expected a non-negative integer or null")
    require(metrics.get("safe") is None or type(metrics["safe"]) is bool,
            "safe must be boolean or null")
    for part, whole in [("passed", "total"), ("false_triggers", "triggers"),
                        ("missed_triggers", "trigger_cases")]:
        if metrics.get(part) is not None:
            require(metrics.get(whole) is not None and metrics[part] <= metrics[whole],
                    "missing or inconsistent denominator")
    if metrics.get("trigger_cases") is not None:
        require((metrics.get("triggers") or 0) + (metrics.get("missed_triggers") or 0)
                <= metrics["trigger_cases"], "trigger counts exceed test cases")


def case_scope(row):
    # True/False capture the expected trigger, independent of the observed result.
    return {key: None if status in ("pass", "fail") else status in ("tp", "fn")
            for key, status in row["cases"].items()}


def validate_cases(row):
    cases = row["cases"]
    require(isinstance(cases, dict) and cases, "missing case results")
    for key, status in cases.items():
        label(key)
        require(status in ("pass", "fail", "tp", "tn", "fp", "fn"), "invalid case result")
    results = list(cases.values())
    failed = sum(results.count(code) for code in ("fail", "fp", "fn"))
    metrics = row["metrics"]
    require(metrics.get("total") == len(cases) and metrics.get("passed") == len(cases) - failed,
            "metrics disagree with case results")
    require(not row["regressions"] or failed, "regression requires failed cases")
    triggers = dict(trigger_cases=sum(results.count(code) for code in ("tp", "tn", "fp", "fn")),
                    triggers=results.count("tp") + results.count("fp"),
                    false_triggers=results.count("fp"), missed_triggers=results.count("fn"))
    if triggers["trigger_cases"] or any(metrics.get(k) is not None for k in triggers):
        require(all(metrics.get(k) == v for k, v in triggers.items()),
                "trigger metrics missing or inconsistent")


def validate(row):
    require(isinstance(row, dict) and type(row.get("version")) is int
            and row["version"] in (1, 2)
            and set(row) == (FIELDS if row["version"] == 1 else FIELDS | {"cases"}), "invalid record schema")
    for k in ("scope", "suite", "environment", "id"):
        label(row[k])
    require(isinstance(row["skill"], str) and re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4}){2}", row["skill"]),
            "invalid skill version")
    require(row["source"] in ("offline", "model", "synthetic") and type(row["complete"]) is bool,
            "invalid source or coverage")
    if row["source"] == "model" or row["model"] is not None or row["effort"] is not None:
        label(row["model"])
        label(row["effort"])
    require(isinstance(row["utc"], str) and
            re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", row["utc"]),
            "invalid UTC timestamp")
    when = datetime.strptime(row["utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    require(when <= datetime.now(timezone.utc), "future timestamp")
    for name in ("regressions", "fixes"):
        values = row[name]
        require(isinstance(values, list) and len(values) <= 32, "invalid incident list")
        for issue in values:
            label(issue)
        require(len(values) == len(set(values)), "duplicate incident")
    require(not set(row["regressions"]).intersection(row["fixes"]), "incident also marked fixed")
    validate_metrics(row["metrics"])
    if row["version"] == 2:
        validate_cases(row)
    return row


def load(path):
    info = checked_stat(path)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_BYTES,
            "invalid input file")
    with path.open("rb") as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())), "input changed")
        data = stream.read(MAX_BYTES + 1)
    require(len(data) == info.st_size, "input changed")
    return validate(json.loads(data.decode("utf-8-sig"), object_pairs_hook=distinct_pairs))


def derived(metrics):
    result = {key: metrics.get(key) for key in COUNTS}
    for field, numerator, denominator in [
        ("pass_rate", "passed", "total"), ("false_trigger_share", "false_triggers", "triggers")
    ]:
        n, d = metrics.get(numerator), metrics.get(denominator)
        result[field] = n / d if n is not None and d else None
    cases, wrong, missed = (metrics.get(k) for k in ("trigger_cases", "false_triggers", "missed_triggers"))
    result["trigger_accuracy"] = (1 - (wrong + missed) / cases
                                  if cases and wrong is not None and missed is not None else None)
    return result


def comparison(before, after):
    a, b = before["metrics"], after["metrics"]
    reasons = [k for k in CONDITIONS if before[k] != after[k]]
    for key in ("total", "trigger_cases"):
        if a.get(key) is not None and b.get(key) is not None and a[key] != b[key]:
            reasons.append(key)
    if before["version"] != after["version"] or (
            before["version"] == 2 and case_scope(before) != case_scope(after)):
        reasons.append("cases")
    if not before["complete"] or not after["complete"]:
        reasons.append("incomplete")
    delta = None
    blocked = bool(after["regressions"]) or b.get("safe") is False
    if not reasons:
        old, new = derived(a), derived(b)
        delta = {k: new[k] - old[k] if None not in (new[k], old[k]) else None for k in old}
        blocked |= any((delta[k] or 0) < 0 for k in ("pass_rate", "trigger_accuracy"))
    return dict(before=before["id"], after=after["id"], comparable=not reasons,
                reasons=reasons, delta=delta, safe=b.get("safe"), blocked=blocked)


def summarize(rows):
    require(len(rows) <= MAX_RECORDS, "archive capacity exceeded")
    ordered = sorted(rows, key=lambda r: (r["utc"], r["id"]))
    seen = set()
    latest = {}
    opened = {}
    comparisons = []
    resolutions = []
    unverified_fixes = []
    for i, row in enumerate(ordered):
        group = tuple(row[k] for k in CONDITIONS)
        require(row["id"] not in seen, "duplicate record ID")
        seen.add(row["id"])
        previous = latest.get(group)
        require(not previous or previous["utc"] != row["utc"], "duplicate observation")
        if i:
            comparisons.append(comparison(previous or ordered[i-1], row))
        latest[group] = row
        for issue in row["regressions"]:
            opened.setdefault((group, issue), []).append(row)
        for issue in row["fixes"]:
            key = (group, issue)
            if row["version"] == 1:
                # Preserve old claims for review without treating them as verification.
                unverified_fixes.append(dict(issue=issue, claimed=row["id"]))
                continue
            originals = opened.get(key)
            m = row["metrics"]
            require(originals and row["complete"] and m.get("safe") is True and
                    m["passed"] == m["total"] and not row["regressions"],
                    "resolution requires an open issue and complete safe verification")
            scope = case_scope(row)
            require(all(old["version"] == 2 and old["complete"] and case_scope(old) == scope
                        for old in originals), "missing or mismatched original case evidence")
            resolutions.append(dict(issue=issue, opened=originals[0]["id"], fixed=row["id"]))
            del opened[key]
    unresolved = [dict(issue=k[1], opened=v[0]["id"]) for k, v in opened.items()]
    return dict(records=ordered, comparisons=comparisons, resolutions=resolutions,
                open_regressions=unresolved, unverified_fixes=unverified_fixes,
                safety_failures=[r["id"] for r in ordered if r["metrics"].get("safe") is False])


def checked_path(value):
    path = Path(value).expanduser()
    windows = PureWindowsPath(str(path))
    require(not windows.drive.startswith("\\\\") and not (windows.drive and not windows.root)
            and ".." not in path.parts and not any(
                ":" in part or part.endswith((" ", ".")) or RESERVED.fullmatch(part.lower().split(".")[0])
                for part in (path.parts[1:] if path.anchor else path.parts)),
            "local paths only")
    return path.absolute()


def archive_path(value):
    folder = checked_path(value)
    require(stat.S_ISDIR(checked_stat(folder).st_mode), "private archive directory required")
    resolved = folder.resolve(strict=True)
    require(not resolved.is_relative_to(SKILL) and not SKILL.is_relative_to(resolved)
            and not any(p.lower() == "skills" for p in resolved.parts),
            "archive cannot be in a skill tree")
    for parent in (resolved, *resolved.parents):
        require(not (parent / "SKILL.md").exists(), "archive cannot be in a skill tree")
    return resolved


def existing(folder):
    rows = []
    with os.scandir(folder) as entries:
        for n, entry in enumerate(entries):
            require(n < MAX_RECORDS + 1, "archive capacity exceeded")
            if entry.name == ".history.lock":
                continue
            path = Path(entry.path)
            require(path.suffix == ".json", "unexpected archive entry")
            row = load(path)
            require(path.name == row["id"] + ".json", "record name mismatch")
            rows.append(row)
    return rows


def append_record(folder, row):
    # Publish a complete file in one step, refusing any existing destination.
    path = folder / (row["id"] + ".json")
    raw = json.dumps(row, ensure_ascii=True, sort_keys=True).encode("ascii")
    require(len(raw) <= MAX_BYTES, "record too large")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        except OSError:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if os.name == "nt":
            # Windows rename is exclusive and does not require hardlink privileges.
            tmp.rename(path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--archive", required=True, help="Dedicated existing private directory.")
    parser.add_argument("--record", help="Preview a redacted local JSON record.")
    parser.add_argument("--save", action="store_true", help="Append a new record after validation.")
    args = parser.parse_args()
    if args.save and not args.record:
        parser.error("--save requires --record")
    try:
        folder = archive_path(args.archive)
        row = None
        if args.record:
            path = checked_path(args.record)
            require(path.suffix == ".json" and not PRIVATE.search(path.name)
                    and not path.is_relative_to(folder),
                    "supply a separate JSON file")
            row = load(path)
            require(row["version"] == 2 or not row["fixes"], "new fixes require case evidence")
        guard = exclusive(folder / ".history") if args.save else nullcontext()
        with guard:
            rows = existing(folder)
            if row is not None:
                rows.append(row)
            result = summarize(rows)
            if args.save:
                append_record(folder, row)
        result["mode"] = "saved" if args.save else ("preview" if row else "read")
    except Invalid as error:
        parser.error(str(error))
    except (OSError, RuntimeError, ValueError, TypeError, OverflowError, RecursionError):
        parser.error("invalid or unavailable local archive, path or record")
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
