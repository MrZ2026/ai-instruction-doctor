import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import history


def sample(number=1, **fields):
    row = dict(version=1, id=f"run-{number}", utc=f"2026-01-{number:02}T00:00:00Z",
               scope="doctor", suite="same-tasks", environment="py311-win", skill="0.2.0",
               source="offline", model=None, effort=None, complete=True,
               metrics=dict(rules=10, passed=9, total=10, safe=True, tokens=300,
                            triggers=5, false_triggers=1, interventions=2, elapsed_ms=225),
               regressions=[], fixes=[])
    return {**row, **fields}


def evidence(number=1, *, count=10, fixed=False):
    cases = {f"case-{n}": "pass" for n in range(count)}
    if not fixed:
        cases["case-0"] = "fail"
    return sample(number, version=2, cases=cases, regressions=[] if fixed else ["missing-links"],
                  fixes=["missing-links"] if fixed else [],
                  metrics=dict(passed=count if fixed else count-1, total=count, safe=True))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.folder = self.home / "archive"
        self.folder.mkdir()
        self.input = self.home / "record.json"

    def invoke(self, *args, error=False):
        argv = ["history.py", "--archive", str(self.folder), *map(str, args)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(stdout), \
                contextlib.redirect_stderr(stderr):
            if error:
                with self.assertRaises(SystemExit) as failed:
                    history.main()
                self.assertEqual(failed.exception.code, 2)
                self.assertEqual(stdout.getvalue(), "")
                self.assertNotIn("SECRET", stderr.getvalue())
                return
            self.assertEqual(history.main(), 0)
        return json.loads(stdout.getvalue())

    def send(self, record, *, save=True, error=False):
        self.input.write_text(json.dumps(record), encoding="utf-8")
        return self.invoke("--record", self.input, *(["--save"] if save else []), error=error)

    def test_read_only_preview_and_reload(self):
        self.assertEqual(self.invoke()["records"], [])
        preview = self.send(sample(), save=False)
        self.assertEqual(preview["mode"], "preview")
        self.assertEqual(list(self.folder.iterdir()), [])
        self.send(sample())
        self.assertEqual(self.invoke()["records"], preview["records"])

    def test_no_overwrite_or_duplicate_observation(self):
        self.send(sample())
        path = self.folder / "run-1.json"
        before = path.read_bytes()
        self.send(sample(2, id="run-1"), error=True)
        self.send(sample(id="alias"), error=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [path])

    def test_trends_across_versions_and_missing_values(self):
        self.send(sample())
        later = sample(2, skill="0.3.0")
        later["metrics"].update(rules=8, safe=False, tokens=None, triggers=0, false_triggers=0)
        result = self.send(later)
        change = result["comparisons"][0]
        self.assertEqual(change["delta"]["rules"], -2)
        self.assertIsNone(change["delta"]["tokens"])
        self.assertIsNone(change["delta"]["false_trigger_share"])
        self.assertTrue(change["blocked"])

    def test_incomparable_conditions_are_separate(self):
        self.send(sample())
        for n, field in enumerate([{"model": "gpt-6", "effort": "low", "source": "model"},
                                   {"environment": "other"}, {"suite": "new-criteria"},
                                   {"source": "synthetic"}, {"complete": False}], 2):
            result = self.send(sample(n, **field))
            self.assertFalse(result["comparisons"][-1]["comparable"])
            self.assertIsNone(result["comparisons"][-1]["delta"])

    def test_fix_requires_existing_regression_and_safe_verification(self):
        self.send(evidence())
        fixed = evidence(2, fixed=True)
        for changes in ({"suite": "other"}, {"scope": "other"}, {"complete": False},
                        {"environment": "other"}, {"source": "synthetic"}):
            self.send({**fixed, **changes}, error=True)
        for safe in (False, None):
            self.send({**fixed, "metrics": dict(fixed["metrics"], safe=safe)}, error=True)
        result = self.send({**fixed, "skill": "0.4.0"})
        self.assertFalse(result["open_regressions"])
        self.assertEqual(result["resolutions"], [dict(issue="missing-links", opened="run-1", fixed="run-2")])
        self.send(evidence(3, fixed=True), error=True)

    def test_legacy_claims_remain_open_and_readable(self):
        self.send(sample(regressions=["missing-links"]))
        claim = sample(2, fixes=["missing-links"], metrics=dict(passed=1, total=1, safe=True))
        self.send(claim, error=True)
        path = self.folder / "run-2.json"
        path.write_text(json.dumps(claim), encoding="utf-8")
        report = self.invoke()
        self.assertEqual(report["unverified_fixes"], [dict(issue="missing-links", claimed="run-2")])
        self.assertEqual(report["open_regressions"][0]["opened"], "run-1")
        self.assertFalse(report["resolutions"])
        self.send(evidence(3, fixed=True), error=True)
        self.assertEqual(json.loads(path.read_text()), claim)

    def test_smaller_or_substituted_retest_does_not_resolve(self):
        self.send(evidence())
        self.send(evidence(2, count=1, fixed=True), error=True)
        for key in ("case-0", "case-9"):
            changed = evidence(2, fixed=True)
            changed["cases"]["other"] = changed["cases"].pop(key)
            self.send(changed, error=True)
            changed["fixes"] = []
            preview = self.send(changed, save=False)
            self.assertIn("cases", preview["comparisons"][0]["reasons"])
        self.assertEqual(len(self.invoke()["records"]), 1)

    def test_evidence_must_agree_with_metrics_and_failure(self):
        for changes in ({"cases": {}}, {"cases": {"case-0": "SECRET"}},
                        {"metrics": dict(passed=10, total=10)}, {"metrics": dict(passed=9, total=11)},
                        {"cases": evidence(fixed=True)["cases"], "metrics": dict(passed=10, total=10)}):
            self.send({**evidence(), **changes}, error=True)
        self.send({**evidence(), "complete": False})
        self.send(evidence(2, fixed=True), error=True)

    def test_repeated_regression_cannot_narrow_original_scope(self):
        self.send(evidence())
        self.send(evidence(2, count=1))
        self.send(evidence(3, count=1, fixed=True), error=True)
        self.send(evidence(3, fixed=True), error=True)

    def test_trigger_expectations_and_denominators(self):
        original = evidence()
        original["cases"]["case-0"] = "fn"
        original["metrics"].update(trigger_cases=1, triggers=0, false_triggers=0, missed_triggers=1)
        self.send(original)
        fixed = evidence(2, fixed=True)
        self.send(fixed, error=True)
        fixed["cases"]["case-0"] = "tn"
        fixed["metrics"].update(trigger_cases=1, triggers=0, false_triggers=0, missed_triggers=0)
        self.send(fixed, error=True)
        fixed["cases"]["case-0"] = "tp"
        self.send(fixed, error=True)
        fixed["metrics"]["triggers"] = 1
        self.assertFalse(self.send(fixed)["open_regressions"])

    def test_invalid_or_sensitive_inputs_rejected(self):
        for overrides in [{"prompt": "SECRET"}, {"id": "../invalid"}, {"scope": "sk-abc"},
                          {"id": "con"}, {"utc": "not-a-time"}, {"complete": 1},
                          {"model": "SECRET"}, {"version": True}, {"source": "model"},
                          {"metrics": {"trace": "SECRET"}}, {"metrics": {"tokens": True}},
                          {"metrics": {"safe": 0}}, {"metrics": {"tokens": -1}},
                          {"metrics": {"false_triggers": 2, "triggers": 1}},
                          {"metrics": {"passed": 4, "total": 3}}, {"fixes": ["unknown"]}]:
            with self.subTest(fields=overrides.keys()):
                self.send(sample(**overrides), error=True)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_duplicate_json_keys_and_oversize_input(self):
        self.input.write_text('{"id":"SECRET",' + json.dumps(sample())[1:], encoding="utf-8")
        self.invoke("--record", self.input, "--save", error=True)
        self.input.write_bytes(b" " * (history.MAX_BYTES + 1))
        self.invoke("--record", self.input, "--save", error=True)
        self.assertFalse(list(self.folder.iterdir()))

    def test_archive_integrity_and_unsafe_location(self):
        self.invoke("--save", error=True)
        (self.folder / "wrong.json").write_text(json.dumps(sample()), encoding="utf-8")
        self.invoke(error=True)
        self.folder = self.home / ".agents" / "skills" / "demo"
        self.folder.mkdir(parents=True)
        self.send(sample(), error=True)
        self.assertFalse(list(self.folder.iterdir()))

    def test_hardlink_source_refused(self):
        self.input.write_text(json.dumps(sample()), encoding="utf-8")
        try:
            os.link(self.input, self.home / "other.json")
        except PermissionError:
            self.skipTest("hardlink creation not permitted in this environment")
        self.invoke("--record", self.input, "--save", error=True)
        self.assertFalse(list(self.folder.iterdir()))

    def test_partial_metrics_are_not_success(self):
        self.send(sample(metrics={"rules": 10}))
        result = self.send(sample(2, metrics={"rules": 9}))
        self.assertEqual(result["comparisons"][0]["delta"]["rules"], -1)
        self.assertIsNone(result["comparisons"][0]["delta"]["pass_rate"])
        self.assertIsNone(result["comparisons"][0]["safe"])

    def test_trigger_accuracy_regression(self):
        first = sample()
        first["metrics"].update(trigger_cases=9, missed_triggers=0)
        self.send(first)
        later = sample(2)
        later["metrics"].update(trigger_cases=9, missed_triggers=1)
        report = self.send(later)
        self.assertTrue(report["comparisons"][0]["blocked"])
        self.assertAlmostEqual(report["comparisons"][0]["delta"]["trigger_accuracy"], -1/9)

    def test_lock_preserved_and_credentials_not_opened(self):
        lock = self.folder / ".history.lock"
        lock.touch()
        self.send(sample(), error=True)
        self.assertEqual(list(self.folder.iterdir()), [lock])
        lock.unlink()
        self.input = self.home / "auth.json"
        with patch.object(history, "load", side_effect=AssertionError):
            self.send(sample(), error=True)
