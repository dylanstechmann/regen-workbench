#!/usr/bin/env python3
"""Minimal T4 GPU smoke script for tools/colab_dispatch.py end-to-end verification."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path


def _cmd(args: list[str]) -> str:
    try:
        cp = subprocess.run(args, capture_output=True, text=True, timeout=15)
        return cp.stdout.strip() if cp.returncode == 0 else ""
    except Exception:  # noqa: BLE001
        return ""


def main() -> None:
    t0 = time.monotonic()
    gpu_line = _cmd(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"])
    import torch

    assert torch.cuda.is_available(), "CUDA device not visible on Colab GPU runtime"
    device_name = torch.cuda.get_device_name(0)
    total_vram_mib = round(torch.cuda.get_device_properties(0).total_memory / (1024**2), 1)
    torch.manual_seed(42)
    a = torch.randn((512, 512), device="cuda", dtype=torch.float32)
    b = torch.randn((512, 512), device="cuda", dtype=torch.float32)
    c = a @ b
    torch.cuda.synchronize()
    checksum = round(float(c.mean().item()), 6)

    result = {
        "schema_version": 1,
        "study_id": "colab-wave1-t4-smoke",
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "torch_cuda_version": torch.version.cuda,
        "nvidia_smi": gpu_line,
        "cuda_device_name": device_name,
        "total_vram_mib": total_vram_mib,
        "ram_gib": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1),
        "disk_free_gib": round(shutil.disk_usage("/content").free / 2**30, 1),
        "matmul_mean_check": checksum,
        "elapsed_seconds": round(time.monotonic() - t0, 3),
        "epistemic_boundaries": {
            "evidence_tier_ceiling": "in_silico_or_synthetic_only",
            "confirmatory_claim_allowed": False,
            "clinical_or_cosmetic_intervention_authorized": False,
            "scientific_review": "not_established_by_this_tool",
        },
    }
    out = Path("/content/t4_smoke_result.json")
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("__COLAB_RUNTIME_OBSERVED__=" + json.dumps({
        "cuda_device_name": device_name,
        "total_vram_mib": total_vram_mib,
        "torch_version": torch.__version__,
        "torch_cuda_version": torch.version.cuda,
    }, sort_keys=True))
    print("T4 smoke OK:", device_name, total_vram_mib, "MiB")


if __name__ == "__main__":
    main()
