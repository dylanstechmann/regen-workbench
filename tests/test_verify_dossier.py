from __future__ import annotations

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


def plan_document(inputs: list[dict] | None = None) -> bytes:
    return json.dumps({
        "schema_version": 1,
        "generated_utc": "2026-10-07T00:00:00Z",
        "workbench_revision": {"revision": "unknown", "detail": "test fixture"},
        "python_version": "3.12.3",
        "declared_dependencies": {"verification": ["python>=3.10 standard library only"], "rerun": []},
        "commands": {"verify_archive": "python tools/verify_dossier.py <archive.zip> --strict"},
        "inputs": inputs or [],
        "expected_outputs": [],
        "limits": ["fixture"],
    }).encode()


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


if __name__ == "__main__":
    unittest.main()
