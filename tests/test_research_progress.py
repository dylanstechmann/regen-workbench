"""Progress cards must preserve evidence types and withhold stale or undeclared files."""
from contextlib import redirect_stdout
import copy
import hashlib
import http.client
from http.server import ThreadingHTTPServer
import io
import json
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import research_progress as progress
import regen_desk as desk


class ProgressTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.index = self.root / "tools/data/research-progress.json"
        self.index.parent.mkdir(parents=True)
        self.report = self.root / "studies/demo/REPORT.md"
        self.report.parent.mkdir(parents=True)
        self.report.write_text("# Synthetic software fixture\n", encoding="utf-8", newline="\n")
        self.result = self.report.with_name("results.json")
        self.result.write_text('{"measured":false}\n', encoding="utf-8", newline="\n")
        def artifact(ident, path):
            content = path.read_text(encoding="utf-8").encode("utf-8")
            return {"id": ident, "label": ident, "path": path.relative_to(self.root).as_posix(),
                    "sha256_lf_text": hashlib.sha256(content).hexdigest(), "bytes_utf8_lf": len(content)}
        self.document = {"schema_version": 1, "updates": [{"id": "demo-model", "title": "Demonstration model",
            "topic": "Software fixture", "updated_on": "2026-10-19", "evidence_kind": "illustrative_model",
            "result": "Entirely synthetic demonstration.", "boundary": "No biological observations.",
            "next_step": "Qualify measured inputs.", "artifacts": [artifact("report", self.report), artifact("results", self.result)]}]}
        self.save()

    def save(self):
        self.index.write_text(json.dumps(self.document), encoding="utf-8")

    def test_matching_card_has_plain_text_downloads_and_evidence_kind(self):
        card = progress.catalog(self.root)["updates"][0]
        self.assertTrue(card["available"])
        self.assertEqual(card["artifact_integrity"], {"matched": 2, "declared": 2})
        self.assertEqual(card["scientific_review"], "unrecorded_in_catalog")
        self.assertEqual(card["evidence_label"], "Illustrative model")
        self.assertNotIn("path", card["artifacts"][0])
        content, mime = progress.artifact_file(self.root, "demo-model", "report")
        self.assertEqual(content, b"# Synthetic software fixture\n")
        self.assertEqual(mime, "text/plain; charset=utf-8")

    def test_one_changed_file_withholds_whole_summary_and_all_downloads(self):
        self.result.write_text('{"measured":true}\n', encoding="utf-8")
        card = progress.catalog(self.root)["updates"][0]
        self.assertFalse(card["available"])
        self.assertEqual(card["artifact_integrity"], {"matched": 1, "declared": 2})
        self.assertEqual(card["scientific_review"], "unrecorded_in_catalog")
        self.assertNotIn("result", card)
        self.assertNotIn("artifacts", card)
        self.assertEqual(card["title"], "Progress entry needs review")
        with self.assertRaises(ValueError):
            progress.artifact_file(self.root, "demo-model", "report")

    def test_offline_preflight_reports_unavailable_artifact_ids(self):
        other = copy.deepcopy(self.document["updates"][0])
        other["id"] = "another-model"
        self.document["updates"].append(other)
        self.save()

        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(progress.main([], repo_root=self.root), 0)
        self.assertEqual(json.loads(output.getvalue()), {
            "entry_count": 2, "available_entry_count": 2,
            "bytes_verified_entry_count": 2,
            "pin_mismatch_entry_count": 0, "pin_mismatch_entries": {},
            "unavailable_entry_count": 0,
            "unavailable_entries": {}, "artifact_failures": {},
            "scientific_review": "not_established_by_this_tool",
            "confirmatory_claim_allowed": False,
            "boundary": "Entry counts describe local byte and pin verification and artifact availability only. "
                        "An unavailable artifact is never counted as byte-verified, and scientific review is not established by this tool.",
        })

        self.report.unlink()
        self.result.write_text('{"measured":true}\n', encoding="utf-8")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(progress.main([], repo_root=self.root), 1)
        self.assertEqual(json.loads(output.getvalue()), {
            "entry_count": 2, "available_entry_count": 0,
            "bytes_verified_entry_count": 0,
            "pin_mismatch_entry_count": 0, "pin_mismatch_entries": {},
            "unavailable_entry_count": 2,
            "unavailable_entries": {
                "demo-model": ["report", "results"],
                "another-model": ["report", "results"],
            },
            "artifact_failures": {
                "demo-model": {"report": "missing", "results": "pin_mismatch"},
                "another-model": {"report": "missing", "results": "pin_mismatch"},
            },
            "scientific_review": "not_established_by_this_tool",
            "confirmatory_claim_allowed": False,
            "boundary": "Entry counts describe local byte and pin verification and artifact availability only. "
                        "An unavailable artifact is never counted as byte-verified, and scientific review is not established by this tool.",
        })

    def test_offline_preflight_reports_safe_diagnostics_for_bad_inputs(self):
        for content, reason in [
            (b"\xff", "invalid_utf8"),
            (b"x" * (progress.MAX_TEXT_BYTES + 1), "too_large"),
            (b"# synthetic software fixture\n", "pin_mismatch"),
        ]:
            with self.subTest(reason=reason):
                self.report.write_bytes(content)
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(progress.main([], repo_root=self.root), 1)
                parsed = json.loads(output.getvalue())
                self.assertEqual(parsed["artifact_failures"], {
                    "demo-model": {"report": reason},
                })
                self.assertEqual(parsed["pin_mismatch_entry_count"], 1)
                self.assertEqual(parsed["pin_mismatch_entries"], {"demo-model": ["report"]})
                self.assertEqual(parsed["unavailable_entry_count"], 0)
                self.assertEqual(parsed["unavailable_entries"], {})

        self.document["updates"][0]["artifacts"][0]["path"] = "studies/../private.md"
        self.save()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(progress.main([], repo_root=self.root), 1)
        self.assertEqual(json.loads(output.getvalue())["artifact_failures"], {
            "demo-model": {"report": "unsafe_path"},
        })
        self.assertNotIn("private.md", output.getvalue())

    def test_offline_preflight_rejects_an_empty_catalog_explicitly(self):
        self.document["updates"] = []
        self.save()
        errors = io.StringIO()
        with redirect_stdout(io.StringIO()) as output, patch("sys.stderr", errors):
            with self.assertRaises(SystemExit) as raised:
                progress.main([], repo_root=self.root)
        self.assertEqual(raised.exception.code, 2)
        self.assertEqual(output.getvalue(), "")
        self.assertIn("at least one curated entry", errors.getvalue())

    def test_windows_line_endings_do_not_invalidate_same_text(self):
        self.report.write_bytes(b"# Synthetic software fixture\r\n")
        self.assertTrue(progress.catalog(self.root)["updates"][0]["available"])
        content, _ = progress.artifact_file(self.root, "demo-model", "report")
        self.assertNotIn(b"\r", content)
        artifact = progress.catalog(self.root)["updates"][0]["artifacts"][0]
        self.assertEqual(artifact["bytes_utf8_lf"], len(content))
        self.assertEqual(artifact["sha256_lf_text"], hashlib.sha256(content).hexdigest())

    def test_undeclared_private_absolute_and_traversal_paths_are_not_served(self):
        with self.assertRaises(ValueError):
            progress.artifact_file(self.root, "demo-model", "undeclared")
        original = copy.deepcopy(self.document)
        for name in ["data/private.json", "studies/../../private.json", str(self.report), "studies\\demo\\REPORT.md"]:
            with self.subTest(path=name):
                self.document = copy.deepcopy(original)
                self.document["updates"][0]["artifacts"][0]["path"] = name
                self.save()
                self.assertFalse(progress.catalog(self.root)["updates"][0]["available"])
                with self.assertRaises((ValueError, OSError)):
                    progress.artifact_file(self.root, "demo-model", "report")

    def test_symlink_does_not_make_an_external_file_a_study_artifact(self):
        external = self.root / "outside.md"
        external.write_bytes(self.report.read_bytes())
        link = self.report.with_name("linked.md")
        try:
            link.symlink_to(external)
        except OSError:
            self.skipTest("Host does not permit creating symlink test fixtures")
        self.document["updates"][0]["artifacts"][0]["path"] = "studies/demo/linked.md"
        self.save()
        self.assertFalse(progress.catalog(self.root)["updates"][0]["available"])

    def test_invalid_classification_and_duplicate_identifiers_are_rejected(self):
        self.document["updates"][0]["evidence_kind"] = "proven-human-rejuvenation"
        self.save()
        with self.assertRaises(ValueError):
            progress.catalog(self.root)
        self.document["updates"][0]["evidence_kind"] = "illustrative_model"
        self.document["updates"].append(copy.deepcopy(self.document["updates"][0]))
        self.save()
        with self.assertRaises(ValueError):
            progress.catalog(self.root)

    def test_http_read_only_routes_recheck_files_and_reject_ambiguous_ids(self):
        workspace = desk.Desk(self.root / "workspace")
        self.addCleanup(lambda: workspace.executor.shutdown(wait=True))
        patcher = patch.object(desk, "HOME", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), desk.make_handler(workspace))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
        self.addCleanup(connection.close)
        before = workspace.store_path.read_bytes()
        for url, status in [("/api/research-progress", 200),
            ("/api/research-progress/artifact?update_id=demo-model&artifact_id=report", 200),
            ("/api/research-progress/artifact?update_id=demo-model&update_id=other&artifact_id=report", 400),
            ("/api/research-progress/artifact?update_id=demo-model&artifact_id=missing", 400)]:
            connection.request("GET", url)
            response = connection.getresponse()
            self.assertEqual(response.status, status)
            response.read()
        self.assertEqual(workspace.store_path.read_bytes(), before)
        self.result.write_text("changed", encoding="utf-8")
        connection.request("GET", "/api/research-progress/artifact?update_id=demo-model&artifact_id=report")
        response = connection.getresponse()
        self.assertEqual(response.status, 400)
        response.read()

    def test_public_catalog_matches_local_files_and_keeps_goal_and_model_labels(self):
        cards = progress.catalog(ROOT)["updates"]
        self.assertTrue(cards)
        self.assertTrue(all(card["available"] for card in cards))
        self.assertIn("research_plan", {card["evidence_kind"] for card in cards})
        self.assertIn("illustrative_model", {card["evidence_kind"] for card in cards})
        self.assertIn("observational_reanalysis", {card["evidence_kind"] for card in cards})

    def test_thermal_card_prose_stays_within_its_pinned_artifact(self):
        rows = {row["id"]: row for row in progress._document(ROOT)}
        card = rows["habitat-thermal-rejection"]
        artifact = next(item for item in card["artifacts"] if item["id"] == "thermal-report")
        document = json.loads((ROOT / artifact["path"]).read_text(encoding="utf-8"))
        self.assertEqual({run["scenario"] for run in document["runs"]},
                         {"earth-underground", "moon-subsurface", "mars-subsurface"})
        self.assertNotIn("outage", card["result"].lower())
        self.assertNotIn("26.3", card["result"])

    def test_habitat_closed_loop_cards_pin_exact_study_bytes(self):
        study = ROOT / "studies/habitat-closed-loop-2026-11-28"
        expected_files = {
            "collection-30-cycles.json": (11403, "b735a2ba78f3980db2193a302210e5cc0961c8b5391d08c7e0904930022b1dbe"),
            "shared-bus-30-cycles.json": (699978, "da0ab712f7068dce6d51aafe300eb698e518ea5c5ff3800309a4e6ab51e341aa"),
            "multilevel-30-cycles.json": (708234, "710e360285f3295e197124e311a09cc421767504846e06c994e08d0a28de6a9f"),
            "multilevel-fixture-30-cycles.json": (707357, "88e4825be4f4c9c0917546cab1c66b63451431b993f530640848718c8923188e"),
            "support-interface-input.json": (9075, "73837c5223455ddabe10d529d04e39c3eeaa98e4da652424ea1613ba56c67ba3"),
            "womb-support-interface-summary.json": (4442, "455e566df6611fa66c9f87ec51d66c10c0f22a14da690d67fad8da799558f7e8"),
            "womb-support-interface-receipt.json": (7737, "1bf3aeedf60c09baefd55236e9af0408f53555e815ec64978ca8dab47a1f09fe"),
        }
        for name, (size, digest) in expected_files.items():
            with self.subTest(file=name):
                content = (study / name).read_bytes()
                self.assertEqual(len(content), size)
                self.assertEqual(hashlib.sha256(content).hexdigest(), digest)
                self.assertNotIn(b"\r", content)
        rows = progress._document(ROOT)
        self.assertEqual(len(rows), 29)
        self.assertEqual(sum(len(row["artifacts"]) for row in rows), 52)
        expected_cards = {
            "habitat-water-collection": [("collection-report", "collection-30-cycles.json", 11403,
                "b735a2ba78f3980db2193a302210e5cc0961c8b5391d08c7e0904930022b1dbe")],
            "habitat-shared-electricity": [("shared-bus-report", "shared-bus-30-cycles.json", 699978,
                "da0ab712f7068dce6d51aafe300eb698e518ea5c5ff3800309a4e6ab51e341aa")],
            "habitat-multilevel-construction": [
                ("multilevel-report", "multilevel-30-cycles.json", 708234,
                 "710e360285f3295e197124e311a09cc421767504846e06c994e08d0a28de6a9f"),
                ("multilevel-fixture-report", "multilevel-fixture-30-cycles.json", 707357,
                 "88e4825be4f4c9c0917546cab1c66b63451431b993f530640848718c8923188e"),
            ],
            "habitat-support-interface": [
                ("support-input", "support-interface-input.json", 9075,
                 "73837c5223455ddabe10d529d04e39c3eeaa98e4da652424ea1613ba56c67ba3"),
                ("womb-summary", "womb-support-interface-summary.json", 4442,
                 "455e566df6611fa66c9f87ec51d66c10c0f22a14da690d67fad8da799558f7e8"),
                ("womb-receipt", "womb-support-interface-receipt.json", 7737,
                 "1bf3aeedf60c09baefd55236e9af0408f53555e815ec64978ca8dab47a1f09fe"),
            ],
        }
        by_id = {row["id"]: row for row in rows}
        for entry_id, expected in expected_cards.items():
            with self.subTest(entry=entry_id):
                row = by_id[entry_id]
                self.assertEqual(row["evidence_kind"], "illustrative_model")
                self.assertEqual(row["topic"], "Habitat life-support accounting")
                actual = [(artifact["id"], artifact["path"].rsplit("/", 1)[-1],
                           artifact["bytes_utf8_lf"], artifact["sha256_lf_text"])
                          for artifact in row["artifacts"]]
                self.assertEqual(actual, expected)

    def test_plant_agriculture_boundary_card_pins_exact_study_bytes(self):
        study = ROOT / "studies/plant-agriculture-boundary-2026-12-01"
        content = (study / "plant-agriculture-rollup.json").read_bytes()
        self.assertEqual(len(content), 8706)
        self.assertEqual(hashlib.sha256(content).hexdigest(),
                         "33c218d1abbd2c7f30a800bf0a78c8cfe6cb5cb39ebc21b159fbdb97debf8e1e")
        self.assertNotIn(b"\r", content)
        rows = progress._document(ROOT)
        row = {entry["id"]: entry for entry in rows}["plant-agriculture-boundary"]
        self.assertEqual(row["evidence_kind"], "source_inventory")
        self.assertEqual(row["topic"], "Plant genome editing and agriculture")
        self.assertEqual(
            [(artifact["id"], artifact["path"].rsplit("/", 1)[-1],
              artifact["bytes_utf8_lf"], artifact["sha256_lf_text"])
             for artifact in row["artifacts"]],
            [("plant-agriculture-rollup", "plant-agriculture-rollup.json", 8706,
              "33c218d1abbd2c7f30a800bf0a78c8cfe6cb5cb39ebc21b159fbdb97debf8e1e")],
        )
        card = next(item for item in progress.catalog(ROOT)["updates"]
                    if item["id"] == "plant-agriculture-boundary")
        self.assertEqual(card["availability"], {"state": "available", "artifact_failures": {}})
        self.assertEqual(card["artifact_integrity"], {"matched": 1, "declared": 1})
        document = json.loads(content)
        self.assertEqual(document["schema"], "baseevidence-plant-agriculture-rollup/1")
        self.assertIs(document["descriptive_only"], True)
        self.assertIs(document["confirmatory_claim_allowed"], False)
        self.assertIs(document["agronomic_or_field_efficacy_established"], False)
        self.assertIs(document["substitutes_for_environmental_control"], False)
        self.assertEqual(document["totals"]["plant_studies"], 3)
        self.assertEqual(document["totals"]["plant_observations"], 3)
        self.assertEqual(document["count_categories"]["missing_count"]["observations"], 3)
        self.assertEqual(document["count_categories"]["reported_count"]["observations"], 0)
        self.assertEqual(document["count_categories"]["reported_no_signal"]["observations"], 0)
        self.assertEqual(document["denominator_gaps"]["totals"]["undocumented_count_fields"], 12)
        self.assertEqual(document["correction_linkage"]["correction_pmids"], ["40275090"])
        self.assertEqual(
            {entry["repository"] for entry in document["cross_repo_context"]},
            {"habitat-resource-sandbox", "rural-florida-agriculture", "uniStemCourseSimulators"},
        )
        for entry in document["cross_repo_context"]:
            self.assertIs(entry["link_only"], True)
            self.assertIs(entry["content_imported"], False)

    def test_editing_inventory_counts_are_observations(self):
        card = next(item for item in progress.catalog(ROOT)["updates"]
                    if item["id"] == "editing-independent-unit-coverage")
        self.assertEqual(card["evidence_label"], "Source-linked evidence inventory")
        self.assertEqual(card["artifact_integrity"], {"matched": 2, "declared": 2})
        body, _ = progress.artifact_file(ROOT, card["id"], "domain-rollup")
        report = json.loads(body)
        self.assertEqual(report["totals"]["observations_by_independent_unit_count"],
                         {"recorded": 27, "undocumented": 27})
        self.assertIs(report["causal_effect_estimated"], False)

    @unittest.skipUnless(shutil.which("node"), "Node runtime needed for frontend regression")
    def test_frontend_failed_refresh_withholds_previously_visible_results(self):
        subprocess.run([shutil.which("node"), str(ROOT / "tests/research_progress_ui.test.js")], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
