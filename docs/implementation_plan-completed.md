> **Superseded.** This plan documents the completed 2026-11-04 BioHub/Boltz-2
> integration wave and is kept for history. Both planned modules
> (`tools/regen_cellxgene.py`, `tools/regen_boltz2.py`) are tracked at `HEAD`
> and on `origin/main`; its baseline anchor `36ec5c3` and branch
> `continuation/2026-11-04-versioning` predate the current branch.

# Two-phase BioHub and NVIDIA Boltz-2 integration plan

## Overview

### Baseline and execution rules

- Repository: `/workspace/regen-workbench`.
- Continue on branch `continuation/2026-11-04-versioning` at baseline HEAD `36ec5c37dbdec1256c1faeadd866a00a7203ae5d`. Do not create or switch branches, stash, reset, restore, clean, amend, commit, or push.
- Preserve the eight existing uncommitted snapshot-hardening paths and all of their current hunks:
  1. `RESEARCH_DESK.md`
  2. `RESEARCH_PROGRAMS.md`
  3. `ROADMAP.md`
  4. `studies/mutation_repair_pilot/tebv_benchmark/experiment.json`
  5. `tests/test_experiment_manifest.py`
  6. `tests/test_regen_desk.py`
  7. `tools/regen_desk.py`
  8. `tools/validate_experiment_manifest.py`
- Three of those paths need narrow additive integration edits (`RESEARCH_DESK.md`, `tests/test_regen_desk.py`, and `tools/regen_desk.py`). Apply them to the current working copy rather than replacing the files or discarding existing edits. The other five must remain byte-for-byte unchanged in this wave.
- Use one coding agent on this repository at a time. Complete Phase 1 and its checks before starting Phase 2. Both integrations are explicitly authorized, so no further implementation confirmation is required; this does not authorize any commit or live NVIDIA request.
- Never read or write `.env`; do not print, copy, persist, or transmit credentials. The NVIDIA key exposed in chat is compromised: do not use it, quote it, copy it into a fixture, or put it in a command argument. Phase 2 is entirely offline/mocked. Live NVIDIA inference remains unauthorized until a rotated key is supplied privately and the terms/data-flow review is complete.
- Use only the Python standard library and tooling already present. Do not install packages, add Census/H5AD clients, add a generic remote-execution facility, or add an MCP tool.
- The only real provider traffic in this wave is the explicitly authorized unauthenticated CELLxGENE metadata smoke GET. Never retrieve an H5AD/asset URL or bulk-mirror collections. All NVIDIA transport tests must be mocked.

### Phase 1 — CZI BioHub / CELLxGENE metadata

Add a narrow public-metadata adapter for CELLxGENE Discover, a static link-only BioHub resource catalog, a ResearchDesk provider, and two explicit CLI operations. Normalize collection, dataset, version, and H5AD asset identity without downloading measurements. A manifest is a version-pinned description of remote assets, not a downloaded dataset or a scientific review.

The implementation references are:

- Public collections: `https://api.cellxgene.cziscience.com/curation/v1/collections?visibility=PUBLIC`
- One collection: `https://api.cellxgene.cziscience.com/curation/v1/collections/{collection_uuid}`
- Curation Swagger: `https://api.cellxgene.cziscience.com/curation/ui/`
- Census documentation: `https://chanzuckerberg.github.io/cellxgene-census/`
- Public data policy: `https://cellxgene.cziscience.com/docs/032__Contribute%20and%20Publish%20Data`
- Virtual Cells Platform: `https://virtualcellmodels.cziscience.com/`
- VCP documentation: `https://chanzuckerberg.github.io/virtual-cells-platform/`
- Benchmarks: `https://github.com/chanzuckerberg/cz-benchmarks`

Use the known public collection `63d03351-06be-478e-a0db-f7a653b6b19b` for the real-shape fixture and the later single-collection smoke. Its detail shape includes `collection_version_id` and datasets with `dataset_id`, `dataset_version_id`, `title`, `cell_count`, `schema_version`, and H5AD assets with `filesize` and an HTTPS URL on `datasets.cellxgene.cziscience.com`.

### Phase 2 — NVIDIA hosted Boltz-2 adapter

After BioHub is complete, add a separate Boltz-2 request validator, bounded one-shot hosted POST adapter, strict response extractor, and `regen boltz2 predict` CLI. Keep `tools/regen_nvidia.py` and its OpenFold3 behavior untouched. Reuse its public `NvidiaError`; do not refactor or share its transport. Its key loader is not suitable for this wave because it has a direct `.env` fallback: Boltz-2 must read only the already-injected `NVIDIA_API_KEY` process environment variable and must never open `.env`.

Implementation documentation references:

- Hosted inference schema: `https://docs.api.nvidia.com/nim/reference/mit-boltz2-infer`
- Hosted model page and terms links: `https://docs.api.nvidia.com/nim/reference/mit-boltz2`
- Detailed NIM inference documentation: `https://docs.nvidia.com/nim/bionemo/boltz2/1.10.0/inference.html`

The detailed NIM documentation is evidence for field shape, not proof of hosted parity. Set `model_version` to `null` unless a real hosted response verifies it; do not infer a hosted version from a model card. This wave must document that hosted inference, hosted limits, model version, and hosted MSA behavior were not observed.

## Types

Use ordinary bounded dictionaries/lists for JSON artifacts and small internal records. Do not introduce a package model, ORM, schema migration, or Bioprint exchange schema change.

### Phase 1 types

- **`BioHubResource`**: static mapping with `id`, `title`, `url`, `kind`, `access`, `implemented`, and `notes`.
  - Public Curation GET metadata is the only implemented network capability.
  - Census, VCP, MLflow, model, and benchmark entries use `access: "link_only"` and `implemented: false`; their notes must not imply inference, model execution, or universal open model licensing.
  - Discover policy text may link the CC-BY public-data policy, but every dataset retains `source_review_required: true` and `attribution_required: true`; a portal-level policy link does not eliminate dataset/source review.
- **`NormalizedAsset`**: `filetype` (exactly `H5AD`), `url`, `declared_bytes`, and optional source-supplied `sha256`.
  - `declared_bytes` comes from `filesize`; it is not an observed local size.
  - `sha256` is `null` when the source has no valid digest. Never manufacture a dataset hash from metadata or an asset URL.
- **`NormalizedDataset`**: `dataset_id`, `dataset_version_id`, optional `title`, optional `cell_count`, `schema_version`, bounded scientific metadata, and one or more normalized H5AD assets. List-stub parsing may leave `title`/`cell_count` absent, but identity, versions, and H5AD assets remain mandatory for a manifest.
- **`NormalizedCollection`**: `collection_id`, `collection_version_id`, bounded `name`, `description`, `doi`, other allowlisted metadata, and normalized datasets. Collection and dataset tombstones are rejected, not returned as ordinary results.
- **Version-pinned manifest**: manifest `schema_version: 1`, `provider: "cellxgene"`, `state: "manifest_only"`, collection/dataset IDs and version IDs, normalized assets, `downloaded: false`, `asset_fetch_attempted: false`, `scientific_review: "not_established"`, and `measurements_imported: false`.
  - Keep dataset `schema_version` separate from the manifest format version.
  - Use `declared_bytes`, never an ambiguous observed `bytes` field. Do not add `observed_bytes`, a local dataset path, or a downloaded-at timestamp.
  - A CLI receipt may hash the metadata JSON it actually wrote; that hash is explicitly not an H5AD checksum.
- **`CellxGeneSearchRecord`**: generated public collection URL, display title, optional date, and normalized extras (`collection_id`, `collection_version_id`, `dataset_id`, `dataset_version_id`, `cell_count`, `schema_version`, declared asset counts/sizes, and manifest). ResearchDesk wraps this with its existing `hit()` helper and the evidence label `public dataset metadata; measurements not reviewed`.

### Phase 2 request types

The canonical request is compact, sorted, UTF-8 JSON with `allow_nan=False`, materialized defaults, and an 8 MiB maximum.

- Top-level allowlist: `polymers`, `ligands`, `recycling_steps`, `sampling_steps`, `diffusion_samples`, `step_scale`, `output_format`, `sampling_steps_affinity`, `diffusion_samples_affinity`, `affinity_mw_correction`.
- **Polymer**: exactly one object with exactly `id: "A"`, `molecule_type: "protein"`, and `sequence`. Sequence is 1–4096 characters matching standard one-letter amino acids plus `X` (`[ACDEFGHIKLMNPQRSTVWYX]+`). Omit `msa`; reject it if supplied.
- **Ligand**: omitted/`ligands: []`, or exactly one object with `id: "B1"`, exactly one of `smiles` or `ccd`, and optional boolean `predict_affinity` defaulting to `false`.
  - SMILES is a bounded nonempty printable-ASCII string (maximum 4096 characters); this adapter validates transport shape, not chemical identity.
  - CCD matches `[A-Z0-9]{1,5}` and must already be uppercase.
- **Structure settings**: `recycling_steps=3` (integer 1–10), `sampling_steps=50` (integer 10–1000), `diffusion_samples=1` exactly, finite `step_scale=1.638` (0.5–5), and `output_format="mmcif"` only.
- **Affinity settings**: allowed only when the sole ligand has `predict_affinity: true`. Canonicalize `sampling_steps_affinity=200` (integer 10–1000), `diffusion_samples_affinity=5` (integer 1–10), and `affinity_mw_correction=false` (boolean). Explicit lower values inside those bounds are valid.
- Reject unknown fields and all out-of-scope capabilities, including DNA/RNA, additional polymers/ligands, alternate IDs, MSAs, constraints, templates, cyclic/modification fields, affinity embeddings, `max_parallel_samples`, `without_potentials`, `concatenate_msas`, and PAE/PDE write flags. Reject booleans used as integers and every nonfinite number.

### Phase 2 response/artifact types

- **Structure result**: flat `structures` containing exactly one inline mmCIF object for the MVP. Require `format: "mmcif"`, plausible nonempty mmCIF text, and at most 32 MiB per structure. Reject URLs or other references in place of structure text; never dereference a response URL.
- **Per-structure arrays**: retain `confidence_scores`, `ptm_scores`, `iptm_scores`, `ligand_iptm_scores`, `protein_iptm_scores`, `complex_plddt_scores`, `complex_iplddt_scores`, `complex_pde_scores`, `complex_ipde_scores`, `chains_ptm_scores`, and `pair_chains_iptm_scores` without ranking or selecting a “best” sample.
  - Required per-sample numeric arrays have exactly the structure count (one). Values must be real, finite JSON numbers, not bools or numeric strings.
  - Optional/interface arrays may be missing or `null` when not applicable to one protein with zero/one ligand. If present as an array, enforce the expected sample cardinality; an empty nonapplicable array may normalize to absent. Do not invent zeros.
  - Validate bounded nested chain-pair maps and all numeric leaves. Do not assume a map iteration order or use an array position as a quality rank.
- **Affinities**: a mapping keyed by ligand ID. Without affinity prediction, accept an empty/missing mapping only. With affinity prediction, require key `B1` and validate arrays including `affinity_pic50`, `affinity_pred_value`, `affinity_probability_binary`, `model_1_affinity_pred_value`, `model_1_affinity_probability_binary`, `model_2_affinity_pred_value`, and `model_2_affinity_probability_binary`. Their length must agree with `diffusion_samples_affinity`; missing optional ensemble arrays remain missing, while malformed/nonfinite/cardinality-mismatched values fail. Embedding fields are out of scope.
- **Metrics and deprecated matrices**: `metrics` is an optional bounded top-level object with finite numeric retained values. `pae` and `pde` must be `null` when present; reject non-null matrices because the corresponding request flags are unsupported.
- **Run artifacts**:
  - `request.json`: canonical request, with no credential.
  - `response.json`: complete bounded raw successful response JSON so unknown but valid ensemble fields are not lost. Preserve the exact received bytes and their hash; do not persist it if it contains the submitted key.
  - `structure-01.mmcif`: the single inline structure, with independently computed SHA-256 and byte count.
  - `manifest.json`: sanitized success metadata, fixed endpoint/model, `model_version: null`, canonical request/response digests, full validated score/affinity arrays, structure digest/size, timing, and non-claim labels. Do not copy response URLs, credentials, or unneeded response metadata into it.
  - `status.json`: failure/ambiguous status with bounded status-only diagnostics. On any failed response validation, no success manifest, raw success response, or mmCIF is published.
  - Provenance receipt under ignored `data/provenance/`: hashes only the actual local artifacts and never includes the bearer key.

## Files

### Phase 1 file changes

| Path | Action | Purpose |
|---|---|---|
| `tools/regen_cellxgene.py` | Add | Static BioHub registry, strict pure parsers, UUID/text search, manifest builder, confined resource/collection CLI implementation. |
| `tests/test_regen_cellxgene.py` | Add | Synthetic real-shape parser/search/manifest/transport/security tests. |
| `tools/regen_desk.py` | Narrow additive edit on current uncommitted version | Import adapter, register `cellxgene` as a keyless provider, add a `search_provider()` branch using existing `hit()`/`fetch_json()`. Retain existing snapshot, reviewed-submit, and partial-failure machinery and every pre-existing hunk. |
| `tools/regen.py` | Narrow edit | Add lazy `biohub` dispatch and command help; no generic URL or execution argument. |
| `tests/test_regen_desk.py` | Add tests on current uncommitted version | Provider registration, normalization, snapshot, partial failure, nine-provider/max-eight selection behavior, and evidence labels without removing snapshot-hardening tests. |
| `tests/test_regen_cli.py` | Add tests | BioHub dispatch, exit codes, no provenance before a real fetch, and output confinement. |
| `tests/test_bioprint_exchange.py` | Add one narrow test | Mock a reviewed `cellxgene` query through the existing queue and export; no fixture or schema changes and no H5AD artifact. |
| `README.md` | Narrow documentation edit | Public metadata-only capability, commands, bounds, and observed/mock evidence distinction. |
| `RESEARCH_DESK.md` | Narrow additive edit on current uncommitted version | Add CELLxGENE to Evidence with the exact evidence limitation and 1–8 selection limit. |
| `MANUAL_ACCOUNTS.md` | Narrow edit | Replace the full-mirror implication with single-collection metadata inspection, no H5AD in this wave, policy/attribution review, and link-only VCP/model/benchmark scope. |
| ignored `data/provenance/biohub/**` and `data/provenance/*cellxgene*.json` | Runtime evidence only | New confined CLI output and real-fetch receipts; never commit these artifacts. |

Do not change Bioprint schemas/fixtures, `tools/regen_mcp.py`, `config/tools.yaml`, Compose files, dependency manifests, or `.gitignore`. Existing ignored output locations are sufficient.

### Phase 2 file changes

| Path | Action | Purpose |
|---|---|---|
| `tools/regen_boltz2.py` | Add | Strict MVP canonicalization, environment-only key loading, bounded one-shot POST, response validation, confined artifacts, receipts, and CLI. |
| `tests/test_regen_boltz2.py` | Add | Fully offline/mocked request, response, transport, credential, output, and CLI coverage. |
| `tools/regen.py` | Narrow second-phase edit | Add lazy `boltz2` dispatch and help while preserving the BioHub dispatch and `fold-nvidia`. |
| `tests/test_regen_cli.py` | Narrow second-phase edit | Assert exact Boltz-2 argv dispatch and non-silent failure. |
| `DOCKING.md` | Narrow documentation edit | Add the hosted Boltz-2 command, MVP restrictions, output/non-claim semantics, terms/data review, and unrun status. |
| `MANUAL_ACCOUNTS.md` | Narrow documentation edit | Distinguish hosted Boltz-2 from local NGC pulls, require private key rotation and terms review before any future live use, and state this wave used no key. |
| `README.md` | Narrow documentation edit | List the separate Boltz-2 CLI, ignored output location, no MCP/Desk integration, and offline/mock validation status. |
| ignored `data/structures/boltz2/**` and `data/provenance/*boltz2*.json` | Mocked runtime output only in tests/future real use | Confined new run directories and receipts; no live output is created in this wave. |

Keep `tools/regen_nvidia.py` and `tests/test_regen_nvidia.py` unchanged; run the latter as regression coverage. Do not add Boltz-2 to ResearchDesk, its provider registry, MCP, Bioprint exchange, or a provider-wide transport abstraction. No Compose edit is needed: the existing one-off `remote-fold` service already supplies `NVIDIA_API_KEY` as a process environment variable and mounts only the existing tools/examples/data paths.

## Functions

### Phase 1 — `tools/regen_cellxgene.py`

Implement small functions with dependency-injected fetch/record callbacks so every network test is mocked:

- `resource_catalog() -> list[dict]`: return a defensive copy of the static registry. It performs no I/O.
- `validate_uuid(value, label) -> str`: require a canonical UUID string and return lowercase canonical form; reject placeholders, nonstrings, and noncanonical/malformed values.
- `validate_asset_url(value) -> str`: require HTTPS, hostname exactly `datasets.cellxgene.cziscience.com`, no userinfo, nondefault port, query, or fragment, and a bounded safe H5AD path. This validates metadata only; it never fetches.
- `normalize_asset(raw)`, `normalize_dataset(raw, *, list_stub=False)`, and `normalize_collection(raw, *, list_stub=False)`: pure allowlisted normalization.
  - Require all collection/dataset/version identities and H5AD assets. Allow only the documented list-stub omissions (`title` and `cell_count`).
  - Reject collection/dataset tombstones, duplicate collection IDs, dataset IDs, dataset version IDs, asset URLs/identities, missing versions/assets, malformed types, empty/oversized text, excessive collection/dataset/asset/metadata counts, negative/excess `filesize`/`cell_count`, booleans in integer fields, invalid schema versions, and every nonfinite retained number.
  - Centralize explicit bounds (for example response collections ≤1000, datasets/collection ≤500, H5AD assets/dataset ≤8, bounded metadata lists/text) as named constants so tests exercise the boundaries rather than relying on memory usage. Ignore non-H5AD asset types after bounded type validation; require at least one unique valid H5AD asset per dataset.
- `build_manifest(collection, datasets=None) -> dict`: emit deterministic `manifest_only` JSON for all or selected normalized datasets. Include declared sizes and optional source digests exactly as supplied; always set download/review/import flags to their non-claimed values.
- `collection_api_url(collection_id) -> str`: construct the only detail URL from the validated UUID on fixed `https://api.cellxgene.cziscience.com`; never accept a caller-provided endpoint.
- `search_collections(query, limit, fetch_json) -> tuple[raw, list[CellxGeneSearchRecord]]`:
  - Require the existing ResearchDesk limit range 1–10 and a bounded nonempty query.
  - If the entire query is a UUID, make exactly one detail GET and return only that exact collection's bounded dataset hits/manifests.
  - Otherwise make exactly one GET of the fixed `.../collections?visibility=PUBLIC` endpoint. Filter client-side with `casefold()` over collection name, description, DOI, and available dataset metadata. Do not issue detail calls for every match.
  - Handle list stubs without dataset title/cell count, use stable collection/dataset identity for display fallback, sort deterministically by identity, and truncate only after complete strict validation/deduplication. Return no more than `limit` hits with normalized extras and manifests.
  - Neither branch may pass an asset URL to the fetch callback. Convert malformed upstream shapes to a bounded adapter exception without upstream response-body leakage.
- `write_resource_catalog(output_dir) -> dict`: write `resources.json` only into a new validated confined directory. Do not fetch and do not call `regen.record`.
- `fetch_collection_manifest(collection_id, output_dir, *, fetch_json, record) -> dict`: validate the destination first, GET only the single collection endpoint, strictly parse before publishing, then write bounded `source.json` (reserialized public response metadata) and `manifest.json`. Call `regen.record` only after the real GET, with the exact observed API URL, retrieval time, collection/version IDs, counts, explicit `h5ad_downloaded: false`, and hashes/sizes of the metadata outputs.
- `main(argv=None)`: implement `biohub resources --out NEW_DIR` and `biohub collection COLLECTION_UUID --out NEW_DIR`; return/raise consistent nonzero errors without tracebacks or credential/response-body echoes.

For both output commands, require a new nonsymlink directory beneath resolved `data/provenance/biohub/`. Refuse existing paths and escapes before any network call. Stage metadata in a sibling temporary directory and rename only after complete validation/writing so malformed responses cannot publish partial success output. Runtime artifacts stay under ignored `data/provenance/`.

### Phase 1 — existing entry points

- In `regen_desk.search_provider()`, add an explicit `provider == "cellxgene"` branch before the final Exa fallback. Call `search_collections(query, limit, fetch_json)`, then construct rows through existing `hit()` with `evidence_type="public dataset metadata; measurements not reviewed"` and normalized extras. Return the raw metadata response for existing `Desk.snapshot()` and `regen.record()` handling.
- Add `PROVIDERS["cellxgene"] = ("CZ CELLxGENE Discover", None, False)`. Keep ResearchDesk selection at 1–8 providers even though the registry becomes nine entries; do not silently raise the cap.
- Reuse `Desk.submit()`, `Desk.execute()`, `Desk.snapshot()`, reviewed Bioprint submission tokens, per-provider partial failure, and existing redaction. Do not bypass these with a separate Desk network path.
- In `tools/regen.py`, add `cmd_biohub(argv)` with lazy import and register `COMMANDS["biohub"]`. Catch only expected parse/I/O/provider exceptions through the normal concise `die()`/nonzero CLI style.

### Phase 2 — `tools/regen_boltz2.py`

- `validate_request(request: object) -> bytes`: pure strict MVP validation and canonicalization. Materialize all applicable defaults without mutating the caller, reject unsupported fields/capabilities and nonfinite values, and enforce `MAX_REQUEST_BYTES = 8 * 1024 * 1024`.
- `load_api_key() -> str`: read only `os.environ.get("NVIDIA_API_KEY", "").strip()`. Do not accept a file path, read `.env`, or log the value. A missing key fails before creating output or sending traffic.
- `_send(encoded: bytes, api_key: str, timeout: float) -> tuple[dict, bytes]`: independently implement the fixed-endpoint POST with `urllib.request`, a local no-redirect opener, `MAX_RESPONSE_BYTES = 100 * 1024 * 1024`, and one bounded read of `limit + 1`.
  - Send `Authorization: Bearer ...`, JSON content/accept headers, and a credential-free User-Agent. Never put the key in the URL, argv, exception, status, manifest, or receipt.
  - Refuse all redirects. Do not automatically retry any POST. HTTP 408/429/5xx and connection/timeout failures raise reused `NvidiaError(submission_unknown=True)`; other HTTP errors fail normally. Close HTTP errors without reading their bodies and report only the numeric status and a fixed message.
  - A 200 response with oversize, invalid UTF-8/JSON, nonobject JSON, or invalid content is a failed completed submission, not a reason to retry. Enforce 1–3600 second timeout validation.
- `validate_response(result, request_settings) -> dict`: strict in-memory extraction before publishing success artifacts. Validate structure count/format/text/size, all required and optional score arrays, nested chain scores, ligand-keyed affinity cardinality, finite metrics, and `pae`/`pde` nullability. Preserve complete arrays and mapping keys; do not rank, average, relabel, or convert predictions to measured IC50/Ki/Kd.
- `_receipt(...)`: write a local `boltz2-predict` provenance receipt following current OpenFold status conventions (`complete`, `failed`, or `unknown`) with request/artifact hashes and no secrets. Do not alter OpenFold's `_receipt` or action names.
- `predict(request, output_dir, api_key, *, timeout=600, send=_send) -> dict`:
  - Validate request, key, timeout, and new destination before transport. Require output beneath resolved `data/structures/boltz2/`, create it once, and save canonical `request.json`.
  - Invoke `_send` exactly once. On `NvidiaError`, write only bounded `status.json` plus the failure/unknown receipt; leave no `response.json`, success manifest, or structure files.
  - On success, validate/extract the entire response in memory before writing any success artifact. Then preserve the complete bounded raw `response.json`, write `structure-01.mmcif`, write sanitized `manifest.json` with all hashes/bytes and prediction-only interpretation, and issue the complete receipt. Any extraction failure follows the no-partial-success path.
- `main(argv=None)`: implement `boltz2 predict REQUEST.json --out NEW_DIR [--timeout SECONDS]`. Require a regular request file no larger than 8 MiB, parse bounded JSON, never accept a key argument, print only sanitized summaries/errors, and return nonzero on expected failures.

In `tools/regen.py`, add `cmd_boltz2(argv)` with lazy import and `COMMANDS["boltz2"]`; exact dispatch is `regen boltz2 predict REQUEST.json --out NEW_DIR`.

## Classes

- Add `CellxGeneError(ValueError)` (or an equivalent narrow adapter exception) for bounded CELLxGENE schema/transport failures. It carries no raw response body. Pure validation helpers may raise `ValueError` internally, but the public adapter must present one predictable failure type to its CLI and allow ResearchDesk to retain partial provider failures.
- Reuse `regen_nvidia.NvidiaError` for Boltz-2 HTTP/status and `submission_unknown` semantics. Do not subclass or modify OpenFold3's transport, request, response, receipt, or CLI classes/functions.
- Use a tiny local `_NoRedirect(HTTPRedirectHandler)` in `regen_boltz2.py` so redirect refusal does not require changing shared OpenFold code.
- No additional class hierarchy, ORM models, remote job framework, MCP resources/tools, or new Bioprint exchange classes are needed. JSON-compatible dictionaries and pure functions are sufficient.

## Dependencies

- Runtime: existing Python 3.11+ standard library (`argparse`, `datetime`, `hashlib`, `json`, `math`, `os`, `pathlib`, `re`, `tempfile`, `time`, `typing`, `urllib`, `uuid`) and existing repository modules.
- BioHub may use `regen.http_json` for its CLI and injected `regen_desk.fetch_json` for ResearchDesk. Both are existing GET-capable JSON helpers with bounded behavior; asset URLs are never passed to either. Continue using `regen.record` only for actual metadata fetches.
- Boltz-2 uses its own standard-library `urllib` transport and imports only `NvidiaError` from `regen_nvidia`. Its environment-only key loader works with the existing Compose interpolation; code must not open `.env` itself.
- Tests use `unittest`, `unittest.mock`, temporary directories, synthetic in-memory responses, and existing local HTTP test patterns. No real NVIDIA server, credential, GPU, or model weights are needed.
- Do not add `requests`, `cellxgene-census`, `anndata`, `h5py`, `boltz`, MLflow, SDKs, or any other package. Census/VCP/MLflow/models/benchmarks remain documentation links only.
- Before any future live Boltz-2 request (outside this wave), review the hosted model page's NVIDIA API Trial Service Terms, NVIDIA Community Model License, upstream MIT license, input/output retention, cost/quota, and input sensitivity. No such request is part of testing or acceptance here.

## Testing

### Phase 1 focused tests

Build a minimal synthetic response with the real known collection's field shape and deterministic UUIDs; do not copy donor-level metadata or download existing H5AD files.

`tests/test_regen_cellxgene.py` must cover:

1. Valid real-shape collection parsing, exact collection/dataset/version/asset identity, normalized bounded metadata, declared byte counts, optional source SHA-256 behavior, and deterministic manifests.
2. Required `state: manifest_only`, `downloaded: false`, `asset_fetch_attempted: false`, `scientific_review: not_established`, and `measurements_imported: false`; metadata hashes are not represented as H5AD hashes.
3. UUID search using only one exact detail endpoint; case-insensitive text matching over collection name/description/DOI and dataset fields using only the PUBLIC list endpoint; deterministic hit limits.
4. List stubs lacking `title`/`cell_count`, while missing collection/dataset/version IDs or H5AD assets still fail closed.
5. Malformed JSON shapes/types/UUIDs/schema versions, collection and dataset tombstones, duplicate collection/dataset/version/asset identities, missing assets, zero/negative/excess sizes and counts, bool-as-int, NaN/infinity, oversized strings/lists/counts, and non-H5AD-only datasets.
6. Rejection of HTTP, wrong-host, subdomain/userinfo/port/query/fragment, malformed-path, and URL-as-metadata escapes. A mock fetch that raises on `datasets.cellxgene.cziscience.com` proves no asset fetch in UUID search, text search, manifest construction, or resource catalog output.
7. Registry labels for link-only Census/VCP/MLflow/model/benchmark access and the absence of inference or per-model licensing claims; Discover policy/attribution review remains explicit.
8. Resource CLI performs no fetch and no `regen.record`; collection CLI records only after an actual metadata GET. Existing/outside/symlink output paths fail before transport, invalid responses publish no success directory, and expected errors exit nonzero without body leaks.

Extend `tests/test_regen_desk.py` to verify:

- The state lists nine providers with CELLxGENE keyless, while requests for more than eight providers remain invalid and duplicate provider handling is unchanged.
- `search_provider("cellxgene", ...)` routes through existing `fetch_json()` and `hit()`, returns normalized extras/manifests, and uses `public dataset metadata; measurements not reviewed`.
- Existing `Desk.snapshot()` writes only the raw public metadata JSON and receipt. A CELLxGENE failure alongside a successful provider yields `partial`; successful snapshots and hashes survive, and no H5AD/asset fetch occurs.
- Existing reviewed-submit confirmation remains mandatory and all current uncommitted snapshot-hardening tests remain intact.

Extend `tests/test_regen_cli.py` for exact `biohub` subcommand/argv dispatch, output confinement, and nonzero errors. Add one narrow `tests/test_bioprint_exchange.py` case that changes an in-memory existing bundle query to `providerIds: ["cellxgene"]`, uses the actual review/queue/export path with `search_provider` mocked, verifies the returned metadata snapshot/hash and manifest-only evidence in the archive, and asserts no schema/fixture change or H5AD artifact.

Run sequentially from the repository root:

```bash
python -B -m unittest discover -s tests -p "test_regen_cellxgene.py" -v
python -B -m unittest discover -s tests -p "test_regen_desk.py" -v
python -B -m unittest discover -s tests -p "test_regen_cli.py" -v
python -B -m unittest discover -s tests -p "test_bioprint_exchange.py" -v
```

Then perform the one authorized public smoke, with a fresh ignored output directory:

```bash
python -B tools/regen.py biohub collection 63d03351-06be-478e-a0db-f7a653b6b19b --out data/provenance/biohub/public-collection-smoke-2026-11-16
```

Acceptance requires one real unauthenticated GET to the exact detail URL, successful strict parsing, `source.json`/`manifest.json` and a `regen.record` receipt containing actual retrieval time, observed endpoint, and metadata output SHA-256/bytes. Inspect the resulting JSON only under ignored `data/provenance/`; do not follow any asset URL. Explicitly verify that no H5AD/bulk request occurred. If the smoke fails, record/report the actual failure without inventing version/counts or claiming public validation.

Update `README.md`, `RESEARCH_DESK.md`, and `MANUAL_ACCOUNTS.md` only from observed results. Label the single GET as real public metadata validation, mocked unit transport as mocked, measurements as not imported/reviewed, and all VCP/Census/model/benchmark capabilities as link-only. Preserve all current RESEARCH_DESK hunks.

### Phase 2 focused offline tests

`tests/test_regen_boltz2.py` must never call the hosted endpoint. Cover:

1. Canonical protein-only and protein-plus-ligand requests, exact `A`/`B1` IDs, standard amino acids plus `X`, length 1 and 4096 boundaries, all defaults, explicit lower affinity settings, sorted bytes, and request cap.
2. Every unsupported field/capability: DNA/RNA, empty/multiple polymers, multiple ligands, wrong IDs, missing/ambiguous SMILES+CCD, lowercase CCD, invalid sequence/SMILES types, nonboolean affinity flags, noninteger/bool/out-of-range settings, nonfinite `step_scale`, non-1 `diffusion_samples`, non-`mmcif` output, MSA, constraints, templates, modifications, embeddings, and PAE/PDE flags.
3. A valid mocked structure response and a valid ligand-affinity response with all parallel/ensemble arrays, complete raw JSON preservation, exact structure bytes/hash, sanitized manifest, and no positional “best” ranking or IC50/Ki/Kd measurement claim.
4. Malformed/nonobject/invalid JSON, nonfinite numbers, wrong structures/array/affinity cardinality, missing required fields, defensive missing/null optional arrays and metrics, invalid nested chain maps, non-null PAE/PDE, unexpected affinity keys, URL-as-structure, invalid mmCIF, and response/structure oversize.
5. Status-only 401/422 bodies that must not leak, 408/429/500/503 and timeout/connection submission-unknown states, redirect refusal with no bearer forwarding, exactly one POST with no automatic retry, and no success artifact after any failure.
6. Existing/outside output rejection before network, no partial response/manifest/mmCIF publication on malformed responses, request/status/receipt behavior on failure, and complete hashes on success.
7. Key loader present/missing environment behavior with file reads explicitly forbidden; no key in argv, stdout, stderr, exceptions, status, manifests, raw artifacts, or receipts. Use only obvious fake test sentinels, never the exposed key.
8. CLI request-size/type checks, new confined output requirement, exact arguments passed to `predict`, sanitized exit behavior, and `_send` mocked exactly once.

Run sequentially:

```bash
python -B -m unittest discover -s tests -p "test_regen_boltz2.py" -v
python -B -m unittest discover -s tests -p "test_regen_nvidia.py" -v
python -B -m unittest discover -s tests -p "test_regen_cli.py" -v
```

The unchanged OpenFold3 test module is a required regression gate. Do not run `regen boltz2` without a mocked `_send`; do not run any live NVIDIA inference, even if an old environment key happens to exist.

Narrowly update `DOCKING.md`, `MANUAL_ACCOUNTS.md`, and `README.md` to distinguish documented schema from observed behavior: Boltz-2 code and responses were offline/mocked; no hosted model version, hosted limit, MSA behavior, charge, runtime, or inference result was observed. Note the required private key rotation and terms/data review without repeating the exposed credential.

### Final combined and full validation

Run the combined relevant modules, then the full suite, sequentially:

```bash
python -B -m unittest discover -s tests -p "test_regen_cellxgene.py" -v
python -B -m unittest discover -s tests -p "test_regen_desk.py" -v
python -B -m unittest discover -s tests -p "test_regen_cli.py" -v
python -B -m unittest discover -s tests -p "test_bioprint_exchange.py" -v
python -B -m unittest discover -s tests -p "test_regen_boltz2.py" -v
python -B -m unittest discover -s tests -p "test_regen_nvidia.py" -v
python -B -m unittest discover -s tests -v
```

Use the repository's existing documented dev/research containers if the local interpreter lacks current test-only tooling such as RDKit; do not install anything. Do not fake a skipped environment as a pass.

Finish with:

```bash
git diff --check
git status --short
git diff --name-only
python3 .claude/skills/secrets-guard/scripts/scan_secrets.py --worktree
```

The secrets scan must remain on nonignored worktree content and must not open `.env`. Inspect the final diff and untracked source list for accidental runtime artifacts, credential text, asset downloads, or changes to the five preserved paths that were not supposed to change. Confirm the final documentation separately states: (a) the real public CELLxGENE GET and its actual result, (b) all other CELLxGENE transport tests were mocked, and (c) NVIDIA hosted inference was not run. Make no commit.

## Implementation Order

1. **Reconfirm the working baseline.** Verify branch/HEAD and `git status --short`; inventory the eight pre-existing modified files. Work directly atop them with one coding agent, no stash/reset/restore/clean/commit. Do not inspect `.env` or any credential value.
2. **Implement the pure BioHub core.** Add the static resource registry, bounds, UUID/URL validators, collection/dataset/asset normalizers, deterministic manifest builder, and dependency-injected UUID/text search. Write the synthetic parser/search tests first or alongside each unit and prove no asset URL reaches transport.
3. **Wire BioHub into existing interfaces.** Add the keyless `cellxgene` provider branch using existing Desk hit/fetch/snapshot/review/partial-failure paths; keep max selections at eight. Add `regen biohub resources` and `regen biohub collection`, with new confined output directories and real-fetch-only `regen.record`. Add the focused Desk/CLI/Bioprint tests without changing exchange schemas.
4. **Run Phase 1 focused tests and public metadata smoke.** Stop for any code/test failure. Run only the known single-collection GET, retain actual URL/time/hash evidence under ignored `data/provenance/`, and verify no H5AD/bulk download. Update the three Phase 1 documents narrowly from observed results while preserving existing edits.
5. **Phase 1 gate.** Confirm all Phase 1 focused tests pass, real/mock evidence labels are accurate, no new dependency or MCP/generic remote tool exists, and the eight baseline modifications remain preserved. Do not commit. Only then begin Boltz-2.
6. **Implement Boltz-2 validation and offline response handling.** Add the separate module with strict canonical requests, environment-only key loading, fixed endpoint, independent no-redirect one-shot transport, bounded response reading, complete raw response preservation, strict arrays/affinities, sanitized manifests, and no-partial-success behavior. Leave `regen_nvidia.py` untouched.
7. **Add only the explicit Boltz-2 CLI.** Register `regen boltz2 predict REQUEST.json --out NEW_DIR`, confined under ignored `data/structures/boltz2/`. Do not add Desk/MCP/provider-registry integration or key arguments.
8. **Run Phase 2 offline tests and OpenFold regressions.** Exercise all success/failure/redirect/submission-unknown/key/output cases through mocks. Run unchanged `test_regen_nvidia.py` and updated CLI tests. No live NVIDIA call is authorized or needed.
9. **Document Phase 2 and perform final gates.** Narrowly update DOCKING/MANUAL_ACCOUNTS/README with hosted-parity caveats, terms/data review, private rotation prerequisite, and prediction-not-measurement language. Run combined relevant tests, the full Python suite, `git diff --check`, status/diff inventory, and the nonignored-worktree secrets scan. Leave all work uncommitted and report actual results without claiming live NVIDIA inference.
