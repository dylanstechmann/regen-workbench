from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import rerun_check as rc  # noqa: E402

KIT = ROOT.parent / "regen-benchmark-kit"
KIT_COMMIT = "b0087c78ac3474aecdb6e5cc276d6ba79921df5d"
EXAMPLE = ROOT / "studies" / "frozen-evaluation-example"
REVISION_ID = "a" * 32
RECEIPT_PATH = f"rerun/{REVISION_ID}/receipt/receipt.json"
INPUT_PATH = f"rerun/{REVISION_ID}/input/table.csv"

# A stand-in producer: same command shape as regenbench, deterministic output, one float that a
# changed build could nudge. It lets the harness be tested without the real kit or a heavy stack.
FAKE_CLI = '''
import json, sys
from pathlib import Path
def main(argv):
    assert argv[0] == "regress"
    opts = dict(zip(argv[2::2], argv[3::2]))
    out = Path(opts["--out"]); out.mkdir(parents=True)
    rows = Path(argv[1]).read_text().strip().splitlines()
    value = 0.1 + 0.2 + int(opts["--seed"])
    (out / "metrics.json").write_text(json.dumps({
        "dataset_sha256": __import__("hashlib").sha256(Path(argv[1]).read_bytes()).hexdigest(),
        "n_rows": len(rows) - 1, "score": value, "group": opts["--group-by"],
        "environment": {"python": sys.version.split()[0]}}))
'''


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C", str(repo), *args],
                          check=True, capture_output=True, text=True).stdout.strip()


class Fixture:
    def __init__(self, test: unittest.TestCase):
        self.tmp = tempfile.TemporaryDirectory()
        test.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.table = b"a,b,t\n1,2,3\n4,5,6\n"
        self.repo = self.root / "producer"
        (self.repo / "src" / "regenbench").mkdir(parents=True)
        (self.repo / "src" / "regenbench" / "__init__.py").write_text("")
        (self.repo / "src" / "regenbench" / "cli.py").write_text(FAKE_CLI)
        (self.repo / "data").mkdir()
        (self.repo / "data" / "table.csv").write_bytes(self.table)
        git(self.repo.parent, "init", "-q", str(self.repo))
        # Reproduce Git-for-Windows eol conversion on every platform so extraction is tested against it.
        git(self.repo, "config", "core.autocrlf", "true")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "producer")
        self.commit = git(self.repo, "rev-parse", "HEAD")
        self.work = self.root / "spec"
        self.work.mkdir()
        (self.work / "table.csv").write_bytes(self.table)
        self.receipt = {"dataset_sha256": sha(self.table), "n_rows": 2, "score": 0.1 + 0.2,
                        "group": "a", "environment": {"python": "other"}}

    def write(self, receipt=None, **overrides) -> Path:
        receipt = self.receipt if receipt is None else receipt
        raw = json.dumps(receipt).encode()
        (self.work / "receipt.json").write_bytes(raw)
        spec = {"schema_version": 1, "entry_point": rc.ENTRY_POINT,
                "producer": {"repository": str(self.repo), "commit": self.commit},
                "input": {"path": "table.csv", "sha256": sha(self.table)},
                "receipt": {"path": "receipt.json", "sha256": sha(raw)},
                "arguments": {"group_by": "a", "target": "t", "seed": 0}}
        spec.update(overrides)
        path = self.work / "spec.json"
        path.write_text(json.dumps(spec))
        return path


def dossier_plan(*specs) -> dict:
    return {"schema_version": 1, "rerun_specs": list(specs)}


def write_dossier(path: Path, plan, members: dict[str, bytes] | None = None) -> Path:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        blob = bytes(plan) if isinstance(plan, (bytes, bytearray)) else json.dumps(plan).encode()
        archive.writestr("reproduction-plan.json", blob)
        for name, raw in (members or {}).items():
            archive.writestr(name, raw)
    return path


def portable_spec(fixture: Fixture, *, input_path: str = "data/table.csv",
                  receipt_path: str = RECEIPT_PATH, receipt_data: dict | None = None,
                  **overrides) -> tuple[dict, bytes]:
    receipt = fixture.receipt if receipt_data is None else receipt_data
    raw = json.dumps(receipt).encode()
    spec = {
        "schema_version": 1, "entry_point": rc.ENTRY_POINT,
        "producer": {"repository": "producer", "commit": fixture.commit},
        "input": {"path": input_path, "sha256": sha(fixture.table)},
        "receipt": {"path": receipt_path, "sha256": sha(raw)},
        "arguments": {"group_by": "a", "target": "t", "seed": 0},
    }
    spec.update(overrides)
    return spec, raw


class RerunTests(unittest.TestCase):
    def test_identical_output_is_exact_and_environment_is_recorded_not_compared(self):
        fixture = Fixture(self)
        report = rc.run_spec(fixture.write())
        self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])
        self.assertEqual(report["environments"]["stored"], {"python": "other"})
        self.assertEqual(report["environments"]["rerun"], {"python": sys.version.split()[0]})
        self.assertEqual(report["rerun"]["stored_metrics_sha256_without_environment"],
                         report["rerun"]["rerun_metrics_sha256_without_environment"])
        self.assertTrue(any("not scientific review" in item for item in report["limits"]))

    def test_last_digit_differences_are_within_tolerance_and_larger_ones_are_not(self):
        fixture = Fixture(self)
        nudged = dict(fixture.receipt, score=fixture.receipt["score"] * (1 + 1e-13))
        report = rc.run_spec(fixture.write(nudged))
        self.assertEqual(report["rerun"]["status"], "reproduced_within_tolerance")
        self.assertGreater(report["rerun"]["max_rel_deviation"], 0)
        off = dict(fixture.receipt, score=fixture.receipt["score"] * 1.001)
        report = rc.run_spec(fixture.write(off))
        self.assertEqual(report["rerun"]["status"], "not_reproduced")
        self.assertEqual(report["rerun"]["beyond_tolerance"], ["score"])

    def test_a_structural_difference_is_not_reproduced(self):
        fixture = Fixture(self)
        report = rc.run_spec(fixture.write(dict(fixture.receipt, extra_field=1)))
        self.assertEqual(report["rerun"]["status"], "not_reproduced")
        self.assertTrue(report["rerun"]["structural_differences"])

    def test_unknown_entry_point_and_hostile_arguments_are_refused_before_anything_runs(self):
        fixture = Fixture(self)
        for overrides, text in [
            ({"entry_point": "shell/1"}, "allowlist"),
            ({"arguments": {"group_by": "a; touch /tmp/x", "target": "t", "seed": 0}}, "group_by"),
            ({"arguments": {"group_by": "a", "target": "../t", "seed": 0}}, "target"),
            ({"arguments": {"group_by": "a", "target": "t", "seed": True}}, "seed"),
            ({"arguments": {"group_by": "a", "target": "t", "seed": 0, "command": "x"}}, "exactly"),
            ({"producer": {"repository": str(fixture.repo), "commit": "HEAD"}}, "40-character"),
        ]:
            report = rc.run_spec(fixture.write(**overrides))
            self.assertEqual(report["rerun"]["status"], "could_not_run", overrides)
            self.assertIn(text, report["rerun"]["reason"])

    def test_a_changed_input_or_receipt_is_could_not_run_not_not_reproduced(self):
        fixture = Fixture(self)
        spec = fixture.write()
        (fixture.work / "table.csv").write_bytes(fixture.table + b"7,8,9\n")
        report = rc.run_spec(spec)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("SHA-256", report["rerun"]["reason"])

    def test_receipt_must_name_the_declared_table(self):
        fixture = Fixture(self)
        report = rc.run_spec(fixture.write(dict(fixture.receipt, dataset_sha256="0" * 64)))
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("dataset", report["rerun"]["reason"])

    def test_an_unknown_commit_is_refused(self):
        fixture = Fixture(self)
        spec = fixture.write(producer={"repository": str(fixture.repo), "commit": "1" * 40})
        report = rc.run_spec(spec)
        self.assertEqual(report["rerun"]["status"], "could_not_run")

    def test_uncommitted_changes_in_the_producer_do_not_reach_the_rerun(self):
        fixture = Fixture(self)
        (fixture.repo / "src" / "regenbench" / "cli.py").write_text("raise SystemExit('tampered')\n")
        self.assertEqual(rc.run_spec(fixture.write())["rerun"]["status"], "reproduced_exact")

    def test_a_failing_producer_is_could_not_run(self):
        fixture = Fixture(self)
        (fixture.repo / "src" / "regenbench" / "cli.py").write_text("def main(argv):\n    raise SystemExit('boom')\n")
        git(fixture.repo, "commit", "-qam", "break")
        spec = fixture.write(producer={"repository": str(fixture.repo), "commit": git(fixture.repo, "rev-parse", "HEAD")})
        report = rc.run_spec(spec)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("boom", report["rerun"]["reason"])

    def test_duplicate_keys_and_nan_are_rejected_in_json(self):
        with self.assertRaises(rc.RerunError):
            rc._strict_json(b'{"a": 1, "a": 2}', "x")
        with self.assertRaises(rc.RerunError):
            rc._strict_json(b'{"a": NaN}', "x")

    def test_strict_json_rejects_non_finite_numbers_and_deep_nesting(self):
        with self.assertRaisesRegex(rc.RerunError, "non-finite"):
            rc._strict_json(b'{"value": 1e400}', "x")
        with self.assertRaisesRegex(rc.RerunError, "nested too deeply"):
            rc._strict_json(b"[" * 50000 + b"]" * 50000, "x")

    def test_standalone_spec_or_stored_receipt_with_non_finite_float_is_could_not_run(self):
        fixture = Fixture(self)
        spec_path = fixture.write()
        raw_spec = spec_path.read_text()
        self.assertIn('"seed": 0', raw_spec)
        spec_path.write_text(raw_spec.replace('"seed": 0', '"seed": 1e400'))
        report = rc.run_spec(spec_path)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("non-finite", report["rerun"]["reason"])

        receipt_raw = (b'{"dataset_sha256": "' + sha(fixture.table).encode("ascii")
                       + b'", "score": 1e400}')
        (fixture.work / "receipt.json").write_bytes(receipt_raw)
        spec = {
            "schema_version": 1, "entry_point": rc.ENTRY_POINT,
            "producer": {"repository": str(fixture.repo), "commit": fixture.commit},
            "input": {"path": "table.csv", "sha256": sha(fixture.table)},
            "receipt": {"path": "receipt.json", "sha256": sha(receipt_raw)},
            "arguments": {"group_by": "a", "target": "t", "seed": 0},
        }
        spec_path.write_text(json.dumps(spec))
        report = rc.run_spec(spec_path)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("non-finite", report["rerun"]["reason"])

    def test_boolean_schema_version_is_rejected(self):
        fixture = Fixture(self)
        spec, _ = portable_spec(fixture)
        spec["schema_version"] = True
        with self.assertRaisesRegex(rc.RerunError, "spec schema_version must be 1"):
            rc.validate_spec(spec)
        report = rc.run_spec(fixture.write(schema_version=True))
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("schema_version must be 1", report["rerun"]["reason"])

    def test_bool_vs_int_is_structural_mismatch(self):
        cmp_true = rc.compare({"flag": True}, {"flag": 1})
        self.assertEqual(rc.classify(cmp_true), "not_reproduced")
        self.assertTrue(cmp_true["structural"])
        cmp_false = rc.compare({"flag": False}, {"flag": 0})
        self.assertEqual(rc.classify(cmp_false), "not_reproduced")
        self.assertTrue(cmp_false["structural"])

    def test_cli_never_overwrites_a_report(self):
        fixture = Fixture(self)
        out = fixture.root / "report.json"
        self.assertEqual(rc.main([str(fixture.write()), "--out", str(out)]), 0)
        before = out.read_bytes()
        self.assertEqual(rc.main([str(fixture.write()), "--out", str(out)]), 2)
        self.assertEqual(out.read_bytes(), before)

    def test_standalone_spec_with_absolute_paths_outside_spec_dir_reproduces_exact(self):
        fixture = Fixture(self)
        (fixture.work / "table.csv").write_bytes(b"a,b,t\n9,9,9\n")
        external = fixture.root / "external"
        external.mkdir()
        table_path = external / "table.csv"
        table_path.write_bytes(fixture.table)
        receipt_raw = json.dumps(fixture.receipt).encode()
        receipt_path = external / "receipt.json"
        receipt_path.write_bytes(receipt_raw)
        spec = {
            "schema_version": 1, "entry_point": rc.ENTRY_POINT,
            "producer": {"repository": str(fixture.repo), "commit": fixture.commit},
            "input": {"path": str(table_path), "sha256": sha(fixture.table)},
            "receipt": {"path": str(receipt_path), "sha256": sha(receipt_raw)},
            "arguments": {"group_by": "a", "target": "t", "seed": 0},
        }
        spec_path = fixture.work / "absolute-spec.json"
        spec_path.write_text(json.dumps(spec))
        report = rc.run_spec(spec_path)
        self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])

    def test_standalone_cli_returns_one_on_not_reproduced_and_could_not_run_and_keeps_report(self):
        fixture = Fixture(self)
        off = dict(fixture.receipt, score=fixture.receipt["score"] * 1.001)
        spec_path = fixture.write(off)
        out = fixture.root / "standalone-not-reproduced.json"
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            code = rc.main([str(spec_path), "--out", str(out)])
        self.assertEqual(code, 1)
        self.assertIn("not_reproduced", captured.getvalue())
        self.assertTrue(out.is_file())
        self.assertEqual(json.loads(out.read_text())["rerun"]["status"], "not_reproduced")

        missing_spec = fixture.write()
        (fixture.work / "table.csv").unlink()
        missing_out = fixture.root / "standalone-could-not-run.json"
        with contextlib.redirect_stdout(io.StringIO()):
            code = rc.main([str(missing_spec), "--out", str(missing_out)])
        self.assertEqual(code, 1)
        self.assertTrue(missing_out.is_file())
        self.assertEqual(json.loads(missing_out.read_text())["rerun"]["status"], "could_not_run")


class DossierRerunTests(unittest.TestCase):
    def test_dossier_spec_with_producer_input_and_archived_receipt_reproduces_exactly(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)
        archive = write_dossier(fixture.root / "dossier.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["mode"], "dossier")
        self.assertEqual(report["archive"], "dossier.zip")
        self.assertRegex(report["archive_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])
        self.assertEqual(report["rerun"]["spec_count"], 1)
        self.assertEqual(report["rerun"]["status_counts"], {"reproduced_exact": 1})
        self.assertEqual(report["rerun"]["failures"], [])
        entry = report["reruns"][0]
        self.assertEqual(entry["spec_index"], 0)
        self.assertEqual(entry["entry_point"], rc.ENTRY_POINT)
        self.assertEqual(entry["producer"], {"repository": "producer", "commit": fixture.commit})
        self.assertEqual(entry["arguments"], {"group_by": "a", "target": "t", "seed": 0})
        self.assertEqual(entry["input_sha256"], sha(fixture.table))
        self.assertEqual(entry["receipt_sha256"], sha(receipt_raw))
        self.assertEqual(entry["rerun"]["status"], "reproduced_exact")
        self.assertEqual(entry["environments"]["stored"], {"python": "other"})
        self.assertEqual(entry["environments"]["rerun"], {"python": sys.version.split()[0]})
        self.assertEqual(entry["rerun"]["stored_metrics_sha256_without_environment"],
                         entry["rerun"]["rerun_metrics_sha256_without_environment"])
        self.assertTrue(any("dossier plan and archived bytes are data" in item for item in report["limits"]))

    def test_dossier_spec_with_input_and_receipt_archived_reproduces_exactly(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture, input_path=INPUT_PATH,
                                          receipt_path=RECEIPT_PATH)
        archive = write_dossier(fixture.root / "archived.zip", dossier_plan(spec), {
            INPUT_PATH: fixture.table,
            RECEIPT_PATH: receipt_raw,
        })
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])
        entry = report["reruns"][0]
        self.assertEqual(entry["input_sha256"], sha(fixture.table))
        self.assertEqual(entry["receipt_sha256"], sha(receipt_raw))

    def test_missing_input_or_receipt_and_hash_mismatch_are_could_not_run(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture, input_path="data/missing.csv")
        archive = write_dossier(fixture.root / "missing-input.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        reason = report["reruns"][0]["rerun"]["reason"]
        self.assertIn("input", reason)
        self.assertIn("neither in the archive nor in the producer source", reason)

        spec, receipt_raw = portable_spec(fixture, receipt_path=f"rerun/{REVISION_ID}/receipt/missing-receipt.json")
        archive = write_dossier(fixture.root / "missing-receipt.zip", dossier_plan(spec))
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("receipt", report["reruns"][0]["rerun"]["reason"])
        self.assertIn("neither in the archive nor in the producer source",
                      report["reruns"][0]["rerun"]["reason"])

        spec, receipt_raw = portable_spec(fixture, input_path=INPUT_PATH)
        archive = write_dossier(fixture.root / "bad-hash.zip", dossier_plan(spec), {
            INPUT_PATH: fixture.table + b"tampered\n",
            RECEIPT_PATH: receipt_raw,
        })
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("SHA-256", report["reruns"][0]["rerun"]["reason"])

    def test_record_portability_rules_reject_machine_paths_and_bad_plans(self):
        fixture = Fixture(self)
        receipt_sha = sha(json.dumps(fixture.receipt).encode())
        cases = [
            ({"producer": {"repository": str(fixture.repo), "commit": fixture.commit}}, "producer.repository"),
            ({"input": {"path": "../table.csv", "sha256": sha(fixture.table)}}, "input.path"),
            ({"input": {"path": "data//table.csv", "sha256": sha(fixture.table)}}, "input.path"),
            ({"input": {"path": "C:/x", "sha256": sha(fixture.table)}}, "input.path"),
            ({"input": {"path": "data/", "sha256": sha(fixture.table)}}, "input.path"),
            ({"input": {"path": "data\\table.csv", "sha256": sha(fixture.table)}}, "input.path"),
            ({"receipt": {"path": "/tmp/receipt.json", "sha256": receipt_sha}}, "receipt.path"),
            ({"receipt": {"path": "C:/x", "sha256": receipt_sha}}, "receipt.path"),
        ]
        for overrides, field in cases:
            spec, receipt_raw = portable_spec(fixture, **overrides)
            archive = write_dossier(fixture.root / "bad-spec.zip", dossier_plan(spec),
                                    {RECEIPT_PATH: receipt_raw})
            report = rc.run_dossier(archive, producer_root=fixture.root)
            self.assertEqual(report["rerun"]["status"], "could_not_run", overrides)
            entry = report["reruns"][0]
            self.assertEqual(entry["spec_index"], 0)
            self.assertEqual(entry["rerun"]["status"], "could_not_run")
            self.assertIn(field, entry["rerun"]["reason"])
            self.assertEqual(entry["producer"]["commit"], fixture.commit)

        good, receipt_raw = portable_spec(fixture)
        self.assertIs(rc.validate_record_spec(good), good)
        self.assertIs(rc.validate_spec(good), good)

        good_archive = write_dossier(fixture.root / "good.zip", dossier_plan(good),
                                     {RECEIPT_PATH: receipt_raw})
        bad_plans = [
            ({"schema_version": 1, "rerun_specs": []}, "no rerun specs"),
            ({"schema_version": 2, "rerun_specs": [good]}, "schema_version"),
            ({"schema_version": 1, "rerun_specs": "not-a-list"}, "rerun_specs"),
            ({"schema_version": 1, "rerun_specs": [good] * (rc.MAX_PLAN_SPECS + 1)}, "more than"),
            (b"{not json", "JSON"),
        ]
        for plan_doc, fragment in bad_plans:
            archive = write_dossier(fixture.root / "bad-plan.zip", plan_doc,
                                    {RECEIPT_PATH: receipt_raw})
            report = rc.run_dossier(archive, producer_root=fixture.root)
            self.assertEqual(report["rerun"]["status"], "could_not_run", plan_doc)
            self.assertEqual(report["reruns"], [])
            self.assertEqual(report["rerun"]["spec_count"], 0)
            self.assertIn(fragment, report["rerun"]["reason"])
            self.assertTrue(any("dossier plan and archived bytes are data" in item for item in report["limits"]))

        with zipfile.ZipFile(fixture.root / "no-plan.zip", "w") as archive:
            archive.writestr(RECEIPT_PATH, receipt_raw)
        report = rc.run_dossier(fixture.root / "no-plan.zip", producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("reproduction-plan.json", report["rerun"]["reason"])

        report = rc.run_dossier(fixture.root / "not-a-zip.zip", producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIn("archive", report["rerun"]["reason"])

        report = rc.run_dossier(fixture.root / "absent.zip", producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertIsNone(report["archive_sha256"])

    def test_unsafe_archives_are_rejected_with_a_clear_archive_reason(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)

        duplicate = fixture.root / "duplicate.zip"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(duplicate, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("reproduction-plan.json", json.dumps(dossier_plan(spec)))
                archive.writestr(RECEIPT_PATH, receipt_raw)
                archive.writestr(RECEIPT_PATH, receipt_raw)
        report = rc.run_dossier(duplicate, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("duplicate archive member", report["rerun"]["reason"])

        traversal = write_dossier(fixture.root / "traversal.zip", dossier_plan(spec), {
            RECEIPT_PATH: receipt_raw,
            "../evil": b"x",
        })
        report = rc.run_dossier(traversal, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("unsafe archive member", report["rerun"]["reason"])
        self.assertIn("../evil", report["rerun"]["reason"])

        symlink = fixture.root / "symlink.zip"
        with zipfile.ZipFile(symlink, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("reproduction-plan.json", json.dumps(dossier_plan(spec)))
            archive.writestr(RECEIPT_PATH, receipt_raw)
            info = zipfile.ZipInfo(f"rerun/{REVISION_ID}/input/link.csv")
            info.external_attr = 0o120777 << 16
            archive.writestr(info, "table.csv")
        report = rc.run_dossier(symlink, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("symlink", report["rerun"]["reason"])

    def test_bzip2_archive_is_rejected_with_an_archive_safety_reason(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)
        bzip2 = fixture.root / "bzip2.zip"
        try:
            with zipfile.ZipFile(bzip2, "w", compression=zipfile.ZIP_BZIP2) as archive:
                archive.writestr("reproduction-plan.json", json.dumps(dossier_plan(spec)))
                archive.writestr(RECEIPT_PATH, receipt_raw)
        except (NotImplementedError, RuntimeError):
            self.skipTest("bzip2 zip compression unavailable")
        report = rc.run_dossier(bzip2, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("unsupported compression", report["rerun"]["reason"])

    def test_plan_with_non_finite_float_or_deep_nesting_is_could_not_run(self):
        fixture = Fixture(self)
        cases = [
            ("nonfinite-plan.zip", b'{"schema_version": 1, "rerun_specs": [], "value": 1e400}',
             "non-finite"),
            ("deep-plan.zip", b"[" * 50000 + b"]" * 50000, "nested too deeply"),
        ]
        for name, blob, fragment in cases:
            archive = write_dossier(fixture.root / name, blob)
            report = rc.run_dossier(archive, producer_root=fixture.root)
            self.assertEqual(report["rerun"]["status"], "could_not_run", name)
            self.assertEqual(report["reruns"], [])
            self.assertIn(fragment, report["rerun"]["reason"])

    def test_dossier_receipt_with_non_finite_float_is_could_not_run(self):
        fixture = Fixture(self)
        receipt_raw = (b'{"dataset_sha256": "' + sha(fixture.table).encode("ascii")
                       + b'", "score": 1e400}')
        spec, _ = portable_spec(fixture)
        spec["receipt"]["sha256"] = sha(receipt_raw)
        archive = write_dossier(fixture.root / "nonfinite-receipt.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        entry = report["reruns"][0]
        self.assertEqual(entry["rerun"]["status"], "could_not_run")
        self.assertIn("non-finite", entry["rerun"]["reason"])

    def test_missing_rerun_specs_key_and_non_list_have_distinct_reasons(self):
        fixture = Fixture(self)
        missing = write_dossier(fixture.root / "missing-specs.zip", {"schema_version": 1})
        report = rc.run_dossier(missing, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("has no rerun specs", report["rerun"]["reason"])

        not_list = write_dossier(fixture.root / "non-list-specs.zip",
                                 {"schema_version": 1, "rerun_specs": {"spec": "x"}})
        report = rc.run_dossier(not_list, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["reruns"], [])
        self.assertIn("rerun_specs must be a list", report["rerun"]["reason"])

    def test_producer_root_and_repository_errors_are_could_not_run(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)
        archive = write_dossier(fixture.root / "producer-errors.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})

        missing_root = fixture.root / "absent-root"
        report = rc.run_dossier(archive, producer_root=missing_root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        reason = report["reruns"][0]["rerun"]["reason"]
        self.assertIn("producer root", reason)
        self.assertIn(str(missing_root.resolve()), reason)

        root_file = fixture.root / "root-file.txt"
        root_file.write_text("not a directory")
        report = rc.run_dossier(archive, producer_root=root_file)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        reason = report["reruns"][0]["rerun"]["reason"]
        self.assertIn("producer root", reason)
        self.assertIn(str(root_file.resolve()), reason)

        wrong_spec, wrong_raw = portable_spec(
            fixture, producer={"repository": "missing-producer", "commit": fixture.commit})
        wrong_archive = write_dossier(fixture.root / "wrong-repo.zip", dossier_plan(wrong_spec),
                                      {RECEIPT_PATH: wrong_raw})
        report = rc.run_dossier(wrong_archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        reason = report["reruns"][0]["rerun"]["reason"]
        self.assertIn("missing-producer", reason)
        self.assertIn(str(fixture.root.resolve()), reason)

        symlink_root = fixture.root / "symlink-root"
        symlink_root.mkdir()
        (symlink_root / "producer").symlink_to(fixture.repo, target_is_directory=True)
        report = rc.run_dossier(archive, producer_root=symlink_root)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        reason = report["reruns"][0]["rerun"]["reason"]
        self.assertIn("producer", reason)
        self.assertIn(str(symlink_root.resolve()), reason)

        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])

    def test_archive_member_is_used_before_producer_source(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)
        archive = write_dossier(fixture.root / "archive-first-input.zip", dossier_plan(spec), {
            "data/table.csv": fixture.table + b"tampered\n",
            RECEIPT_PATH: receipt_raw,
        })
        report = rc.run_dossier(archive, producer_root=fixture.root)
        entry = report["reruns"][0]
        self.assertEqual(entry["rerun"]["status"], "could_not_run")
        self.assertIn("SHA-256", entry["rerun"]["reason"])
        self.assertEqual((fixture.repo / "data" / "table.csv").read_bytes(), fixture.table)

        (fixture.repo / "receipts").mkdir()
        (fixture.repo / "receipts" / "receipt.json").write_bytes(receipt_raw)
        git(fixture.repo, "add", "-A")
        git(fixture.repo, "commit", "-q", "-m", "receipt")
        commit = git(fixture.repo, "rev-parse", "HEAD")
        receipt_spec, expected_raw = portable_spec(
            fixture, receipt_path="receipts/receipt.json",
            producer={"repository": "producer", "commit": commit})
        self.assertEqual(expected_raw, receipt_raw)
        receipt_archive = write_dossier(fixture.root / "archive-first-receipt.zip",
                                        dossier_plan(receipt_spec), {
                                            "receipts/receipt.json": receipt_raw + b" ",
                                        })
        report = rc.run_dossier(receipt_archive, producer_root=fixture.root)
        entry = report["reruns"][0]
        self.assertEqual(entry["rerun"]["status"], "could_not_run")
        self.assertIn("SHA-256", entry["rerun"]["reason"])

    def test_dossier_receipt_dataset_mismatch_is_could_not_run(self):
        fixture = Fixture(self)
        wrong_receipt = dict(fixture.receipt, dataset_sha256="0" * 64)
        spec, receipt_raw = portable_spec(fixture, receipt_data=wrong_receipt)
        archive = write_dossier(fixture.root / "dataset-mismatch.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})
        report = rc.run_dossier(archive, producer_root=fixture.root)
        entry = report["reruns"][0]
        self.assertEqual(entry["rerun"]["status"], "could_not_run")
        self.assertIn("dataset", entry["rerun"]["reason"])

    def test_multiple_specs_aggregate_and_one_failure_does_not_stop_others(self):
        fixture = Fixture(self)
        exact_spec, exact_raw = portable_spec(fixture)
        off_receipt = dict(fixture.receipt, score=fixture.receipt["score"] * 1.001)
        off_spec, off_raw = portable_spec(fixture, receipt_data=off_receipt,
                                          receipt_path=f"rerun/{REVISION_ID}/receipt/off.json")
        missing_spec, _ = portable_spec(fixture, receipt_path=f"rerun/{REVISION_ID}/receipt/missing.json")
        archive = write_dossier(fixture.root / "multi.zip",
                                dossier_plan(exact_spec, off_spec, missing_spec), {
                                    RECEIPT_PATH: exact_raw,
                                    f"rerun/{REVISION_ID}/receipt/off.json": off_raw,
                                })
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "not_reproduced", report["rerun"])
        self.assertEqual(report["rerun"]["spec_count"], 3)
        self.assertEqual(report["rerun"]["status_counts"],
                         {"could_not_run": 1, "not_reproduced": 1, "reproduced_exact": 1})
        statuses = [entry["rerun"]["status"] for entry in report["reruns"]]
        self.assertEqual(statuses, ["reproduced_exact", "not_reproduced", "could_not_run"])
        self.assertEqual(report["reruns"][1]["rerun"]["beyond_tolerance"], ["score"])
        self.assertEqual([failure["spec_index"] for failure in report["rerun"]["failures"]], [1, 2])
        self.assertEqual([failure["status"] for failure in report["rerun"]["failures"]],
                         ["not_reproduced", "could_not_run"])

    def test_aggregate_is_within_tolerance_when_specs_are_exact_or_within_tolerance(self):
        fixture = Fixture(self)
        exact_spec, exact_raw = portable_spec(fixture)
        nudged = dict(fixture.receipt, score=fixture.receipt["score"] * (1 + 1e-13))
        nudged_spec, nudged_raw = portable_spec(fixture, receipt_data=nudged,
                                                receipt_path=f"rerun/{REVISION_ID}/receipt/nudged.json")
        archive = write_dossier(fixture.root / "within.zip",
                                dossier_plan(nudged_spec, exact_spec), {
                                    f"rerun/{REVISION_ID}/receipt/nudged.json": nudged_raw,
                                    RECEIPT_PATH: exact_raw,
                                })
        report = rc.run_dossier(archive, producer_root=fixture.root)
        self.assertEqual(report["rerun"]["status"], "reproduced_within_tolerance", report["rerun"])
        statuses = [entry["rerun"]["status"] for entry in report["reruns"]]
        self.assertEqual(statuses, ["reproduced_within_tolerance", "reproduced_exact"])

    def test_cli_dossier_mode_exit_codes_overwrite_and_argument_errors(self):
        fixture = Fixture(self)
        spec, receipt_raw = portable_spec(fixture)
        archive = write_dossier(fixture.root / "ok.zip", dossier_plan(spec),
                                {RECEIPT_PATH: receipt_raw})
        out = fixture.root / "dossier-report.json"
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            code = rc.main(["--dossier", str(archive), "--producer-root", str(fixture.root),
                            "--out", str(out)])
        self.assertEqual(code, 0)
        self.assertIn("spec 0", captured.getvalue())
        self.assertIn("reproduced_exact", captured.getvalue())
        self.assertIn("overall", captured.getvalue())
        report = json.loads(out.read_text())
        self.assertEqual(report["mode"], "dossier")
        self.assertEqual(report["rerun"]["status"], "reproduced_exact")
        before = out.read_bytes()
        self.assertEqual(rc.main(["--dossier", str(archive), "--producer-root", str(fixture.root),
                                  "--out", str(out)]), 2)
        self.assertEqual(out.read_bytes(), before)

        off = dict(fixture.receipt, score=fixture.receipt["score"] * 1.001)
        off_spec, off_raw = portable_spec(fixture, receipt_data=off)
        off_archive = write_dossier(fixture.root / "off.zip", dossier_plan(off_spec),
                                    {RECEIPT_PATH: off_raw})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rc.main(["--dossier", str(off_archive), "--producer-root", str(fixture.root),
                                      "--out", str(fixture.root / "off-report.json")]), 1)

        empty_archive = write_dossier(fixture.root / "empty.zip", {"schema_version": 1, "rerun_specs": []})
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(rc.main(["--dossier", str(empty_archive), "--producer-root", str(fixture.root),
                                      "--out", str(fixture.root / "empty-report.json")]), 1)

        for argv in (
            ["--out", str(fixture.root / "neither.json")],
            [str(fixture.write()), "--dossier", str(archive), "--out", str(fixture.root / "both.json")],
        ):
            with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
                rc.main(argv)
            self.assertEqual(ctx.exception.code, 2)

    def test_standalone_failed_run_still_carries_declared_hashes(self):
        fixture = Fixture(self)
        spec = fixture.write()
        (fixture.work / "table.csv").unlink()
        report = rc.run_spec(spec)
        self.assertEqual(report["rerun"]["status"], "could_not_run")
        self.assertEqual(report["input_sha256"], sha(fixture.table))
        self.assertEqual(report["receipt_sha256"], sha(json.dumps(fixture.receipt).encode()))

    def test_max_plan_specs_matches_verifier_and_desk_constants(self):
        self.assertEqual(rc.MAX_PLAN_SPECS, 16)
        from verify_dossier import MAX_RERUN_SPECS
        self.assertEqual(MAX_RERUN_SPECS, rc.MAX_PLAN_SPECS)
        try:
            import regen_desk as desk
        except ImportError:
            return
        self.assertEqual(getattr(desk, "MAX_RERUN_SPECS", 16), rc.MAX_PLAN_SPECS)

    def test_desk_export_to_rerun_to_verification_end_to_end(self):
        import regen
        import regen_desk as desk
        import verify_dossier as vd

        fixture = Fixture(self)
        with tempfile.TemporaryDirectory() as workspace_temp:
            workspace = Path(workspace_temp)
            (workspace / "config").mkdir()
            shutil.copyfile(ROOT / "config" / "research-blueprints.json",
                            workspace / "config" / "research-blueprints.json")
            for name in ("data", "cache", "prov"):
                (workspace / name).mkdir()
            (workspace / "data" / "table.csv").write_bytes(fixture.table)
            (workspace / "studies" / "e2e").mkdir(parents=True)
            receipt_raw = json.dumps(fixture.receipt).encode()
            (workspace / "studies" / "e2e" / "receipt.json").write_bytes(receipt_raw)
            with patch.object(regen, "DATA", workspace / "data"), \
                    patch.object(regen, "CACHE", workspace / "cache"), \
                    patch.object(regen, "PROV", workspace / "prov"), \
                    patch.object(desk, "HOME", workspace):
                instance = desk.Desk(workspace / "desk")
                try:
                    record = instance.research_record({
                        "record_type": "rerun_spec",
                        "blueprint_id": "tissues",
                        "title": "End-to-end rerun spec",
                        "content": {
                            "schema_version": 1,
                            "entry_point": rc.ENTRY_POINT,
                            "producer": {"repository": "producer", "commit": fixture.commit},
                            "input": {"path": "data/table.csv",
                                      "sha256": sha(fixture.table)},
                            "receipt": {"path": "studies/e2e/receipt.json",
                                        "sha256": sha(receipt_raw)},
                            "arguments": {"group_by": "a", "target": "t", "seed": 0},
                        },
                    })
                    archive_bytes = instance.export_archive("tissues")
                finally:
                    instance.executor.shutdown(wait=True)
            self.assertRegex(record["revision_id"], r"^[0-9a-f]{32}$")
            archive = workspace / "desk-e2e.zip"
            archive.write_bytes(archive_bytes)
            report = rc.run_dossier(archive, producer_root=fixture.root)
            self.assertEqual(report["rerun"]["status"], "reproduced_exact", report["rerun"])
            self.assertEqual(report["archive_sha256"], sha(archive_bytes))
            self.assertEqual(len(report["reruns"]), 1)
            report_path = workspace / "desk-e2e-report.json"
            report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                   encoding="utf-8")
            verification = vd.verify_dossier(archive, strict=True,
                                             rerun_report_path=report_path)
            self.assertTrue(verification["verified"], verification["errors"])
            self.assertEqual(verification["errors"], [])
            self.assertEqual(verification["reproduction"], "reproduced_exact")
            self.assertEqual(verification["reproduction_report"]["status"], "matched")
            self.assertEqual(verification["rerun_specs"]["status"], "declared")


@unittest.skipUnless((KIT / ".git").exists() and (KIT / "examples/nist_ipsc/data/features.csv").exists(),
                     "sibling regen-benchmark-kit checkout not present")
class NistReceiptTests(unittest.TestCase):
    def test_the_vendored_nist_receipt_reruns_from_its_pinned_commit(self):
        try:
            import numpy, sklearn  # noqa: F401, E401
        except ImportError:
            self.skipTest("numpy and scikit-learn are needed to rerun regenbench")
        provenance = json.loads((EXAMPLE / "inputs" / "PROVENANCE.json").read_text(encoding="utf-8"))
        receipt = EXAMPLE / "inputs" / "nist_ipsc_regression_metrics.json"
        with tempfile.TemporaryDirectory() as temporary:
            spec = Path(temporary) / "spec.json"
            spec.write_text(json.dumps({
                "schema_version": 1, "entry_point": rc.ENTRY_POINT,
                "producer": {"repository": str(KIT), "commit": provenance["source_commit_that_added_the_receipt"]},
                "input": {"path": str(KIT / "examples/nist_ipsc/data/features.csv"),
                          "sha256": provenance["feature_table_sha256"]},
                "receipt": {"path": str(receipt), "sha256": provenance["receipt_sha256"]},
                "arguments": {"group_by": "source_well", "target": "reference_nuclear_fraction", "seed": 0}}))
            report = rc.run_spec(spec)
        self.assertIn(report["rerun"]["status"], {"reproduced_exact", "reproduced_within_tolerance"}, report["rerun"])
        self.assertLess(report["rerun"]["max_rel_deviation"], 1e-9)


if __name__ == "__main__":
    unittest.main()
