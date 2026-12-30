#!/usr/bin/env python3
"""Colab GPU Wave 2 runner (Stages A & B): Vina + GNINA CNN redocking & control-aware cross-docking.

Intended to be executed on an ephemeral Colab runtime via:
  python3 tools/colab_dispatch.py run -s regen-w2-docking --gpu T4 --high-mem \\
    --max-cu-budget 15.0 \\
    --script studies/colab-wave2-senolytic-docking-md-2026-12-29/run_docking_colab.py \\
    --upload studies/colab-wave2-senolytic-docking-md-2026-12-29/wave2_manifest.json:/content/wave2_manifest.json \\
    --upload data/structures/colab-wave1-refs/pdb_refs.tar.gz:/content/pdb_refs.tar.gz \\
    --download /content/wave2_docking_summary.json:wave2_docking_summary.json \\
    --download /content/wave2_docking_results.tar.gz:wave2_docking_results.tar.gz \\
    --out data/structures/colab-wave2-docking

Note: ``tools/colab_dispatch.py`` runs scripts with default ``/content/*`` arguments.
When passing non-default CLI flags (e.g. ``--no-gpu``, ``--cpu 8``, ``--resume``),
invoke the script directly inside the allocated Colab session or via a thin wrapper.

Epistemic boundary: all poses, Vina affinities, GNINA CNNscore/CNNaffinity values,
and redocking RMSDs are in_silico_or_synthetic_only hypotheses, never measured
binding affinity, IC50/Ki/Kd, efficacy, safety, or biological confirmation.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import math
import os
import re
import shutil
import site
import stat
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

HEX64_RE = re.compile(r"^[0-9a-f]{64}\Z")
SAFE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
MAX_TAR_MEMBERS = 256
MAX_TAR_TOTAL_BYTES = 128 * 1024 * 1024
MAX_TAR_MEMBER_BYTES = 32 * 1024 * 1024
GNINA_SOCKET_TIMEOUT = 60
GNINA_DOWNLOAD_MAX_SECONDS = 900
GNINA_DOWNLOAD_RETRIES = 3
ALLOWED_NVIDIA_CU12_PKGS = frozenset({
    "cuda_runtime",
    "cublas",
    "cufft",
    "cusolver",
    "cudnn",
    "nvjitlink",
    "curand",
    "cusparse",
})
GNINA_CU12_MISSING_LIBS = (
    "libcudart.so.12",
    "libcublas.so.12",
    "libcufft.so.11",
    "libcusolver.so.11",
    "libcudnn.so.9",
)
GNINA_CU12_PIP_SPECS = (
    "nvidia-cuda-runtime-cu12<13",
    "nvidia-cublas-cu12<13",
    "nvidia-cufft-cu12<13",
    "nvidia-cusolver-cu12<13",
    "nvidia-cudnn-cu12<10",
    "nvidia-nvjitlink-cu12<13",
)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
    print(f"[{ts}] {msg}", flush=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_valid_hex64(value: Any) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _validate_slug(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SAFE_SLUG_RE.fullmatch(value) or ".." in value:
        raise ValueError(f"Invalid {label}: {value!r}")
    return value


def _write_text_atomic(path: Path, text: str) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fd = -1
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        tmp.unlink(missing_ok=True)
        raise


def _copy_file_atomic(src: Path, dst: Path) -> None:
    if dst.is_symlink():
        raise ValueError(f"Refusing to overwrite symlink: {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as in_fh:
        fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.", suffix=".tmp", dir=str(dst.parent))
        tmp = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as out_fh:
                fd = -1
                for chunk in iter(lambda: in_fh.read(1 << 20), b""):
                    out_fh.write(chunk)
            os.replace(tmp, dst)
        except BaseException:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            tmp.unlink(missing_ok=True)
            raise


def _resolve_strict_no_symlink(root: Path, rel: Any) -> Path | None:
    """Resolve ``rel`` strictly under ``root`` while rejecting symlinks at every path segment."""
    if not isinstance(rel, str) or not rel or "\x00" in rel or "\\" in rel or ":" in rel:
        return None
    posix = PurePosixPath(rel)
    if posix.is_absolute() or ".." in posix.parts:
        return None
    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts:
        return None
    base = root.resolve()
    probe = base
    for part in parts:
        probe = probe / part
        if probe.is_symlink():
            return None
    resolved = probe.resolve()
    if resolved == base or base not in resolved.parents:
        return None
    return resolved


def _validate_manifest_basics(manifest: dict[str, Any]) -> None:
    for key in ("gnina_binary", "gnina_fallback_binary"):
        entry = manifest.get(key)
        if not isinstance(entry, dict):
            raise ValueError(f"Manifest missing {key}")
        _validate_slug(entry.get("filename"), f"{key}.filename")
        if not isinstance(entry.get("url"), str) or not entry["url"].startswith("https://"):
            raise ValueError(f"Manifest {key}.url must be an https:// URL")
        if not _is_positive_int(entry.get("expected_bytes")):
            raise ValueError(f"Manifest {key}.expected_bytes must be a positive integer")
        if not _is_valid_hex64(entry.get("expected_sha256")):
            raise ValueError(f"Manifest {key}.expected_sha256 must be lowercase 64-hex")
    targets = manifest.get("native_redock_targets") or []
    if not targets:
        raise ValueError("Manifest native_redock_targets is empty")
    target_ids: set[str] = set()
    for target in targets:
        tid = _validate_slug(target.get("id"), "native_redock_targets.id")
        if tid in target_ids:
            raise ValueError(f"Duplicate native_redock_targets id: {tid!r}")
        target_ids.add(tid)
        _validate_slug(target.get("compound_id"), f"target {tid} compound_id")
        if not _is_valid_hex64(target.get("reference_sha256")):
            raise ValueError(f"Target {tid} has invalid reference_sha256")
        _validate_slug(target.get("reference_cif"), f"target {tid} reference_cif")
    panel = manifest.get("bclxl_cross_docking_panel") or {}
    rec_tids = panel.get("receptor_target_ids") or []
    if not rec_tids:
        raise ValueError("Manifest bclxl_cross_docking_panel.receptor_target_ids is empty")
    for rec_tid in rec_tids:
        _validate_slug(rec_tid, "bclxl_cross_docking_panel.receptor_target_ids")
        if rec_tid not in target_ids:
            raise ValueError(f"Cross-docking receptor {rec_tid!r} missing from native_redock_targets")
    compounds = panel.get("compounds") or []
    if not compounds:
        raise ValueError("Manifest bclxl_cross_docking_panel.compounds is empty")
    seen_cids: set[str] = set()
    for comp in compounds:
        cid = _validate_slug(comp.get("compound_id"), "bclxl_cross_docking_panel.compound_id")
        if cid in seen_cids:
            raise ValueError(f"Duplicate panel compound_id: {cid!r}")
        seen_cids.add(cid)


def _safe_extract_tar(
    archive: Path,
    dest_dir: Path,
    *,
    max_members: int = MAX_TAR_MEMBERS,
    max_total_bytes: int = MAX_TAR_TOTAL_BYTES,
    max_member_bytes: int = MAX_TAR_MEMBER_BYTES,
) -> list[Path]:
    """Safely extract regular files from a tar archive with streaming caps, no symlinks, no duplicates."""
    if dest_dir.is_symlink():
        raise ValueError(f"Destination directory must not be a symlink: {dest_dir}")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_root = dest_dir.resolve()
    extracted: list[Path] = []
    seen_paths: set[str] = set()
    seen_members = 0
    total_bytes = 0

    with tarfile.open(archive, "r:*") as tf:
        for member in tf:
            seen_members += 1
            if seen_members > max_members:
                raise ValueError(f"Tar archive exceeds member cap ({max_members})")
            raw_name = member.name
            if not raw_name or "\x00" in raw_name or ":" in raw_name or "\\" in raw_name:
                raise ValueError(f"Unsafe tar member name: {raw_name!r}")
            posix = PurePosixPath(raw_name)
            rel = Path(raw_name)
            if posix.is_absolute() or rel.is_absolute() or ".." in posix.parts or ".." in rel.parts:
                raise ValueError(f"Unsafe tar path traversal member: {raw_name!r}")
            if member.issym() or member.islnk() or member.isdev():
                raise ValueError(f"Refusing non-regular tar member (link/device): {raw_name!r}")
            parts = [p for p in posix.parts if p not in ("", ".")]
            if not parts:
                if member.isdir():
                    continue
                raise ValueError(f"Unsafe empty tar member path: {raw_name!r}")
            norm = "/".join(parts)
            target = _resolve_strict_no_symlink(dest_root, norm)
            if target is None:
                raise ValueError(f"Tar member traverses symlink or escapes root: {raw_name!r}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if not member.isfile():
                raise ValueError(f"Unsupported tar member type: {raw_name!r}")
            if norm in seen_paths:
                raise ValueError(f"Duplicate tar member path: {norm!r}")
            seen_paths.add(norm)
            if member.size < 0 or member.size > max_member_bytes:
                raise ValueError(f"Tar member exceeds size limit ({max_member_bytes}): {raw_name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(member)
            if src is None:
                raise ValueError(f"Could not read tar member: {raw_name!r}")
            member_written = 0
            try:
                with src, target.open("wb") as dst:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        member_written += len(chunk)
                        total_bytes += len(chunk)
                        if member_written > max_member_bytes:
                            raise ValueError(f"Streamed member exceeded byte limit: {raw_name!r}")
                        if total_bytes > max_total_bytes:
                            raise ValueError(f"Archive exceeded total extracted byte limit ({max_total_bytes})")
                        dst.write(chunk)
            except BaseException:
                target.unlink(missing_ok=True)
                raise
            extracted.append(target)
    return extracted


def _extract_and_verify_pdb_refs(archive: Path, dest_dir: Path, targets: list[dict[str, Any]]) -> dict[str, Path]:
    if dest_dir.is_symlink():
        raise ValueError(f"Refusing symlinked PDB refs directory: {dest_dir}")
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    extracted_set = {p.resolve() for p in _safe_extract_tar(archive, dest_dir)}
    verified: dict[str, Path] = {}
    root = dest_dir.resolve()
    for target in targets:
        fname = _validate_slug(target["reference_cif"], f"target {target['id']} reference_cif")
        expected = target["reference_sha256"]
        if not _is_valid_hex64(expected):
            raise ValueError(f"Invalid reference_sha256 for {target['id']}")
        candidate = _resolve_strict_no_symlink(root, fname)
        if candidate is None or candidate.parent != root or candidate not in extracted_set or not candidate.is_file():
            raise FileNotFoundError(f"Missing expected PDB reference {fname} for {target['id']}")
        actual = sha256_file(candidate)
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {fname}: expected {expected}, got {actual}")
        verified[target["id"]] = candidate
    return verified


def _detect_gpu_driver() -> dict[str, Any]:
    info: dict[str, Any] = {"gpu": "none", "driver_version": None, "driver_major": None}
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if out.returncode == 0 and out.stdout.strip():
            line = out.stdout.strip().splitlines()[0]
            info["gpu"] = line
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 3:
                info["driver_version"] = parts[2]
                m = re.match(r"^(\d+)", parts[2])
                if m:
                    info["driver_major"] = int(m.group(1))
        else:
            info["gpu"] = "probe_error"
    except FileNotFoundError:
        info["gpu"] = "none"
    except (OSError, subprocess.SubprocessError):
        info["gpu"] = "probe_error"
    return info


def _select_gnina_spec(manifest: dict[str, Any], driver_major: int | None, force_fallback: bool = False) -> dict[str, Any]:
    primary = manifest["gnina_binary"]
    fallback = manifest["gnina_fallback_binary"]
    if force_fallback:
        return fallback
    min_primary = int(primary.get("min_cuda_driver_major", 570))
    if driver_major is not None and driver_major < min_primary:
        log(f"Detected CUDA driver major {driver_major} < {min_primary}; selecting fallback GNINA {fallback['version']}")
        return fallback
    return primary


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Allow HTTP redirects only to https:// targets (fail closed on protocol downgrade)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        if urllib.parse.urlparse(resolved).scheme.lower() != "https":
            raise ValueError(f"Refusing non-HTTPS redirect during GNINA download: {resolved!r}")
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def _ensure_gnina_binary(
    spec: dict[str, Any],
    bin_dir: Path,
    *,
    opener: Any = None,
    max_retries: int = GNINA_DOWNLOAD_RETRIES,
    sleep_fn: Any = time.sleep,
    max_total_seconds: float | None = GNINA_DOWNLOAD_MAX_SECONDS,
) -> tuple[Path, str]:
    """Download and verify exact byte size + 64-hex SHA-256 of pinned GNINA binary."""
    url = spec.get("url")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("GNINA binary spec url must start with https://")
    filename = _validate_slug(spec.get("filename"), "gnina filename")
    expected_bytes = spec.get("expected_bytes")
    expected_sha256 = spec.get("expected_sha256")
    if not _is_positive_int(expected_bytes) or not _is_valid_hex64(expected_sha256):
        raise ValueError("GNINA binary spec must have positive expected_bytes and 64-hex expected_sha256")
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / filename
    if target.is_symlink():
        raise ValueError(f"Refusing symlinked GNINA target path: {target}")
    if target.is_file():
        if target.stat().st_size == expected_bytes and sha256_file(target) == expected_sha256:
            target.chmod(target.stat().st_mode | stat.S_IXUSR)
            log(f"Verified cached GNINA binary {target.name} ({expected_bytes} B, sha256={expected_sha256[:16]}...)")
            return target, expected_sha256

    http_opener = opener if opener is not None else urllib.request.build_opener(_HttpsOnlyRedirectHandler())
    attempts = max(1, int(max_retries))
    deadline = (time.monotonic() + max_total_seconds) if max_total_seconds is not None else None
    last_exc: Exception | None = None

    for attempt in range(1, attempts + 1):
        retry_delay: float | None = None
        retry_msg: str | None = None
        fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".download", dir=str(bin_dir))
        tmp = Path(tmp_name)
        promoted = False
        try:
            if deadline is not None:
                rem = deadline - time.monotonic()
                if rem <= 1.0:
                    raise TimeoutError("GNINA download wall-clock deadline exceeded")
                sock_timeout = min(float(GNINA_SOCKET_TIMEOUT), max(1.0, rem))
            else:
                sock_timeout = float(GNINA_SOCKET_TIMEOUT)

            log(f"Downloading GNINA {spec['version']} ({expected_bytes} B, attempt {attempt}/{attempts}) from {url}")
            req = urllib.request.Request(url, headers={"User-Agent": "regen-workbench-wave2/1.0"})
            written = 0
            digest = hashlib.sha256()
            with os.fdopen(fd, "wb") as fh:
                fd = -1
                with http_opener.open(req, timeout=sock_timeout) as resp:
                    final_url = getattr(resp, "geturl", lambda: url)()
                    if isinstance(final_url, str) and not final_url.lower().startswith("https://"):
                        raise ValueError(f"Refusing non-HTTPS final URL during GNINA download: {final_url!r}")
                    while True:
                        if deadline is not None and time.monotonic() > deadline:
                            raise TimeoutError("GNINA download wall-clock deadline exceeded mid-stream")
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        written += len(chunk)
                        if written > expected_bytes:
                            raise ValueError(f"Downloaded GNINA exceeded expected_bytes ({expected_bytes})")
                        digest.update(chunk)
                        fh.write(chunk)
            if written < expected_bytes:
                delay = float(2 ** attempt)
                if attempt < attempts and (deadline is None or (deadline - time.monotonic()) > delay + 1.0):
                    retry_delay = delay
                    retry_msg = f"Truncated GNINA download ({written}/{expected_bytes} B); retrying in {delay:.0f}s"
                else:
                    raise ValueError(f"GNINA byte size mismatch: expected {expected_bytes}, got {written}")
            else:
                actual_sha = digest.hexdigest()
                if actual_sha != expected_sha256:
                    raise ValueError(f"GNINA SHA-256 mismatch: expected {expected_sha256}, got {actual_sha}")
                os.replace(tmp, target)
                promoted = True
                target.chmod(target.stat().st_mode | stat.S_IXUSR)
                log(f"Verified GNINA binary {target.name} (sha256={actual_sha[:16]}...)")
                return target, actual_sha
        except ValueError:
            raise
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            last_exc = exc
            delay = float(2 ** attempt)
            if attempt < attempts and (deadline is None or (deadline - time.monotonic()) > delay + 1.0):
                retry_delay = delay
                retry_msg = f"Transient GNINA download error ({type(exc).__name__}: {exc}); retrying in {delay:.0f}s"
        finally:
            if fd >= 0:
                try:
                    os.close(fd)
                except OSError:
                    pass
            if not promoted:
                tmp.unlink(missing_ok=True)

        if retry_delay is not None:
            if retry_msg:
                log(retry_msg)
            sleep_fn(retry_delay)
        else:
            break

    raise RuntimeError(f"Failed to download GNINA binary after {attempts} attempts: {last_exc}") from last_exc


def _ensure_python_deps() -> dict[str, str]:
    """Install pinned RDKit and Biopython on Colab VM if absent and return exact versions."""
    needed = []
    for mod, pkg in (("rdkit", "rdkit==2026.3.6"), ("Bio", "biopython==1.89")):
        try:
            __import__(mod)
        except ImportError:
            needed.append(pkg)
    if needed:
        log(f"Installing Python packages: {', '.join(needed)}")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--quiet", *needed],
            check=True,
            timeout=600,
        )
    import Bio
    from rdkit import rdBase
    return {
        "python_version": sys.version.split()[0],
        "rdkit_version": rdBase.rdkitVersion,
        "biopython_version": Bio.__version__,
    }


def _trusted_site_packages_roots() -> list[Path]:
    """Return resolved site-packages directories (never CWD or arbitrary sys.path entries)."""
    candidates: list[str] = []
    try:
        candidates.extend(site.getsitepackages())
    except AttributeError:
        pass
    try:
        user_site = site.getusersitepackages()
        if isinstance(user_site, str) and user_site:
            candidates.append(user_site)
    except AttributeError:
        pass
    paths = sysconfig.get_paths()
    for key in ("purelib", "platlib"):
        val = paths.get(key)
        if val:
            candidates.append(val)
    roots: list[Path] = []
    seen: set[Path] = set()
    for raw in candidates:
        p = Path(raw)
        if not p.is_absolute() or p.is_symlink() or not p.is_dir():
            continue
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            roots.append(rp)
    return roots


def _collect_nvidia_cu12_lib_dirs(site_roots: list[Path] | None = None) -> list[str]:
    """Find allowlisted pip-installed nvidia-*-cu12 shared library dirs strictly inside site-packages."""
    roots = _trusted_site_packages_roots() if site_roots is None else site_roots
    dirs: list[str] = []
    seen: set[str] = set()
    for base in roots:
        if not base.is_dir() or base.is_symlink():
            continue
        nv_root = base / "nvidia"
        if nv_root.is_symlink() or not nv_root.is_dir():
            continue
        base_resolved = base.resolve()
        for pkg_name in sorted(ALLOWED_NVIDIA_CU12_PKGS):
            pkg_dir = nv_root / pkg_name
            if pkg_dir.is_symlink() or not pkg_dir.is_dir():
                continue
            lib_dir = pkg_dir / "lib"
            if lib_dir.is_symlink() or not lib_dir.is_dir():
                continue
            resolved = lib_dir.resolve()
            if base_resolved not in resolved.parents:
                continue
            s = str(resolved)
            if s not in seen:
                seen.add(s)
                dirs.append(s)
    return dirs


def _build_gnina_env(gnina_bin: Path) -> dict[str, str]:
    """Ensure CUDA 12 shared libs (including libcudnn.so.9) are on LD_LIBRARY_PATH on CUDA 13 hosts."""
    env = os.environ.copy()
    ld_dirs = _collect_nvidia_cu12_lib_dirs()
    if ld_dirs:
        prev = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = ":".join(ld_dirs + ([prev] if prev else []))
    probe = subprocess.run([str(gnina_bin), "--version"], env=env, capture_output=True, text=True, timeout=30, check=False)
    if probe.returncode == 0:
        return env
    err_txt = (probe.stderr or probe.stdout or "")
    if any(lib in err_txt for lib in GNINA_CU12_MISSING_LIBS):
        log("Installing isolated CUDA 12 runtime + cuDNN 9 libraries for GNINA on CUDA 13 host")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-cache-dir", "--quiet", *GNINA_CU12_PIP_SPECS],
            check=True,
            timeout=600,
        )
        ld_dirs = _collect_nvidia_cu12_lib_dirs()
        prev = os.environ.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = ":".join(ld_dirs + ([prev] if prev else []))
    return env


def _prepare_receptor_and_native_ligand(
    cif_path: Path,
    chain_id: str,
    ligand_ccd: str,
    ligand_smiles: str,
    out_receptor_pdb: Path,
    out_native_sdf: Path,
) -> dict[str, Any]:
    """Extract clean protein chain PDB + template-bond-ordered native ligand SDF in shared frame."""
    from Bio.PDB import MMCIFParser, PDBIO, Select
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdDetermineBonds

    parser = MMCIFParser(QUIET=True)
    structure = parser.get_structure("rec", str(cif_path))
    model = next(structure.get_models())
    if chain_id not in model:
        raise ValueError(f"Chain {chain_id!r} not found in {cif_path.name}")

    class ProteinChainSelect(Select):
        def accept_chain(self, chain):
            return chain.id == chain_id

        def accept_residue(self, residue):
            return residue.id[0] == " "

        def accept_atom(self, atom):
            return atom.get_altloc() in (" ", "A", "1")

    lig_candidates = [
        res for res in model[chain_id]
        if res.id[0] != " " and res.get_resname().strip() == ligand_ccd
    ]
    if not lig_candidates:
        for ch in model:
            for res in ch:
                if res.id[0] != " " and res.get_resname().strip() == ligand_ccd:
                    lig_candidates.append(res)
    if not lig_candidates:
        raise ValueError(f"Ligand CCD {ligand_ccd!r} not found in {cif_path.name}")
    native_res = max(lig_candidates, key=lambda r: len(list(r.get_atoms())))

    if out_receptor_pdb.is_symlink():
        raise ValueError(f"Refusing symlinked receptor output path: {out_receptor_pdb}")
    out_receptor_pdb.parent.mkdir(parents=True, exist_ok=True)
    fd_rec, tmp_rec_name = tempfile.mkstemp(
        prefix=f".{out_receptor_pdb.stem}.", suffix=out_receptor_pdb.suffix or ".pdb", dir=str(out_receptor_pdb.parent)
    )
    os.close(fd_rec)
    tmp_rec = Path(tmp_rec_name)
    try:
        io = PDBIO()
        io.set_structure(model)
        io.save(str(tmp_rec), ProteinChainSelect())
        os.replace(tmp_rec, out_receptor_pdb)
    except BaseException:
        tmp_rec.unlink(missing_ok=True)
        raise

    heavy_atoms = []
    for atom in native_res.get_atoms():
        if atom.is_disordered():
            alts = sorted(atom.disordered_get_id_list())
            chosen = "A" if "A" in alts else alts[0]
            atom = atom.disordered_get(chosen)
        el = (atom.element or "").strip()
        if not el or el.upper() == "H":
            continue
        el = el[0].upper() + el[1:].lower()
        heavy_atoms.append((el, atom.get_coord()))
    if not heavy_atoms:
        raise ValueError(f"No heavy atoms found for native ligand {ligand_ccd} in {cif_path.name}")

    rw = Chem.RWMol()
    conf = Chem.Conformer(len(heavy_atoms))
    for idx, (el, coord) in enumerate(heavy_atoms):
        rw.AddAtom(Chem.Atom(el))
        conf.SetAtomPosition(idx, (float(coord[0]), float(coord[1]), float(coord[2])))
    raw_mol = rw.GetMol()
    raw_mol.AddConformer(conf, assignId=True)
    rdDetermineBonds.DetermineConnectivity(raw_mol, useHueckel=False)

    template = Chem.MolFromSmiles(ligand_smiles)
    if template is None:
        raise ValueError(f"Invalid canonical SMILES for native ligand {ligand_ccd}")
    template = Chem.RemoveHs(template)
    bond_order_assigned = False
    try:
        assigned = AllChem.AssignBondOrdersFromTemplate(template, raw_mol)
        Chem.SanitizeMol(assigned)
        mol_to_write = assigned
        bond_order_assigned = True
    except Exception:
        try:
            Chem.SanitizeMol(raw_mol)
        except Exception:
            Chem.SanitizeMol(
                raw_mol,
                sanitizeOps=Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_PROPERTIES,
            )
        mol_to_write = raw_mol

    if out_native_sdf.is_symlink():
        raise ValueError(f"Refusing symlinked native ligand SDF path: {out_native_sdf}")
    mol_to_write.SetProp("_Name", f"{cif_path.stem}_{ligand_ccd}_native")
    out_native_sdf.parent.mkdir(parents=True, exist_ok=True)
    fd_nat, tmp_nat_name = tempfile.mkstemp(
        prefix=f".{out_native_sdf.stem}.", suffix=out_native_sdf.suffix or ".sdf", dir=str(out_native_sdf.parent)
    )
    os.close(fd_nat)
    tmp_nat = Path(tmp_nat_name)
    try:
        writer = Chem.SDWriter(str(tmp_nat))
        writer.write(mol_to_write)
        writer.close()
        os.replace(tmp_nat, out_native_sdf)
    except BaseException:
        tmp_nat.unlink(missing_ok=True)
        raise

    return {
        "receptor_pdb": out_receptor_pdb.name,
        "receptor_pdb_sha256": sha256_file(out_receptor_pdb),
        "native_ligand_sdf": out_native_sdf.name,
        "native_ligand_sdf_sha256": sha256_file(out_native_sdf),
        "native_ligand_heavy_atoms": int(mol_to_write.GetNumHeavyAtoms()),
        "bond_order_assigned_from_smiles": bond_order_assigned,
    }


def _smiles_to_3d_sdf(smiles: str, compound_id: str, out_sdf: Path, seed: int = 42) -> dict[str, Any]:
    """Build deterministic 3D conformer SDF + compute RDKit descriptors for MW-confounder audit."""
    from rdkit import Chem
    from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES for {compound_id}")
    descriptors = {
        "mol_weight": round(float(Descriptors.MolWt(mol)), 3),
        "exact_mol_wt": round(float(Descriptors.ExactMolWt(mol)), 3),
        "clogp": round(float(Descriptors.MolLogP(mol)), 3),
        "tpsa": round(float(Descriptors.TPSA(mol)), 3),
        "hbd": int(rdMolDescriptors.CalcNumHBD(mol)),
        "hba": int(rdMolDescriptors.CalcNumHBA(mol)),
        "rotatable_bonds": int(rdMolDescriptors.CalcNumRotatableBonds(mol)),
        "heavy_atoms": int(mol.GetNumHeavyAtoms()),
    }
    mol_h = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = int(seed)
    params.useSmallRingTorsions = True
    status = AllChem.EmbedMolecule(mol_h, params)
    if status != 0:
        params.useRandomCoords = True
        status = AllChem.EmbedMolecule(mol_h, params)
        if status != 0:
            raise RuntimeError(f"RDKit 3D embedding failed for {compound_id}")
    try:
        AllChem.MMFFOptimizeMolecule(mol_h, maxIters=500)
    except Exception:
        AllChem.UFFOptimizeMolecule(mol_h, maxIters=500)
    if out_sdf.is_symlink():
        raise ValueError(f"Refusing symlinked input SDF path: {out_sdf}")
    mol_h.SetProp("_Name", compound_id)
    out_sdf.parent.mkdir(parents=True, exist_ok=True)
    fd_in, tmp_in_name = tempfile.mkstemp(
        prefix=f".{out_sdf.stem}.", suffix=out_sdf.suffix or ".sdf", dir=str(out_sdf.parent)
    )
    os.close(fd_in)
    tmp_in = Path(tmp_in_name)
    try:
        writer = Chem.SDWriter(str(tmp_in))
        writer.write(mol_h)
        writer.close()
        os.replace(tmp_in, out_sdf)
    except BaseException:
        tmp_in.unlink(missing_ok=True)
        raise
    return {
        "input_sdf": out_sdf.name,
        "input_sdf_sha256": sha256_file(out_sdf),
        "descriptors": descriptors,
    }


def _parse_gnina_sdf_scores(docked_sdf: Path) -> list[dict[str, float]]:
    """Read minimizedAffinity (Vina), CNNscore, and CNNaffinity from docked SDF properties."""
    from rdkit import Chem, RDLogger

    RDLogger.DisableLog("rdApp.warning")
    try:
        suppl = Chem.SDMolSupplier(str(docked_sdf), removeHs=True, sanitize=True, strictParsing=False)
        modes: list[dict[str, float]] = []
        for idx, mol in enumerate(suppl):
            if mol is None:
                continue
            props = mol.GetPropsAsDict()
            entry: dict[str, Any] = {"mode_index": idx}
            for src_key, dst_key in (
                ("minimizedAffinity", "vina_affinity_kcal_mol"),
                ("CNNscore", "cnn_score"),
                ("CNNaffinity", "cnn_affinity"),
            ):
                val = props.get(src_key)
                if val is not None:
                    try:
                        fval = float(val)
                    except (TypeError, ValueError):
                        continue
                    if math.isfinite(fval):
                        entry[dst_key] = round(fval, 6)
            modes.append(entry)
        return modes
    finally:
        RDLogger.EnableLog("rdApp.warning")


def _compute_pose_rmsd(docked_sdf: Path, native_sdf: Path, mode_index: int = 0) -> tuple[float | None, str]:
    """Compute symmetry-aware heavy-atom in-place RMSD (shared receptor coordinate frame)."""
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolAlign

    RDLogger.DisableLog("rdApp.warning")
    try:
        probe_suppl = Chem.SDMolSupplier(str(docked_sdf), removeHs=True, sanitize=True)
        ref_suppl = Chem.SDMolSupplier(str(native_sdf), removeHs=True, sanitize=True)
        if mode_index >= len(probe_suppl) or len(ref_suppl) == 0:
            return None, "missing_pose_or_reference"
        probe = probe_suppl[mode_index]
        ref = ref_suppl[0]
        if probe is None or ref is None:
            return None, "invalid_sdf_record"
        for m in (probe, ref):
            for atom in m.GetAtoms():
                atom.SetAtomMapNum(0)
        try:
            rmsd = float(rdMolAlign.CalcRMS(probe, ref, maxMatches=10000))
            return round(rmsd, 4), "computed"
        except Exception as exc:
            return None, f"unavailable:{type(exc).__name__}"
    finally:
        RDLogger.EnableLog("rdApp.warning")


def _sdf_matches_expected_smiles(docked_sdf: Path, expected_smiles: str) -> bool:
    """Check that the first valid pose in ``docked_sdf`` matches expected molecular formula & heavy atoms."""
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors

    expected = Chem.MolFromSmiles(expected_smiles)
    if expected is None:
        return False
    expected_no_h = Chem.RemoveHs(expected)
    exp_formula = rdMolDescriptors.CalcMolFormula(expected_no_h)
    exp_heavy = expected_no_h.GetNumHeavyAtoms()

    RDLogger.DisableLog("rdApp.warning")
    try:
        suppl = Chem.SDMolSupplier(str(docked_sdf), removeHs=True, sanitize=True, strictParsing=False)
        for mol in suppl:
            if mol is None:
                continue
            return (
                mol.GetNumHeavyAtoms() == exp_heavy
                and rdMolDescriptors.CalcMolFormula(mol) == exp_formula
            )
    finally:
        RDLogger.EnableLog("rdApp.warning")
    return False


def _summarize_gnina_sdf(
    out_sdf: Path,
    *,
    elapsed: float | None = None,
    expected_smiles: str | None = None,
    final_name: str | None = None,
) -> dict[str, Any] | None:
    """Parse a completed GNINA output SDF into a standardized docking result record."""
    if out_sdf.is_symlink() or not out_sdf.is_file() or out_sdf.stat().st_size == 0:
        return None
    if expected_smiles is not None and not _sdf_matches_expected_smiles(out_sdf, expected_smiles):
        return None
    modes = _parse_gnina_sdf_scores(out_sdf)
    if not modes:
        return None
    if not any("vina_affinity_kcal_mol" in m and "cnn_score" in m and "cnn_affinity" in m for m in modes):
        return None
    best_vina = min(
        (m for m in modes if "vina_affinity_kcal_mol" in m),
        key=lambda m: m["vina_affinity_kcal_mol"],
        default=modes[0],
    )
    best_cnn_score = max(
        (m for m in modes if "cnn_score" in m),
        key=lambda m: m["cnn_score"],
        default=modes[0],
    )
    best_cnn_aff = max(
        (m for m in modes if "cnn_affinity" in m),
        key=lambda m: m["cnn_affinity"],
        default=modes[0],
    )
    return {
        "status": "ok",
        "elapsed_seconds": elapsed,
        "pose_sdf": final_name or out_sdf.name,
        "pose_sdf_sha256": sha256_file(out_sdf),
        "num_modes_returned": len(modes),
        "top_pose_index": int(best_cnn_score["mode_index"]),
        "vina_best_mode_index": int(best_vina["mode_index"]),
        "vina_affinity_kcal_mol": best_vina.get("vina_affinity_kcal_mol"),
        "cnn_score": best_cnn_score.get("cnn_score"),
        "cnn_affinity": best_cnn_aff.get("cnn_affinity"),
        "top_cnn_pose_vina_kcal_mol": best_cnn_score.get("vina_affinity_kcal_mol"),
        "top_cnn_pose_cnn_affinity": best_cnn_score.get("cnn_affinity"),
        "modes": modes,
    }


def _run_gnina_dock(
    gnina_bin: Path,
    receptor_pdb: Path,
    autobox_ligand_sdf: Path,
    ligand_sdf: Path,
    out_sdf: Path,
    params: dict[str, Any],
    timeout_seconds: int = 300,
    env: dict[str, str] | None = None,
    no_gpu: bool = False,
    cpu_threads: int | None = None,
) -> dict[str, Any]:
    if out_sdf.is_symlink():
        raise ValueError(f"Refusing symlinked docked pose path: {out_sdf}")
    out_sdf.parent.mkdir(parents=True, exist_ok=True)
    # Preserve the .sdf suffix so GNINA/OpenBabel OBConversion::FormatFromExt recognizes the format,
    # while leading '.' keeps temporary files excluded from bundle packing.
    suffix = out_sdf.suffix or ".sdf"
    fd_tmp, tmp_sdf_name = tempfile.mkstemp(prefix=f".{out_sdf.stem}.", suffix=f".tmp{suffix}", dir=str(out_sdf.parent))
    os.close(fd_tmp)
    tmp_sdf = Path(tmp_sdf_name)
    cmd = [
        str(gnina_bin),
        "--receptor", str(receptor_pdb),
        "--ligand", str(ligand_sdf),
        "--autobox_ligand", str(autobox_ligand_sdf),
        "--autobox_add", str(params.get("autobox_add_angstrom", 6.0)),
        "--exhaustiveness", str(params.get("exhaustiveness", 16)),
        "--num_modes", str(params.get("num_modes", 9)),
        "--seed", str(params.get("seed", 42)),
        "--cnn_scoring", str(params.get("cnn_scoring", "rescore")),
        "--out", str(tmp_sdf),
    ]
    if no_gpu:
        cmd.append("--no_gpu")
    if cpu_threads is not None and cpu_threads > 0:
        cmd.extend(["--cpu", str(int(cpu_threads))])
    t0 = time.monotonic()
    promoted = False
    try:
        try:
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        except subprocess.TimeoutExpired:
            return {
                "status": "timeout",
                "elapsed_seconds": round(time.monotonic() - t0, 3),
                "error": f"gnina timed out after {timeout_seconds}s",
            }
        elapsed = round(time.monotonic() - t0, 3)
        if proc.returncode != 0 or not tmp_sdf.is_file() or tmp_sdf.stat().st_size == 0:
            err_tail = (proc.stderr or proc.stdout or "").strip()[-400:]
            return {
                "status": "error",
                "returncode": proc.returncode,
                "elapsed_seconds": elapsed,
                "error": err_tail or "gnina produced empty output",
            }
        parsed = _summarize_gnina_sdf(tmp_sdf, elapsed=elapsed, final_name=out_sdf.name)
        if parsed is None:
            return {
                "status": "error",
                "returncode": proc.returncode,
                "elapsed_seconds": elapsed,
                "error": "No valid docked poses with Vina+CNN scores parsed from SDF",
            }
        os.replace(tmp_sdf, out_sdf)
        promoted = True
        return parsed
    finally:
        if not promoted:
            tmp_sdf.unlink(missing_ok=True)


def _write_bundle_manifest(bundle_dir: Path, study_id: str, epistemic_boundaries: dict[str, Any]) -> Path:
    """Write a structure_compare.py-compatible list-shaped manifest.json inside ``bundle_dir``."""
    entries: list[dict[str, Any]] = []
    for fp in sorted(bundle_dir.rglob("*")):
        if not fp.is_file() or fp.is_symlink():
            continue
        rel = fp.relative_to(bundle_dir).as_posix()
        if rel == "manifest.json" or fp.name.startswith("."):
            continue
        entries.append({
            "path": rel,
            "sha256": sha256_file(fp),
            "bytes": fp.stat().st_size,
        })
    doc = {
        "schema_version": 1,
        "study_id": study_id,
        "stage": "docking_vina_gnina",
        "created_utc": utc_now(),
        "epistemic_boundaries": epistemic_boundaries,
        "files": entries,
    }
    manifest_path = bundle_dir / "manifest.json"
    _write_text_atomic(manifest_path, json.dumps(doc, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return manifest_path


def _pack_results_bundle(
    bundle_dir: Path,
    summary_path: Path,
    out_tar: Path,
    *,
    study_id: str = "",
    epistemic_boundaries: dict[str, Any] | None = None,
) -> str:
    if out_tar.is_symlink():
        raise ValueError(f"Refusing symlinked bundle output path: {out_tar}")
    bundle_copy = bundle_dir / summary_path.name
    _copy_file_atomic(summary_path, bundle_copy)
    if study_id and epistemic_boundaries is not None:
        _write_bundle_manifest(bundle_dir, study_id, epistemic_boundaries)
    out_tar.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out_tar.name}.", suffix=".tmp", dir=str(out_tar.parent))
    os.close(fd)
    tmp_tar = Path(tmp_name)
    try:
        with tarfile.open(tmp_tar, "w:gz") as tf:
            for fp in sorted(bundle_dir.rglob("*")):
                if fp.is_file() and not fp.is_symlink() and not fp.name.startswith("."):
                    tf.add(fp, arcname=fp.relative_to(bundle_dir).as_posix())
        os.replace(tmp_tar, out_tar)
    except BaseException:
        tmp_tar.unlink(missing_ok=True)
        raise
    return sha256_file(out_tar)


def _verify_bundle_rel_file(bundle_dir: Path, rel: Any, expected_sha: Any) -> bool:
    """Confirm ``rel`` stays inside ``bundle_dir`` without symlinks and matches expected SHA-256."""
    if not isinstance(rel, str) or not rel or not _is_valid_hex64(expected_sha):
        return False
    path = _resolve_strict_no_symlink(bundle_dir, rel)
    if path is None or not path.is_file():
        return False
    return sha256_file(path) == expected_sha


def _load_resumable_records(
    summary_path: Path,
    bundle_dir: Path,
    manifest_sha: str,
) -> tuple[dict[str, dict[str, Any]], dict[tuple[str, str], dict[str, Any]], float]:
    """Load SHA-256-verified completed records with canonical bundle paths for deterministic --resume."""
    if summary_path.is_symlink() or not summary_path.is_file():
        return {}, {}, 0.0
    prev = json.loads(summary_path.read_text(encoding="utf-8"))
    if prev.get("wave2_manifest_sha256") != manifest_sha:
        raise ValueError("Cannot --resume: previous docking summary wave2_manifest_sha256 does not match manifest")

    prev_redock: dict[str, dict[str, Any]] = {}
    for row in prev.get("native_redock") or []:
        if not isinstance(row, dict):
            continue
        tid = row.get("id")
        if not isinstance(tid, str) or not SAFE_SLUG_RE.fullmatch(tid) or ".." in tid:
            continue
        prep = row.get("preparation") or {}
        if not isinstance(prep, dict):
            continue
        native_sha = prep.get("native_ligand_sdf_sha256") or prep.get("native_sdf_sha256")
        exp_rec_rel = f"receptors/{tid}_receptor.pdb"
        exp_nat_rel = f"native_ligands/{tid}_native.sdf"
        exp_pose_rel = f"native_redock_poses/{tid}_redock.sdf"
        if (
            row.get("status") == "ok"
            and row.get("receptor_pdb_rel") == exp_rec_rel
            and row.get("native_sdf_rel") == exp_nat_rel
            and row.get("pose_sdf_rel") == exp_pose_rel
            and _verify_bundle_rel_file(bundle_dir, exp_pose_rel, row.get("pose_sdf_sha256"))
            and _verify_bundle_rel_file(bundle_dir, exp_rec_rel, prep.get("receptor_pdb_sha256"))
            and _verify_bundle_rel_file(bundle_dir, exp_nat_rel, native_sha)
        ):
            prev_redock[tid] = row

    prev_cross: dict[tuple[str, str], dict[str, Any]] = {}
    for rec_tid, rows in (prev.get("bclxl_cross_docking") or {}).items():
        if not isinstance(rec_tid, str) or not SAFE_SLUG_RE.fullmatch(rec_tid) or ".." in rec_tid or not isinstance(rows, list):
            continue
        exp_rec_rel = f"receptors/{rec_tid}_receptor.pdb"
        for row in rows:
            if not isinstance(row, dict):
                continue
            cid = row.get("compound_id")
            if not isinstance(cid, str) or not SAFE_SLUG_RE.fullmatch(cid) or ".." in cid:
                continue
            exp_pose_rel = f"cross_dock_poses/{rec_tid}__{cid}.sdf"
            rec_rel = row.get("receptor_pdb_rel")
            rec_ok = rec_rel is None or (
                rec_rel == exp_rec_rel and _resolve_strict_no_symlink(bundle_dir, exp_rec_rel) is not None
            )
            if (
                row.get("status") == "ok"
                and row.get("pose_sdf_rel") == exp_pose_rel
                and rec_ok
                and _verify_bundle_rel_file(bundle_dir, exp_pose_rel, row.get("pose_sdf_sha256"))
            ):
                prev_cross[(rec_tid, cid)] = row

    raw_elapsed = prev.get("elapsed_seconds")
    if raw_elapsed is None:
        prev_elapsed = 0.0
    elif isinstance(raw_elapsed, bool) or not isinstance(raw_elapsed, (int, float)) or not math.isfinite(float(raw_elapsed)) or float(raw_elapsed) < 0.0:
        prev_elapsed = 0.0
    else:
        prev_elapsed = float(raw_elapsed)
    return prev_redock, prev_cross, prev_elapsed


def _count_unvisited_prior_docking(
    manifest: dict[str, Any],
    native_redock_results: list[dict[str, Any]],
    cross_docking: dict[str, list[dict[str, Any]]],
    prev_redock: dict[str, dict[str, Any]],
    prev_cross: dict[tuple[str, str], dict[str, Any]],
) -> int:
    seen_tids = {r.get("id") for r in native_redock_results}
    count = sum(
        1 for target in (manifest.get("native_redock_targets") or [])
        if target["id"] not in seen_tids and target["id"] in prev_redock
    )
    panel = manifest.get("bclxl_cross_docking_panel") or {}
    for rec_tid in panel.get("receptor_target_ids") or []:
        cur_cids = {r.get("compound_id") for r in (cross_docking.get(rec_tid) or [])}
        count += sum(
            1 for comp in (panel.get("compounds") or [])
            if comp["compound_id"] not in cur_cids and (rec_tid, comp["compound_id"]) in prev_cross
        )
    return count


def _build_checkpoint_doc(
    *,
    manifest: dict[str, Any],
    manifest_sha: str,
    docking_params: dict[str, Any],
    runtime_observed: dict[str, Any],
    native_redock_results: list[dict[str, Any]],
    cross_docking: dict[str, list[dict[str, Any]]],
    prev_redock: dict[str, dict[str, Any]],
    prev_cross: dict[tuple[str, str], dict[str, Any]],
    elapsed_seconds: float,
) -> dict[str, Any]:
    """Merge current progress with unvisited verified prior records so checkpoints never wipe Stage B."""
    seen_tids = {r.get("id") for r in native_redock_results}
    merged_redock = list(native_redock_results)
    for target in manifest.get("native_redock_targets") or []:
        tid = target["id"]
        if tid not in seen_tids and tid in prev_redock:
            merged_redock.append(prev_redock[tid])

    panel = manifest.get("bclxl_cross_docking_panel") or {}
    merged_cross: dict[str, list[dict[str, Any]]] = {}
    for rec_tid in panel.get("receptor_target_ids") or []:
        cur_rows = list(cross_docking.get(rec_tid) or [])
        cur_cids = {r.get("compound_id") for r in cur_rows}
        for comp in panel.get("compounds") or []:
            cid = comp["compound_id"]
            if cid not in cur_cids and (rec_tid, cid) in prev_cross:
                cur_rows.append(prev_cross[(rec_tid, cid)])
        if cur_rows or rec_tid in cross_docking:
            merged_cross[rec_tid] = cur_rows

    return {
        "schema_version": 1,
        "study_id": manifest["study_id"],
        "stage": "docking_vina_gnina",
        "completed_utc": utc_now(),
        "elapsed_seconds": elapsed_seconds,
        "wave2_manifest_sha256": manifest_sha,
        "epistemic_boundaries": manifest["epistemic_boundaries"],
        "runtime_observed": runtime_observed,
        "docking_params": docking_params,
        "native_redock": merged_redock,
        "bclxl_cross_docking": merged_cross,
    }


def _status_tally(redock_rows: list[dict[str, Any]], cross_map: dict[str, list[dict[str, Any]]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    all_rows = list(redock_rows) + [row for rows in cross_map.values() for row in rows]
    for row in all_rows:
        st = str(row.get("status") or "unknown")
        counts[st] = counts.get(st, 0) + 1
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Colab Wave 2 Vina + GNINA CNN docking runner")
    parser.add_argument("--manifest", default="/content/wave2_manifest.json", help="Path to wave2_manifest.json")
    parser.add_argument("--pdb-refs-tar", default="/content/pdb_refs.tar.gz", help="Path to pinned Wave 1 pdb_refs.tar.gz")
    parser.add_argument("--work-dir", default="/content/wave2_docking_work", help="Working directory for intermediate & bundle files")
    parser.add_argument("--summary-out", default="/content/wave2_docking_summary.json", help="Output JSON summary path")
    parser.add_argument("--bundle-out", default="/content/wave2_docking_results.tar.gz", help="Output results tarball path")
    parser.add_argument("--force-fallback-gnina", action="store_true", help="Force fallback GNINA v1.3.2 binary regardless of CUDA driver")
    parser.add_argument("--no-gpu", action="store_true", help="Run GNINA Vina + CNN rescoring on CPU (--no_gpu)")
    parser.add_argument("--cpu", type=int, default=None, help="Explicit positive CPU thread count passed to gnina --cpu")
    parser.add_argument("--resume", action="store_true", help="Reuse SHA-256-verified completed poses from --summary-out")
    parser.add_argument(
        "--recover-existing-sdfs",
        action="store_true",
        help="Emergency recovery: reuse formula-verified scored SDFs in work-dir/bundle without SHA-256 provenance checks (prefer --resume when --summary-out exists)",
    )
    parser.add_argument("--per-ligand-timeout", type=int, default=None, help="Positive per-ligand GNINA timeout seconds (default 900 CPU / 300 GPU)")
    parser.add_argument("--max-wall-seconds", type=int, default=None, help="Positive total wall-clock budget seconds (default from manifest)")
    args = parser.parse_args(argv)

    start_mono = time.monotonic()
    manifest_path = Path(args.manifest).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _validate_manifest_basics(manifest)
    manifest_sha = sha256_file(manifest_path)

    docking_params = dict(manifest.get("docking_params") or {})
    if args.max_wall_seconds is not None:
        if args.max_wall_seconds <= 0:
            raise ValueError("--max-wall-seconds must be a positive integer")
        max_wall = int(args.max_wall_seconds)
    else:
        max_wall = int(docking_params.get("max_wall_seconds", 2400))
    if args.per_ligand_timeout is not None:
        if args.per_ligand_timeout <= 0:
            raise ValueError("--per-ligand-timeout must be a positive integer")
        per_lig_timeout = int(args.per_ligand_timeout)
    else:
        per_lig_timeout = 900 if args.no_gpu else 300
    if args.cpu is not None and args.cpu <= 0:
        raise ValueError("--cpu must be a positive integer")

    work_dir = Path(args.work_dir).resolve()
    refs_dir = work_dir / "pdb_refs"
    bundle_dir = work_dir / "bundle"
    receptors_dir = bundle_dir / "receptors"
    native_dir = bundle_dir / "native_ligands"
    inputs_dir = work_dir / "ligand_inputs_3d"
    redock_dir = bundle_dir / "native_redock_poses"
    cross_dir = bundle_dir / "cross_dock_poses"
    for d in (refs_dir, receptors_dir, native_dir, inputs_dir, redock_dir, cross_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Validate local inputs BEFORE pip installs or 2 GB GNINA download
    verified_cifs = _extract_and_verify_pdb_refs(Path(args.pdb_refs_tar).resolve(), refs_dir, manifest["native_redock_targets"])
    log(f"Verified {len(verified_cifs)} experimental PDB references from {args.pdb_refs_tar}")

    summary_path = Path(args.summary_out)
    if summary_path.is_symlink():
        raise ValueError(f"Refusing symlinked --summary-out path: {summary_path}")
    summary_path = summary_path.resolve()
    prev_redock: dict[str, dict[str, Any]] = {}
    prev_cross: dict[tuple[str, str], dict[str, Any]] = {}
    prev_elapsed = 0.0
    if args.resume:
        prev_redock, prev_cross, prev_elapsed = _load_resumable_records(summary_path, bundle_dir, manifest_sha)
        if prev_redock or prev_cross:
            log(f"Resume mode: verified {len(prev_redock)} Stage A + {len(prev_cross)} Stage B prior records")

    gpu_info = _detect_gpu_driver()
    py_versions = _ensure_python_deps()
    gnina_spec = _select_gnina_spec(manifest, gpu_info.get("driver_major"), force_fallback=args.force_fallback_gnina)
    dl_budget = max(0.0, min(float(GNINA_DOWNLOAD_MAX_SECONDS), max_wall - (time.monotonic() - start_mono)))
    gnina_bin, gnina_sha = _ensure_gnina_binary(gnina_spec, work_dir / "bin", max_total_seconds=dl_budget)
    gnina_env = _build_gnina_env(gnina_bin)
    gnina_ver_out = subprocess.run([str(gnina_bin), "--version"], env=gnina_env, capture_output=True, text=True, timeout=30, check=False)
    if gnina_ver_out.returncode != 0:
        raise RuntimeError(f"GNINA binary failed --version (rc={gnina_ver_out.returncode}): {(gnina_ver_out.stderr or gnina_ver_out.stdout).strip()[:300]}")
    gnina_cli_version = (gnina_ver_out.stdout or gnina_ver_out.stderr or "").strip()[:200]

    prepared_receptors: dict[str, dict[str, Any]] = {}
    native_redock_results: list[dict[str, Any]] = []
    cross_docking: dict[str, list[dict[str, Any]]] = {}
    rmsd_thresh = float(docking_params.get("redock_rmsd_threshold_angstrom", 2.0))
    reused_count = 0

    def _checkpoint() -> dict[str, Any]:
        run_elapsed = round(time.monotonic() - start_mono, 2)
        unvisited = _count_unvisited_prior_docking(
            manifest, native_redock_results, cross_docking, prev_redock, prev_cross
        )
        effective_reused = reused_count + unvisited
        total_elapsed = round(prev_elapsed + run_elapsed, 2) if (prev_elapsed and effective_reused > 0) else run_elapsed
        runtime_obs = {
            **gpu_info,
            **py_versions,
            "gnina_version_spec": gnina_spec["version"],
            "gnina_binary_name": gnina_spec["filename"],
            "gnina_binary_sha256": gnina_sha,
            "gnina_device": "cpu" if args.no_gpu else "cuda",
            "cpu_count": os.cpu_count(),
            "per_ligand_timeout_seconds": per_lig_timeout,
            "resumed_from_previous_run": bool(effective_reused > 0),
            "reused_record_count": effective_reused,
            "gnina_cli_version": gnina_cli_version,
        }
        doc = _build_checkpoint_doc(
            manifest=manifest,
            manifest_sha=manifest_sha,
            docking_params=docking_params,
            runtime_observed=runtime_obs,
            native_redock_results=native_redock_results,
            cross_docking=cross_docking,
            prev_redock=prev_redock,
            prev_cross=prev_cross,
            elapsed_seconds=total_elapsed,
        )
        _write_text_atomic(summary_path, json.dumps(doc, indent=2, ensure_ascii=True, allow_nan=False) + "\n")
        return doc

    # Stage A: Prepare receptors + native ligands and run native co-crystal redocking
    for target in manifest["native_redock_targets"]:
        tid = target["id"]
        rec_pdb = receptors_dir / f"{tid}_receptor.pdb"
        nat_sdf = native_dir / f"{tid}_native.sdf"
        if tid in prev_redock:
            prev_row = prev_redock[tid]
            verified_rec = _resolve_strict_no_symlink(bundle_dir, prev_row.get("receptor_pdb_rel"))
            verified_nat = _resolve_strict_no_symlink(bundle_dir, prev_row.get("native_sdf_rel"))
            if verified_rec is not None and verified_nat is not None:
                prepared_receptors[tid] = {
                    **(prev_row.get("preparation") or {}),
                    "receptor_pdb_path": verified_rec,
                    "native_sdf_path": verified_nat,
                }
                native_redock_results.append(prev_row)
                reused_count += 1
                log(f"[Stage A] Reusing verified native redock for {tid}")
                continue
        remaining_wall = max_wall - (time.monotonic() - start_mono)
        if remaining_wall <= 1.0:
            log(f"[Stage A] Skipping {tid}: wall-clock budget ({max_wall}s) reached")
            native_redock_results.append({"id": tid, "status": "skipped_wall_budget"})
            _checkpoint()
            continue
        prep = _prepare_receptor_and_native_ligand(
            verified_cifs[tid],
            target["receptor_chain"],
            target["ligand_ccd"],
            target["ligand_smiles"],
            rec_pdb,
            nat_sdf,
        )
        prepared_receptors[tid] = {
            **prep,
            "receptor_pdb_path": rec_pdb,
            "native_sdf_path": nat_sdf,
        }
        lig_in_sdf = inputs_dir / f"{tid}_{target['compound_id']}_in.sdf"
        lig_meta = _smiles_to_3d_sdf(target["ligand_smiles"], target["compound_id"], lig_in_sdf, seed=int(docking_params.get("seed", 42)))
        out_pose_sdf = redock_dir / f"{tid}_redock.sdf"
        recovered = (
            _summarize_gnina_sdf(out_pose_sdf, expected_smiles=target["ligand_smiles"])
            if args.recover_existing_sdfs
            else None
        )
        if recovered is not None:
            dock_res = recovered
            reused_count += 1
            log(f"[Stage A] WARNING: Recovered formula-checked scored native redock SDF for {tid} (unverified provenance)")
        else:
            remaining_after_prep = max_wall - (time.monotonic() - start_mono)
            if remaining_after_prep <= 1.0:
                log(f"[Stage A] Skipping {tid} docking after prep: wall-clock budget ({max_wall}s) reached")
                dock_res = {"status": "skipped_wall_budget"}
            else:
                eff_timeout = max(1, min(per_lig_timeout, int(remaining_after_prep)))
                log(f"[Stage A] Native redocking {tid} ({target['pdb_id']} / {target['ligand_ccd']})")
                dock_res = _run_gnina_dock(
                    gnina_bin, rec_pdb, nat_sdf, lig_in_sdf, out_pose_sdf, docking_params,
                    timeout_seconds=eff_timeout, env=gnina_env, no_gpu=args.no_gpu, cpu_threads=args.cpu,
                )
        if dock_res["status"] == "ok":
            rmsd_cnn, rmsd_cnn_status = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=dock_res["top_pose_index"])
            rmsd_vina, rmsd_vina_status = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=dock_res["vina_best_mode_index"])
            best_any = None
            for m in dock_res["modes"]:
                r_i, _ = _compute_pose_rmsd(out_pose_sdf, nat_sdf, mode_index=int(m["mode_index"]))
                if r_i is not None and (best_any is None or r_i < best_any):
                    best_any = r_i
            dock_res.update({
                "pose_sdf_rel": f"native_redock_poses/{out_pose_sdf.name}",
                "native_sdf_rel": f"native_ligands/{nat_sdf.name}",
                "receptor_pdb_rel": f"receptors/{rec_pdb.name}",
                "rmsd_top_cnn_angstrom": rmsd_cnn,
                "rmsd_top_cnn_status": rmsd_cnn_status,
                "rmsd_top_vina_angstrom": rmsd_vina,
                "rmsd_top_vina_status": rmsd_vina_status,
                "rmsd_best_of_modes_angstrom": best_any,
                "within_2a_top_cnn": bool(rmsd_cnn is not None and rmsd_cnn <= rmsd_thresh),
                "within_2a_top_vina": bool(rmsd_vina is not None and rmsd_vina <= rmsd_thresh),
            })
            log(
                f"[Stage A] Done {tid}: vina={dock_res.get('vina_affinity_kcal_mol')} "
                f"cnn={dock_res.get('cnn_score')} rmsd_cnn={rmsd_cnn}A rmsd_vina={rmsd_vina}A"
            )
        else:
            log(f"[Stage A] {dock_res.get('status')} {tid}: {dock_res.get('error')}")
        native_redock_results.append({
            "id": tid,
            "pdb_id": target["pdb_id"],
            "target_family": target["target_family"],
            "ligand_ccd": target["ligand_ccd"],
            "compound_id": target["compound_id"],
            "reference_sha256": target["reference_sha256"],
            "preparation": prep,
            "descriptors": lig_meta["descriptors"],
            **dock_res,
        })
        _checkpoint()

    # Stage B: Control-aware 12-compound BCL-xL cross-docking (lazy 3D embedding per compound)
    panel = manifest["bclxl_cross_docking_panel"]
    panel_inputs: dict[str, dict[str, Any]] = {}

    def _get_panel_input(comp: dict[str, Any]) -> dict[str, Any]:
        cid = comp["compound_id"]
        if cid not in panel_inputs:
            in_sdf = inputs_dir / f"panel_{cid}_in.sdf"
            meta = _smiles_to_3d_sdf(comp["smiles"], cid, in_sdf, seed=int(docking_params.get("seed", 42)))
            panel_inputs[cid] = {**meta, "sdf_path": in_sdf}
        return panel_inputs[cid]

    for rec_tid in panel["receptor_target_ids"]:
        rec_info = prepared_receptors.get(rec_tid)
        rows: list[dict[str, Any]] = []
        cross_docking[rec_tid] = rows
        if rec_info is None:
            log(f"[Stage B] Receptor {rec_tid} was not prepared in Stage A (likely wall budget); skipping cross-docking")
            for comp in panel["compounds"]:
                cid = comp["compound_id"]
                if (rec_tid, cid) in prev_cross:
                    rows.append(prev_cross[(rec_tid, cid)])
                    reused_count += 1
                else:
                    rows.append({
                        "compound_id": cid,
                        "role": comp["role"],
                        "status": "skipped_wall_budget",
                        "error": f"Receptor {rec_tid} unavailable from Stage A",
                    })
            _checkpoint()
            continue

        for comp in panel["compounds"]:
            cid = comp["compound_id"]
            if (rec_tid, cid) in prev_cross:
                rows.append(prev_cross[(rec_tid, cid)])
                reused_count += 1
                log(f"[Stage B] Reusing verified cross-dock for {cid} into {rec_tid}")
                continue
            remaining_wall = max_wall - (time.monotonic() - start_mono)
            if remaining_wall <= 1.0:
                log(f"[Stage B] Skipping {rec_tid}/{cid}: wall-clock budget ({max_wall}s) reached")
                rows.append({"compound_id": cid, "role": comp["role"], "status": "skipped_wall_budget"})
                _checkpoint()
                continue
            out_sdf = cross_dir / f"{rec_tid}__{cid}.sdf"
            p_in = _get_panel_input(comp)
            recovered = (
                _summarize_gnina_sdf(out_sdf, expected_smiles=comp["smiles"])
                if args.recover_existing_sdfs
                else None
            )
            if recovered is not None:
                dock_res = recovered
                reused_count += 1
                log(f"[Stage B] WARNING: Recovered formula-checked scored cross-dock SDF for {cid} into {rec_tid}")
            else:
                remaining_after_embed = max_wall - (time.monotonic() - start_mono)
                if remaining_after_embed <= 1.0:
                    log(f"[Stage B] Skipping {rec_tid}/{cid} after 3D embed: wall-clock budget ({max_wall}s) reached")
                    dock_res = {"status": "skipped_wall_budget"}
                else:
                    eff_timeout = max(1, min(per_lig_timeout, int(remaining_after_embed)))
                    log(f"[Stage B] Cross-docking {cid} ({comp['role']}) into {rec_tid}")
                    dock_res = _run_gnina_dock(
                        gnina_bin,
                        rec_info["receptor_pdb_path"],
                        rec_info["native_sdf_path"],
                        p_in["sdf_path"],
                        out_sdf,
                        docking_params,
                        timeout_seconds=eff_timeout,
                        env=gnina_env,
                        no_gpu=args.no_gpu,
                        cpu_threads=args.cpu,
                    )
            if dock_res["status"] == "ok":
                dock_res["pose_sdf_rel"] = f"cross_dock_poses/{out_sdf.name}"
                dock_res["receptor_pdb_rel"] = f"receptors/{rec_info['receptor_pdb_path'].name}"
                el_val = dock_res.get("elapsed_seconds")
                el_str = f"{el_val}s" if el_val is not None else "recovered"
                log(
                    f"[Stage B] Done {rec_tid}/{cid}: vina={dock_res.get('vina_affinity_kcal_mol')} "
                    f"cnn_score={dock_res.get('cnn_score')} cnn_aff={dock_res.get('cnn_affinity')} "
                    f"elapsed={el_str}"
                )
            else:
                log(f"[Stage B] {dock_res.get('status')} {rec_tid}/{cid}: {dock_res.get('error')}")
            rows.append({
                "compound_id": cid,
                "role": comp["role"],
                "pubchem_cid": comp["pubchem_cid"],
                "assay_id": comp["assay_id"],
                "label_source": comp["label_source"],
                "descriptors": p_in["descriptors"],
                **dock_res,
            })
            _checkpoint()

    final_doc = _checkpoint()
    bundle_out = Path(args.bundle_out)
    if bundle_out.is_symlink():
        raise ValueError(f"Refusing symlinked --bundle-out path: {bundle_out}")
    bundle_sha = _pack_results_bundle(
        bundle_dir,
        summary_path,
        bundle_out.resolve(),
        study_id=manifest["study_id"],
        epistemic_boundaries=manifest["epistemic_boundaries"],
    )
    tally = _status_tally(final_doc["native_redock"], final_doc["bclxl_cross_docking"])
    print(
        "__COLAB_RUNTIME_OBSERVED__=" + json.dumps(final_doc["runtime_observed"], sort_keys=True, allow_nan=False),
        flush=True,
    )
    log(
        f"Finished docking run: tally={tally} Summary={summary_path} "
        f"Bundle={args.bundle_out} (sha256={bundle_sha[:16]}...)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
