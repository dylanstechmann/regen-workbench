from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from verify_dossier import (  # noqa: E402
    DossierVerificationError,
    _entry_matches_rerun_spec,
    _unsafe_member_reason,
    main,
    verify_dossier,
)


def archive_bytes(members: dict[str, bytes], *, index_paths: list[str] | None = None,
                  overrides: dict[str, dict] | None = None, extra_index: list[dict] | None = None) -> bytes:
    """Build a dossier-shaped archive and derive archive-index.json from its members."""
    overrides = overrides or {}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        index = []
        for name in (index_paths if index_paths is not None else list(members)):
            blob = members.get(name, b"")
            row = {"path": name, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}
            row.update(overrides.get(name, {}))
            index.append(row)
        index.extend(extra_index or [])
        for name, blob in members.items():
            archive.writestr(name, blob)
        archive.writestr("archive-index.json",
                         json.dumps({"schema_version": 1, "notes_included": False, "files": index}).encode())
    return buffer.getvalue()


def dossier_document(linked: dict | None = None, *, runs: list | None = None,
                     run_source_lineage: dict | None = None) -> bytes:
    document = {
        "blueprint": {"id": "tissues", "title": "Tissue regeneration"},
        "campaigns": [],
        "runs": runs or [],
        "linked_research": linked or {"experiments": [], "model_bundles": []},
        "exported_utc": "2026-10-07T00:00:00Z",
    }
    if run_source_lineage is not None:
        document["run_source_lineage"] = run_source_lineage
    return json.dumps(document).encode()


def plan_document(inputs: list[dict] | None = None, *, rerun_specs=None,
                  rerun_spec_issues=None) -> bytes:
    document = {
        "schema_version": 1,
        "generated_utc": "2026-10-07T00:00:00Z",
        "workbench_revision": {"revision": "unknown", "detail": "test fixture"},
        "python_version": "3.12.3",
        "declared_dependencies": {"verification": ["python>=3.10 standard library only"], "rerun": []},
        "commands": {"verify_archive": "python tools/verify_dossier.py <archive.zip> --strict"},
        "inputs": inputs or [],
        "expected_outputs": [],
        "limits": ["fixture"],
    }
    if rerun_specs is not None:
        document["rerun_specs"] = rerun_specs
    if rerun_spec_issues is not None:
        document["rerun_spec_issues"] = rerun_spec_issues
    return json.dumps(document).encode()


RECEIPT_PATH = f"rerun/{'1' * 32}/receipt/receipt.json"
RECEIPT_BYTES = b'{"dataset_sha256": "' + b"b" * 64 + b'", "score": 0.3}\n'
SECOND_RECEIPT_PATH = f"rerun/{'2' * 32}/receipt/receipt.json"
SECOND_RECEIPT_BYTES = b'{"dataset_sha256": "' + b"b" * 64 + b'", "score": 0.4}\n'
INPUT_PATH = "examples/nist_ipsc/data/features.csv"
INPUT_SHA = "b" * 64
PRODUCER_REPO = "regen-benchmark-kit"
COMMIT = "a" * 40
ARGUMENTS = {"group_by": "source_well", "target": "reference_nuclear_fraction", "seed": 0}


def portable_spec(*, receipt_bytes: bytes = RECEIPT_BYTES, receipt_path: str = RECEIPT_PATH,
                  input_path: str = INPUT_PATH, input_sha: str = INPUT_SHA,
                  repository: str = PRODUCER_REPO, commit: str = COMMIT,
                  arguments: dict | None = None,
                  entry_point: str = "regenbench-regress/1") -> dict:
    return {
        "schema_version": 1,
        "entry_point": entry_point,
        "producer": {"repository": repository, "commit": commit},
        "input": {"path": input_path, "sha256": input_sha},
        "receipt": {"path": receipt_path, "sha256": hashlib.sha256(receipt_bytes).hexdigest()},
        "arguments": dict(ARGUMENTS if arguments is None else arguments),
    }


def single_report(spec: dict, status: str, *, reason=None) -> dict:
    return {
        "schema_version": 1,
        "tool": "tools/rerun_check.py",
        "entry_point": spec["entry_point"],
        "producer": {"repository": spec["producer"]["repository"],
                     "commit": spec["producer"]["commit"]},
        "arguments": dict(spec["arguments"]),
        "input_sha256": spec["input"]["sha256"],
        "receipt_sha256": spec["receipt"]["sha256"],
        "rerun": {"status": status, "reason": reason},
    }


def dossier_report(archive: Path, specs: list[dict], statuses: list[str], *,
                   archive_sha256: str | None = None) -> dict:
    entries = []
    for index, (spec, status) in enumerate(zip(specs, statuses)):
        entries.append({
            "spec_index": index,
            "entry_point": spec["entry_point"],
            "producer": dict(spec["producer"]),
            "arguments": dict(spec["arguments"]),
            "input_sha256": spec["input"]["sha256"],
            "receipt_sha256": spec["receipt"]["sha256"],
            "rerun": {"status": status, "reason": None},
        })
    return {
        "schema_version": 1,
        "tool": "tools/rerun_check.py",
        "mode": "dossier",
        "archive": archive.name,
        "archive_sha256": (archive_sha256 if archive_sha256 is not None
                           else hashlib.sha256(archive.read_bytes()).hexdigest()),
        "reruns": entries,
        "rerun": {"status": statuses[0] if statuses else "could_not_run", "reason": None},
    }


def minimal_members(**extra: bytes) -> dict[str, bytes]:
    members = {
        "dossier.json": dossier_document(),
        "research_records.json": json.dumps({"schema_version": 1, "records": []}).encode(),
        "research_dossier.md": b"# Tissue regeneration\n",
        "public_draft.md": b"# Discussion draft\n",
        "reproduction-plan.json": plan_document(),
    }
    members.update(extra)
    return members


def run_lineage_members():
    """One valid, relocatable search snapshot and its original absolute-path receipt."""
    run_id = "a" * 32
    provider = "pubmed"
    receipt_name = "1234567890123456789_desk-fetch.json"
    snapshot = b'{"redacted": true}\n'
    digest = hashlib.sha256(snapshot).hexdigest()
    receipt = json.dumps({
        "action": "desk-fetch",
        "when": "2026-11-28T00:00:00Z",
        "payload": {"provider": provider, "run_id": run_id,
                    "snapshot": "JSON reserialized with configured credentials redacted"},
        "outputs": [{"path": f"/historical/workstation/data/desk/runs/{run_id}/{provider}.json",
                     "sha256": digest, "bytes": len(snapshot)}],
    }, indent=2).encode()
    snapshot_path = f"runs/{run_id}/{provider}.json"
    receipt_path = f"run-source-lineage/{run_id}/{receipt_name}"
    snapshot_lineage = {
        "provider": provider,
        "declared_snapshot_sha256": digest,
        "declared_receipt_name": receipt_name,
        "archived_snapshot_path": snapshot_path,
        "archived_snapshot_sha256": digest,
        "archived_receipt_path": receipt_path,
        "archived_receipt_sha256": hashlib.sha256(receipt).hexdigest(),
        "collection_status": "collected",
        "problems": [],
    }
    lineage = {"schema_version": 1, "collection_status": "complete", "runs": [{
        "run_id": run_id, "declaration_status": "declared", "lineage_status": "collected_unverified",
        "snapshots": [snapshot_lineage],
    }]}
    run = {"id": run_id, "kind": "search", "status": "complete", "blueprint_id": "tissues",
           "created_utc": "2026-11-28T00:00:00Z",
           "result": {"hits": [], "providers": [{
               "provider": provider, "status": "ok", "count": 0,
               "file": f"{provider}.json", "sha256": digest, "receipt": receipt_name,
           }]}}
    members = minimal_members(**{snapshot_path: snapshot, receipt_path: receipt})
    members["dossier.json"] = dossier_document(runs=[run], run_source_lineage=lineage)
    return members, receipt_path, snapshot_lineage


def write_archive(directory: Path, blob: bytes, name: str = "dossier.zip") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_bytes(blob)
    return path


class VerifyDossierTests(unittest.TestCase):
    def test_intact_archive_verifies_and_separates_review_from_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), archive_bytes(minimal_members()))
            report = verify_dossier(path, strict=True)
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["ancestry_resolved"], "no_linked_sources_declared")
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(report["reproduction"], "not_attempted")
        self.assertTrue(report["reproduction_requirements"]["plan_present"])
        self.assertEqual(report["inventory"]["indexed_files"], 5)

    def test_changed_bytes_fail_with_the_offending_path(self):
        members = minimal_members()
        blob = archive_bytes(members)
        tampered = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(blob)) as source, zipfile.ZipFile(tampered, "w") as target:
            for name in source.namelist():
                content = source.read(name)
                if name == "research_dossier.md":
                    content = content + b"appended after export\n"
                target.writestr(name, content)
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), tampered.getvalue()))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("research_dossier.md" in error and "inventory hash" in error
                            for error in report["errors"]), report["errors"])

    def test_missing_inventoried_file_is_reported(self):
        members = minimal_members()
        paths = list(members) + ["runs/" + "a" * 32 + "/run.json"]
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), archive_bytes(members, index_paths=paths))
            report = verify_dossier(path)
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("does not contain" in error for error in report["errors"]), report["errors"])

    def test_required_documents_must_be_present(self):
        members = minimal_members()
        del members["research_records.json"]
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["bytes_verified"])
        self.assertIn("required document is missing: research_records.json", report["errors"])

    def test_escaping_and_absolute_member_paths_are_rejected(self):
        for unsafe in ("../escape.md", "/etc/passwd", "runs/../../escape.md", " leading.md"):
            with self.subTest(unsafe=unsafe):
                members = minimal_members()
                buffer = io.BytesIO()
                with zipfile.ZipFile(buffer, "w") as archive:
                    for name, blob in members.items():
                        archive.writestr(name, blob)
                    archive.writestr(unsafe, b"payload")
                    index = [{"path": name, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}
                             for name, blob in members.items()]
                    archive.writestr("archive-index.json",
                                     json.dumps({"schema_version": 1, "files": index}).encode())
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), buffer.getvalue()))
                self.assertFalse(report["bytes_verified"])
                # The verifier quotes the raw member name with !r, so compare the same way.
                self.assertTrue(any("unsafe archive member" in error and repr(unsafe) in error
                                    for error in report["errors"]), report["errors"])

    def test_member_name_rule_rejects_backslashes_and_traversal(self):
        # Exercised directly because Windows zipfile rewrites os.sep both when
        # writing and when reading names, so a backslash member cannot be built
        # portably through an archive. A foreign archiver can still emit one.
        for unsafe, reason in (
            ("dir\\file.md", "backslash"),
            ("..", "relative traversal"),
            ("a/../../b.md", "relative traversal"),
            ("./a.md", "non-canonical"),
            ("a//b.md", "non-canonical"),
            ("/abs.md", "absolute"),
            ("C:/abs.md", "absolute"),
            ("trailing /file.md", "whitespace"),
            ("", "empty"),
            ("runs/", "empty or directory"),
        ):
            with self.subTest(unsafe=unsafe):
                detected = _unsafe_member_reason(unsafe)
                self.assertIsNotNone(detected, unsafe)
                self.assertIn(reason, detected)
        for safe in ("dossier.json", "runs/abc/metrics.json", "linked-research/experiments/e1/experiment.json"):
            with self.subTest(safe=safe):
                self.assertIsNone(_unsafe_member_reason(safe))

    def test_symlink_member_is_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, blob in minimal_members().items():
                archive.writestr(name, blob)
            info = zipfile.ZipInfo("linked-research/experiments/e1/experiment.json")
            info.external_attr = (0o120777 << 16)
            archive.writestr(info, "/etc/passwd")
            archive.writestr("archive-index.json", json.dumps({"schema_version": 1, "files": [
                {"path": "dossier.json", "sha256": "0" * 64, "bytes": 1}]}).encode())
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), buffer.getvalue()))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("symlink" in error for error in report["errors"]), report["errors"])

    def test_duplicate_member_is_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name, blob in minimal_members().items():
                archive.writestr(name, blob)
            archive.writestr("research_dossier.md", b"# A second copy\n")
            archive.writestr("archive-index.json", json.dumps({"schema_version": 1, "files": [
                {"path": "dossier.json", "sha256": "0" * 64, "bytes": 1}]}).encode())
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), buffer.getvalue()))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("duplicate archive member" in error for error in report["errors"]), report["errors"])

    def test_oversize_member_is_rejected_without_reading_it(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, blob in minimal_members().items():
                archive.writestr(name, blob)
            archive.writestr("runs/" + "b" * 32 + "/huge.csv", b"0" * 20_000_001)
            archive.writestr("archive-index.json", json.dumps({"schema_version": 1, "files": [
                {"path": "dossier.json", "sha256": "0" * 64, "bytes": 1}]}).encode())
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), buffer.getvalue()))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("exceeds the" in error and "huge.csv" in error for error in report["errors"]),
                        report["errors"])

    def test_undeclared_member_is_a_warning_and_a_strict_failure(self):
        members = minimal_members()
        declared = [name for name in members if name != "public_draft.md"]
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), archive_bytes(members, index_paths=declared))
            lenient = verify_dossier(path)
            strict = verify_dossier(path, strict=True)
        self.assertTrue(lenient["bytes_verified"], lenient["errors"])
        self.assertIn("public_draft.md", lenient["inventory"]["undeclared_members"])
        self.assertTrue(any("not listed in the inventory" in warning for warning in lenient["warnings"]))
        self.assertFalse(strict["bytes_verified"])

    def test_run_output_mismatched_at_export_is_surfaced(self):
        run_path = "runs/" + "c" * 32 + "/metrics.json"
        members = minimal_members(**{run_path: b'{"metric": 1}'})
        overrides = {run_path: {"listed_in_run_manifest": True, "source_matches_run_manifest": False,
                                "source_sha256": "d" * 64}}
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), archive_bytes(members, overrides=overrides))
            lenient = verify_dossier(path)
            strict = verify_dossier(path, strict=True)
        self.assertTrue(lenient["bytes_verified"], lenient["errors"])
        self.assertEqual(lenient["inventory"]["run_outputs_mismatched_at_export"], [run_path])
        self.assertFalse(strict["bytes_verified"])
        self.assertTrue(any("run manifest hash" in error for error in strict["errors"]))

    def test_declared_linked_source_must_resolve_inside_the_archive(self):
        output = "linked-research/experiments/e1/outputs/receipt.json"
        blob = b'{"receipt": true}'
        linked = {"experiments": [{"experiment_id": "e1", "title": "Imaging", "files": [
            {"archive_path": output, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}]}],
            "model_bundles": []}
        members = minimal_members(**{output: blob})
        members["dossier.json"] = dossier_document(linked)
        with tempfile.TemporaryDirectory() as temp:
            resolved = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
            self.assertEqual(resolved["ancestry_resolved"], "resolved", resolved["errors"])
            self.assertEqual(resolved["ancestry"]["resolved"], [output])

            absent = dict(members)
            del absent[output]
            report = verify_dossier(write_archive(Path(temp), archive_bytes(absent), name="absent.zip"))
            self.assertEqual(report["ancestry_resolved"], "unresolved")
            self.assertIn(output, report["ancestry"]["missing"])

            swapped = dict(members)
            swapped[output] = b'{"receipt": false}'
            report = verify_dossier(write_archive(Path(temp), archive_bytes(swapped), name="swapped.zip"))
            self.assertEqual(report["ancestry_resolved"], "unresolved")
            self.assertIn(output, report["ancestry"]["mismatched"])

    def test_valid_run_source_lineage_verifies_and_legacy_state_is_explicit(self):
        members, _receipt_path, _lineage = run_lineage_members()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
            legacy = verify_dossier(write_archive(Path(temp), archive_bytes(minimal_members()), name="legacy.zip"),
                                    strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["ancestry_resolved"], "resolved")
        self.assertEqual(report["run_source_lineage"]["status"], "resolved")
        self.assertEqual(report["run_source_lineage"]["runs"][0]["snapshots"][0]["status"], "resolved")
        self.assertEqual(report["scientific_lineage"], "no_research_records")
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(report["reproduction"], "not_attempted")
        self.assertTrue(legacy["verified"], legacy["errors"])
        self.assertEqual(legacy["run_source_lineage"]["status"], "not_declared")
        self.assertEqual(legacy["run_source_lineage"]["availability"], "unavailable")

    def test_omitted_run_lineage_is_not_accepted_as_legacy_absence(self):
        members, _receipt_path, _lineage = run_lineage_members()
        document = json.loads(members["dossier.json"])
        document["run_source_lineage"]["runs"] = []
        members["dossier.json"] = json.dumps(document).encode()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
        self.assertTrue(any("omitted from run-source lineage coverage" in problem
                            for problem in report["run_source_lineage"]["problems"]))

    def test_original_run_result_provider_and_snapshot_digest_are_binding(self):
        for field, value, expected_problem in (
            ("provider", "openalex", "provider coverage"),
            ("sha256", "0" * 64, "original run-result declaration"),
        ):
            with self.subTest(field=field):
                members, _receipt_path, _lineage = run_lineage_members()
                document = json.loads(members["dossier.json"])
                document["runs"][0]["result"]["providers"][0][field] = value
                members["dossier.json"] = json.dumps(document).encode()
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
                self.assertFalse(report["verified"])
                self.assertTrue(report["bytes_verified"], report["errors"])
                self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
                self.assertTrue(any(expected_problem in problem
                                    for problem in report["run_source_lineage"]["problems"]))

    def test_false_not_declared_cannot_hide_original_snapshot_declaration(self):
        members, _receipt_path, _lineage = run_lineage_members()
        document = json.loads(members["dossier.json"])
        document["run_source_lineage"]["runs"][0] = {
            "run_id": "a" * 32, "declaration_status": "not_declared",
            "lineage_status": "unavailable", "snapshots": [],
        }
        members["dossier.json"] = json.dumps(document).encode()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
        self.assertTrue(any("falsely claims not_declared" in problem
                            for problem in report["run_source_lineage"]["problems"]))

    def test_legacy_run_results_without_snapshot_references_remain_valid(self):
        for state in ("missing", "null"):
            with self.subTest(state=state):
                provider = {"provider": "pubmed", "status": "ok", "count": 0}
                if state == "null":
                    provider["receipt"] = None
                run = {"id": "d" * 32, "kind": "search", "status": "complete", "blueprint_id": "tissues",
                       "created_utc": "2026-11-28T00:00:00Z",
                       "result": {"hits": [], "providers": [provider]}}
                members = minimal_members()
                members["dossier.json"] = dossier_document(runs=[run])
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
                self.assertTrue(report["verified"], report["errors"])
                self.assertEqual(report["run_source_lineage"]["status"], "not_declared")
                self.assertEqual(report["run_source_lineage"]["availability"], "unavailable")

    def test_malformed_receipt_cannot_impersonate_legacy_absence(self):
        for malformed in (123, {}, True, []):
            for lineage_state in ("not_declared", "omitted"):
                with self.subTest(receipt=malformed, lineage_state=lineage_state):
                    members, _receipt_path, _lineage = run_lineage_members()
                    document = json.loads(members["dossier.json"])
                    document["runs"][0]["result"]["providers"][0]["receipt"] = malformed
                    if lineage_state == "omitted":
                        del document["run_source_lineage"]
                    else:
                        document["run_source_lineage"]["runs"][0] = {
                            "run_id": "a" * 32, "declaration_status": "not_declared",
                            "lineage_status": "unavailable", "snapshots": [],
                        }
                    members["dossier.json"] = json.dumps(document).encode()
                    with tempfile.TemporaryDirectory() as temp:
                        report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
                    self.assertFalse(report["verified"])
                    self.assertTrue(report["bytes_verified"], report["errors"])
                    self.assertEqual(report["ancestry_resolved"], "unresolved")
                    self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
                    self.assertNotEqual(report["run_source_lineage"]["status"], "not_declared")
                    problems = report["run_source_lineage"]["problems"]
                    self.assertTrue(any("malformed non-string receipt" in problem for problem in problems))
                    expected = "falsely claims not_declared" if lineage_state == "not_declared" else "lineage is omitted"
                    self.assertTrue(any(expected in problem for problem in problems))

    def test_deleted_run_receipt_is_unresolved_without_changing_archived_byte_integrity(self):
        members, receipt_path, _lineage = run_lineage_members()
        del members[receipt_path]
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["ancestry_resolved"], "unresolved")
        self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
        self.assertTrue(any("receipt is missing" in problem
                            for problem in report["run_source_lineage"]["problems"]))

    def test_modified_run_receipt_is_unresolved_even_when_inventory_is_refreshed(self):
        members, receipt_path, lineage = run_lineage_members()
        receipt = json.loads(members[receipt_path])
        members[receipt_path] = json.dumps(receipt, indent=4).encode()
        lineage["archived_receipt_sha256"] = "0" * 64  # export declaration still names the original receipt
        members["dossier.json"] = dossier_document(
            runs=[json.loads(members["dossier.json"])["runs"][0]],
            run_source_lineage={"schema_version": 1, "collection_status": "complete", "runs": [{
                "run_id": "a" * 32, "declaration_status": "declared",
                "lineage_status": "collected_unverified", "snapshots": [lineage]}]})
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertTrue(any("receipt digest" in problem for problem in report["run_source_lineage"]["problems"]))

    def test_wrong_receipt_run_provider_or_snapshot_digest_is_rejected(self):
        for field, value in (("run_id", "b" * 32), ("provider", "openalex")):
            with self.subTest(field=field):
                members, receipt_path, lineage = run_lineage_members()
                receipt = json.loads(members[receipt_path])
                receipt["payload"][field] = value
                members[receipt_path] = json.dumps(receipt).encode()
                lineage["archived_receipt_sha256"] = hashlib.sha256(members[receipt_path]).hexdigest()
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
                self.assertFalse(report["verified"])
                self.assertTrue(report["bytes_verified"], report["errors"])
                self.assertTrue(any(f"payload.{field}" in problem
                                    for problem in report["run_source_lineage"]["problems"]))

        members, receipt_path, lineage = run_lineage_members()
        receipt = json.loads(members[receipt_path])
        receipt["outputs"][0]["sha256"] = "0" * 64
        members[receipt_path] = json.dumps(receipt).encode()
        lineage["archived_receipt_sha256"] = hashlib.sha256(members[receipt_path]).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertTrue(any("output digest" in problem for problem in report["run_source_lineage"]["problems"]))

    def test_forged_absolute_receipt_output_cannot_redirect_snapshot_resolution(self):
        members, receipt_path, lineage = run_lineage_members()
        receipt = json.loads(members[receipt_path])
        receipt["outputs"][0]["path"] = "/etc/passwd"
        members[receipt_path] = json.dumps(receipt).encode()
        lineage["archived_receipt_sha256"] = hashlib.sha256(members[receipt_path]).hexdigest()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertFalse(report["verified"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertTrue(any("output basename" in problem for problem in report["run_source_lineage"]["problems"]))

    def test_archive_without_a_plan_warns_instead_of_failing(self):
        members = minimal_members()
        del members["reproduction-plan.json"]
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertFalse(report["reproduction_requirements"]["plan_present"])
        self.assertTrue(any("no reproduction-plan.json" in warning for warning in report["warnings"]))

    def test_unreadable_and_absent_archives_raise_actionable_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(DossierVerificationError, "does not exist"):
                verify_dossier(Path(temp) / "missing.zip")
            broken = write_archive(Path(temp), b"not a zip file", name="broken.zip")
            with self.assertRaisesRegex(DossierVerificationError, "readable zip"):
                verify_dossier(broken)

    def test_relocated_archive_verifies_and_cli_reports_status(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            original = write_archive(Path(first) / "nested", archive_bytes(minimal_members()))
            moved = Path(second) / "renamed-copy.zip"
            moved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, moved)
            report_path = Path(second) / "report.json"
            self.assertEqual(main([str(moved), "--strict", "--out", str(report_path)]), 0)
            saved = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertTrue(saved["bytes_verified"])
            self.assertEqual(saved["archive"], "renamed-copy.zip")
            self.assertEqual(main([str(moved), "--out", str(report_path)]), 2)

    def test_cli_returns_one_for_a_failed_verification(self):
        members = minimal_members()
        del members["dossier.json"]
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), archive_bytes(members))
            self.assertEqual(main([str(path)]), 1)

    def test_bzip2_compression_is_rejected(self):
        members = minimal_members()
        buffer = io.BytesIO()
        try:
            with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_BZIP2) as archive:
                index = []
                for name, blob in members.items():
                    index.append({"path": name, "sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)})
                    archive.writestr(name, blob)
                archive.writestr(
                    "archive-index.json",
                    json.dumps({"schema_version": 1, "notes_included": False, "files": index}).encode(),
                )
        except (NotImplementedError, RuntimeError):
            self.skipTest("bzip2 zip compression unavailable")
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), buffer.getvalue()))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("unsupported compression method" in err for err in report["errors"]), report["errors"])

    def test_corrupt_deflate_stream_produces_structured_error(self):
        members = minimal_members()
        members["research_dossier.md"] = b"# Corrupt deflate payload\n" * 10
        blob = archive_bytes(members)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            info = archive.getinfo("research_dossier.md")
        raw = bytearray(blob)
        fn_len, extra_len = struct.unpack_from("<HH", raw, info.header_offset + 26)
        data_offset = info.header_offset + 30 + fn_len + extra_len
        for idx in range(info.compress_size):
            raw[data_offset + idx] = 0xFF
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), bytes(raw)))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("could not be read safely" in err for err in report["errors"]), report["errors"])

    def test_actual_uncompressed_bytes_exceeding_declared_size_are_rejected(self):
        members = minimal_members()
        blob = archive_bytes(members)
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), blob)
            with zipfile.ZipFile(path) as archive:
                info = archive.getinfo("research_dossier.md")
                with patch.object(archive, "open", return_value=io.BytesIO(b"x" * (info.file_size + 50))):
                    with self.assertRaisesRegex(DossierVerificationError, "exceed declared size"):
                        from verify_dossier import _read_bounded_member
                        _read_bounded_member(archive, info, 100_000_000)

    def test_second_full_archive_read_is_eliminated_for_non_receipts(self):
        members, _receipt_path, _lineage = run_lineage_members()
        blob = archive_bytes(members)
        with tempfile.TemporaryDirectory() as temp:
            path = write_archive(Path(temp), blob)
            with patch.object(zipfile.ZipFile, "read", side_effect=AssertionError("unbounded ZipFile.read called")):
                report = verify_dossier(path, strict=True)
        self.assertTrue(report["verified"], report["errors"])


class RerunDossierTests(unittest.TestCase):
    def test_valid_rerun_spec_binds_archived_receipt_and_leaves_input_external(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        block = report["rerun_specs"]
        self.assertEqual(block["status"], "declared")
        self.assertEqual(block["count"], 1)
        self.assertEqual(block["problems"], [])
        summary = block["specs"][0]
        self.assertEqual(summary["index"], 0)
        self.assertEqual(summary["entry_point"], "regenbench-regress/1")
        self.assertEqual(summary["producer"], spec["producer"])
        self.assertEqual(summary["arguments"], spec["arguments"])
        self.assertEqual(summary["receipt"], {
            "path": RECEIPT_PATH,
            "sha256": spec["receipt"]["sha256"],
            "in_archive": True,
            "resolved": True,
        })
        self.assertEqual(summary["input"], {
            "path": INPUT_PATH,
            "sha256": INPUT_SHA,
            "in_archive": False,
            "resolved": None,
        })
        self.assertEqual(report["reproduction_requirements"]["rerun_specs"],
                         {"status": "declared", "count": 1})
        self.assertEqual(report["reproduction"], "not_attempted")

    def test_missing_pinned_archive_receipt_fails_verification(self):
        spec = portable_spec()
        members = minimal_members()
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["verified"])
        self.assertFalse(report["bytes_verified"])
        self.assertEqual(report["rerun_specs"]["status"], "incomplete")
        self.assertTrue(any(
            "declares pinned archive path" in error and "missing from the archive" in error
            for error in report["errors"]
        ), report["errors"])
        binding = report["rerun_specs"]["specs"][0]["receipt"]
        self.assertFalse(binding["in_archive"])
        self.assertFalse(binding["resolved"])

    def test_archived_receipt_whose_bytes_differ_from_declared_hash_fails(self):
        spec = portable_spec()
        spec["receipt"]["sha256"] = "c" * 64
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["verified"])
        self.assertEqual(report["rerun_specs"]["status"], "incomplete")
        self.assertTrue(any("does not match the archived bytes" in error
                            for error in report["errors"]), report["errors"])
        self.assertFalse(report["rerun_specs"]["specs"][0]["receipt"]["resolved"])

    def test_invalid_portable_specs_fail_structure_validation(self):
        cases = []
        cases.append(("absolute repository", portable_spec(repository="/tmp/regen-benchmark-kit")))
        traversal = portable_spec()
        traversal["input"]["path"] = "../escape.csv"
        cases.append(("traversal path", traversal))
        extra_key = portable_spec()
        extra_key["command"] = "python anything.py"
        cases.append(("extra key", extra_key))
        bad_arguments = portable_spec(
            arguments={"group_by": "source_well", "target": "../bad target", "seed": 0})
        cases.append(("invalid arguments", bad_arguments))
        for label, spec in cases:
            with self.subTest(label=label):
                members = minimal_members()
                members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
                self.assertEqual(report["rerun_specs"]["status"], "invalid")
                self.assertFalse(report["verified"])
                self.assertTrue(any(
                    "reproduction-plan.json rerun_specs[0] is invalid:" in error
                    for error in report["errors"]
                ), report["errors"])

    def test_rerun_spec_list_shape_and_bounds(self):
        spec = portable_spec()
        for value, message in (
            ("not-a-list", "rerun_specs must be a list"),
            ([spec] * 17, "more than 16 rerun specs"),
        ):
            with self.subTest(value=value if isinstance(value, str) else len(value)):
                members = minimal_members()
                members["reproduction-plan.json"] = plan_document(rerun_specs=value)
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
                self.assertFalse(report["verified"])
                self.assertTrue(any(message in error for error in report["errors"]), report["errors"])

    def test_plan_without_rerun_specs_reports_not_declared(self):
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(minimal_members())))
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["rerun_specs"],
                         {"status": "not_declared", "count": 0, "specs": [], "problems": [],
                          "issues": []})
        self.assertEqual(report["reproduction_requirements"]["rerun_specs"],
                         {"status": "not_declared", "count": 0})
        self.assertIsNone(report["reproduction_report"])
        empty_members = minimal_members()
        empty_members["reproduction-plan.json"] = plan_document(rerun_specs=[])
        with tempfile.TemporaryDirectory() as temp:
            empty = verify_dossier(write_archive(Path(temp), archive_bytes(empty_members)))
        self.assertEqual(empty["rerun_specs"]["status"], "not_declared")
        self.assertEqual(empty["rerun_specs"]["count"], 0)

    def test_rerun_spec_issues_are_validated(self):
        valid_issue = {"revision_id": "rev-1", "field": "receipt", "kind": "missing",
                       "detail": "receipt path was not portable"}
        members = minimal_members()
        members["reproduction-plan.json"] = plan_document(rerun_spec_issues=[valid_issue])
        with tempfile.TemporaryDirectory() as temp:
            accepted = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertTrue(accepted["verified"], accepted["errors"])
        self.assertEqual(accepted["errors"], [])
        self.assertEqual(accepted["rerun_specs"]["status"], "incomplete")
        self.assertEqual(accepted["rerun_specs"]["issues"], [valid_issue])
        self.assertIn(
            "reproduction plan lists 1 rerun spec issue(s); see rerun_specs.issues",
            accepted["warnings"],
        )

        malformed = [
            (
                {"revision_id": "rev-1", "field": "receipt", "kind": "missing"},
                "reproduction-plan.json rerun_spec_issues[0] must be an object with exactly "
                "revision_id, field, kind, detail",
            ),
            (
                {"revision_id": "rev-1", "field": "other", "kind": "missing", "detail": "x"},
                "reproduction-plan.json rerun_spec_issues[0] field must be input, receipt or spec",
            ),
            (
                {"revision_id": "rev-1", "field": "input", "kind": "missing", "detail": "x" * 501},
                "reproduction-plan.json rerun_spec_issues[0] fields must be non-empty strings up to "
                "500 characters",
            ),
            (
                {"revision_id": "rev-1", "field": "spec", "kind": "missing", "detail": "x",
                 "extra": "y"},
                "reproduction-plan.json rerun_spec_issues[0] must be an object with exactly "
                "revision_id, field, kind, detail",
            ),
        ]
        for issue, expected in malformed:
            with self.subTest(issue=sorted(issue)):
                members = minimal_members()
                members["reproduction-plan.json"] = plan_document(rerun_spec_issues=[issue])
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
                self.assertFalse(report["verified"])
                self.assertIn(expected, report["errors"])
                self.assertEqual(report["rerun_specs"]["issues"], [issue])

        for value, expected in (
            ("not-a-list", "reproduction-plan.json rerun_spec_issues must be a list"),
            ([valid_issue] * 201,
             "reproduction-plan.json rerun_spec_issues has more than 200 entries"),
        ):
            label = len(value) if isinstance(value, list) else value
            with self.subTest(value=label):
                members = minimal_members()
                members["reproduction-plan.json"] = plan_document(rerun_spec_issues=value)
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
                self.assertFalse(report["verified"])
                self.assertIn(expected, report["errors"])
                if not isinstance(value, list):
                    self.assertEqual(report["rerun_specs"]["issues"], [])

    def test_rerun_specs_are_not_checked_without_rerun_check_sibling(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            report_path = Path(temp) / "rerun-report.json"
            report_path.write_text(
                json.dumps(single_report(spec, "reproduced_exact")), encoding="utf-8")
            with patch("verify_dossier._rc", None):
                report = verify_dossier(archive)
                bound = verify_dossier(archive, rerun_report_path=report_path)
            self.assertTrue(report["verified"], report["errors"])
        block = report["rerun_specs"]
        self.assertEqual(block["status"], "not_checked")
        self.assertEqual(block["count"], 1)
        self.assertEqual(block["specs"], [])
        self.assertEqual(block["issues"], [])
        self.assertIn("compatible rerun_check.py", block["detail"])
        self.assertIn("validate_record_spec", block["detail"])
        self.assertIn("rerun_check.py", block["detail"])
        self.assertTrue(any("compatible rerun_check.py" in warning for warning in report["warnings"]))
        self.assertEqual(report["reproduction_requirements"]["rerun_specs"],
                         {"status": "not_checked", "count": 1})

        self.assertTrue(bound["verified"], bound["errors"])
        self.assertEqual(bound["errors"], [])
        self.assertEqual(bound["rerun_specs"]["status"], "not_checked")
        self.assertEqual(bound["reproduction"], "not_attempted")
        bound_report = bound["reproduction_report"]
        self.assertEqual(bound_report["status"], "unmatched")
        self.assertIsNone(bound_report["reported_status"])
        self.assertEqual(len(bound_report["report_sha256"]), 64)
        self.assertTrue(any("compatible rerun_check.py" in problem
                            for problem in bound_report["problems"]), bound_report["problems"])
        self.assertTrue(any("rerun report" in warning for warning in bound["warnings"]))

    def test_module_load_ignores_rerun_check_without_validate_record_spec(self):
        import importlib
        import importlib.util
        import types
        fake = types.ModuleType("rerun_check")
        fake.VALUE = 1
        original_import = importlib.import_module

        def fake_import(name, *args, **kwargs):
            if name == "rerun_check":
                return fake
            return original_import(name, *args, **kwargs)

        spec = importlib.util.spec_from_file_location(
            "verify_dossier_mixed_probe", ROOT / "tools" / "verify_dossier.py")
        module = importlib.util.module_from_spec(spec)
        with patch("importlib.import_module", side_effect=fake_import):
            spec.loader.exec_module(module)
        self.assertIsNone(module._rc)

    def test_single_spec_rerun_report_is_matched_and_surfaced(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            report_path = Path(temp) / "rerun-report.json"
            report_path.write_text(
                json.dumps(single_report(spec, "reproduced_within_tolerance")), encoding="utf-8")
            report = verify_dossier(archive, rerun_report_path=report_path)
            expected_sha = hashlib.sha256(report_path.read_bytes()).hexdigest()
        self.assertTrue(report["verified"], report["errors"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["reproduction"], "reproduced_within_tolerance")
        block = report["reproduction_report"]
        self.assertEqual(block["status"], "matched")
        self.assertEqual(block["reported_status"], "reproduced_within_tolerance")
        self.assertEqual(block["report_sha256"], expected_sha)
        self.assertEqual(len(block["report_sha256"]), 64)
        self.assertEqual(block["matched_spec_indexes"], [0])
        self.assertEqual(block["reruns"], [{
            "spec_index": 0,
            "status": "reproduced_within_tolerance",
            "reason": None,
        }])
        self.assertEqual(block["problems"], [])
        self.assertEqual(report["warnings"], [])

    def test_dossier_shape_rerun_report_binds_archive_sha_and_aggregates(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            report_path = Path(temp) / "dossier-report.json"
            report_path.write_text(
                json.dumps(dossier_report(archive, [spec], ["reproduced_exact"])), encoding="utf-8")
            report = verify_dossier(archive, rerun_report_path=report_path)

            wrong_path = Path(temp) / "wrong-archive-report.json"
            wrong_path.write_text(
                json.dumps(dossier_report(archive, [spec], ["reproduced_exact"],
                                          archive_sha256="0" * 64)), encoding="utf-8")
            wrong = verify_dossier(archive, rerun_report_path=wrong_path)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["reproduction"], "reproduced_exact")
        self.assertEqual(report["reproduction_report"]["status"], "matched")
        self.assertEqual(report["reproduction_report"]["reported_status"], "reproduced_exact")
        self.assertEqual(report["reproduction_report"]["matched_spec_indexes"], [0])
        self.assertEqual(report["reproduction_report"]["reruns"][0]["spec_index"], 0)

        self.assertTrue(wrong["verified"], wrong["errors"])
        self.assertEqual(wrong["reproduction"], "not_attempted")
        self.assertEqual(wrong["reproduction_report"]["status"], "invalid")
        self.assertEqual(wrong["reproduction_report"]["problems"],
                         ["rerun report archive_sha256 does not match the verified archive file"])
        self.assertTrue(any("rerun report" in warning for warning in wrong["warnings"]),
                        wrong["warnings"])
        self.assertEqual(len(wrong["reproduction_report"]["report_sha256"]), 64)

    def test_dossier_rerun_report_aggregates_statuses_like_rerun_check(self):
        first = portable_spec()
        second = portable_spec(receipt_bytes=SECOND_RECEIPT_BYTES,
                               receipt_path=SECOND_RECEIPT_PATH)
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES,
                                     SECOND_RECEIPT_PATH: SECOND_RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[first, second])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            report_path = Path(temp) / "dossier-report.json"
            report_path.write_text(json.dumps(dossier_report(
                archive, [first, second], ["reproduced_exact", "reproduced_within_tolerance"],
            )), encoding="utf-8")
            report = verify_dossier(archive, rerun_report_path=report_path)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["reproduction_report"]["status"], "matched")
        self.assertEqual(report["reproduction_report"]["reported_status"],
                         "reproduced_within_tolerance")
        self.assertEqual(report["reproduction"], "reproduced_within_tolerance")
        self.assertEqual(report["reproduction_report"]["matched_spec_indexes"], [0, 1])
        self.assertEqual([row["spec_index"] for row in report["reproduction_report"]["reruns"]],
                         [0, 1])

    def test_unmatched_rerun_report_stays_not_attempted_and_warns(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        mutations = [
            ("commit", {"producer": {"repository": PRODUCER_REPO, "commit": "c" * 40}}),
            ("arguments", {"arguments": {"group_by": "source_well", "target": "other_target",
                                         "seed": 0}}),
            ("input", {"input_sha256": "d" * 64}),
        ]
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            for label, override in mutations:
                with self.subTest(label=label):
                    document = single_report(spec, "reproduced_exact")
                    document.update(override)
                    report_path = Path(temp) / f"unmatched-{label}.json"
                    report_path.write_text(json.dumps(document), encoding="utf-8")
                    report = verify_dossier(archive, rerun_report_path=report_path)
                    self.assertTrue(report["verified"], report["errors"])
                    self.assertEqual(report["reproduction"], "not_attempted")
                    self.assertEqual(report["reproduction_report"]["status"], "unmatched")
                    self.assertEqual(report["reproduction_report"]["matched_spec_indexes"], [])
                    self.assertEqual(report["reproduction_report"]["reruns"], [])
                    self.assertTrue(any("rerun report" in warning for warning in report["warnings"]),
                                    report["warnings"])

    def test_missing_and_invalid_json_rerun_reports(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            with self.assertRaisesRegex(DossierVerificationError, "does not exist"):
                verify_dossier(archive, rerun_report_path=Path(temp) / "missing.json")
            bad_path = Path(temp) / "bad.json"
            bad_path.write_text("{not valid json", encoding="utf-8")
            report = verify_dossier(archive, rerun_report_path=bad_path)
            bad_sha = hashlib.sha256(bad_path.read_bytes()).hexdigest()
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["reproduction"], "not_attempted")
        block = report["reproduction_report"]
        self.assertEqual(block["status"], "invalid")
        self.assertEqual(block["report_sha256"], bad_sha)
        self.assertTrue(any("rerun report" in warning for warning in report["warnings"]),
                        report["warnings"])

    def test_producer_relative_rerun_path_is_external_and_canonical_missing_is_pinned(self):
        spec = portable_spec(input_path="rerun/features.csv")
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["rerun_specs"]["status"], "declared")
        self.assertIsNone(report["rerun_specs"]["specs"][0]["input"]["resolved"])
        self.assertFalse(report["rerun_specs"]["specs"][0]["input"]["in_archive"])

        for noncanonical in ("rerun/features.csv", "rerun/r1/receipt/x.json"):
            with self.subTest(noncanonical=noncanonical):
                spec = portable_spec(input_path=noncanonical)
                members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
                members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
                with tempfile.TemporaryDirectory() as temp:
                    report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
                self.assertTrue(report["verified"], report["errors"])
                self.assertEqual(report["rerun_specs"]["specs"][0]["input"]["resolved"], None)
                self.assertEqual(report["errors"], [])

        missing = f"rerun/{'3' * 32}/receipt/missing.json"
        pinned = portable_spec(receipt_path=missing)
        members = minimal_members()
        members["reproduction-plan.json"] = plan_document(rerun_specs=[pinned])
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["verified"])
        self.assertEqual(report["rerun_specs"]["status"], "incomplete")
        self.assertTrue(any(
            f"declares pinned archive path {missing}, which is missing from the archive" in error
            for error in report["errors"]
        ), report["errors"])
        self.assertFalse(report["rerun_specs"]["specs"][0]["receipt"]["resolved"])

    def test_rerun_spec_issues_make_status_incomplete_and_block_report_matching(self):
        spec = portable_spec()
        issue = {"revision_id": "rev-1", "field": "receipt", "kind": "missing",
                 "detail": "receipt path was not portable"}
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec],
                                                          rerun_spec_issues=[issue])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            plain = verify_dossier(archive, strict=True)
            report_path = Path(temp) / "dossier-report.json"
            report_path.write_text(
                json.dumps(dossier_report(archive, [spec], ["reproduced_exact"])), encoding="utf-8")
            bound = verify_dossier(archive, rerun_report_path=report_path)
        self.assertTrue(plain["verified"], plain["errors"])
        self.assertEqual(plain["errors"], [])
        self.assertEqual(plain["rerun_specs"]["status"], "incomplete")
        self.assertEqual(plain["rerun_specs"]["issues"], [issue])
        self.assertIn("reproduction plan lists 1 rerun spec issue(s); see rerun_specs.issues",
                      plain["warnings"])
        self.assertEqual(plain["reproduction_requirements"]["rerun_specs"],
                         {"status": "incomplete", "count": 1})
        self.assertTrue(bound["verified"], bound["errors"])
        self.assertEqual(bound["reproduction"], "not_attempted")
        bound_report = bound["reproduction_report"]
        self.assertEqual(bound_report["status"], "unmatched")
        self.assertIsNone(bound_report["reported_status"])
        self.assertTrue(any("rerun specs are incomplete or invalid" in problem
                            for problem in bound_report["problems"]), bound_report["problems"])
        self.assertTrue(any("rerun spec issue(s)" in warning for warning in bound["warnings"]))
        self.assertTrue(any("rerun report" in warning for warning in bound["warnings"]))

    def test_two_spec_report_subset_duplicate_invalid_status_unknown_index_and_empty(self):
        first = portable_spec()
        second = portable_spec(receipt_bytes=SECOND_RECEIPT_BYTES,
                               receipt_path=SECOND_RECEIPT_PATH)
        specs = [first, second]
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES,
                                     SECOND_RECEIPT_PATH: SECOND_RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=specs)
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            base = dossier_report(archive, specs, ["reproduced_exact", "reproduced_exact"])
            cases = []

            subset = json.loads(json.dumps(base))
            subset["reruns"] = subset["reruns"][:1]
            cases.append(("subset", subset, "unmatched",
                          "does not cover declared rerun spec 1"))

            duplicate = json.loads(json.dumps(base))
            duplicate["reruns"] = [duplicate["reruns"][0], duplicate["reruns"][0]]
            cases.append(("duplicate", duplicate, "unmatched",
                          "duplicates coverage of rerun spec 0"))

            invalid_status = json.loads(json.dumps(base))
            invalid_status["reruns"][0]["rerun"]["status"] = "reproduced"
            cases.append(("invalid status", invalid_status, "invalid",
                          "invalid rerun.status"))

            unknown_index = json.loads(json.dumps(base))
            unknown_index["reruns"][0]["spec_index"] = 99
            cases.append(("unknown spec index", unknown_index, "unmatched",
                          "does not match any declared rerun spec"))

            empty = json.loads(json.dumps(base))
            empty["reruns"] = []
            empty["rerun"] = {"status": "reproduced_exact", "reason": None}
            cases.append(("empty reruns", empty, "unmatched",
                          "does not cover declared rerun spec 0"))

            for label, document, expected_status, expected_problem in cases:
                with self.subTest(label=label):
                    path = Path(temp) / f"report-{label.replace(' ', '-')}.json"
                    path.write_text(json.dumps(document), encoding="utf-8")
                    report = verify_dossier(archive, rerun_report_path=path)
                    self.assertTrue(report["verified"], report["errors"])
                    self.assertEqual(report["reproduction"], "not_attempted")
                    block = report["reproduction_report"]
                    self.assertEqual(block["status"], expected_status)
                    self.assertEqual(len(block["report_sha256"]), 64)
                    self.assertTrue(any(expected_problem in problem for problem in block["problems"]),
                                    block["problems"])
                    self.assertTrue(any("rerun report" in warning for warning in report["warnings"]))

    def test_status_aggregation_parity_with_rerun_check_and_surfaced_reports(self):
        import itertools
        import rerun_check
        import verify_dossier as verify_module
        statuses = list(verify_module.RERUN_STATUSES)
        for length in (2, 3):
            for combo in itertools.product(statuses, repeat=length):
                with self.subTest(combo=combo):
                    self.assertEqual(
                        verify_module._aggregate_rerun_statuses(list(combo)),
                        rerun_check._aggregate_statuses(list(combo)),
                    )
        expected = {
            ("reproduced_exact", "reproduced_exact"): "reproduced_exact",
            ("reproduced_exact", "reproduced_within_tolerance"): "reproduced_within_tolerance",
            ("reproduced_exact", "could_not_run"): "could_not_run",
            ("not_reproduced", "could_not_run"): "not_reproduced",
            ("could_not_run", "could_not_run"): "could_not_run",
            ("reproduced_within_tolerance", "could_not_run"): "could_not_run",
            ("not_reproduced", "reproduced_exact"): "not_reproduced",
        }
        for combo, result in expected.items():
            with self.subTest(expected=combo):
                self.assertEqual(verify_module._aggregate_rerun_statuses(list(combo)), result)
                self.assertEqual(rerun_check._aggregate_statuses(list(combo)), result)

        first = portable_spec()
        second = portable_spec(receipt_bytes=SECOND_RECEIPT_BYTES,
                               receipt_path=SECOND_RECEIPT_PATH)
        specs = [first, second]
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES,
                                     SECOND_RECEIPT_PATH: SECOND_RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=specs)
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            for pair, expected_status in (
                (("reproduced_exact", "reproduced_within_tolerance"),
                 "reproduced_within_tolerance"),
                (("reproduced_exact", "could_not_run"), "could_not_run"),
                (("not_reproduced", "could_not_run"), "not_reproduced"),
            ):
                with self.subTest(pair=pair):
                    path = Path(temp) / f"report-{pair[0]}-{pair[1]}.json"
                    path.write_text(json.dumps(dossier_report(archive, specs, list(pair))),
                                    encoding="utf-8")
                    report = verify_dossier(archive, rerun_report_path=path)
                    self.assertTrue(report["verified"], report["errors"])
                    self.assertEqual(report["reproduction_report"]["status"], "matched")
                    self.assertEqual(report["reproduction_report"]["reported_status"],
                                     expected_status)
                    self.assertEqual(report["reproduction"],
                                     rerun_check._aggregate_statuses(list(pair)))
                    self.assertEqual(report["reproduction"], expected_status)

    def test_dossier_report_requires_archive_sha_and_single_report_may_omit(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            missing_path = Path(temp) / "missing-sha.json"
            missing_doc = dossier_report(archive, [spec], ["reproduced_exact"])
            del missing_doc["archive_sha256"]
            missing_path.write_text(json.dumps(missing_doc), encoding="utf-8")
            missing = verify_dossier(archive, rerun_report_path=missing_path)

            wrong_path = Path(temp) / "wrong-sha.json"
            wrong_path.write_text(json.dumps(dossier_report(
                archive, [spec], ["reproduced_exact"], archive_sha256="0" * 64,
            )), encoding="utf-8")
            wrong = verify_dossier(archive, rerun_report_path=wrong_path)

            single_path = Path(temp) / "single.json"
            single_path.write_text(json.dumps(single_report(spec, "reproduced_exact")),
                                   encoding="utf-8")
            single = verify_dossier(archive, rerun_report_path=single_path)

            single_wrong_path = Path(temp) / "single-wrong.json"
            single_wrong_doc = single_report(spec, "reproduced_exact")
            single_wrong_doc["archive_sha256"] = "0" * 64
            single_wrong_path.write_text(json.dumps(single_wrong_doc), encoding="utf-8")
            single_wrong = verify_dossier(archive, rerun_report_path=single_wrong_path)

        for report, expected_problem in (
            (missing, "rerun report archive_sha256 must be a 64-character lowercase hex digest "
                      "for a dossier report"),
            (wrong, "rerun report archive_sha256 does not match the verified archive file"),
            (single_wrong, "rerun report archive_sha256 does not match the verified archive file"),
        ):
            with self.subTest(problem=expected_problem):
                self.assertTrue(report["verified"], report["errors"])
                self.assertEqual(report["reproduction"], "not_attempted")
                self.assertEqual(report["reproduction_report"]["status"], "invalid")
                self.assertEqual(report["reproduction_report"]["problems"], [expected_problem])
                self.assertTrue(any("rerun report" in warning for warning in report["warnings"]))
        self.assertTrue(single["verified"], single["errors"])
        self.assertEqual(single["reproduction"], "reproduced_exact")
        self.assertEqual(single["reproduction_report"]["status"], "matched")

    def test_malformed_report_shapes_are_invalid_with_report_sha(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            base = dossier_report(archive, [spec], ["reproduced_exact"])
            cases = []

            def add(label, transform, expected_problem):
                document = json.loads(json.dumps(base))
                cases.append((label, json.dumps(transform(document)).encode("utf-8"),
                              expected_problem))

            add("reruns non-list", lambda d: {**d, "reruns": "not-a-list"},
                "rerun report reruns must be a list")
            add("entry non-object", lambda d: {**d, "reruns": [123]},
                "rerun report entry 0 must be an object")
            add("missing rerun object",
                lambda d: {**d, "reruns": [{k: v for k, v in d["reruns"][0].items()
                                           if k != "rerun"}]},
                "rerun report entry 0 needs a rerun object")
            add("invalid status",
                lambda d: {**d, "reruns": [{**d["reruns"][0],
                                           "rerun": {"status": "reproduced", "reason": None}}]},
                "rerun report entry 0 has an invalid rerun.status: 'reproduced'")

            single = single_report(spec, "reproduced_exact")
            single.pop("rerun")
            cases.append((
                "single report missing rerun",
                json.dumps(single).encode("utf-8"),
                "rerun report must be a single-spec report (with a rerun object) or a dossier report",
            ))
            cases.append((
                "duplicate keys",
                b'{"reruns": [], "reruns": [], "archive_sha256": "'
                + base["archive_sha256"].encode("utf-8") + b'"}',
                "repeated object key",
            ))
            cases.append((
                "NaN constant",
                json.dumps(base)[:-1].encode("utf-8") + b', "value": NaN}',
                "non-JSON constant NaN",
            ))

            for label, raw, expected_problem in cases:
                with self.subTest(label=label):
                    path = Path(temp) / f"{label.replace(' ', '-')}.json"
                    path.write_bytes(raw)
                    report = verify_dossier(archive, rerun_report_path=path)
                    self.assertTrue(report["verified"], report["errors"])
                    self.assertEqual(report["reproduction"], "not_attempted")
                    block = report["reproduction_report"]
                    self.assertEqual(block["status"], "invalid")
                    self.assertEqual(block["report_sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertTrue(any(expected_problem in problem for problem in block["problems"]),
                                    block["problems"])
                    self.assertTrue(any("rerun report" in warning for warning in report["warnings"]))

    def test_report_file_symlink_and_oversize_raise(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            target = Path(temp) / "target.json"
            target.write_text(json.dumps(single_report(spec, "reproduced_exact")),
                              encoding="utf-8")
            link = Path(temp) / "link.json"
            link.symlink_to(target)
            with self.assertRaisesRegex(DossierVerificationError, "symlink"):
                verify_dossier(archive, rerun_report_path=link)
            big = Path(temp) / "big.json"
            big.write_text("{" + " " * 100 + "}", encoding="utf-8")
            with patch("verify_dossier.MAX_RERUN_REPORT_BYTES", 50):
                with self.assertRaisesRegex(DossierVerificationError, "larger than the 50 byte limit"):
                    verify_dossier(archive, rerun_report_path=big)

    def test_nonfinite_float_token_in_report_is_invalid_without_crashing(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        raw = (json.dumps(single_report(spec, "reproduced_exact"))[:-1].encode("utf-8")
               + b', "value": 1e400}')
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            path = Path(temp) / "inf-report.json"
            path.write_bytes(raw)
            for rc in ("loaded", None):
                with self.subTest(rc=rc):
                    with contextlib.ExitStack() as stack:
                        if rc is None:
                            stack.enter_context(patch("verify_dossier._rc", None))
                        report = verify_dossier(archive, rerun_report_path=path)
                    self.assertTrue(report["verified"], report["errors"])
                    self.assertEqual(report["reproduction"], "not_attempted")
                    block = report["reproduction_report"]
                    self.assertEqual(block["status"], "invalid")
                    self.assertEqual(block["report_sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertTrue(block["problems"])
                    self.assertTrue(any("rerun report" in warning for warning in report["warnings"]))

    def test_archive_json_nonfinite_float_is_unreadable(self):
        members = minimal_members()
        raw = (json.dumps({
            "blueprint": {"id": "tissues", "title": "Tissue regeneration"},
            "campaigns": [],
            "runs": [],
            "linked_research": {"experiments": [], "model_bundles": []},
            "exported_utc": "2026-10-07T00:00:00Z",
        })[:-1].encode("utf-8") + b', "metric": 1e400}')
        members["dossier.json"] = raw
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["bytes_verified"])
        self.assertTrue(any("dossier.json is not readable JSON" in error
                            for error in report["errors"]), report["errors"])

    def test_bounded_rerun_specs_processing_reports_one_count_error(self):
        members = minimal_members()
        members["reproduction-plan.json"] = plan_document(rerun_specs=[None] * 50)
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["verified"])
        count_errors = [error for error in report["errors"] if "more than 16 rerun specs" in error]
        spec_errors = [error for error in report["errors"] if "rerun_specs[" in error]
        self.assertEqual(len(count_errors), 1)
        self.assertEqual(len(spec_errors), 16)
        self.assertFalse(any(f"rerun_specs[{index}]" in error
                             for index in range(16, 50) for error in spec_errors))
        block = report["rerun_specs"]
        self.assertEqual(block["count"], 50)
        self.assertEqual(len(block["specs"]), 16)
        self.assertEqual(block["status"], "invalid")

    def test_boundary_inclusive_spec_and_issue_limits(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec] * 16)
        with tempfile.TemporaryDirectory() as temp:
            accepted = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertTrue(accepted["verified"], accepted["errors"])
        self.assertEqual(accepted["rerun_specs"]["count"], 16)
        self.assertEqual(len(accepted["rerun_specs"]["specs"]), 16)
        self.assertEqual(accepted["rerun_specs"]["status"], "declared")

        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec] * 17)
        with tempfile.TemporaryDirectory() as temp:
            over = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(over["verified"])
        self.assertIn("reproduction-plan.json has more than 16 rerun specs", over["errors"])
        self.assertEqual(over["rerun_specs"]["count"], 17)
        self.assertEqual(len(over["rerun_specs"]["specs"]), 16)

        issue = {"revision_id": "r" * 500, "field": "spec", "kind": "k" * 500, "detail": "d" * 500}
        members = minimal_members()
        members["reproduction-plan.json"] = plan_document(rerun_spec_issues=[issue] * 200)
        with tempfile.TemporaryDirectory() as temp:
            issues_ok = verify_dossier(write_archive(Path(temp), archive_bytes(members)), strict=True)
        self.assertTrue(issues_ok["verified"], issues_ok["errors"])
        self.assertEqual(issues_ok["errors"], [])
        self.assertEqual(len(issues_ok["rerun_specs"]["issues"]), 200)
        self.assertEqual(issues_ok["rerun_specs"]["status"], "incomplete")

        members["reproduction-plan.json"] = plan_document(rerun_spec_issues=[issue] * 201)
        with tempfile.TemporaryDirectory() as temp:
            too_many = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(too_many["verified"])
        self.assertIn("reproduction-plan.json rerun_spec_issues has more than 200 entries",
                      too_many["errors"])

        long_issue = dict(issue, detail="d" * 501)
        members["reproduction-plan.json"] = plan_document(rerun_spec_issues=[long_issue])
        with tempfile.TemporaryDirectory() as temp:
            too_long = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(too_long["verified"])
        self.assertIn(
            "reproduction-plan.json rerun_spec_issues[0] fields must be non-empty strings up to "
            "500 characters",
            too_long["errors"],
        )

    def test_rerun_limit_constants_match_sibling_modules(self):
        import regen_desk
        import rerun_check
        import verify_dossier as verify_module
        self.assertEqual(verify_module.MAX_RERUN_SPECS, rerun_check.MAX_PLAN_SPECS)
        self.assertEqual(verify_module.MAX_RERUN_SPECS, regen_desk.MAX_RERUN_SPECS)
        self.assertEqual(verify_module.MAX_RERUN_SPEC_ISSUES, regen_desk.MAX_RERUN_SPEC_ISSUES)
        self.assertEqual(verify_module.MAX_RERUN_SPEC_ISSUE_CHARS,
                         regen_desk.MAX_RERUN_SPEC_ISSUE_CHARS)

    def test_boolean_plan_schema_version_is_rejected(self):
        members = minimal_members()
        plan = json.loads(members["reproduction-plan.json"])
        plan["schema_version"] = True
        members["reproduction-plan.json"] = json.dumps(plan).encode()
        with tempfile.TemporaryDirectory() as temp:
            report = verify_dossier(write_archive(Path(temp), archive_bytes(members)))
        self.assertFalse(report["verified"])
        self.assertIn("reproduction-plan.json schema_version must be 1", report["errors"])

    def test_entry_matching_handles_missing_spec_producer_and_path_repository(self):
        spec = portable_spec()
        entry = {
            "entry_point": spec["entry_point"],
            "producer": {"repository": f"/some/local/{PRODUCER_REPO}", "commit": COMMIT},
            "arguments": dict(ARGUMENTS),
            "input_sha256": INPUT_SHA,
            "receipt_sha256": spec["receipt"]["sha256"],
            "spec_index": 0,
        }
        summary = {"index": 0, "entry_point": spec["entry_point"], "producer": spec["producer"],
                   "arguments": spec["arguments"], "input": spec["input"],
                   "receipt": spec["receipt"]}
        self.assertTrue(_entry_matches_rerun_spec(entry, summary))
        self.assertFalse(_entry_matches_rerun_spec(entry, {"entry_point": spec["entry_point"],
                                                          "arguments": spec["arguments"],
                                                          "input": spec["input"],
                                                          "receipt": spec["receipt"],
                                                          "index": 0}))

    def test_cli_binds_rerun_report_and_prints_reproduction_status(self):
        spec = portable_spec()
        members = minimal_members(**{RECEIPT_PATH: RECEIPT_BYTES})
        members["reproduction-plan.json"] = plan_document(rerun_specs=[spec])
        with tempfile.TemporaryDirectory() as temp:
            archive = write_archive(Path(temp), archive_bytes(members))
            report_path = Path(temp) / "rerun-report.json"
            report_path.write_text(
                json.dumps(single_report(spec, "reproduced_within_tolerance")), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as captured:
                code = main([str(archive), "--rerun-report", str(report_path), "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(captured.getvalue())
            self.assertEqual(payload["reproduction"], "reproduced_within_tolerance")
            self.assertEqual(payload["reproduction_report"]["status"], "matched")

            with contextlib.redirect_stdout(io.StringIO()) as captured:
                code = main([str(archive), "--rerun-report", str(report_path)])
            self.assertEqual(code, 0)
            self.assertIn("reproduction report  matched (reproduced_within_tolerance)",
                          captured.getvalue())

            unmatched = single_report(spec, "reproduced_exact")
            unmatched["arguments"] = {"group_by": "source_well", "target": "other_target",
                                      "seed": 0}
            unmatched_path = Path(temp) / "unmatched-report.json"
            unmatched_path.write_text(json.dumps(unmatched), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as captured:
                code = main([str(archive), "--rerun-report", str(unmatched_path)])
            self.assertEqual(code, 0)
            plain = captured.getvalue()
            self.assertIn("reproduction     not_attempted", plain)
            self.assertTrue(any(line.startswith("warning") and "rerun report" in line
                                for line in plain.splitlines()), plain)


if __name__ == "__main__":
    unittest.main()
