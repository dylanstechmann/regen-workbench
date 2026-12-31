# Colab GPU Wave 3: Control-Complete TalkFold Conformational Steering Study Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Execute and verify a control-complete TalkFold conformational steering benchmark across all 3 non-oncology starter targets (`TadA-8e`, `BCL-xL`, `CCR5` × `forward`, `noop`, `reverse` = 9 runs), packaged into Biopython-scored ResearchDesk bundles and summarized in a compact, offline-verifiable tracked study under `studies/colab-wave3-talkfold-steering-2026-12-31/`.

**Architecture:** Fix two recon-discovered starter-spec metadata fields (`ccr5` `reference_chain: "C"`, `bclxl` `min_coverage: 0.55`), build a pure-stdlib study harness (`build_wave3_scorecard.py` + `wave3_manifest.json` + deterministic Cβ-anchored `clause_v1` `clauses/*.json`) tested offline via TDD, run 3 split-stage `--stage cache --use-msa-server` + 9 `--stage steer` jobs on one reused Colab MCP GPU VM (leaving `tools/regen_talkfold.py`, `tools/talkfold_colab_runner.py`, and `tools/structure_compare.py` untouched), package all 9 bundles locally using an ephemeral `uv` Biopython venv so `structure_compare_status == "computed"`, and ship via `/review-team`, green CI, checkpoint tag, and stacked PR #14.

**Tech Stack:** Pure Python standard library (`python3` 3.11/3.12, `unittest`) for all committed repo scripts/tests; Google Colab MCP (`colab_new`, `colab_upload`, `colab_exec`, `colab_job_status`, `colab_download`, `colab_stop`, `colab_usage`, `colab_sessions`) running `tools/talkfold_colab_runner.py` (`boltz==2.2.1` + `holymollyhao/talkfold` @ `e525e82c9171bc3074fc146f23dfa71fdc26f0be`); ephemeral `/tmp/rw-wave3-bio-venv` (`uv` + `biopython` + `numpy`) deleted after local packaging; headless Chromium visual audit.

**Spec:** [`docs/superpowers/specs/2026-12-31-colab-wave3-talkfold-steering-design.md`](../specs/2026-12-31-colab-wave3-talkfold-steering-design.md)

## Global Constraints

- **Branch & isolation:** Work strictly on `wave/colab-wave3-talkfold-2026-12-31` (stacked on `feat/talkfold-research-desk-2026-12-31` @ `9b5af31`). Never modify `origin/main` (`0b2a43a`), PRs #10–#13, `tools/regen_talkfold.py`, `tools/talkfold_colab_runner.py`, `tools/structure_compare.py`, `tools/regen_mcp.py`, `studies/virtual-cell-tool-ecosystem-2026-12-02/catalog_snapshot.json`, `studies/colab-wave1-*`, `studies/colab-wave2-*`, `examples/settlement-006/`, `examples/settlement-007/`, or untracked `COLAB_COMPUTE_SUGGESTIONS.md`.
- **Epistemic & framing boundary:** Personal hobby and learning project; AI-assisted agent-run analyses explicitly distinguished from owner-reviewed/wet-lab work. Every manifest, scorecard, and doc stamps `evidence_tier_ceiling = "in_silico_or_synthetic_only"`, `confirmatory_claim_allowed = false`, `clinical_or_cosmetic_intervention_authorized = false`, `scientific_review = "not_established_by_this_tool"`.
- **Upstream license (`LicenseRef-MITNC-1.0`):** Zero vendored `holymollyhao/talkfold` source/prompts/benchmarks; `claude`/`anthropic` forbidden everywhere; zero LLM API keys uploaded to Colab (`--stage agent` never run on Colab).
- **Compute & storage guardrails:** Hard `15.0 CU` ceiling; single active GPU session (`L4` 3-min try → `T4 high_mem` fallback; CCR5-only `G4`/`A100` escalation only on T4 OOM, else honest non-fatal `oom_on_t4`); `colab_sessions` empty (`0` VMs) on exit; raw `.cif`/`.npz`/`.tar.gz`/PDBs/bundles strictly under gitignored `data/` (`git diff --cached --name-only -- data/` empty); zero host filesystem paths (`/workspace`, `/home`, `/Users`, `C:\`) or secrets in committed files.
- **No post-hoc clause retuning:** All target pairs, `free_residues` masks, Cβ Gaussian `log_w` formula (`σ = 1.2 Å`, 64 bins `2.0–22.0 Å`, shifted `max == 0.0`), and falsification thresholds are frozen in `wave3_manifest.json` before GPU execution. Failed controls are reported honestly.
- **No auto-merge:** Open stacked PR #14 ready for review targeting `feat/talkfold-research-desk-2026-12-31`; never merge without explicit owner confirmation.

## Review Focus

1. **Incomplete or mutated experimental PDB references (`4MBS` Rubredoxin splice missing `224..226` & mutated `163`/`233`, `4QNQ` missing α1–α2 loop):** `parse_mmcif_ca_cb` and `core_aligned_local_rmsd` must intersect strictly by shared `auth_seq_id` mapped via `spec_offset` and fail closed (`ValueError`) if fewer than 3 conserved-core or local Cα atoms match, rather than misaligning by sequential array index. → *Pinned in Task 3.*
2. **Improper reflection (`det(R) = -1`) or degenerate/collinear coordinates in pure-stdlib 3×3 Kabsch superposition:** `kabsch_superpose` must enforce proper rotation (`det(R) == +1`, flipping the sign of the smallest-singular-value column when `det < 0`), clamp numerical `max(0.0, ...)` before `math.sqrt`, and raise `ValueError` on non-finite or `< 3` coordinates. → *Pinned in Task 3.*
3. **Boltz-2 Cβ distogram overflow or core-mask overlap in deterministic clause generation:** `generate_gaussian_log_w` and `build_clause_document` must validate `target_cb` inside `[2.5, 21.5] Å` (strictly below the `>= 22.0 Å` bin-63 overflow), emit exactly 64 finite floats in `[-50.0, 0.0]` with `max(log_w) == 0.0`, reject non-empty `free_residues` overlapping conserved core indices, and enforce identical `free_residues` between `forward` and `reverse`. → *Pinned in Task 2.*
4. **Partial GPU failure (`oom_on_t4` on 352-aa CCR5) and ceiling effects (`baseline_already_near_target` on BCL-xL/CCR5):** `build_scorecard` must support an explicit non-fatal `oom_on_t4` outcome without fabricating metrics, and must classify `|d_cb_base - d_cb_forward| <= threshold` as `"baseline_already_near_target"` (`inconclusive_ceiling_effect`) while still computing `bidirectional_separation` and `core_preservation`. → *Pinned in Task 3.*
5. **Tampered bundles, symlinks, CU ceiling overflow, or unstopped Colab sessions:** `build_scorecard` and `verify_scorecard` must fail closed (`exit 2`) if any bundle fails `regen_talkfold.verify_talkfold_bundle()`, if any input path is a symlink or contains host paths/secrets, if `cu_delta > 15.0`, or if `sessions_clear_after is not True`. → *Pinned in Task 3.*

---

## File Structure

- Modify `examples/talkfold/ccr5-active-gpcr-steering.json` — set `evaluation.reference_chain` to `"C"`.
- Modify `examples/talkfold/bclxl-bh3-pocket-steering.json` — set `evaluation.min_coverage` to `0.55`.
- Create `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json` — prespecified targets, PDB anchors/chains/offsets, `free_residues` masks, core/local spans, falsification thresholds, CU ceiling (`15.0`), epistemic stamps.
- Create `studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py` — pure-stdlib CLI (`--check-manifest`, `generate-clauses`, `build`, `verify`) containing manifest validator, deterministic Gaussian Cβ `clause_v1` generator, mmCIF Cα/Cβ parser, proper-rotation 3×3 Kabsch superposition, and fail-closed scorecard builder/verifier.
- Create `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/{tada8e,bclxl,ccr5}_{forward,noop,reverse}.json` — 9 deterministic host-authored `clause_v1` files (7 static pre-GPU + 2 TadA-8e baseline-anchored generated immediately after cached `b0_sample_0.cif`).
- Create `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json` — verified compact study summary generated from the 9 packaged bundles.
- Create `studies/colab-wave3-talkfold-steering-2026-12-31/README.md` — methods, results tables, honest caveats/failures, and reproduction commands.
- Create `tests/test_colab_wave3_study.py` — offline pure-stdlib unit & contract tests (clean-checkout safe without `data/structures/talkfold/`).
- Modify `docs/COMPUTE_PROVIDERS.md` — concise Wave 3 TalkFold benchmark entry alongside Waves 1 & 2.

---

### Task 1: Starter Spec Fixes & Wave 3 Prespecified Manifest

**Files:**
- Modify: `examples/talkfold/ccr5-active-gpcr-steering.json`
- Modify: `examples/talkfold/bclxl-bh3-pocket-steering.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py` (manifest loader & `--check-manifest` CLI slice)
- Test: `tests/test_colab_wave3_study.py`

**Interfaces:**
- Consumes: `tools/regen_talkfold.py::load_and_validate_spec`, `tools/regen_vc_common.py::check_no_host_paths_recursive`, `tools/regen_vc_common.py::EVIDENCE_TIER`.
- Produces:
  - `MANIFEST_SCHEMA = "colab-wave3-talkfold-manifest/1"`
  - `load_and_validate_manifest(manifest_path: Path, *, repo_root: Path = REPO_ROOT) -> dict[str, Any]`
  - CLI: `python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py --check-manifest` (exit `0` on valid, `2` on invalid)

- [ ] **Step 1: Write failing manifest & starter-spec tests in `tests/test_colab_wave3_study.py`**

Create `tests/test_colab_wave3_study.py` asserting:
- `examples/talkfold/ccr5-active-gpcr-steering.json` passes `rtf.load_and_validate_spec` with `evaluation["reference_chain"] == "C"` and `reference_pdb_id == "7O7F"`.
- `examples/talkfold/bclxl-bh3-pocket-steering.json` passes `rtf.load_and_validate_spec` with `evaluation["min_coverage"] == 0.55` and `reference_pdb_id == "4QNQ"`.
- `load_and_validate_manifest(MANIFEST_PATH)` succeeds with `schema_version == "colab-wave3-talkfold-manifest/1"`, `cu_ceiling == 15.0`, `upstream_talkfold_ref == "e525e82c9171bc3074fc146f23dfa71fdc26f0be"`, `license == "LicenseRef-MITNC-1.0"`, exact 3 targets (`tada8e`, `bclxl`, `ccr5`), every target's `free_residues` strictly disjoint from its `conserved_core_tokens`, and all `epistemic_boundaries` locked (`in_silico_or_synthetic_only`, `confirmatory_claim_allowed is False`, `clinical_or_cosmetic_intervention_authorized is False`, `scientific_review == "not_established_by_this_tool"`).
- `load_and_validate_manifest` rejects a mutated copy with `cu_ceiling > 15.0`, a `free_residues` token overlapping `conserved_core_tokens`, a host path, or `claude`/`anthropic` text.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py -v`
Expected: FAIL (`ModuleNotFoundError` / `FileNotFoundError` / assertion failures on `reference_chain == "A"` and `min_coverage == 0.75`).

- [ ] **Step 3: Apply starter-spec fixes and write `wave3_manifest.json` + manifest validator in `build_wave3_scorecard.py`**

- Edit `examples/talkfold/ccr5-active-gpcr-steering.json`: `"reference_chain": "C"`.
- Edit `examples/talkfold/bclxl-bh3-pocket-steering.json`: `"min_coverage": 0.55`.
- Write `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json` encoding exact values from Spec §4–§5:
  - `tada8e`: `spec_relpath = "examples/talkfold/base-editor-conformational-steering.json"`, `primary_pdb = {"pdb_id": "6VPC", "chain": "E"}`, `secondary_pdb = null`, `auth_to_spec_offset = -1`, pairs `[(108,141,"ASN","CYS",106,139,10.14), (106,144,"VAL","LEU",104,142,9.25), (107,140,"ARG","GLU",105,138,13.84)]`, `free_residues_ranges = [[102,126],[136,165]]`, `core_triad_auth = [57,87,90]`, `core_auth_ranges = [[5,102],[128,136]]`, `local_auth_ranges = [[103,127],[137,149]]`, `clause_mode = "baseline_relative_cb"`, `forward_delta_cb = +3.5`, `reverse_delta_cb = -2.5`, thresholds (`forward_min_delta_cb = 0.75`, `bidirectional_min_sep_cb = 1.5`, `core_triad_max_abs_delta_ca = 1.0`, `ceiling_near_target_cb = null`).
  - `bclxl`: `spec_relpath = "examples/talkfold/bclxl-bh3-pocket-steering.json"`, `primary_pdb = {"pdb_id": "4QNQ", "chain": "A"}`, `secondary_pdb = {"pdb_id": "1R2D", "chain": "A"}`, `auth_to_spec_offset = +7`, pairs `[(111,128,"GLN","ASN",117,134,15.96,10.83), (111,127,"GLN","VAL",117,133,14.72,10.18), (109,127,"THR","VAL",115,133,15.80,11.15), (108,129,"LEU","GLU",114,135,10.68,6.21)]`, `free_residues_ranges = [[106,145]]`, `core_auth_ranges = [[140,185]]`, `local_auth_ranges = [[104,136]]`, `clause_mode = "dual_state_cb"`, thresholds (`forward_min_delta_cb = 1.0`, `bidirectional_min_sep_cb = 1.5`, `core_max_rmsd_ca = 2.0`, `ceiling_near_target_cb = 1.5`).
  - `ccr5`: `spec_relpath = "examples/talkfold/ccr5-active-gpcr-steering.json"`, `primary_pdb = {"pdb_id": "7O7F", "chain": "C"}`, `secondary_pdb = {"pdb_id": "4MBS", "chain": "A"}`, `auth_to_spec_offset = 0`, pairs `[(129,230,"ALA","ARG",128,229,16.34,4.75), (130,231,"VAL","HIS",129,230,16.37,6.33), (130,228,"VAL","LYS",129,227,18.12,8.70), (126,231,"ARG","HIS",125,230,17.82,9.50)]`, `free_residues_ranges = [[124,139],[215,258]]`, `core_auth_ranges = [[33,56],[68,90],[103,124],[144,166],[197,216]]`, `local_auth_ranges = [[227,246]]`, `clause_mode = "dual_state_cb"`, thresholds (`forward_min_delta_cb = 2.0`, `bidirectional_min_sep_cb = 3.0`, `core_max_rmsd_ca = 2.5`, `ceiling_near_target_cb = 2.5`).
- Implement `load_and_validate_manifest(...)` and `--check-manifest` CLI entry in `studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py` (verifying every spec file via `rtf.load_and_validate_spec`, checking `free_residues` bounds & disjointness from conserved core tokens, checking zero host paths/secrets, and verifying `cu_ceiling <= 15.0`).

- [ ] **Step 4: Run tests to verify Task 1 passes**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py tests/test_talkfold.py -v && python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py --check-manifest`
Expected: PASS (`0` failures; `--check-manifest` prints `OK:` and exits `0`).

- [ ] **Step 5: Commit Task 1**

Run `scan_secrets.py --staged` and `claims_scan.py --repo regen-workbench --staged`, then commit:
`git add examples/talkfold/ccr5-active-gpcr-steering.json examples/talkfold/bclxl-bh3-pocket-steering.json studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py tests/test_colab_wave3_study.py && git commit -m "feat(colab-wave3): fix starter spec PDB anchors and add prespecified Wave 3 manifest"`

---

### Task 2: Deterministic Cβ `clause_v1` Generator & Static Dual-State Clauses

**Files:**
- Modify: `studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/bclxl_forward.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/bclxl_noop.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/bclxl_reverse.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/ccr5_forward.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/ccr5_noop.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/ccr5_reverse.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/tada8e_noop.json`
- Test: `tests/test_colab_wave3_study.py`

**Interfaces:**
- Consumes: `load_and_validate_manifest` from Task 1.
- Produces:
  - `BOLTZ2_BIN_CENTERS: tuple[float, ...]` (64 centers spanning `2.0..22.0 Å`, width `20.0 / 63` or exact Boltz-2 linspace `2.0 + i * (20.0 / 63.0)` verified against live smoke `edit.json`)
  - `generate_gaussian_log_w(target_cb: float, *, sigma: float = 1.2) -> list[float]`
  - `build_clause_document(target_cfg: dict[str, Any], condition: str, *, baseline_cb_by_pair: dict[tuple[int, int], float] | None = None) -> dict[str, Any]`
  - `validate_clause_document(doc: dict[str, Any], target_cfg: dict[str, Any], condition: str) -> None`
  - CLI: `build_wave3_scorecard.py generate-clauses (--static-only | --target ID --baseline-cif PATH) --out-dir DIR`

- [ ] **Step 1: Write failing clause-generator & Review Focus #3 tests in `tests/test_colab_wave3_study.py`**

Add tests asserting:
- `generate_gaussian_log_w(15.96)` returns 64 finite floats in `[-50.0, 0.0]` with `max(log_w) == 0.0`, peaking at the bin closest to `15.96 Å`.
- **Review Focus #3:** `generate_gaussian_log_w(22.5)` and `generate_gaussian_log_w(1.5)` and `generate_gaussian_log_w(float("nan"))` raise `ValueError` (strict `[2.5, 21.5] Å` non-overflow bounds).
- `build_clause_document(tcfg, "noop")` produces `{"clauses": [], "free_residues": []}`.
- `build_clause_document(tcfg, "forward")` and `build_clause_document(tcfg, "reverse")` share identical sorted `free_residues` strictly disjoint from `conserved_core_tokens`, with each clause matching `{"op": "pair", "anchor": int, "partners": [int], "log_w": [64 floats]}`.
- All 7 pre-committed static JSON files under `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/` exist, pass `validate_clause_document`, and contain zero host paths or secrets.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py -v`
Expected: FAIL (`AttributeError: module has no attribute 'generate_gaussian_log_w'`).

- [ ] **Step 3: Implement Cβ Gaussian `clause_v1` generator, validator, and generate the 7 static clause JSONs**

- Implement `BOLTZ2_BIN_CENTERS` (verify against `data/structures/talkfold/2026-12-31-tada8e-colab-mcp-smoke/edit.json` bin spacing), `generate_gaussian_log_w`, `build_clause_document`, `validate_clause_document`, and the `generate-clauses` CLI subcommand in `build_wave3_scorecard.py` (canonical LF JSON via `json.dumps(..., indent=2, sort_keys=True, allow_nan=False) + "\n"`).
- Run `python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py generate-clauses --static-only --out-dir studies/colab-wave3-talkfold-steering-2026-12-31/clauses` to emit the 7 static clause files (`bclxl_{forward,noop,reverse}`, `ccr5_{forward,noop,reverse}`, `tada8e_noop`).

- [ ] **Step 4: Run tests to verify Task 2 passes**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py -v`
Expected: PASS.

- [ ] **Step 5: Commit Task 2**

Run `scan_secrets.py --staged` and `claims_scan.py --repo regen-workbench --staged`, then commit:
`git add studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py studies/colab-wave3-talkfold-steering-2026-12-31/clauses/ tests/test_colab_wave3_study.py && git commit -m "feat(colab-wave3): add deterministic C-beta clause_v1 generator and static clauses"`

---

### Task 3: Pure-Stdlib mmCIF Parser, Proper-Rotation 3×3 Kabsch & Fail-Closed Scorecard Engine

**Files:**
- Modify: `studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py`
- Test: `tests/test_colab_wave3_study.py`

**Interfaces:**
- Consumes: `load_and_validate_manifest`, `validate_clause_document`, `tools/regen_talkfold.py::verify_talkfold_bundle`.
- Produces:
  - `SCORECARD_SCHEMA = "colab-wave3-talkfold-scorecard/1"`
  - `parse_mmcif_ca_cb(cif_path: Path, chain_id: str) -> tuple[dict[int, tuple[str, tuple[float, float, float]]], dict[int, tuple[str, tuple[float, float, float]]]]` (keyed by `auth_seq_id`, Gly Cβ falls back to Cα, refuses symlinks & `> 50 MiB`)
  - `kabsch_superpose(mobile: list[tuple[float, float, float]], reference: list[tuple[float, float, float]]) -> tuple[list[list[float]], tuple[float, float, float], tuple[float, float, float], float]` (returns `(R_3x3, mobile_centroid, ref_centroid, rmsd)` with strict `det(R) == +1`)
  - `core_aligned_local_rmsd(cand_ca: dict[int, ...], ref_ca: dict[int, ...], *, core_auth_ids: list[int], local_auth_ids: list[int], auth_to_spec_offset: int) -> dict[str, Any]`
  - `build_scorecard(manifest_path: Path, *, bundles_root: Path, pdb_refs_dir: Path, secondary_compare_dir: Path | None = None, oom_targets: dict[str, dict[str, Any]] | None = None, cu_audit_path: Path | None = None) -> dict[str, Any]`
  - `verify_scorecard(scorecard_path: Path, *, manifest_path: Path, bundles_root: Path | None = None) -> dict[str, Any]`
  - CLI: `build_wave3_scorecard.py build ...` and `build_wave3_scorecard.py verify ...`

- [ ] **Step 1: Write failing tests covering Kabsch, mmCIF parsing, scorecard assembly, and Review Focus #1, #2, #4, #5 in `tests/test_colab_wave3_study.py`**

Add tests asserting:
- **Review Focus #2 (Reflection & degenerate Kabsch):** Known 3D rotation + translation recovers `rmsd < 1e-9` and `det(R) == +1.0` (within `1e-9`); chiral mirror reflection `z -> -z` enforces `det(R) == +1.0` (yielding strictly positive RMSD, NOT `0.0`); `< 3` points or `NaN` raises `ValueError`.
- **Review Focus #1 (Incomplete/mutated PDB intersection):** `core_aligned_local_rmsd` on synthetic CIFs with missing `auth_seq_id` gaps and residue-name substitutions aligns strictly by shared `auth_seq_id` + `auth_to_spec_offset` and detects a pure `5.0 Å` rigid-body hinge shift of the local region (`local_rmsd ≈ 5.0 Å`, `core_rmsd ≈ 0.0 Å`); raises `ValueError` when `< 3` core Cαs match.
- **Synthetic end-to-end scorecard build + verify:** Packaging synthetic `forward`, `noop`, and `reverse` bundles via `rtf.package_talkfold_run` produces a scorecard passing `verify_scorecard` with `noop_invariance == "pass"`, `bidirectional_separation == "pass"`, and `core_preservation == "pass"`.
- **Review Focus #4 (Partial `oom_on_t4` & `baseline_already_near_target`):** `build_scorecard` with `oom_targets={"ccr5": {"status": "oom_on_t4", "gpu": "T4", "detail": "..."}}` records non-fatal `status: "oom_on_t4"` without fabricating metrics; a dual-state baseline within `<= 1.5 Å` of holo records `forward_steering: "baseline_already_near_target"` (`inconclusive_ceiling_effect`) while evaluating `bidirectional_separation` normally.
- **Review Focus #5 (Fail-closed tamper/symlink/CU/session checks):** Tampering one `.cif` in a bundle, symlinking an input PDB/bundle, passing `cu_delta = 15.01`, setting `sessions_clear_after = False`, or injecting a host path causes `build_scorecard`/`verify_scorecard` to fail closed (`ValueError` / CLI exit `2`).

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py -v`
Expected: FAIL (`AttributeError` for `kabsch_superpose` / `build_scorecard`).

- [ ] **Step 3: Implement `parse_mmcif_ca_cb`, pure-stdlib 3×3 Kabsch SVD/Jacobi, `core_aligned_local_rmsd`, `build_scorecard`, `verify_scorecard`, and CLI subcommands in `build_wave3_scorecard.py`**

Implementation details for pure-stdlib 3×3 Kabsch:
- Compute centered `3×3` covariance matrix `H = X^T Y`, symmetric `H^T H`, and 3×3 symmetric Jacobi eigendecomposition (exact to `< 1e-12` in `<= 50` sweeps) to obtain right singular vectors `V`, singular values `s_i = sqrt(max(0.0, eig_i))`, and left singular vectors `U` (completing orthonormal 3rd column via cross product when rank 2).
- Compute `R = V U^T`; if `det(R) < 0`, negate the 3rd column of `V` (smallest singular value) and recompute `R = V U^T` so `det(R) == +1` always holds.
- Verify every bundle via `rtf.verify_talkfold_bundle()`, reject symlinks on all file/dir inputs, enforce `vc.check_no_host_paths_recursive` and secret regex scan, verify `cu_delta <= 15.0` and `sessions_clear_after is True`, and stamp all epistemic boundaries.

- [ ] **Step 4: Run tests to verify Task 3 passes**

Run: `python3 -B -m unittest tests/test_colab_wave3_study.py tests/test_talkfold.py -v`
Expected: PASS (all Review Focus #1–#5 tests green on pure stdlib!).

- [ ] **Step 5: Commit Task 3**

Run `scan_secrets.py --staged` and `claims_scan.py --repo regen-workbench --staged`, then commit:
`git add studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py tests/test_colab_wave3_study.py && git commit -m "feat(colab-wave3): implement pure-stdlib Kabsch alignment and fail-closed scorecard engine"`

---

### Task 4: Experimental PDB Fetch & Live Split-Stage Colab MCP Execution (`<= 15.0 CU`)

**Files:**
- Modify: `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json` (pin fetched RCSB PDB SHA-256 digests)
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/tada8e_forward.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/clauses/tada8e_reverse.json`
- Gitignored runtime outputs under `data/structures/pdb-refs/` and `data/structures/talkfold_work/wave3-2026-12-31/`

**Interfaces:**
- Consumes: `tools/talkfold_colab_runner.py` (untouched), `examples/talkfold/*.json`, `build_wave3_scorecard.py generate-clauses`, Colab MCP (`colab_sessions`, `colab_usage`, `colab_new`, `colab_upload`, `colab_exec`, `colab_job_status`, `colab_download`, `colab_stop`).
- Produces:
  - 5 verified local experimental mmCIFs under `data/structures/pdb-refs/` (`6VPC.cif`, `4QNQ.cif`, `1R2D.cif`, `7O7F.cif`, `4MBS.cif`) with SHA-256s recorded in `wave3_manifest.json`.
  - 3 cache tarballs + 9 steer tarballs under `data/structures/talkfold_work/wave3-2026-12-31/`.
  - `data/structures/talkfold_work/wave3-2026-12-31/colab_cu_audit.json` (`start_balance_cu`, `end_balance_cu`, `cu_delta <= 15.0`, `gpu`, `session_name`, `elapsed_wall_seconds`, `sessions_clear_after: true`).

- [ ] **Step 1: Preflight Colab pool & fetch experimental PDB references (`0.00 CU`)**

- Call `colab_sessions` (must be `0` VMs) and `colab_usage` (record `start_balance_cu`).
- Fetch `6VPC`, `4QNQ`, `1R2D`, `7O7F`, `4MBS` from `https://files.rcsb.org/download/<ID>.cif` into gitignored `data/structures/pdb-refs/` (reusing existing verified `4QNQ` if identical) and record their byte sizes + SHA-256s in `wave3_manifest.json`.
- Validate all 3 starter specs offline with `python3 -B tools/regen.py talkfold validate examples/talkfold/<spec>.json`.

- [ ] **Step 2: Allocate single Colab GPU session (`L4` 3-min try → `T4 high_mem` fallback)**

- Call `colab_new(session="regen-w3-talkfold", gpu="L4", project="regen-workbench", owner="talkfold", vm_policy="dedicated")`; if HTTP 503/timeout, fall back to `colab_new(session="regen-w3-talkfold", gpu="T4", high_mem=True, project="regen-workbench", owner="talkfold", vm_policy="dedicated")`.
- Upload ONLY `tools/talkfold_colab_runner.py` and the 3 validated spec JSONs (`tada8e_spec.json`, `bclxl_spec.json`, `ccr5_spec.json`) via `colab_upload` (zero `.env`, zero LLM keys).

- [ ] **Step 3: Run Stage 1 (`--stage cache --use-msa-server`) for all 3 targets sequentially**

- Execute `talkfold_colab_runner.py --stage cache --use-msa-server --spec <spec> --out-dir tf_w3_<target>` via `colab_exec(background=True)` for `tada8e`, `bclxl`, then `ccr5` (monitoring each via `colab_job_status` and downloading `tf_w3_<target>/talkfold_cache_bundle.tar.gz` immediately after completion).
- Note: if `ccr5` OOMs on `T4` during cache or steer, stop the `T4` after finishing `tada8e` + `bclxl`, escalate **CCR5 only** to a short `G4`/`A100` session strictly within the remaining `15.0 CU` ceiling (or record `oom_on_t4` honestly if unavailable).

- [ ] **Step 4: Generate final `tada8e_{forward,reverse}.json` from cached `b0_sample_0.cif` & upload all 9 clauses**

- Extract `b0_sample_0.cif` locally from `tada8e`'s downloaded cache tarball and run:
  `python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py generate-clauses --target tada8e --baseline-cif <extracted_b0> --out-dir studies/colab-wave3-talkfold-steering-2026-12-31/clauses`
- Verify all 9 `clauses/*.json` files offline with `tests/test_colab_wave3_study.py` and upload them via `colab_upload`.

- [ ] **Step 5: Run Stage 2 (`--stage steer`) for all 9 runs sequentially, download every tarball, stop VM & audit CU**

- Run `--stage steer --spec <spec> --cache-tar tf_w3_<target>/talkfold_cache_bundle.tar.gz --edit-json <clause>.json --out-dir tf_w3_<target>_<cond>` for `{tada8e, bclxl, ccr5} × {forward, noop, reverse}` via `colab_exec(background=True)`, downloading each `talkfold_steer_bundle.tar.gz` right after completion.
- Immediately call `colab_stop(session="regen-w3-talkfold")` (and any CCR5 escalation session if used), then verify `colab_sessions` returns `0` VMs and `colab_usage` confirms `cu_delta <= 15.0 CU`.
- Write gitignored `data/structures/talkfold_work/wave3-2026-12-31/colab_cu_audit.json` (plus per-target/overall session audit fields).

- [ ] **Step 6: Commit final TadA-8e clauses and pinned PDB SHA-256s in `wave3_manifest.json`**

Verify `git status -s` shows zero files under `data/`, run `scan_secrets.py --staged` + `claims_scan.py --repo regen-workbench --staged`, and commit:
`git add studies/colab-wave3-talkfold-steering-2026-12-31/wave3_manifest.json studies/colab-wave3-talkfold-steering-2026-12-31/clauses/tada8e_forward.json studies/colab-wave3-talkfold-steering-2026-12-31/clauses/tada8e_reverse.json && git commit -m "chore(colab-wave3): freeze TadA-8e baseline-anchored clauses and PDB reference hashes"`

---

### Task 5: Ephemeral Biopython Packaging (9 ResearchDesk Bundles), Scorecard, Docs & Visual Audit

**Files:**
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json`
- Create: `studies/colab-wave3-talkfold-steering-2026-12-31/README.md`
- Modify: `docs/COMPUTE_PROVIDERS.md`
- Modify: `tests/test_colab_wave3_study.py` (add committed `wave3_scorecard.json` verification test that runs cleanly without gitignored `data/`)
- Gitignored outputs: 9 verified bundles at `data/structures/talkfold/2026-12-31-w3-{tada8e,bclxl,ccr5}-{forward,noop,reverse}`

**Interfaces:**
- Consumes: 9 downloaded steer tarballs, 5 fetched PDB mmCIFs, `colab_cu_audit.json`, `tools/regen_talkfold.py::package_talkfold_run`, `tools/structure_compare.py`, `build_wave3_scorecard.py build/verify`.
- Produces: 9 Biopython-scored ResearchDesk bundles (`structure_compare_status: "computed"`), committed `wave3_scorecard.json`, `README.md`, updated `docs/COMPUTE_PROVIDERS.md`, and refreshed headless Chromium Desk preview screenshots.

- [ ] **Step 1: Package all 9 steer tarballs with real Biopython via ephemeral `/tmp/rw-wave3-bio-venv`**

- Create `/tmp/rw-wave3-bio-venv` using `uv venv --python 3.11 /tmp/rw-wave3-bio-venv && uv pip install --python /tmp/rw-wave3-bio-venv/bin/python biopython numpy` (strictly in `/tmp`, deleted in `trap`).
- Run `/tmp/rw-wave3-bio-venv/bin/python -B tools/regen.py talkfold package <steer_tar> --spec <spec> --reference-pdb data/structures/pdb-refs/<PRIMARY>.cif --colab-cu-json data/structures/talkfold_work/wave3-2026-12-31/colab_cu_audit.json --out data/structures/talkfold/2026-12-31-w3-<target>-<cond>` for all 9 runs.
- Verify every packaged bundle has `verified: true`, `structure_compare_status: "computed"`, non-null `rmsd_vs_baseline_ca` & `rmsd_vs_reference_ca`, and `experimental_pdb_reference: "recorded"`.
- Run secondary-state `tools/structure_compare.py` (`1R2D` chain A for all 3 BCL-xL bundles + baseline; `4MBS` chain A for all 3 CCR5 bundles + baseline) into gitignored `data/structures/talkfold_work/wave3-2026-12-31/secondary_compare/` using `/tmp/rw-wave3-bio-venv/bin/python`, then delete `/tmp/rw-wave3-bio-venv`.

- [ ] **Step 2: Build & verify `wave3_scorecard.json` (pure stdlib)**

Run:
```bash
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py build \
  --bundles-root data/structures/talkfold \
  --pdb-refs-dir data/structures/pdb-refs \
  --secondary-compare-dir data/structures/talkfold_work/wave3-2026-12-31/secondary_compare \
  --cu-audit data/structures/talkfold_work/wave3-2026-12-31/colab_cu_audit.json \
  --out studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json
python3 -B studies/colab-wave3-talkfold-steering-2026-12-31/build_wave3_scorecard.py verify \
  studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json \
  --bundles-root data/structures/talkfold
```
Expected: exit `0`, all prespecified metrics & caveats recorded honestly, zero host paths or secrets.

- [ ] **Step 3: Write `studies/colab-wave3-talkfold-steering-2026-12-31/README.md`, update `docs/COMPUTE_PROVIDERS.md`, and add committed-scorecard offline test**

- Write `README.md` with personal hobby/learning & AI-assisted framing, exact executed GPU/CU/wall-time table, full quantitative tables (NO-OP invariance, Cβ/Cα forward vs reverse deltas, global & core-aligned dual-state PDB RMSDs, conserved-core preservation, ranking scores), and prominent honest caveats/failures.
- Add concise Wave 3 note in `docs/COMPUTE_PROVIDERS.md`.
- Add test in `tests/test_colab_wave3_study.py` verifying committed `wave3_scorecard.json` via `verify_scorecard(..., bundles_root=None)` (passing in clean checkouts without `data/`).

- [ ] **Step 4: Run headless Chromium ResearchDesk visual audit against the live 9 Biopython-scored bundles**

- Start a temporary loopback `regen_desk.py serve` pointing at `data/structures/talkfold/`, run headless Chromium across Desktop (`1280×900`) and Mobile (`360×820`) confirming non-null `CA RMSD vs baseline` and `CA RMSD vs PDB ref` columns, green `experimental_pdb_reference: recorded` & `reversed_or_noop_prompt: recorded` badges, `0px` horizontal overflow, and `0` console/HTTP errors; visually inspect the screenshots with `read_file`.

- [ ] **Step 5: Run clean-checkout tests, `secrets-guard`, `claims_scan`, and commit Task 5**

- Verify clean clone (`git clone --shared`) passes `test_colab_wave3_study.py`, `test_talkfold.py`, `test_regen_foundation_models.py`, `test_regen_virtual_cells.py`, `test_repo_hygiene.py`, Node DOM tests, and `build_wave3_scorecard.py --check-manifest` + `verify`.
- Run `scan_secrets.py --staged` and `claims_scan.py --repo regen-workbench --staged`, confirm `git diff --cached --name-only -- data/` is empty, and commit:
  `git add studies/colab-wave3-talkfold-steering-2026-12-31/wave3_scorecard.json studies/colab-wave3-talkfold-steering-2026-12-31/README.md docs/COMPUTE_PROVIDERS.md tests/test_colab_wave3_study.py && git commit -m "feat(colab-wave3): record Biopython-scored TalkFold steering study and verified scorecard"`

---

### Task 6: Targeted `/review-team` Audit, Live CI, Checkpoint Tag & Stacked PR #14

**Files:**
- Review & harden any accepted findings in Wave 3 files only
- Create: `/workspace/checkpoint-manifest-regen-workbench-colab-wave3-talkfold-2026-12-31.json`
- Update: `walkthrough.md` artifact

- [ ] **Step 1: Run targeted `/review-team` audit across Wave 3 branch diff**

Launch independent read-only reviewers (`Correctness`, `Security & Abuse`, `Performance & Reliability`, `Testing Strategy`, `Documentation & DX`) against `git diff 9b5af31`. Fix any genuine Critical/High/Medium findings, re-run full local + clean-checkout tests, `secrets-guard --staged`, and `claims_scan.py --staged`, and commit any hardening fixes.

- [ ] **Step 2: Push `wave/colab-wave3-talkfold-2026-12-31` and verify 8/8 GitHub Actions CI jobs green**

Run `git push -u origin wave/colab-wave3-talkfold-2026-12-31` and watch `gh run watch` until all 8 CI jobs pass (including `windows-latest` Python 3.11/3.12 and `rdkit` with real Biopython). Confirm `origin/main` remains `0b2a43a` and PR #13 remains `9b5af31`.

- [ ] **Step 3: Cut & push annotated checkpoint tag and manifest**

Run `/workspace/.agent-tools/checkpoint_portfolio.py --workspace /workspace --tag checkpoint/colab-wave3-talkfold-2026-12-31 --message "Checkpoint regen-workbench Colab Wave 3 TalkFold control-complete steering study and green CI" --expected-branch wave/colab-wave3-talkfold-2026-12-31 --push --manifest-out /workspace/checkpoint-manifest-regen-workbench-colab-wave3-talkfold-2026-12-31.json regen-workbench`. Verify `"all_origin_main_unchanged": true` and `"pushed": true`.

- [ ] **Step 4: Open stacked PR #14 (ready for review, never auto-merged) & update `walkthrough.md`**

Open PR #14 via `gh pr create --base feat/talkfold-research-desk-2026-12-31 --head wave/colab-wave3-talkfold-2026-12-31 --title ... --body-file ...` (personal hobby/learning & AI-assisted framing, exact CU & session teardown audit, honest results + caveats, 24/24 green check verification). Update `walkthrough.md` with Wave 3 results, CI links, checkpoint tag, screenshots, and PR #14 URL.
