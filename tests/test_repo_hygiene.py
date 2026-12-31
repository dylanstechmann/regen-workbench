"""Static repository hygiene checks for notebooks, MCP configs, and examples."""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import regen_boltz2 as boltz2  # noqa: E402

FORBIDDEN_PATTERNS = (
    re.compile(r"nvapi-[A-Za-z0-9_-]{12,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"C:\\\\Users\\\\|C:/Users/|/Users/[^/\s]+/"),
)


class RepositoryHygieneTests(unittest.TestCase):
    def test_tracked_notebooks_are_clean_valid_json_without_outputs_or_secrets(self) -> None:
        notebooks = sorted((ROOT / "notebooks").glob("*.ipynb"))
        self.assertTrue(notebooks, "Expected at least one tracked notebook under notebooks/")
        for nb_path in notebooks:
            with self.subTest(notebook=nb_path.name):
                raw = nb_path.read_text(encoding="utf-8")
                for pattern in FORBIDDEN_PATTERNS:
                    self.assertIsNone(pattern.search(raw), f"Forbidden pattern in {nb_path.name}: {pattern.pattern}")
                doc = json.loads(raw)
                self.assertIsInstance(doc, dict)
                self.assertIsInstance(doc.get("cells"), list)
                for idx, cell in enumerate(doc["cells"]):
                    if cell.get("cell_type") == "code":
                        self.assertEqual(cell.get("outputs", []), [], f"{nb_path.name} cell {idx} has saved outputs")
                        self.assertIsNone(cell.get("execution_count"), f"{nb_path.name} cell {idx} has execution_count")
                        src_lines = cell.get("source") or []
                        py_lines = [
                            line for line in src_lines
                            if not line.lstrip().startswith(("%", "!"))
                        ]
                        ast.parse("".join(py_lines), filename=f"{nb_path.name}#cell{idx}")

        openfold_nb = (ROOT / "notebooks" / "openfold3-colab.ipynb").read_text(encoding="utf-8")
        self.assertNotIn("aws s3 cp", openfold_nb)
        self.assertIn("openfold3==0.5.1", openfold_nb)
        self.assertNotIn("openfold3==0.4.2", openfold_nb)
        self.assertIn("of3-ob-2025-06-30-174k.pt", openfold_nb)
        self.assertIn("2_287_872_989", openfold_nb)
        self.assertIn("bd43301c011d5f87580d3e8b548658869433e4488399feb03035ba248f8e29e4", openfold_nb)
        self.assertIn("EXPECTED_SHA256", openfold_nb)
        self.assertIn("'-o', PARAMS, '--', PARAMS_URL", openfold_nb)
        self.assertIn("manifest.json", openfold_nb)
        self.assertIn("in_silico_or_synthetic_only", openfold_nb)
        self.assertIn("not_established_by_this_tool", openfold_nb)
        fold_cells = [
            cell for cell in json.loads(openfold_nb)["cells"]
            if cell.get("cell_type") == "code" and "subprocess.Popen(cmd" in "".join(cell.get("source") or [])
        ]
        self.assertEqual(len(fold_cells), 1)
        fold_src = "".join(fold_cells[0]["source"])
        self.assertIn("hashlib.sha256()", fold_src)
        self.assertIn("actual_sha256 == EXPECTED_SHA256", fold_src)
        self.assertLess(fold_src.index("hashlib.sha256()"), fold_src.index("subprocess.Popen(cmd"))

    def test_mcp_and_opencode_configs_parse_cleanly(self) -> None:
        for rel in (".mcp.json", "opencode.json"):
            path = ROOT / rel
            if not path.exists():
                continue
            with self.subTest(config=rel):
                raw = path.read_text(encoding="utf-8")
                for pattern in FORBIDDEN_PATTERNS:
                    self.assertIsNone(pattern.search(raw), f"Forbidden pattern in {rel}: {pattern.pattern}")
                doc = json.loads(raw)
                self.assertIsInstance(doc, dict)

    def test_boltz2_example_request_validates(self) -> None:
        example_path = ROOT / "examples" / "boltz2-nvidia-1ubq.json"
        self.assertTrue(example_path.is_file(), "examples/boltz2-nvidia-1ubq.json must exist")
        request = json.loads(example_path.read_text(encoding="utf-8"))
        canonical = boltz2.validate_request(request)
        parsed = json.loads(canonical.decode("utf-8"))
        self.assertEqual(parsed["polymers"][0]["id"], "A")
        self.assertEqual(parsed["output_format"], "mmcif")

    def test_stale_completed_plan_and_duplicate_sim_dirs_are_removed(self) -> None:
        self.assertFalse((ROOT / "docs" / "implementation_plan-completed.md").exists())
        for dirname in ("calibration-output", "measurement-import", "oxygen-output"):
            self.assertFalse((ROOT / "studies" / "simulation-toolchain" / dirname).exists())

    @unittest.skipIf(
        sys.platform == "win32" or shutil.which("bash") is None,
        "POSIX bash check runs on Linux/macOS CI",
    )
    def test_bootstrap_script_rejects_unknown_flags(self) -> None:
        result = subprocess.run(
            ["bash", str(ROOT / "scripts" / "bootstrap.sh"), "--unknown-flag"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown option", result.stderr)


if __name__ == "__main__":
    unittest.main()
