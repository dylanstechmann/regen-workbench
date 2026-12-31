# Design Specification: TalkFold Integration for `regen-workbench` ResearchDesk (Approach 3 + Colab MCP)

- **Date:** 2026-12-31
- **Status:** Approved
- **Target Repository:** `regen-workbench` (branch `feat/talkfold-research-desk-2026-12-31` off `wave/colab-wave2-2026-12-29` @ `5d51296`; `origin/main` untouched at `0b2a43a`)
- **Upstream Reference:** TalkFold — *Steering Pretrained Co-folding Models with Frontier Language Models* ([arXiv:2612.45825](https://arxiv.org/abs/2612.45825), [github.com/holymollyhao/talkfold](https://github.com/holymollyhao/talkfold) @ `e525e82c9171bc3074fc146f23dfa71fdc26f0be`, license `MIT + NO CLAUDE License` / `LicenseRef-MITNC-1.0`)
- **Framing:** AI-assisted personal hobby and learning workbench. All TalkFold predictions and conformational steering outputs remain strictly `in_silico_or_synthetic_only` (`confirmatory_claim_allowed: false`, `clinical_or_cosmetic_intervention_authorized: false`, `scientific_review: "not_established_by_this_tool"`).

---

## 1. Intent & Scope

Integrate **TalkFold** into `regen-workbench` and its **ResearchDesk** UI for training-free, natural-language distogram steering of frozen co-folding models (Boltz-2 v2.2.1 primary backbone) across:
- **Drug development** (active/inactive receptor state switching and cryptic/ligand-accessible pocket exploration),
- **Anti-aging research** (senolytic and regenerative target complexes such as BCL-xL / BH3-family and tissue-repair signaling receptors), and
- **Preventative somatic genome repair** (base/prime DNA-editing and genome-maintenance protein conformations under `reprogramming` and `base-editing-evidence`, without adding a dedicated cancer/oncology ResearchDesk blueprint area).

---

## 2. Approaches Considered & Selected Design

Direct browser-button GPU/LLM execution inside ResearchDesk was rejected because the ResearchDesk container intentionally has no GPU, no `bubblewrap` orchestration, and strict read-only model execution rules (`remote_execution_via_desk_allowed: false`, `remote_execution_via_mcp_allowed: false`).

1. **Approach 1 — Read-only catalog + router + offline spec validator:** Smallest surface; adds TalkFold to `config/foundation-models.json` and `config/virtual-cell-adapters.json` with manual external execution and comparison.
2. **Approach 2 — Approach 1 + ResearchDesk receipt-checked run viewer:** Adds read-only SHA-256 bundle verification and unsteered-vs-steered viewing inside ResearchDesk without shipping an opt-in runner or Colab workflow.
3. **Approach 3 *(Selected)* — Approach 2 + Opt-in Local / Colab MCP GPU Runner:** Full end-to-end validated workflow combining read-only ResearchDesk catalog/router/viewer, pure-stdlib CLI (`tools/regen_talkfold.py` → `regen talkfold`), and a secret-safe Colab MCP GPU runner (`tools/talkfold_colab_runner.py`).

---

## 3. Hard Guardrails & Settled Technical Decisions

- **Upstream `LicenseRef-MITNC-1.0` compliance:** Never vendor or copy any `holymollyhao/talkfold` source code, prompts, or GPCR benchmark files/MSAs into `regen-workbench`. Explicitly reject `backend="claude"` and `api_provider="anthropic"` in schemas, CLI, Colab runner, and receipt verification; permit only non-Anthropic backends (`codex`, `agy`, or `api` with `openai` / `gemini` / `google-genai`). Enforce `license_review_required: true` everywhere.
- **Direct `Boltz2Runner` hooks for split Colab execution (Path A):** `tools/talkfold_colab_runner.py` calls `Boltz2Runner.dump_baseline()` (`--stage cache`) and `Boltz2Runner.steer_and_rollout()` (`--stage steer`) directly, guarded by TalkFold's `verify_edit_json()` and `regen-workbench`'s SHA-256 bundle verification. This enables stopping Colab VMs between `cache` and `steer` (avoiding upstream `pipeline.py`'s `st_mtime_ns` checkpoint-fingerprint lock), keeps LLM API keys completely off Colab, works with both **Colab MCP** and `tools/colab_dispatch.py`, and supports both bare-metal `bwrap` `--stage agent` runs and locally drafted/reviewed `edit.json` handoffs when container user namespaces are restricted.
- **Boltz-2 v2.2.1 Colab scope & checkpoint verification:** `tools/talkfold_colab_runner.py` supports `boltz2` (verifying `boltz2_conf.ckpt` byte size `2,286,561,469` and SHA-256 `090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1` before loading weights, plus safe tar extraction for CCD `mols/`), failing closed on other backbones (`of3`, `mol1`, `protenix`, `esmfold2`, which remain permitted in `talkfold-steering-request/1` for `regen talkfold run-local`).
- **Opt-in MSA server policy:** `talkfold-steering-request/1` includes `use_msa_server` (boolean, default `false`). When `false` and no `msa_relpath` is supplied, Colab runs strictly single-sequence (`msa: empty`, zero `api.colabfold.com` egress). When enabled (`true` or `--use-msa-server`), `--stage cache` fetches `.a3m` files and bundles them in `talkfold_cache_bundle.tar.gz` for deterministic reuse during `--stage steer`.
- **Canonical env-var naming:** Standardize on upstream `TALKFOLD_BOLTZ2_CACHE` plus presence-only `OPENAI_API_KEY` and `GEMINI_API_KEY` (reading `os.environ` only; never opening `.env`).
- **One seed per bundle & explicit comparison selectors:** `talkfold-steering-request/1` carries an optional `evaluation` block (`receptor_chain`, `partner_chain`, `reference_chain`, `reference_partner_chain`, `ligand_ccd`); `talkfold-run-bundle/1` represents one seed per flat SHA-256-verified directory under `$REGEN_DATA/structures/talkfold/<bundle-id>/` (`seed_idx` recorded in `receipt.json`).
- **Historical `settlement-006` / `settlement-007` immutability:** Decouple live catalog assertions in `studies/virtual-cell-tool-ecosystem-2026-12-02/build_virtual_cell_study.py`, `tools/settlement_006_contribution.py`, and `tools/settlement_007_contribution.py` so their committed `2026-12-02` snapshots (`11` models / `9` virtual-cell adapters) stay 100% byte-identical while live `config/foundation-models.json` grows to 12 models. Keep `talkfold` on its dedicated `regen talkfold` CLI without altering `rvc.ALL_VALIDATABLE_ADAPTERS`.
- **Read-only ResearchDesk integration:** Add `GET /api/talkfold/runs` and `GET /api/talkfold/artifact/<bundle_id>/<filename>` in `tools/regen_desk.py` with fail-closed SHA-256 verification, symlink/hardlink refusal, parent confinement, and 12 MiB cap; render the **TalkFold conformational steering runs** panel inside `#models` (`Models & tools`) with accessible responsive tables, negative-control checklists, and collapsed opt-in CLI / Colab MCP instructions.
- **Zero MCP execution exposure:** `tools/regen_mcp.py` continues exposing only its 23 local tools and read-only config/provenance resources (no TalkFold or remote GPU execution tools).
