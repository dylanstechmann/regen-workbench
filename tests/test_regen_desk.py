from __future__ import annotations

import hashlib
import http.client
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import regen
import regen_desk as desk
import regen_cellxgene as cx
import validate_experiment_manifest as manifest_validator

cx_test_collection_id = "63d03351-06be-478e-a0db-f7a653b6b19b"


def cellxgene_fixture():
    return {
        "collection_id": cx_test_collection_id,
        "collection_version_id": "10000000-0000-4000-8000-000000000001",
        "visibility": "PUBLIC",
        "name": "Synthetic desk collection",
        "description": "Metadata only",
        "doi": None,
        "datasets": [{
            "dataset_id": "20000000-0000-4000-8000-000000000001",
            "dataset_version_id": "30000000-0000-4000-8000-000000000001",
            "title": "Synthetic desk dataset",
            "cell_count": 101,
            "schema_version": "5.1.0",
            "assets": [{
                "filetype": "H5AD", "filesize": 4097,
                "url": "https://datasets.cellxgene.cziscience.com/synthetic/desk.h5ad",
            }],
        }],
    }


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name, value in (("DATA", self.root / "data"), ("CACHE", self.root / "cache"), ("PROV", self.root / "provenance")):
            patcher = patch.object(regen, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.desk = desk.Desk(self.root / "desk")
        self.addCleanup(lambda: self.desk.executor.shutdown(wait=True))

    def finish(self, request):
        job = self.desk.submit({"blueprint_id": "glycation", **request})
        self.desk.executor.shutdown(wait=True)
        return self.desk.run(job["id"])

    def test_partial_failure_preserves_real_snapshot_and_hashes(self):
        responses = [({"results": ["test snapshot"]}, [desk.hit("pubmed", "A study", "https://example.org/paper")]), desk.ProviderError("HTTP 429")]
        with patch.object(desk, "search_provider", side_effect=responses):
            run = self.finish({"kind": "search", "query": "carnosine", "providers": ["pubmed", "openalex"]})
        self.assertEqual(run["status"], "partial")
        self.assertEqual(len(run["result"]["hits"]), 1)
        path = self.desk.runs / run["id"]
        report = json.loads((path / "manifest.json").read_text())
        self.assertNotIn("run.json", report["outputs"])
        for file, metadata in report["outputs"].items():
            self.assertEqual(hashlib.sha256((path / file).read_bytes()).hexdigest(), metadata["sha256"])
        self.assertFalse((path / "openalex.json").exists())

    def test_cellxgene_is_ninth_keyless_provider_but_selection_cap_remains_eight(self):
        providers = self.desk.state()["providers"]
        self.assertEqual(len(providers), 9)
        record = next(item for item in providers if item["id"] == "cellxgene")
        self.assertEqual(record["name"], "CZ CELLxGENE Discover")
        self.assertIsNone(record["key_configured"])
        self.assertFalse(record["key_required"])
        with self.assertRaisesRegex(ValueError, "1-8"):
            self.desk.submit({"blueprint_id": "glycation", "kind": "search", "query": "kidney",
                              "providers": list(desk.PROVIDERS)})
        with patch.object(self.desk.executor, "submit"):
            run = self.desk.submit({"blueprint_id": "glycation", "kind": "search", "query": "kidney",
                                    "providers": ["cellxgene", "cellxgene"]})
        self.assertEqual(run["parameters"]["providers"], ["cellxgene"])

    def test_cellxgene_provider_uses_adapter_fetch_hit_and_metadata_evidence(self):
        raw = cellxgene_fixture()
        calls = []
        def fetch(url, *args, **kwargs):
            calls.append(url)
            self.assertNotIn(cx.ASSET_HOST, url)
            return raw
        with patch.object(desk, "cellxgene_get", side_effect=fetch):
            returned, rows = desk.search_provider("cellxgene", cx_test_collection_id, 2)
        self.assertIs(returned, raw)
        self.assertEqual(calls, [cx.collection_api_url(cx_test_collection_id)])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["provider"], "cellxgene")
        self.assertEqual(row["evidence_type"], "public dataset metadata; measurements not reviewed")
        self.assertEqual(row["collection_version_id"], "10000000-0000-4000-8000-000000000001")
        self.assertEqual(row["dataset_version_id"], "30000000-0000-4000-8000-000000000001")
        self.assertEqual(row["h5ad_asset_count"], 1)
        self.assertEqual(row["declared_bytes"], 4097)
        self.assertEqual(row["manifest"]["state"], "manifest_only")
        self.assertFalse(row["manifest"]["asset_fetch_attempted"])

    def test_cellxgene_desk_refuses_redirect_without_reading_asset_or_arbitrary_host(self):
        received = {"origin": 0, "destination": 0}

        class DestinationHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["destination"] += 1
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"must-not-be-read")

            def log_message(self, *_args):
                pass

        destination = ThreadingHTTPServer(("127.0.0.1", 0), DestinationHandler)

        class OriginHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["origin"] += 1
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{destination.server_port}/redirected-asset.h5ad",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
        threads = [threading.Thread(target=server.serve_forever, daemon=True)
                   for server in (origin, destination)]
        for thread in threads:
            thread.start()
        try:
            with patch.object(cx, "API_ROOT", f"http://127.0.0.1:{origin.server_port}"), \
                    patch.object(desk, "fetch_json", side_effect=AssertionError("generic fetch forbidden")), \
                    patch.object(desk, "urlopen", side_effect=AssertionError("generic opener forbidden")):
                with self.assertRaises(desk.ProviderError) as caught:
                    desk.search_provider("cellxgene", cx_test_collection_id, 1)
            self.assertEqual(received, {"origin": 1, "destination": 0})
            self.assertEqual(str(caught.exception), "CELLxGENE metadata GET returned HTTP 302")
            self.assertNotIn("redirected-asset", str(caught.exception))
            self.assertNotIn(str(destination.server_port), str(caught.exception))
        finally:
            for server in (origin, destination):
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=2)

    def test_cellxgene_partial_failure_preserves_snapshot_and_no_asset_fetch(self):
        raw = cellxgene_fixture()
        calls = []
        def fetch(url, *args, **kwargs):
            calls.append(url)
            if url == cx.collection_api_url(cx_test_collection_id):
                return raw
            raise desk.ProviderError("HTTP 429")
        with patch.object(desk, "cellxgene_get", side_effect=fetch), \
                patch.object(desk, "fetch_json", side_effect=fetch):
            run = self.finish({"kind": "search", "query": cx_test_collection_id,
                               "providers": ["cellxgene", "pubmed"], "limit": 2})
        self.assertEqual(run["status"], "partial")
        provider_rows = {item["provider"]: item for item in run["result"]["providers"]}
        self.assertEqual(provider_rows["cellxgene"]["status"], "ok")
        self.assertEqual(provider_rows["pubmed"]["status"], "error")
        self.assertEqual(calls, [cx.collection_api_url(cx_test_collection_id),
                                 unittest.mock.ANY])
        self.assertTrue(all(cx.ASSET_HOST not in url for url in calls))
        path = self.desk.runs / run["id"]
        snapshot = path / "cellxgene.json"
        self.assertEqual(json.loads(snapshot.read_text()), raw)
        expected_hash = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        self.assertEqual(provider_rows["cellxgene"]["sha256"], expected_hash)
        self.assertFalse(any(item.suffix == ".h5ad" for item in path.rglob("*")))
        self.assertFalse((path / "pubmed.json").exists())

    def test_all_provider_failures_are_not_success(self):
        with patch.object(desk, "search_provider", side_effect=desk.ProviderError("HTTP 403")):
            run = self.finish({"kind": "search", "query": "x", "providers": ["pubmed"]})
        self.assertEqual(run["status"], "failed")
        self.assertEqual(run["result"]["hits"], [])

    def test_anecdote_is_excluded_from_export_until_explicitly_included(self):
        self.desk.note({"blueprint_id": "glycation", "kind": "vendor claim", "direction": "supports", "claim": "Unverified claim", "url": "https://example.org/source"})
        reloaded = desk.Desk(self.desk.root)
        self.addCleanup(lambda: reloaded.executor.shutdown(wait=True))
        default_export = reloaded.export("glycation")
        self.assertEqual(default_export["notes"], [])
        self.assertTrue(default_export["notes_excluded"])
        note = reloaded.export("glycation", include_notes=True)["notes"][0]
        self.assertEqual(note["kind"], "vendor claim")
        self.assertEqual(note["review_status"], "unreviewed")

    def test_experiment_reader_shows_unavailable_organoid_assay_and_external_sources(self):
        result = self.desk.experiments()
        record = next(item for item in result["experiments"]
                      if item["experiment_id"] == "bonn-kidney-tubuloid-cyst-induction-imaging")
        self.assertEqual(record["validation_status"], "valid")
        self.assertEqual(record["assays"][0]["status"], "not_available")
        self.assertEqual(record["summary"]["tool"], "organoid-phenotyping")
        self.assertEqual(record["summary"]["n_manifest_rows"], 280)
        self.assertEqual(record["summary"]["n_pending_annotation_frames"], 280)
        self.assertEqual(record["developmental_context"]["stage_track"], "organoid_or_tissue_model")
        self.assertEqual(len(record["analysis_history"]), 3)
        self.assertEqual(record["current_analysis_by_kind"]["annotation_pilot"], "dede39dccb4cb6db")
        self.assertTrue(any(table["artifact_id"].startswith("phenotyping-measurements-")
                            for table in record["tables"]))
        self.assertFalse(next(item for item in record["artifacts"]
                              if item["id"] == "figure4-cyst-images")["local"])
        self.assertTrue(any(item["uri"] == "https://doi.org/10.60507/FK2/OM25XQ"
                            for item in record["artifacts"]))

    def test_campaign_evidence_is_typed_and_submission_context_is_frozen(self):
        data = {
            "blueprint_id": "reprogramming", "title": "LMNA positive control", "target": "LMNA",
            "hypothesis": "A known pathogenic variant affects vascular function.",
            "evidence": [{"axis_id": "tissue_function", "status": "source reports positive signal",
                          "value": "vasodilation restored", "unit": "qualitative", "comparator": "source control",
                          "timepoint": "in vitro", "source_url": "https://example.org/paper", "notes": "verify methods"}],
            "evidence_records": [
                {"axis_id": "tissue_function", "source_type": "publication", "source_title": "Primary paper",
                 "source_url": "https://example.org/paper", "species": "human", "stage_track": "adult vascular cells",
                 "developmental_interval": "in vitro assay", "model_system": "TEBV", "comparator": "unedited HGPS",
                 "outcome": "acetylcholine-evoked vasodilation", "measure": "percent diameter change",
                 "value": "reported group values", "unit": "%", "independent_unit": "donor",
                 "sample_size": "one HGPS donor", "follow_up": "study endpoint", "license": "CC BY 4.0",
                 "status": "source reports positive signal", "direction": "supports",
                 "notes": "No vessel-level IDs; donor-level generalization is unavailable."},
                {"axis_id": "tissue_function", "source_type": "dataset", "source_title": "Figure 8 data workbook",
                 "source_url": "https://example.org/dataset", "species": "human", "stage_track": "adult vascular cells",
                 "developmental_interval": "in vitro assay", "model_system": "TEBV", "comparator": "vehicle",
                 "outcome": "vasodilation", "measure": "percent diameter change", "value": "see source table",
                 "unit": "%", "independent_unit": "not recoverable", "sample_size": "35 vessel-summary values",
                 "follow_up": "week 3 and 5", "license": "CC0-1.0", "status": "source reports mixed signal",
                 "direction": "mixed", "dataset_sha256": "a" * 64, "notes": "Values do not identify independent donors."},
            ],
        }
        campaign = self.desk.campaign(data)
        self.assertEqual(campaign["evidence"][5]["status"], "source reports positive signal")
        self.assertEqual(len(campaign["evidence_records"]), 2)
        self.assertEqual(campaign["evidence_records"][0]["independent_unit"], "donor")
        self.assertNotEqual(campaign["evidence_records"][0]["record_id"], campaign["evidence_records"][1]["record_id"])
        self.assertIn("35 vessel-summary values", self.desk.export("reprogramming")["markdown"])
        with self.assertRaises(ValueError):
            self.desk.campaign({**data, "evidence": [{"axis_id": "tissue_function", "status": "proven efficacy"}]})
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.desk.campaign({**data, "evidence_records": [{**data["evidence_records"][0], "dataset_sha256": "not-a-hash"}]})
        with patch.object(self.desk.executor, "submit"):
            run = self.desk.submit({"blueprint_id": "reprogramming", "kind": "search", "query": "test", "providers": ["pubmed"], "campaign_id": campaign["id"]})
        saved_path = self.desk.runs / run["id"] / "submission.json"
        frozen = json.loads(saved_path.read_text())
        self.desk.campaign({**data, "id": campaign["id"], "title": "Edited campaign", "evidence": campaign["evidence"], "evidence_records": campaign["evidence_records"]})
        self.assertEqual(frozen["campaign"]["title"], "LMNA positive control")
        self.assertEqual(hashlib.sha256(saved_path.read_bytes()).hexdigest(), run["submission_sha256"])

    def test_dossier_links_hash_verified_experiment_artifacts(self):
        campaign = self.desk.campaign({
            "blueprint_id": "tissues", "title": "Organoid image workflow", "target": "kidney tubuloids",
            "hypothesis": "The source image workflow can support transparent, blinded morphology scoring.",
            "experiment_ids": ["bonn-kidney-tubuloid-cyst-induction-imaging"],
        })
        dossier = self.desk.export("tissues")
        self.assertEqual(dossier["linked_research"]["experiments"][0]["experiment_id"], campaign["experiment_ids"][0])
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        names = set(archive.namelist())
        self.assertIn("linked-research/experiments/bonn-kidney-tubuloid-cyst-induction-imaging/experiment.json", names)
        self.assertTrue(any("outputs/phenotyping-receipt-" in name for name in names))
        index = json.loads(archive.read("archive-index.json"))
        linked = next(row for row in index["files"] if "outputs/phenotyping-receipt-" in row["path"])
        self.assertEqual(linked["sha256"], hashlib.sha256(archive.read(linked["path"])).hexdigest())

    def test_exported_archive_carries_a_plan_and_passes_standalone_verification(self):
        from verify_dossier import verify_dossier

        self.desk.campaign({
            "blueprint_id": "tissues", "title": "Organoid image workflow", "target": "kidney tubuloids",
            "hypothesis": "The source image workflow can support transparent, blinded morphology scoring.",
            "experiment_ids": ["bonn-kidney-tubuloid-cyst-induction-imaging"],
        })
        blob = self.desk.export_archive("tissues")
        plan = json.loads(zipfile.ZipFile(io.BytesIO(blob)).read("reproduction-plan.json"))
        self.assertEqual(plan["schema_version"], 1)
        self.assertIn("revision", plan["workbench_revision"])
        self.assertIn("python>=3.10 standard library only", plan["declared_dependencies"]["verification"])
        self.assertIn(
            "tools/verify_dossier.py with tools/frozen_evaluation.py beside it for research-lineage checks "
            "and tools/rerun_check.py beside it for declared rerun-spec validation",
            plan["declared_dependencies"]["verification"],
        )
        self.assertEqual(plan["linked_experiment_ids"], ["bonn-kidney-tubuloid-cyst-induction-imaging"])
        self.assertTrue(plan["inputs"])
        self.assertTrue(all(len(item["sha256"]) == 64 for item in plan["inputs"]))
        self.assertEqual(plan["rerun_specs"], [])
        self.assertEqual(plan["rerun_spec_issues"], [])
        self.assertIn("rerun_check.py --dossier", plan["commands"]["rerun_dossier"])
        self.assertTrue(any("Rerun specs are user-declared metadata" in item for item in plan["limits"]))

        path = self.root / "exported-dossier.zip"
        path.write_bytes(blob)
        report = verify_dossier(path, strict=True)
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["ancestry_resolved"], "resolved")
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(report["reproduction"], "not_attempted")
        self.assertEqual(report["inventory"]["undeclared_members"], [])

    def test_dossier_links_receipt_verified_model_bundle_outputs(self):
        model_root=self.root / "model-bundles";bundle=model_root / "transport-fixture-01";bundle.mkdir(parents=True)
        input_bytes=b'{"fixture":"dimensionless"}\n'
        report_bytes=json.dumps({"schema_version":1,"result_kind":"dimensionless_two_compartment_transport",
            "biological_measurements":False,"physiologically_calibrated":False,"human_gestation_prediction":False,
            "limits":[],"outputs":{"final_core_state":0.2},"alternative_model":{"name":"one stock"},
            "assumptions":["dimensionless test fixture"]}).encode()+b"\n"
        (bundle/"input_config.json").write_bytes(input_bytes);(bundle/"transport_report.json").write_bytes(report_bytes)
        outputs={name:{"sha256":hashlib.sha256(raw).hexdigest(),"size_bytes":len(raw)}
                 for name,raw in (("input_config.json",input_bytes),("transport_report.json",report_bytes))}
        (bundle/"receipt.json").write_text(json.dumps({"schema_version":1,"bundle_kind":"dimensionless_transport_theory",
            "package_version":"0.2.0","python_version":"3.12","input_sha256":outputs["input_config.json"]["sha256"],
            "implementation_sha256":{"pyproject.toml":"b"*64},"metadata":{},"outputs":outputs}),encoding="utf-8")
        with patch.object(desk,"ECTOGENESIS_MODEL_ROOT",model_root):
            self.desk.campaign({"blueprint_id":"tissues","title":"Transport fixture review","target":"exchange",
                "hypothesis":"Compare a dimensionless compartment model with a single-stock alternative.",
                "model_bundle_ids":["transport-fixture-01"]})
            dossier=self.desk.export("tissues")
            self.assertEqual(dossier["linked_research"]["model_bundles"][0]["bundle_kind"],"dimensionless_transport_theory")
            archive=zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        receipt_name="linked-research/model-bundles/transport-fixture-01/receipt.json"
        report_name="linked-research/model-bundles/transport-fixture-01/transport_report.json"
        self.assertIn(receipt_name,archive.namelist());self.assertIn(report_name,archive.namelist())
        index=json.loads(archive.read("archive-index.json"))
        row=next(item for item in index["files"] if item["path"]==report_name)
        self.assertEqual(row["sha256"],hashlib.sha256(archive.read(report_name)).hexdigest())


    def test_linked_research_uses_snapshot_bytes_without_post_validation_reads(self):
        manifest_path = self.root / "snapshot-manifest.json"
        output_path = self.root / "snapshot-output.json"
        manifest_bytes = b'{"exact":"manifest"}\r\n'
        output_bytes = b'{"exact":"output"}\x00\n'
        manifest_path.write_bytes(manifest_bytes)
        output_path.write_bytes(output_bytes)
        document = {
            "repository_id": "regen-workbench",
            "title": "Exact-byte fixture",
            "artifacts": [{"id": "output", "kind": "analysis_output", "repository": "regen-workbench",
                           "path": "snapshot-output.json"}],
        }

        def snapshot_then_mutate(*_args, **_kwargs):
            snapshot = manifest_validator.ValidatedExperimentSnapshot(
                document, manifest_path.read_bytes(), {"output": output_path.read_bytes()})
            manifest_path.write_bytes(b"changed manifest")
            output_path.write_bytes(b"changed output")
            return snapshot

        def forbidden_read(*_args, **_kwargs):
            raise AssertionError("linked export must not reread through _artifact_bytes")

        validator = SimpleNamespace(
            validate_experiment_manifest_snapshot=snapshot_then_mutate,
            _artifact_bytes=forbidden_read,
        )
        card = {"experiment_id": "snapshot-fixture", "validation_status": "valid",
                "manifest_path": manifest_path.name}
        campaigns = [{"experiment_ids": ["snapshot-fixture"], "model_bundle_ids": []}]
        with patch.object(self.desk, "experiments", return_value={"experiments": [card]}), \
                patch.object(desk, "HOME", self.root), \
                patch.object(desk, "experiment_manifest_tools", return_value=validator):
            linked, files = self.desk._verified_linked_research(campaigns)

        prefix = "linked-research/experiments/snapshot-fixture"
        self.assertEqual(files[f"{prefix}/experiment.json"], manifest_bytes)
        self.assertEqual(files[f"{prefix}/outputs/output.json"], output_bytes)
        record = linked["experiments"][0]
        self.assertEqual(record["manifest_sha256"], hashlib.sha256(manifest_bytes).hexdigest())
        for row in record["files"]:
            self.assertEqual(row["sha256"], hashlib.sha256(files[row["archive_path"]]).hexdigest())


    def test_selected_manifest_replaced_with_symlink_is_rejected_without_resolution(self):
        selected = self.root / "selected-experiment.json"
        selected.write_bytes(b"discovery-era bytes")
        card = {"experiment_id": "replacement-fixture", "validation_status": "valid",
                "manifest_path": selected.name}
        campaigns = [{"experiment_ids": ["replacement-fixture"], "model_bundle_ids": []}]
        validator = desk.experiment_manifest_tools()
        # Discovery has completed when the selected path is replaced by a link.
        selected.unlink()
        target = self.root / "replacement-target.json"
        target.write_bytes(b"{}")
        try:
            os.symlink(target, selected)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symbolic links unavailable: {exc}")
        with patch.object(self.desk, "experiments", return_value={"experiments": [card]}), \
                patch.object(desk, "HOME", self.root), \
                patch.object(desk, "experiment_manifest_tools", return_value=validator):
            with self.assertRaisesRegex(validator.ManifestValidationError, "symbolic link"):
                self.desk._verified_linked_research(campaigns)

    def test_full_archive_uses_snapshot_bytes_and_never_calls_artifact_reader(self):
        experiment_id = "bonn-kidney-tubuloid-cyst-induction-imaging"
        self.desk.campaign({
            "blueprint_id": "tissues", "title": "Snapshot export", "target": "kidney tubuloids",
            "hypothesis": "Exact validated bytes are retained in the exported dossier.",
            "experiment_ids": [experiment_id],
        })
        cards = self.desk.experiments()
        validator = desk.experiment_manifest_tools()
        card = next(item for item in cards["experiments"] if item["experiment_id"] == experiment_id)
        expected = validator.validate_experiment_manifest_snapshot(
            desk.HOME / card["manifest_path"], repo_root=desk.HOME)
        with patch.object(self.desk, "experiments", return_value=cards), \
                patch.object(desk, "experiment_manifest_tools", return_value=validator), \
                patch.object(validator, "_artifact_bytes",
                             side_effect=AssertionError("export performed a second artifact read")):
            blob = self.desk.export_archive("tissues")
        archive = zipfile.ZipFile(io.BytesIO(blob))
        prefix = f"linked-research/experiments/{experiment_id}"
        self.assertEqual(archive.read(f"{prefix}/experiment.json"), expected.manifest_bytes)
        by_id = {item["id"]: item for item in expected.document["artifacts"]}
        for artifact_id, exact in expected.analysis_outputs.items():
            artifact = by_id[artifact_id]
            suffix = Path(artifact.get("member_path", artifact["path"])).suffix.lower()
            archive_path = f"{prefix}/outputs/{artifact_id}{suffix}"
            self.assertEqual(archive.read(archive_path), exact)
        index = json.loads(archive.read("archive-index.json"))
        for row in index["files"]:
            self.assertEqual(row["sha256"], hashlib.sha256(archive.read(row["path"])).hexdigest())

    def test_export_archive_catches_freshness_change_before_writing(self):
        self.desk.campaign({
            "blueprint_id": "tissues", "title": "Freshness race", "target": "kidney tubuloids",
            "hypothesis": "A changed fresh snapshot must stop archive assembly.",
            "experiment_ids": ["bonn-kidney-tubuloid-cyst-induction-imaging"],
        })
        real = self.desk._verified_linked_research
        calls = 0

        def changing_snapshot(campaigns):
            nonlocal calls
            linked, files = real(campaigns)
            calls += 1
            if calls == 2:
                linked["experiments"][0]["manifest_sha256"] = "0" * 64
            return linked, files

        with patch.object(self.desk, "_verified_linked_research", changing_snapshot), \
                patch.object(desk.ac.ArchiveCollector, "write_zip") as write_zip:
            with self.assertRaisesRegex(ValueError, "changed while the dossier was being prepared"):
                self.desk.export_archive("tissues")
        self.assertEqual(calls, 2)
        write_zip.assert_not_called()

    def test_invalid_selected_artifact_produces_no_partial_archive(self):
        self.desk.campaign({
            "blueprint_id": "tissues", "title": "Invalid selected output", "target": "kidney tubuloids",
            "hypothesis": "An invalid selected artifact must fail before archive assembly.",
            "experiment_ids": ["bonn-kidney-tubuloid-cyst-induction-imaging"],
        })
        cards = self.desk.experiments()

        def invalid_snapshot(*_args, **_kwargs):
            raise manifest_validator.ManifestValidationError("invalid selected output")

        validator = SimpleNamespace(validate_experiment_manifest_snapshot=invalid_snapshot)
        with patch.object(self.desk, "experiments", return_value=cards), \
                patch.object(desk, "experiment_manifest_tools", return_value=validator), \
                patch.object(desk.ac.ArchiveCollector, "write_zip") as write_zip:
            with self.assertRaisesRegex(manifest_validator.ManifestValidationError, "invalid selected output"):
                self.desk.export_archive("tissues")
        write_zip.assert_not_called()

    def test_campaign_starters_cover_repair_tissue_and_delivery(self):
        state = self.desk.state()
        for blueprint_id in ("reprogramming", "tissues", "nanomedicine"):
            self.assertTrue(state["campaign_starters"][blueprint_id])
            self.assertTrue(state["campaign_frameworks"][blueprint_id])
            self.assertTrue(state["campaign_starters"][blueprint_id][0]["reference_url"].startswith("https://"))

    def test_campaign_form_contains_every_renderer_field(self):
        class Forms(HTMLParser):
            def __init__(self):
                super().__init__()
                self.current = None
                self.fields = {}

            def handle_starttag(self, tag, attrs):
                attributes = dict(attrs)
                if tag == "form":
                    self.current = attributes.get("id")
                    if self.current:
                        self.fields[self.current] = set()
                elif self.current and tag in {"input", "select", "textarea"}:
                    name = attributes.get("name")
                    if name:
                        self.fields[self.current].add(name)

            def handle_endtag(self, tag):
                if tag == "form":
                    self.current = None

        parser = Forms()
        parser.feed((Path(__file__).resolve().parents[1] / "tools" / "desk" / "index.html").read_text())
        self.assertTrue({
            "title", "target", "species", "tissue", "hypothesis", "endpoint", "falsifier",
            "evidence_stage", "study_design", "reference_url", "receptor", "structure_notes",
            "starter_id", "center_x", "center_y", "center_z", "size_x", "size_y", "size_z",
        } <= parser.fields["campaign-form"])
        self.assertIn("engine", parser.fields["docking-form"])

    def test_seed_migration_adds_and_prioritizes_areas_without_erasing_edits(self):
        self.desk.store["blueprints"] = [
            item for item in self.desk.store["blueprints"] if item["id"] not in {"tissues", "nanomedicine"}
        ]
        custom = next(item for item in self.desk.store["blueprints"] if item["id"] == "glycation")
        custom["question"] = "My saved question"
        self.desk.note({"blueprint_id": "glycation", "kind": "personal observation", "direction": "unclear", "claim": "Saved note"})
        self.desk.save_store()

        reloaded = desk.Desk(self.desk.root)
        self.addCleanup(lambda: reloaded.executor.shutdown(wait=True))
        ids = [item["id"] for item in reloaded.store["blueprints"]]
        self.assertEqual(ids[:3], ["reprogramming", "tissues", "nanomedicine"])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(next(item for item in reloaded.store["blueprints"] if item["id"] == "glycation")["question"], "My saved question")
        self.assertEqual(reloaded.store["notes"][0]["claim"], "Saved note")
        self.assertEqual(json.loads(reloaded.store_path.read_text())["blueprints"][1]["id"], "tissues")

    def test_curated_findings_reference_known_areas_and_https_urls(self):
        seeds = json.loads((desk.HOME / "config" / "research-blueprints.json").read_text(encoding="utf-8"))
        area_ids = [item["id"] for item in seeds["blueprints"]]
        self.assertEqual(set(seeds["focus_order"]), set(area_ids))
        self.assertEqual(len(area_ids), len(set(area_ids)))
        seen = set()
        priorities = set()
        for finding in seeds["findings"]:
            self.assertIn(finding["blueprint_id"], area_ids)
            self.assertTrue(finding["url"].startswith("https://"))
            identity = (finding["blueprint_id"], finding["title"])
            self.assertNotIn(identity, seen)
            seen.add(identity)
            if "priority" in finding:
                key = (finding["blueprint_id"], finding["priority"])
                self.assertNotIn(key, priorities)
                priorities.add(key)

    def test_invalid_note_source_and_blueprint_rejected(self):
        for data in ({"url": "javascript:alert(1)"}, {"kind": "proven efficacy"}, {"blueprint_id": "missing"}):
            with self.assertRaises(ValueError):
                self.desk.note({"blueprint_id": "glycation", "kind": "anecdote", "direction": "unclear", "claim": "x", **data})

    def test_unknown_actions_and_unbounded_search_rejected(self):
        for params in ({"kind": "shell"}, {"kind": "search", "query": "x", "providers": ["unknown"]}, {"kind": "search", "query": "x", "limit": 1000}, {"kind": "search", "query": "x", "limit": True}):
            with self.assertRaises(ValueError):
                self.desk.submit({"blueprint_id": "glycation", **params})

    def test_redacts_configured_keys_email_and_encoded_keys(self):
        with patch.dict(os.environ, {"EXA_API_KEY": "fake+secret&token", "EMAIL": "private@example.org"}):
            result = desk.redact({"echo": "fake+secret&token private@example.org fake%2Bsecret%26token"})
        self.assertEqual(result["echo"], "[redacted] [redacted] [redacted]")

    def test_raw_network_errors_do_not_expose_keys(self):
        from urllib.error import HTTPError
        with patch.object(desk, "urlopen", side_effect=HTTPError("https://example.org/?api_key=secret", 401, "secret", {}, None)):
            with self.assertRaises(desk.ProviderError) as error:
                desk.fetch_json("https://example.org/?api_key=secret")
        self.assertNotIn("secret", str(error.exception))

    def test_trial_registration_is_not_reported_as_result(self):
        response = {"studies": [{"protocolSection": {"identificationModule": {"nctId": "NCT00000000", "briefTitle": "Trial"}, "statusModule": {"overallStatus": "COMPLETED"}}, "hasResults": False}]}
        with patch.object(desk, "fetch_json", return_value=response):
            _, rows = desk.search_provider("trials", "x", 2)
        self.assertFalse(rows[0]["has_results"])
        self.assertIn("not a result", rows[0]["evidence_type"])

    def test_restart_marks_pending_jobs_interrupted(self):
        path = self.desk.runs / ("a" * 32)
        path.mkdir()
        self.desk.save_run(path, {"id": "a" * 32, "status": "running"})
        reloaded = desk.Desk(self.desk.root, recover_pending=True)
        self.addCleanup(lambda: reloaded.executor.shutdown(wait=True))
        self.assertEqual(reloaded.run("a" * 32)["status"], "interrupted")

    def test_legacy_run_exposes_only_artifacts_that_exist(self):
        run_id = "a" * 32
        path = self.desk.runs / run_id
        path.mkdir()
        self.desk.save_run(path, {"id": run_id, "kind": "search", "status": "failed", "blueprint_id": "glycation", "created_utc": "2026-01-01T00:00:00Z"})
        self.assertEqual(self.desk.run(run_id)["artifacts"], {"submission.json": False, "manifest.json": False, "result.json": False})

    def test_read_only_desk_does_not_interrupt_another_worker(self):
        path = self.desk.runs / ("a" * 32)
        path.mkdir()
        self.desk.save_run(path, {"id": "a" * 32, "status": "running"})
        reader = desk.Desk(self.desk.root)
        self.addCleanup(lambda: reader.executor.shutdown(wait=True))
        self.assertEqual(reader.run("a" * 32)["status"], "running")

    def test_export_includes_runs_outside_display_window(self):
        for i in range(102):
            run_id = format(i, "032x")
            path = self.desk.runs / run_id
            path.mkdir()
            self.desk.save_run(path, {"id": run_id, "kind": "search", "status": "complete", "blueprint_id": "glycation", "created_utc": str(i).zfill(4)})
        self.assertEqual(len(self.desk.state()["runs"]), 100)
        self.assertEqual(len(self.desk.export("glycation")["runs"]), 102)

    def test_run_page_is_filterable_and_paginated(self):
        for i in range(65):
            run_id = format(i, "032x")
            path = self.desk.runs / run_id
            path.mkdir()
            self.desk.save_run(path, {"id": run_id, "kind": "search", "status": "complete", "blueprint_id": "glycation", "created_utc": str(i).zfill(4)})
        page = self.desk.run_page("glycation", offset=50, limit=10)
        self.assertEqual(page["total"], 65)
        self.assertEqual(page["offset"], 50)
        self.assertEqual(len(page["runs"]), 10)
        self.assertEqual(self.desk.run_page("tissues")["total"], 0)

    def test_archive_contains_snapshots_and_public_draft_but_excludes_notes_by_default(self):
        self.desk.note({"blueprint_id": "glycation", "kind": "personal observation", "direction": "unclear", "claim": "private detail"})
        response = {"results": [{"title": "Study", "url": "https://example.org/study"}]}
        with patch.object(desk, "search_provider", return_value=(response, [desk.hit("pubmed", "Study", "https://example.org/study")])):
            run = self.finish({"kind": "search", "query": "test", "providers": ["pubmed"]})
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("glycation")))
        self.assertIn(f"runs/{run['id']}/pubmed.json", archive.namelist())
        self.assertIn(f"runs/{run['id']}/manifest.json", archive.namelist())
        self.assertIn("public_draft.md", archive.namelist())
        self.assertIn("archive-index.json", archive.namelist())
        self.assertNotIn("private detail", archive.read("dossier.json").decode())
        self.assertNotIn("private detail", archive.read("public_draft.md").decode())

    def _completed_search_with_receipt(self):
        response = {"results": [{"title": "Study", "url": "https://example.org/study"}]}
        with patch.object(desk, "search_provider",
                          return_value=(response, [desk.hit("pubmed", "Study", "https://example.org/study")])):
            run = self.finish({"kind": "search", "query": "test", "providers": ["pubmed"]})
        declaration = run["result"]["providers"][0]
        snapshot = self.desk.runs / run["id"] / declaration["file"]
        receipt = regen.PROV / declaration["receipt"]
        return run, declaration, snapshot.read_bytes(), receipt.read_bytes(), receipt

    def test_search_export_retains_exact_snapshot_and_receipt_and_verifies_after_relocation(self):
        from verify_dossier import verify_dossier

        run, declaration, snapshot_bytes, receipt_bytes, _receipt = self._completed_search_with_receipt()
        blob = self.desk.export_archive("glycation")
        archive = zipfile.ZipFile(io.BytesIO(blob))
        snapshot_name = f"runs/{run['id']}/pubmed.json"
        receipt_name = f"run-source-lineage/{run['id']}/{declaration['receipt']}"
        self.assertEqual(archive.read(snapshot_name), snapshot_bytes)
        self.assertEqual(archive.read(receipt_name), receipt_bytes)
        dossier = json.loads(archive.read("dossier.json"))
        lineage = dossier["run_source_lineage"]["runs"][0]["snapshots"][0]
        self.assertEqual(lineage["archived_snapshot_path"], snapshot_name)
        self.assertEqual(lineage["archived_snapshot_sha256"], hashlib.sha256(snapshot_bytes).hexdigest())
        self.assertEqual(lineage["archived_receipt_path"], receipt_name)
        self.assertEqual(lineage["archived_receipt_sha256"], hashlib.sha256(receipt_bytes).hexdigest())

        relocated = self.root / "relocated" / "dossier.zip"
        relocated.parent.mkdir()
        relocated.write_bytes(blob)
        with patch.object(regen, "PROV", self.root / "original-provenance-removed"):
            report = verify_dossier(relocated, strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertEqual(report["ancestry_resolved"], "resolved")
        self.assertEqual(report["run_source_lineage"]["status"], "resolved")
        self.assertEqual(report["scientific_lineage"], "no_research_records")
        self.assertEqual(report["scientific_review"], "not_established_by_this_tool")
        self.assertEqual(report["reproduction"], "not_attempted")

    def test_missing_or_null_snapshot_receipt_remains_legacy_absence(self):
        from verify_dossier import verify_dossier

        run, _declaration, _snapshot, _receipt_bytes, _receipt = self._completed_search_with_receipt()
        run_dir = self.desk.runs / run["id"]
        declaration = run["result"]["providers"][0]
        for state in ("missing", "null"):
            with self.subTest(state=state):
                if state == "missing":
                    declaration.pop("receipt", None)
                else:
                    declaration["receipt"] = None
                self.desk.save_run(run_dir, run)
                blob = self.desk.export_archive("glycation")
                archive = zipfile.ZipFile(io.BytesIO(blob))
                lineage = json.loads(archive.read("dossier.json"))["run_source_lineage"]
                self.assertEqual(lineage["collection_status"], "complete")
                self.assertEqual(lineage["runs"][0]["declaration_status"], "not_declared")
                self.assertEqual(lineage["runs"][0]["lineage_status"], "unavailable")
                path = self.root / f"legacy-{state}.zip"
                path.write_bytes(blob)
                report = verify_dossier(path, strict=True)
                self.assertTrue(report["verified"], report["errors"])
                self.assertEqual(report["run_source_lineage"]["status"], "not_declared")

    def test_malformed_snapshot_receipt_is_incomplete_and_cannot_bypass_redaction(self):
        from verify_dossier import verify_dossier

        run, _declaration, _snapshot, _receipt_bytes, _receipt = self._completed_search_with_receipt()
        run_dir = self.desk.runs / run["id"]
        declaration = run["result"]["providers"][0]
        secret = "malformed-receipt@example.org"
        snapshot_path = run_dir / declaration["file"]
        snapshot = json.loads(snapshot_path.read_text())
        snapshot["private_contact"] = secret
        original = json.dumps(snapshot, indent=4).encode()
        snapshot_path.write_bytes(original)
        declaration["sha256"] = hashlib.sha256(original).hexdigest()
        result_path = run_dir / "result.json"
        manifest_path = run_dir / "manifest.json"

        with patch.dict(os.environ, {"EMAIL": secret}):
            for position, malformed in enumerate((123, {}, True, [])):
                with self.subTest(receipt=malformed):
                    declaration["receipt"] = malformed
                    result_path.write_text(json.dumps(run["result"], indent=2))
                    manifest = json.loads(manifest_path.read_text())
                    for relative, raw in ((declaration["file"], original), ("result.json", result_path.read_bytes())):
                        manifest["outputs"][relative].update(
                            sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
                    manifest_path.write_text(json.dumps(manifest, indent=2))
                    self.desk.save_run(run_dir, run)

                    blob = self.desk.export_archive("glycation")
                    archive = zipfile.ZipFile(io.BytesIO(blob))
                    archived = archive.read(f"runs/{run['id']}/pubmed.json")
                    self.assertNotEqual(archived, original)
                    self.assertNotIn(secret.encode(), archived)
                    self.assertEqual(json.loads(archived)["private_contact"], "[redacted]")
                    lineage = json.loads(archive.read("dossier.json"))["run_source_lineage"]
                    self.assertEqual(lineage["collection_status"], "incomplete")
                    self.assertEqual(lineage["runs"][0]["declaration_status"], "declared")
                    snapshot_lineage = lineage["runs"][0]["snapshots"][0]
                    self.assertEqual(snapshot_lineage["collection_status"], "unresolved")
                    self.assertIsNone(snapshot_lineage["declared_receipt_name"])
                    self.assertIsNone(snapshot_lineage["archived_receipt_path"])
                    self.assertIn("malformed_receipt_declaration",
                                  [problem["kind"] for problem in snapshot_lineage["problems"]])

                    path = self.root / f"malformed-receipt-{position}.zip"
                    path.write_bytes(blob)
                    report = verify_dossier(path, strict=True)
                    self.assertFalse(report["verified"])
                    self.assertTrue(report["bytes_verified"], report["errors"])
                    self.assertEqual(report["run_source_lineage"]["status"], "unresolved")
                    self.assertTrue(any("malformed non-string receipt" in problem
                                        for problem in report["run_source_lineage"]["problems"]))

    def test_corrupted_snapshot_declaration_cannot_bypass_json_redaction(self):
        run, _declaration, _snapshot, _receipt_bytes, _receipt = self._completed_search_with_receipt()
        run_dir = self.desk.runs / run["id"]
        result_path = run_dir / "result.json"
        result = json.loads(result_path.read_text())
        declaration = result["providers"][0]
        declaration["file"] = "result.json"
        secret = "corrupted-declaration@example.org"
        original = json.dumps({**result, "private_contact": secret}, indent=4).encode()
        declaration["sha256"] = hashlib.sha256(original).hexdigest()
        result_path.write_bytes(original)
        run["result"] = result
        self.desk.save_run(run_dir, run)

        with patch.dict(os.environ, {"EMAIL": secret}):
            archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("glycation")))
        archived = archive.read(f"runs/{run['id']}/result.json")
        self.assertNotEqual(archived, original)
        self.assertNotIn(secret.encode(), archived)
        self.assertEqual(json.loads(archived)["private_contact"], "[redacted]")

    def test_missing_snapshot_receipt_is_explicit_and_fails_strict_verification(self):
        from verify_dossier import verify_dossier

        run, declaration, _snapshot, _receipt_bytes, receipt = self._completed_search_with_receipt()
        receipt.unlink()
        blob = self.desk.export_archive("glycation")
        archive = zipfile.ZipFile(io.BytesIO(blob))
        dossier = json.loads(archive.read("dossier.json"))
        lineage = dossier["run_source_lineage"]
        self.assertEqual(lineage["collection_status"], "incomplete")
        snapshot = lineage["runs"][0]["snapshots"][0]
        self.assertEqual(snapshot["collection_status"], "unresolved")
        self.assertIsNone(snapshot["archived_receipt_path"])
        self.assertEqual(snapshot["problems"][0]["kind"], "unreadable")
        index = json.loads(archive.read("archive-index.json"))
        receipt_name = f"run-source-lineage/{run['id']}/{declaration['receipt']}"
        self.assertIn(receipt_name, [item["path"] for item in index["excluded"]])
        path = self.root / "missing-receipt.zip"
        path.write_bytes(blob)
        report = verify_dossier(path, strict=True)
        self.assertFalse(report["verified"])
        self.assertEqual(report["ancestry_resolved"], "unresolved")
        self.assertEqual(report["run_source_lineage"]["status"], "unresolved")

    @unittest.skipUnless(hasattr(os, "symlink"), "symbolic links are not available here")
    def test_symlink_snapshot_receipt_is_explicit_and_never_followed(self):
        from verify_dossier import verify_dossier

        run, declaration, _snapshot, receipt_bytes, receipt = self._completed_search_with_receipt()
        outside = self.root / "outside-receipt.json"
        outside.write_bytes(receipt_bytes + b"\nforged-marker\n")
        receipt.unlink()
        try:
            os.symlink(outside, receipt)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symbolic links unavailable: {exc}")
        blob = self.desk.export_archive("glycation")
        archive = zipfile.ZipFile(io.BytesIO(blob))
        self.assertFalse(any(b"forged-marker" in archive.read(name) for name in archive.namelist()))
        dossier = json.loads(archive.read("dossier.json"))
        snapshot = dossier["run_source_lineage"]["runs"][0]["snapshots"][0]
        self.assertEqual(snapshot["collection_status"], "unresolved")
        self.assertEqual(snapshot["problems"][0]["kind"], "symlink")
        self.assertIsNone(snapshot["archived_receipt_path"])
        path = self.root / "symlink-receipt.zip"
        path.write_bytes(blob)
        report = verify_dossier(path, strict=True)
        self.assertFalse(report["verified"])
        self.assertEqual(report["run_source_lineage"]["status"], "unresolved")

    def test_pubchem_uses_stereo_smiles_and_records_rdkit_version(self):
        if not importlib.util.find_spec("rdkit"):
            self.skipTest("RDKit is optional")
        raw = {"PropertyTable": {"Properties": [{"CID": 1, "SMILES": "N[C@@H](C)C(=O)O", "ConnectivitySMILES": "NC(C)C(=O)O", "Title": "Fixture"}]}}
        with patch.object(desk, "fetch_json", return_value=raw):
            run = self.finish({"kind": "compound", "name": "fixture"})
        self.assertEqual(run["status"], "complete", run.get("error"))
        self.assertIn("@", run["result"]["molecules"][0]["smiles"])
        self.assertTrue(run["result"]["rdkit_version"])

    def test_http_artifacts_and_origin_and_path_containment(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), desk.make_handler(self.desk))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
        self.addCleanup(connection.close)
        run_dir = self.desk.runs / ("b" * 32)
        run_dir.mkdir()
        (run_dir / "result.json").write_text('{"ok":true}')
        connection.request("GET", f"/api/artifact/{run_dir.name}/result.json")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(response.read()), {"ok": True})
        connection.request("GET", "/api/runs?blueprint_id=glycation&offset=0&limit=5")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(response.read())["total"], 0)
        connection.request("GET", "/api/export/glycation.zip")
        response = connection.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader("Content-Type"), "application/zip")
        self.assertTrue(response.read().startswith(b"PK"))
        for method, path, headers in [("POST", "/api/blueprints", {"Content-Type": "application/json", "Origin": "https://malicious.example"}), ("GET", "/api/state", {"Host": "malicious.example"}), ("GET", "/api/artifact/../../workspace.json", {})]:
            connection.request(method, path, body='{}' if method == 'POST' else None, headers=headers)
            response = connection.getresponse()
            self.assertEqual(response.status, 403)
            response.read()

    def test_gnina_fingerprint_cache_avoids_rehash_and_stays_fast(self):
        gnina_bin = regen.CACHE / "gnina" / "gnina"
        gnina_bin.parent.mkdir(parents=True)
        gnina_bin.write_bytes(b"mock gnina binary")
        digest = hashlib.sha256(b"mock gnina binary").hexdigest()
        calls = []

        def fake_probe(path, expected_sha256=None):
            calls.append(path)
            if path is None:
                return {"available": False, "path": None, "version": None, "sha256": None, "error": "not installed"}
            return {"available": True, "path": str(path), "version": "gnina 1.3.3", "sha256": digest, "error": None}

        with patch.object(regen, "probe_executable", side_effect=fake_probe):
            first = self.desk.state()
            initial_calls = len(calls)
            t0 = time.monotonic()
            second = self.desk.state()
            elapsed = time.monotonic() - t0
        self.assertTrue(first["docking_tools"]["gnina"])
        self.assertTrue(second["docking_tools"]["gnina"])
        self.assertEqual(len(calls), initial_calls)
        self.assertLess(elapsed, 0.5)

    def test_corrupt_run_json_is_skipped_on_startup_state_and_page_and_404s_on_run(self):
        bad_id = "c" * 32
        bad_dir = self.desk.runs / bad_id
        bad_dir.mkdir()
        (bad_dir / "run.json").write_text("{corrupt json", encoding="utf-8")
        reloaded = desk.Desk(self.desk.root, recover_pending=True)
        self.addCleanup(lambda: reloaded.executor.shutdown(wait=True))
        state = reloaded.state()
        self.assertFalse(any(r["id"] == bad_id for r in state["runs"]))
        page = reloaded.run_page("glycation")
        self.assertEqual(page["total"], 0)
        with self.assertRaises(FileNotFoundError):
            reloaded.run(bad_id)

    def test_docking_catches_docking_error_without_touching_stderr(self):
        structures = regen.DATA / "structures"
        structures.mkdir(parents=True, exist_ok=True)
        receptor = structures / "receptor.pdbqt"
        ligand = structures / "ligand.pdbqt"
        receptor.write_text("ATOM      1  C   GLY A   1      0.000   0.000   0.000  0.00  0.00    +0.000 C\n")
        ligand.write_text("HETATM    1  C1  UNL     1      0.000   0.000   0.000  0.00  0.00    +0.000 C\n")
        run_dir = self.desk.runs / ("d" * 32)
        run_dir.mkdir()
        params = {
            "engine": "gnina",
            "receptor": str(receptor),
            "ligand": str(ligand),
            "label": "test-lig",
            "role": "candidate",
            "center": [0.0, 0.0, 0.0],
            "size": [20.0, 20.0, 20.0],
            "exhaustiveness": 8,
            "num_modes": 9,
            "cpu": 4,
            "seed": 42,
        }
        sentinel_stderr = io.StringIO()
        digest = hashlib.sha256(b"mock gnina").hexdigest()
        gnina_bin = regen.CACHE / "gnina" / "gnina"
        gnina_bin.parent.mkdir(parents=True, exist_ok=True)
        gnina_bin.write_bytes(b"mock gnina")
        with patch.object(sys, "stderr", sentinel_stderr), \
                patch.object(self.desk, "docking_tool_status", return_value={
                    "vina": {"available": False},
                    "gnina": {"available": True, "sha256": digest},
                }), \
                patch.object(regen, "run_gnina_docking", side_effect=regen.DockingError("mock docking failure")) as runner:
            with self.assertRaisesRegex(ValueError, "mock docking failure"):
                self.desk.docking(run_dir, params)
        self.assertEqual(sentinel_stderr.getvalue(), "")
        self.assertTrue(runner.call_args.kwargs["raise_on_error"])
        self.assertFalse(runner.call_args.kwargs["emit_stdout"])
        self.assertEqual(runner.call_args.kwargs["executable_sha256"], digest)

    def test_completion_json_matches_run_json_on_finalization_error_and_pending_resets(self):
        with patch.object(desk, "search_provider",
                          return_value=({"results": []}, [desk.hit("pubmed", "Study", "https://example.org/s")])), \
                patch.object(regen, "record", side_effect=OSError("provenance write failed")):
            run = self.finish({"kind": "search", "query": "test", "providers": ["pubmed"]})
        self.assertEqual(run["status"], "failed")
        self.assertIn("Provenance finalization failed", run["error"])
        completion = json.loads((self.desk.runs / run["id"] / "completion.json").read_text())
        self.assertEqual(completion["status"], "failed")
        self.assertEqual(completion["error"], run["error"])
        self.assertEqual(self.desk.pending, 0)

        with patch.object(self.desk, "save_run", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.desk.submit({"blueprint_id": "glycation", "kind": "search", "query": "test", "providers": ["pubmed"]})
        self.assertEqual(self.desk.pending, 0)

    def test_fetch_json_refuses_redirect(self):
        received = {"origin": 0, "destination": 0}

        class DestHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["destination"] += 1
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *_args):
                pass

        dest = ThreadingHTTPServer(("127.0.0.1", 0), DestHandler)

        class OriginHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                received["origin"] += 1
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{dest.server_port}/target")
                self.end_headers()

            def log_message(self, *_args):
                pass

        origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
        threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in (origin, dest)]
        for t in threads:
            t.start()
        try:
            with self.assertRaisesRegex(desk.ProviderError, "HTTP 302"):
                desk.fetch_json(f"http://127.0.0.1:{origin.server_port}/start")
            self.assertEqual(received, {"origin": 1, "destination": 0})
        finally:
            for s in (origin, dest):
                s.shutdown()
                s.server_close()
            for t in threads:
                t.join(timeout=2)

    def test_state_and_mutations_return_deep_copied_snapshots(self):
        bp = self.desk.blueprint({"title": "Mutate test"})
        bp["title"] = "Tampered"
        self.assertNotEqual(self.desk.store["blueprints"][-1]["title"], "Tampered")
        snap = self.desk.state()
        snap["blueprints"][0]["title"] = "Tampered state"
        self.assertNotEqual(self.desk.store["blueprints"][0]["title"], "Tampered state")

    def test_submit_rejects_chemistry_job_when_rdkit_unavailable(self):
        with patch.object(desk.importlib.util, "find_spec", return_value=None):
            with self.assertRaisesRegex(ValueError, "RDKit"):
                self.desk.submit({"kind": "compound", "blueprint_id": "glycation", "name": "L-carnosine"})

    def test_compounds_rejects_malicious_or_non_integer_cid(self):
        fake_rdkit = SimpleNamespace(rdBase=SimpleNamespace(rdkitVersion="0.0"))
        run_dir = self.desk.runs / ("e" * 32)
        run_dir.mkdir(parents=True)
        for bad_cid in ("../escape", True, 0, -5, "123"):
            with self.subTest(bad_cid=bad_cid):
                fake_payload = {"PropertyTable": {"Properties": [{"CID": bad_cid, "Title": "Bad", "SMILES": "CCO"}]}}
                with patch.dict(sys.modules, {"rdkit": fake_rdkit, "rdkit.rdBase": fake_rdkit.rdBase}), \
                        patch.object(desk, "fetch_json", return_value=fake_payload):
                    with self.assertRaisesRegex(desk.ProviderError, "invalid compound CID"):
                        self.desk.compounds(run_dir, {"kind": "compound", "name": "ethanol", "threshold": 90})


    def rerun_spec_content(self, **overrides):
        receipt = desk.HOME / "studies" / "frozen-evaluation-example" / "inputs" / "nist_ipsc_regression_metrics.json"
        value = {
            "schema_version": 1,
            "entry_point": "regenbench-regress/1",
            "producer": {"repository": "regen-benchmark-kit", "commit": "0" * 40},
            "input": {"path": "examples/nist_ipsc/data/features.csv",
                      "sha256": "e055bf31bc6d08594b9010625a779d027821c2333cb369e7247c011c81158645"},
            "receipt": {"path": "studies/frozen-evaluation-example/inputs/nist_ipsc_regression_metrics.json",
                        "sha256": hashlib.sha256(receipt.read_bytes()).hexdigest()},
            "arguments": {"group_by": "source_well", "target": "reference_nuclear_fraction", "seed": 0},
        }
        value.update(overrides)
        return value

    def save_rerun_spec(self, content, title="NIST iPSC rerun spec", **extra):
        return self.desk.research_record({"record_type": "rerun_spec", "blueprint_id": "tissues",
                                          "title": title, "content": content, **extra})

    def test_rerun_spec_record_is_saved_hashed_and_revisable(self):
        content = self.rerun_spec_content()
        record = self.save_rerun_spec(content)
        self.assertEqual(record["record_type"], "rerun_spec")
        self.assertEqual(record["content"], content)
        self.assertEqual(record["revision_number"], 1)
        self.assertEqual(record["content_sha256"], desk.research_record_hash("rerun_spec", record["title"], content))
        state = {item["revision_id"]: item for item in self.desk.research_record_state("tissues")}
        current = state[record["revision_id"]]
        self.assertTrue(current["content_integrity_valid"])
        self.assertTrue(current["is_current_revision"])
        self.assertEqual(current["dependency_revision_ids"], [])

        revised = self.save_rerun_spec(self.rerun_spec_content(
            arguments={"group_by": "source_well", "target": "reference_nuclear_fraction", "seed": 7}),
            title=record["title"], family_id=record["family_id"],
            supersedes_revision_id=record["revision_id"])
        self.assertEqual(revised["revision_number"], 2)
        self.assertEqual(revised["family_id"], record["family_id"])
        state = {item["revision_id"]: item for item in self.desk.research_record_state("tissues")}
        self.assertTrue(state[record["revision_id"]]["content_integrity_valid"])
        self.assertFalse(state[record["revision_id"]]["is_current_revision"])
        self.assertTrue(state[revised["revision_id"]]["content_integrity_valid"])
        self.assertTrue(state[revised["revision_id"]]["is_current_revision"])

    def test_rerun_spec_validation_rejects_non_portable_or_malformed_specs(self):
        cases = {
            "absolute repository": lambda spec: spec["producer"].update(repository="/tmp/regen-benchmark-kit"),
            "parent repository": lambda spec: spec["producer"].update(repository="../kit"),
            "absolute input path": lambda spec: spec["input"].update(path="/etc/features.csv"),
            "parent input path": lambda spec: spec["input"].update(path="data/../features.csv"),
            "absolute receipt path": lambda spec: spec["receipt"].update(path="/etc/receipt.json"),
            "parent receipt path": lambda spec: spec["receipt"].update(path="studies/../receipt.json"),
            "unknown entry point": lambda spec: spec.update(entry_point="regenbench-regress/2"),
            "extra field": lambda spec: spec.update(note="declared metadata"),
            "negative seed": lambda spec: spec["arguments"].update(seed=-1),
            "boolean seed": lambda spec: spec["arguments"].update(seed=True),
            "oversized seed": lambda spec: spec["arguments"].update(seed=2 ** 31),
        }
        for label, mutate in cases.items():
            with self.subTest(label):
                spec = self.rerun_spec_content()
                mutate(spec)
                with self.assertRaises(ValueError):
                    self.save_rerun_spec(spec)
        with self.assertRaisesRegex(ValueError, "producer.repository"):
            spec = self.rerun_spec_content()
            spec["producer"]["repository"] = "../kit"
            self.save_rerun_spec(spec)
        with self.assertRaisesRegex(ValueError, "entry_point"):
            self.save_rerun_spec(self.rerun_spec_content(entry_point="regenbench-regress/2"))
        with self.assertRaisesRegex(ValueError, "seed"):
            spec = self.rerun_spec_content()
            spec["arguments"]["seed"] = -1
            self.save_rerun_spec(spec)

    def test_export_pins_workspace_rerun_receipt_and_declares_it(self):
        receipt_path = desk.HOME / "studies" / "frozen-evaluation-example" / "inputs" / "nist_ipsc_regression_metrics.json"
        receipt_bytes = receipt_path.read_bytes()
        receipt_sha = hashlib.sha256(receipt_bytes).hexdigest()
        record = self.save_rerun_spec(self.rerun_spec_content())
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_spec_issues"], [])
        self.assertEqual(len(plan["rerun_specs"]), 1)
        pinned = plan["rerun_specs"][0]
        self.assertEqual(set(pinned), {"schema_version", "entry_point", "producer", "input", "receipt", "arguments"})
        archived_receipt = f"rerun/{record['revision_id']}/receipt/nist_ipsc_regression_metrics.json"
        self.assertEqual(pinned["receipt"]["path"], archived_receipt)
        self.assertEqual(pinned["receipt"]["sha256"], receipt_sha)
        self.assertEqual(pinned["input"]["path"], "examples/nist_ipsc/data/features.csv")
        self.assertEqual(archive.read(archived_receipt), receipt_bytes)
        self.assertEqual(hashlib.sha256(archive.read(archived_receipt)).hexdigest(), receipt_sha)
        index = json.loads(archive.read("archive-index.json"))
        row = next(item for item in index["files"] if item["path"] == archived_receipt)
        self.assertTrue(row["rerun_artifact"])
        self.assertEqual((row["sha256"], row["bytes"]), (receipt_sha, len(receipt_bytes)))
        self.assertIn({"archive_path": archived_receipt, "sha256": receipt_sha, "bytes": len(receipt_bytes)},
                      plan["inputs"])
        stored = json.loads(archive.read("research_records.json"))["records"]
        self.assertEqual(stored[0]["content"]["receipt"]["path"],
                         "studies/frozen-evaluation-example/inputs/nist_ipsc_regression_metrics.json")

    def test_export_reports_rerun_receipt_hash_mismatch_without_archiving(self):
        spec = self.rerun_spec_content()
        spec["receipt"]["sha256"] = "0" * 64
        record = self.save_rerun_spec(spec)
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(len(plan["rerun_specs"]), 1)
        self.assertEqual(plan["rerun_specs"][0]["receipt"]["path"],
                         "studies/frozen-evaluation-example/inputs/nist_ipsc_regression_metrics.json")
        self.assertEqual(plan["rerun_spec_issues"], [{
            "revision_id": record["revision_id"], "field": "receipt", "kind": "sha256_mismatch",
            "detail": "studies/frozen-evaluation-example/inputs/nist_ipsc_regression_metrics.json "
                      "bytes do not match its declared SHA-256",
        }])
        self.assertFalse(any(name.startswith("rerun/") for name in archive.namelist()))
        self.assertFalse(any(item.get("rerun_artifact") for item in
                             json.loads(archive.read("archive-index.json"))["files"]))
        self.assertFalse(any(item["archive_path"].startswith("rerun/") for item in plan["inputs"]))

    def test_export_leaves_non_workspace_rerun_paths_unchanged(self):
        spec = self.rerun_spec_content()
        spec["receipt"] = {"path": "receipts/external.json", "sha256": "a" * 64}
        self.save_rerun_spec(spec)
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_spec_issues"], [])
        self.assertEqual(len(plan["rerun_specs"]), 1)
        self.assertEqual(plan["rerun_specs"][0]["receipt"]["path"], "receipts/external.json")
        self.assertEqual(plan["rerun_specs"][0]["input"]["path"], "examples/nist_ipsc/data/features.csv")
        self.assertFalse(any(name.startswith("rerun/") for name in archive.namelist()))
        self.assertFalse(any(item.get("rerun_artifact") for item in
                             json.loads(archive.read("archive-index.json"))["files"]))

    def test_export_uses_only_current_rerun_spec_revision(self):
        first = self.save_rerun_spec(self.rerun_spec_content())
        data_receipt = regen.DATA / "rerun-fixtures" / "second_receipt.json"
        data_receipt.parent.mkdir(parents=True)
        second_bytes = b'{"receipt": "second"}\n'
        data_receipt.write_bytes(second_bytes)
        second_sha = hashlib.sha256(second_bytes).hexdigest()
        second_content = self.rerun_spec_content(
            receipt={"path": "data/rerun-fixtures/second_receipt.json", "sha256": second_sha},
            arguments={"group_by": "source_well", "target": "reference_nuclear_fraction", "seed": 7})
        second = self.save_rerun_spec(second_content, title=first["title"],
                                      family_id=first["family_id"],
                                      supersedes_revision_id=first["revision_id"])
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_spec_issues"], [])
        self.assertEqual(len(plan["rerun_specs"]), 1)
        pinned = plan["rerun_specs"][0]
        archived_receipt = f"rerun/{second['revision_id']}/receipt/second_receipt.json"
        self.assertEqual(pinned["receipt"]["path"], archived_receipt)
        self.assertEqual(pinned["arguments"]["seed"], 7)
        self.assertEqual(archive.read(archived_receipt), second_bytes)
        self.assertFalse(any(name.startswith(f"rerun/{first['revision_id']}/") for name in archive.namelist()))
        self.assertIn({"archive_path": archived_receipt, "sha256": second_sha, "bytes": len(second_bytes)},
                      plan["inputs"])
        records = json.loads(archive.read("research_records.json"))["records"]
        self.assertEqual(len(records), 2)
        state = {item["revision_id"]: item for item in self.desk.research_record_state("tissues")}
        self.assertFalse(state[first["revision_id"]]["is_current_revision"])
        self.assertTrue(state[second["revision_id"]]["is_current_revision"])

    def test_export_reports_invalid_stored_rerun_spec_without_exporting_it(self):
        content = self.rerun_spec_content()
        content.pop("arguments")
        self.desk.store["research_records"].append({
            "revision_id": "f" * 32, "family_id": "e" * 32, "revision_number": 1,
            "record_type": "rerun_spec", "blueprint_id": "tissues", "title": "Malformed stored spec",
            "content": content,
            "content_sha256": desk.research_record_hash("rerun_spec", "Malformed stored spec", content),
            "supersedes_revision_id": None, "dependency_revision_ids": [], "record_state": "draft",
            "source_urls_fetched": False, "created_utc": "2026-01-01T00:00:00+00:00",
        })
        self.desk.save_store()
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_specs"], [])
        self.assertEqual(len(plan["rerun_spec_issues"]), 1)
        issue = plan["rerun_spec_issues"][0]
        self.assertEqual((issue["revision_id"], issue["field"], issue["kind"]),
                         ("f" * 32, "spec", "invalid_spec"))
        self.assertIn("arguments", issue["detail"])

    def test_exported_rerun_spec_passes_standalone_verification(self):
        from verify_dossier import verify_dossier

        record = self.save_rerun_spec(self.rerun_spec_content())
        path = self.root / "rerun-spec-dossier.zip"
        path.write_bytes(self.desk.export_archive("tissues"))
        report = verify_dossier(path, strict=True)
        self.assertTrue(report["bytes_verified"], report["errors"])
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["rerun_specs"]["status"], "declared")
        self.assertEqual(report["rerun_specs"]["count"], 1)
        pinned = report["rerun_specs"]["specs"][0]
        self.assertEqual(pinned["receipt"]["path"],
                         f"rerun/{record['revision_id']}/receipt/nist_ipsc_regression_metrics.json")
        self.assertIs(pinned["receipt"]["in_archive"], True)
        self.assertIs(pinned["receipt"]["resolved"], True)
        self.assertIsNone(pinned["input"]["resolved"])
        self.assertEqual(report["reproduction"], "not_attempted")
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])

    def test_export_reports_current_rerun_spec_hash_mismatch_as_invalid_spec(self):
        record = self.save_rerun_spec(self.rerun_spec_content())
        stored = next(item for item in self.desk.store["research_records"]
                      if item["revision_id"] == record["revision_id"])
        stored["content_sha256"] = "0" * 64
        self.desk.save_store()
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_specs"], [])
        self.assertEqual(plan["rerun_spec_issues"], [{
            "revision_id": record["revision_id"], "field": "spec", "kind": "invalid_spec",
            "detail": "current rerun_spec revision does not hash to its content_sha256",
        }])

    def test_export_archives_workspace_rerun_input_branch(self):
        from verify_dossier import verify_dossier

        input_path = regen.DATA / "rerun-inputs" / "table.csv"
        input_path.parent.mkdir(parents=True)
        input_bytes = b"group,value\nA,1\n"
        input_path.write_bytes(input_bytes)
        input_sha = hashlib.sha256(input_bytes).hexdigest()
        spec = self.rerun_spec_content(
            input={"path": "data/rerun-inputs/table.csv", "sha256": input_sha})
        record = self.save_rerun_spec(spec)
        path = self.root / "rerun-input-dossier.zip"
        path.write_bytes(self.desk.export_archive("tissues"))
        archived_input = f"rerun/{record['revision_id']}/input/table.csv"
        with zipfile.ZipFile(path) as archive:
            plan = json.loads(archive.read("reproduction-plan.json"))
            index = json.loads(archive.read("archive-index.json"))
            self.assertEqual(archive.read(archived_input), input_bytes)
        self.assertEqual(plan["rerun_spec_issues"], [])
        self.assertEqual(len(plan["rerun_specs"]), 1)
        pinned = plan["rerun_specs"][0]
        self.assertEqual(pinned["input"]["path"], archived_input)
        self.assertEqual(
            pinned["receipt"]["path"],
            f"rerun/{record['revision_id']}/receipt/nist_ipsc_regression_metrics.json",
        )
        row = next(item for item in index["files"] if item["path"] == archived_input)
        self.assertTrue(row["rerun_artifact"])
        self.assertEqual((row["sha256"], row["bytes"]), (input_sha, len(input_bytes)))
        self.assertIn({"archive_path": archived_input, "sha256": input_sha, "bytes": len(input_bytes)},
                      plan["inputs"])
        report = verify_dossier(path, strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["rerun_specs"]["status"], "declared")
        self.assertEqual(report["rerun_specs"]["count"], 1)
        input_binding = report["rerun_specs"]["specs"][0]["input"]
        self.assertIs(input_binding["in_archive"], True)
        self.assertIs(input_binding["resolved"], True)

    def test_export_reports_missing_workspace_rerun_receipt_with_original_path(self):
        spec = self.rerun_spec_content(
            receipt={"path": "studies/does-not-exist-receipt.json", "sha256": "a" * 64})
        record = self.save_rerun_spec(spec)
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(len(plan["rerun_specs"]), 1)
        self.assertEqual(plan["rerun_specs"][0]["receipt"]["path"],
                         "studies/does-not-exist-receipt.json")
        self.assertEqual(len(plan["rerun_spec_issues"]), 1)
        issue = plan["rerun_spec_issues"][0]
        self.assertEqual((issue["revision_id"], issue["field"], issue["kind"]),
                         (record["revision_id"], "receipt", "unreadable"))
        self.assertTrue(issue["detail"])
        self.assertFalse(any(name.startswith("rerun/") for name in archive.namelist()))

    def test_export_reports_private_desk_rerun_path_without_archiving(self):
        private_path = regen.DATA / "research-desk" / "notes.json"
        private_path.parent.mkdir(parents=True)
        private_bytes = b'{"private": true}\n'
        private_path.write_bytes(private_bytes)
        private_sha = hashlib.sha256(private_bytes).hexdigest()
        spec = self.rerun_spec_content(
            receipt={"path": "data/research-desk/notes.json", "sha256": private_sha})
        record = self.save_rerun_spec(spec)
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(len(plan["rerun_specs"]), 1)
        self.assertEqual(plan["rerun_specs"][0]["receipt"]["path"],
                         "data/research-desk/notes.json")
        self.assertEqual(plan["rerun_spec_issues"], [{
            "revision_id": record["revision_id"], "field": "receipt", "kind": "private_desk_path",
            "detail": "data/research-desk/ is the private Desk store and is not archived by rerun specs",
        }])
        self.assertFalse(any(name.startswith("rerun/") for name in archive.namelist()))
        self.assertFalse(any(item.get("rerun_artifact") for item in
                             json.loads(archive.read("archive-index.json"))["files"]))
        self.assertNotIn(private_bytes, [archive.read(name) for name in archive.namelist()])

    def test_export_rejects_rerun_archive_path_longer_than_record_path_limit(self):
        long_name = "a" * 250 + ".json"
        long_path = regen.DATA / long_name
        long_path.parent.mkdir(parents=True, exist_ok=True)
        long_bytes = b'{"long": true}\n'
        long_path.write_bytes(long_bytes)
        long_sha = hashlib.sha256(long_bytes).hexdigest()
        workspace_path = f"data/{long_name}"
        spec = self.rerun_spec_content(
            receipt={"path": workspace_path, "sha256": long_sha})
        record = self.save_rerun_spec(spec)
        self.assertLessEqual(len(workspace_path), 300)
        archive_path = f"rerun/{record['revision_id']}/receipt/{long_name}"
        self.assertGreater(len(archive_path), 300)
        archive = zipfile.ZipFile(io.BytesIO(self.desk.export_archive("tissues")))
        plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(plan["rerun_specs"], [])
        self.assertEqual(len(plan["rerun_spec_issues"]), 1)
        issue = plan["rerun_spec_issues"][0]
        self.assertEqual((issue["revision_id"], issue["field"], issue["kind"]),
                         (record["revision_id"], "spec", "invalid_archive_path"))
        self.assertTrue(issue["detail"])
        self.assertFalse(any(name.startswith("rerun/") for name in archive.namelist()))
        self.assertFalse(any(item.get("rerun_artifact") for item in
                             json.loads(archive.read("archive-index.json"))["files"]))
        self.assertFalse(any(item["archive_path"].startswith("rerun/") for item in plan["inputs"]))

    def test_export_caps_and_truncates_rerun_spec_issues(self):
        from verify_dossier import verify_dossier

        for index in range(3):
            spec = self.rerun_spec_content()
            spec["receipt"]["sha256"] = "0" * 64
            self.save_rerun_spec(spec, title=f"Mismatched receipt spec {index}")
        with patch.object(desk, "MAX_RERUN_SPEC_ISSUES", 2), \
                patch.object(desk, "MAX_RERUN_SPEC_ISSUE_CHARS", 40):
            path = self.root / "rerun-issue-cap.zip"
            path.write_bytes(self.desk.export_archive("tissues"))
        with zipfile.ZipFile(path) as archive:
            plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(len(plan["rerun_specs"]), 3)
        self.assertEqual(len(plan["rerun_spec_issues"]), 2)
        for issue in plan["rerun_spec_issues"]:
            self.assertEqual(set(issue), {"revision_id", "field", "kind", "detail"})
            self.assertIn(issue["field"], {"input", "receipt", "spec"})
            for value in issue.values():
                self.assertTrue(value)
                self.assertLessEqual(len(value), 40)
        report = verify_dossier(path, strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["errors"], [])

    def test_rerun_spec_ui_label_boundary_and_template_match_vendored_receipt(self):
        desk_dir = Path(__file__).resolve().parents[1] / "tools" / "desk"
        html = (desk_dir / "index.html").read_text(encoding="utf-8")
        app = (desk_dir / "app.js").read_text(encoding="utf-8")
        receipt = (desk.HOME / "studies" / "frozen-evaluation-example" / "inputs"
                   / "nist_ipsc_regression_metrics.json")
        receipt_sha = hashlib.sha256(receipt.read_bytes()).hexdigest()
        self.assertIn('<option value="rerun_spec">Rerun spec</option>', html)
        self.assertIn("regenbench-regress/1", html)
        self.assertIn("rerun_spec:", app)
        self.assertIn("entry_point:'regenbench-regress/1'", app)
        self.assertIn(receipt_sha, app)
        rerun_line = next(line for line in app.splitlines() if line.strip().startswith("rerun_spec:"))
        self.assertIn(
            "receipt:{path:'studies/frozen-evaluation-example/inputs/"
            f"nist_ipsc_regression_metrics.json',sha256:'{receipt_sha}'}}",
            rerun_line,
        )

    def test_export_caps_rerun_specs_at_sixteen_with_issue(self):
        from verify_dossier import verify_dossier

        records = [self.save_rerun_spec(self.rerun_spec_content(), title=f"NIST iPSC rerun spec {index}")
                   for index in range(18)]
        path = self.root / "too-many-rerun-specs.zip"
        path.write_bytes(self.desk.export_archive("tissues"))
        with zipfile.ZipFile(path) as archive:
            plan = json.loads(archive.read("reproduction-plan.json"))
        self.assertEqual(len(records), 18)
        self.assertEqual(len(plan["rerun_specs"]), 16)
        self.assertEqual(len(plan["rerun_spec_issues"]), 1)
        issue = plan["rerun_spec_issues"][0]
        self.assertEqual((issue["field"], issue["kind"]), ("spec", "too_many_specs"))
        self.assertEqual(
            issue["detail"],
            "reproduction plans hold at most 16 rerun specs; this and later current specs were omitted",
        )
        self.assertRegex(issue["revision_id"], r"^[0-9a-f]{32}$")
        selected_ids = {spec["receipt"]["path"].split("/")[1] for spec in plan["rerun_specs"]}
        self.assertEqual(len(selected_ids), 16)
        self.assertNotIn(issue["revision_id"], selected_ids)
        self.assertIn(issue["revision_id"], {record["revision_id"] for record in records})
        report = verify_dossier(path, strict=True)
        self.assertTrue(report["verified"], report["errors"])
        self.assertEqual(report["rerun_specs"]["count"], 16)
        self.assertEqual(report["errors"], [])


@unittest.skipUnless(importlib.util.find_spec("rdkit"), "RDKit is optional in the dev image")
class ChemistryTests(unittest.TestCase):
    setUp = DeskTests.setUp
    finish = DeskTests.finish
    def test_stereochemistry_identity_and_similarity(self):
        from rdkit import Chem
        left = desk.molecule("N[C@@H](C)C(=O)O")
        right = desk.molecule("N[C@H](C)C(=O)O")
        row = desk.describe(left, left)
        self.assertIn("@", row["smiles"])
        self.assertEqual(row["similarity"], 1)
        self.assertLess(desk.describe(right, left)["similarity"], 1)
        self.assertEqual(Chem.MolToSmiles(left), row["smiles"])

    def test_generated_graphs_are_distinct_valid_and_preserve_stereo(self):
        from rdkit import Chem
        parent = desk.molecule("N[C@@H](Cc1ccccc1)C(=O)O")
        variants = desk.enumerate_variants(parent)
        self.assertGreater(len(variants), 0)
        smiles = [Chem.MolToSmiles(m) for m, _ in variants]
        self.assertEqual(len(smiles), len(set(smiles)))
        self.assertNotIn(Chem.MolToSmiles(parent), smiles)
        for s in smiles:
            self.assertIn("@", s)
            self.assertIsNotNone(desk.molecule(s))
        self.assertEqual(desk.enumerate_variants(desk.molecule("CCO")), [])

    def test_rejects_disconnected_invalid_and_oversized_inputs(self):
        for smiles in ("not-a-smiles", "CC.O", "C" * 101):
            with self.assertRaises(ValueError):
                desk.molecule(smiles)

    def test_real_conformer_run_hashes_and_relative_energy(self):
        run = self.finish({"kind": "conformers", "smiles": "CCO", "conformers": 2, "seed": 42})
        self.assertEqual(run["status"], "complete", run.get("error"))
        compound = run["result"]["compounds"][0]
        self.assertEqual(compound["conformers_converged"], 2)
        self.assertEqual(min(c["relative_energy_kcal_mol"] for c in compound["conformers"]), 0)
        path = self.desk.runs / run["id"]
        report = json.loads((path / "manifest.json").read_text())
        self.assertIn("conformers/manifest.json", report["outputs"])
        for file, meta in report["outputs"].items():
            self.assertEqual(hashlib.sha256((path / file).read_bytes()).hexdigest(), meta["sha256"])

    def test_property_gate_retains_rejected_variants(self):
        run = self.finish({"kind": "variants", "smiles": "c1ccccc1", "max_mw": 50, "max_tpsa": 0})
        self.assertEqual(run["status"], "complete", run.get("error"))
        self.assertGreater(len(run["result"]["molecules"]), 1)
        self.assertTrue(all(not r["passes_constraints"] for r in run["result"]["molecules"]))


if __name__ == "__main__":
    unittest.main()
