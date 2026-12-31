# Compute providers and overflow routes

This page is the single honest map of where a fold or notebook can run. The
local workbench is the default; hosted and cloud routes are deliberate,
per-run choices. **Neither the MCP server nor the Research Desk invokes any
remote model automatically.** The only in-code remote structural and
virtual-cell adapters are opt-in CLI commands, and the Colab MCP bridge is
omitted from `.mcp.json` by default (opt-in setup is in
[notebooks/README.md](../notebooks/README.md)) until a Colab tab and `uv` are
ready.

Baseline: 64 GB host RAM and a 16 GB laptop GPU. That is enough for monomers,
small complexes, ESM embeddings, and modest single-cell work. It is below
OpenFold3's upstream 32 GB memory prerequisite and far below the 40 GB A100s
used for most upstream testing. Do not treat a successful GPU passthrough as
proof that inference fits.

## Route matrix

| Route | Runs where | Wired in this repo? | Credential / setup | Cost and quota | Use it for | Main limits |
|---|---|---|---|---|---|---|
| Local workbench image | This Docker host | **Wired** (`regen`, MCP, local tools) | None | Hardware you own | Fetching, docking, RDKit, MSA, ESMFold, figures | 16 GB VRAM; CPU-only MCP service |
| Local OpenFold3 profile | This host, opt-in Compose profile | **Wired, optional** (`docker compose --profile openfold3`) | Multi-GB pinned image; parameters on first use | Disk, time, electricity | Public exploratory complex folds if memory allows | Preview model; upstream lists 32 GB memory; GPU may OOM here |
| NVIDIA BioNeMo NIM OpenFold3 | NVIDIA hosted API Catalog | **Wired, opt-in CLI** (`regen fold-nvidia`) | `NVIDIA_API_KEY` (`nvapi-...`) | Developer-program trial access; no published per-job price, quota, or production rate | Public protein/RNA/DNA/ligand prototypes | Trial terms; trial inputs/outputs may be recorded; explicit MSA required; fixed endpoint, one POST, no auto-retry |
| NVIDIA BioNeMo NIM Boltz-2 | NVIDIA hosted API Catalog | **Wired, opt-in CLI** (`regen boltz2`) | `NVIDIA_API_KEY` (`nvapi-...`) | Same trial uncertainty | One protein plus zero/one ligand; optional affinity surrogate | Strict subset; predicted affinity is not measured IC50/Ki/Kd; one POST, no auto-retry |
| JapanFold / OMTX | Vendor hosted APIs | **Wired, opt-in CLI** (`regen fold-japanfold`; `regen omtx` for custom opt-in hub/virtual-cell wrapper) | `JAPANFOLD_API_KEY` (`jf_live_`/`jf_test_`) or `OMTX_API_KEY` (`omtx_...`) + `OMTX_ENDPOINT_URL` | JapanFold: $100 starter credit, $0.26/processor-hour. OMTX: dated $1.50/OpenFold3-job snapshot | JapanFold for protein/RNA/DNA (no ligands); OMTX as priced alternative/watch | JapanFold 1664-residue live limit and 30-day job retention; OMTX price is account-specific and must be rechecked; external MSA data flow |
| Google Colab | Browser Colab VM or headless `colab --auth adc` (`COLAB_CLI_PUBLIC_API=0`) | **Opt-in CLI wrapper** (`tools/colab_dispatch.py`), standalone TalkFold GPU runner (`tools/talkfold_colab_runner.py`), and manual notebook (`notebooks/openfold3-colab.ipynb`); omitted from `.mcp.json`, `tools/regen_mcp.py`, and Research Desk | Google ADC (`colab --auth adc`) or browser Google account; no repo secret | Metered compute units (check `python3 tools/colab_dispatch.py preflight` or `COLAB_CLI_PUBLIC_API=0 colab --auth adc usage` before/after each run); single active GPU runtime across the shared workspace pool | Open-weight A100 80 GB complex folding (`OpenFold3 >=0.5.0`, `Boltz-2`), TalkFold Boltz-2 cache/steer splits (`L4`/`T4`), and interactive notebook overflow | Single-active-GPU pool contention; ephemeral VM disk; `<= 45 min` checkpointed batches; never call `stop --all`; kernel dies = files lost unless downloaded |
| Modal | Serverless GPU/CPU containers | **Documented only** | Modal account and token ID/secret (`ak-...` / `as-...`); deploy an app | Starter includes $30/month free credits, then pay-per-second | Self-hosted NIM/OpenFold3, reproducible batch jobs, provider independence | You own image, startup time, model download, storage, and NIM licensing; billed application load and default 60 s retention; no repo integration |
| Tamarind Bio | Vendor hosted web/API | **Documented only** | Account | Free tier advertises 10 jobs/month; API on non-public Premium plan | Manual large Boltz/AF3-class trials | Not a priced automated route in this checkout |

"Wired, opt-in CLI" means the code exists and is tested offline/mocked, but a
human must supply a new output directory and set the process environment.
There is no MCP tool, Research Desk POST, daemon, or queue for remote folds.

## Choosing a route

1. Fetch an experimental PDB or AlphaFold DB entry before predicting anything.
2. Try local ESMFold, local Boltz if installed, or the local OpenFold3 profile
   only after checking memory. Keep the ligand route separate from docking.
3. For a public, non-sensitive protein/RNA/DNA complex that will not fit,
   prefer JapanFold's posted rate or the NVIDIA trial, in that order. Both send
   protein sequences to an external MSA step by default.
4. Use NVIDIA Boltz-2 only when a one-protein/one-ligand hypothesis justifies
   the trial terms. Use Colab (`tools/colab_dispatch.py` or
   `notebooks/openfold3-colab.ipynb`) for bounded, manual open-weight A100
   80 GB complex folding (`OpenFold3 >=0.5.0`, `Boltz-2`) or interactive
   notebook overflow — never as an unattended service or MCP tool.
5. Use Modal only when you need control or reproducibility enough to own the
   container and its licensing. Budget alerts and a hard stop belong on every
   cloud route.

## NVIDIA hosted adapters

Both adapters POST once to a fixed HTTPS endpoint, refuse redirects, bound the
request (8 MiB) and response (100 MiB; structure 32 MiB), hash local artifacts,
and write under ignored `data/structures/`. A timeout or 408/429/5xx is reported
as `submission_unknown` and is never retried automatically because the server
may already have run it.

- `regen fold-nvidia predict REQUEST.json --out data/structures/openfold3/NEW_DIR`
- `regen boltz2 predict REQUEST.json --out data/structures/boltz2/NEW_DIR`

When invoked inside the one-off `remote-fold` Compose service, host `./data/`
is mounted at `/lab/data/` (so pass `/lab/data/structures/...` to `--out`),
`./examples/` is mounted read-only at `/lab/workbench/examples/`, and
`./config/` is mounted read-only at `/lab/workbench/config/`.

The key is read from the process environment (`NVIDIA_API_KEY`) by `regen
boltz2`; `regen fold-nvidia` falls back to the ignored host `.env` only for
convenience. The one-off `remote-fold` Compose profile can inject it without
putting it in command arguments. An NGC container key is not a hosted API key.

Before live use, rotate the previously exposed key privately, review the
NVIDIA API Trial Service Terms, Community Model License, upstream licenses,
retention, quota/cost, and input sensitivity. Do not paste keys into chat,
fixtures, notebooks, manifests, or receipts. Two public 2026-10-03 OpenFold3
benchmark runs (`1UBQ` and `1YCR`) were executed via `regen fold-nvidia` (see
[DOCKING.md](../DOCKING.md)); by contrast, **no live NVIDIA Boltz-2 inference
has been run from this checkout** (`regen boltz2` tests are offline/mocked,
with loopback-only redirect tests).

## Colab (opt-in CLI wrapper & manual notebook, never auto-invoked)

Colab remains strictly **manual and opt-in** (never exposed in
`tools/regen_mcp.py`, `.mcp.json`, or Research Desk). Three supported ways to
use it:

1. **Headless opt-in ADC CLI wrapper (`tools/colab_dispatch.py`):** Uses the
   workspace's headless `colab --auth adc` CLI with `COLAB_CLI_PUBLIC_API=0`
   (tunnel API). The wrapper is pure Python stdlib and enforces fail-closed
   safety guardrails:
   - **Single-active-GPU policy:** Runs `colab --auth adc sessions` and `usage`
     preflight before creating any runtime; fails closed if another repository's
     GPU session is active (`ActiveSessionError`).
   - **Named session lifecycle, never `stop --all`:** Runs
     `new -s <session>` -> `upload` -> `exec --timeout 0 -f <script>` ->
     `download` -> `stop -s <session>` inside a `try/finally` block, verifying
     `sessions` is empty afterward. `--all` is prohibited.
   - **Strict upload allowlist & secret scan:** Allows only regular files under
     `studies/`, `examples/`, `notebooks/`, `tools/`, or `data/` (blocking
     `.env`, hidden files, credentials, `projects/`, symlink escapes, and any
     file or archive member matching secret patterns), and strips vendor API
     keys from the child process environment.
   - **Bounded batches & receipts:** Caps execution at `<= 45 min` locally
     while passing `--timeout 0` to `colab exec` (avoiding the CLI's default
     30 s silent-output timeout), records `runtime_observed`, file SHA-256
     digests, start/end CU balance and delta, and emits a
     `structure_compare.py`-compatible list-shaped `manifest.json` under
     gitignored `data/`.
2. **By hand in the browser:** open `notebooks/openfold3-colab.ipynb` in Colab,
   choose an A100 GPU runtime, run the cells (`openfold3==0.5.1` + SHA-256
   verified `of3-ob-2025-06-30-174k.pt`), and download the result zip with its
   list-shaped `manifest.json`.
3. **Through the headless ADC Colab MCP server (for split-stage TalkFold GPU runs):**
   The workspace's headless ADC Colab MCP server (`colab_sessions`, `colab_usage`,
   `colab_new`, `colab_upload`, `colab_exec`, `colab_job_status`,
   `colab_download`, `colab_stop`) powers the **TalkFold** natural-language
   distogram steering workflow (`holymollyhao/talkfold`, `arXiv:2612.45825`,
   `LicenseRef-MITNC-1.0`, non-Anthropic backends only). Run
   `regen talkfold validate SPEC.json` and
   `regen talkfold plan SPEC.json --gpu L4 [--json]` alongside standalone
   `tools/talkfold_colab_runner.py`: Colab GPU (24 GB `L4` recommended for
   Boltz-2 `bfloat16` TTO backprop; `T4` fallback for compact targets) runs
   `--stage cache` (`Boltz2Runner.dump_baseline()`) and `--stage steer`
   (`verify_edit_json()` + `Boltz2Runner.steer_and_rollout()`) with SHA-256
   verification of both `mols.tar` and `boltz2_conf.ckpt` and zero LLM API keys
   uploaded to Colab. Constraint generation (`edit.json` matching upstream
   `holymollyhao/talkfold`'s `verify_edit_json` schema against `token_map.json`
   and `di0_lite.npz` from `talkfold_cache_bundle.tar.gz` — or an empty
   `{"clauses": [], "free_residues": []}` no-op control) stays strictly on the
   host. Package completed outputs with
   `regen talkfold package RAW_DIR_OR_TAR --spec SPEC.json --out data/structures/talkfold/RUN_ID [--reference-pdb REF.cif] [--colab-cu-json CU_AUDIT.json]`
   (where optional `CU_AUDIT.json` uses flat keys `session_name`, `gpu`,
   `start_balance_cu`, `end_balance_cu`, `cu_delta`, `sessions_clear_after`,
   `elapsed_wall_seconds`), then inspect the verified bundle read-only inside
   ResearchDesk **Models & tools**.
4. **Browser-attached `googlecolab/colab-mcp` bridge:** For interactive browser
   notebooks rather than headless ADC sessions, install `uv`, add the pinned
   opt-in `colab` entry from [notebooks/README.md](../notebooks/README.md) to
   your local `.mcp.json`, start the client locally, and open a Colab notebook
   in the browser.

```bash
# Run from a host/workspace shell where `colab` (PATH, ~/.local/bin/colab, or --colab-bin)
# and Google ADC credentials exist — NOT inside the unauthenticated workbench/mcp containers.

# 0 CU preflight check (exits 0 when clear, 3 when another GPU session/assignment is active)
python3 tools/colab_dispatch.py preflight

# 0 CU dry-run validation (checks upload allowlist, secret scan, writes dispatch_receipt.json to a fresh --out)
python3 tools/colab_dispatch.py run -s regen-smoke --gpu T4 \
  --script studies/colab-wave1-complex-folding-2026-12-27/smoke_t4.py \
  --download /content/t4_smoke_result.json:t4_smoke_result.json \
  --out data/structures/colab-smoke-dry --dry-run

# Verify a downloaded list-shaped manifest.json (emitted on live runs with >=1 successful --download)
python3 tools/colab_dispatch.py verify-manifest data/structures/colab-wave1-t4-smoke/manifest.json
```

Each invocation requires a fresh `--out` subdirectory under gitignored `data/`
(or `$REGEN_DATA`); `dispatch_receipt.json` is always written there (and live
runs also write a pointer receipt under `$REGEN_DATA/provenance/`), while
`manifest.json` is emitted on live runs that successfully download at least one
file (skipped on `--dry-run` or `--no-manifest`).

The Colab VM is **ephemeral and kernel-local**. It does not see `data/`, `.env`,
this repo, or any host credential. Upload only **public PDB/UniProt sequences,
structures, and pinned scripts** — especially when using the public
ColabFold/MMseqs2 MSA server — and never upload `.env`, vendor API keys
(`NVIDIA_API_KEY`, `JAPANFOLD_API_KEY`, `OMTX_API_KEY`, `OPENAI_API_KEY`,
`GEMINI_API_KEY`, Modal/HF tokens), or private biological data. Always download
structures, manifests, and SHA-256 receipts before stopping the session.

**Burn-rate calibration and CU governance:** Compute units are metered and
observed burn rates vary by accelerator shape (for example, T4 High-RAM around
`~2.17 CU/hr` in workspace snapshots, while A100 80 GB and H100 burn faster;
prefer A100 80 GB over H100 unless 80 GB A100 throughput is demonstrably
insufficient). Always inspect `python3 tools/colab_dispatch.py preflight` (or
`COLAB_CLI_PUBLIC_API=0 colab --auth adc usage`) before and after each
batch, set an explicit per-wave CU ceiling, keep batches `<= 45 min`, and omit
`--high-mem` on `L4` (single-shape runtime). Unparseable CU balances at run
preflight or postflight fail closed, and a run whose observed postflight CU delta
exceeds `--max-cu-budget` is marked failed (exit 2) even when the remote script
exited zero; the budget check can only act after teardown because spend is
measured from the surrounding usage balance. In the 2026-12-28 Wave 1 study
([studies/colab-wave1-complex-folding-2026-12-27/README.md](../studies/colab-wave1-complex-folding-2026-12-27/README.md)),
`A100`, `H100`, `G4`, and `L4` temporarily returned HTTP 503 capacity errors
(`0 CU` charged), while `T4 --high-mem` (`15.36 GB VRAM`, `51.0 GiB RAM`,
Python `3.13.18`) completed both open-weight `OpenFold3 0.5.1` (adaptive
`low_mem`/`32-true` runner YAML) and open-weight `Boltz-2 2.2.1` (`--no_kernels`
in an isolated `uv` Python `3.12` venv) for `4.14 CU` net (`<= 80 CU` ceiling).
This open-weight Colab execution is separate from `regen boltz2` (NVIDIA hosted
NIM), which remains offline/mocked only in this checkout. In the subsequent
2026-12-29/30 Wave 2 study
([studies/colab-wave2-senolytic-docking-md-2026-12-29/README.md](../studies/colab-wave2-senolytic-docking-md-2026-12-29/README.md)),
`CPU --high-mem` (`~0.26 CU/hr`, 8 vCPU) ran orthogonal `GNINA v1.3.3` Vina +
3D-CNN redocking and cross-docking (`~0.37 CU` dedicated share), and standard
`T4` (`~1.32 CU/hr`) ran 6 explicit-solvent `2.0 ns` OpenMM CUDA MD trajectories
(`1.65 CU`; `~2.02 CU` direct Wave 2 spend, `8.50 CU` gross account-wide pool
span across the 6-hour window, well under the `45.0 CU` Wave 2 ceiling). In the
2026-12-31 Wave 3 TalkFold control study
([studies/colab-wave3-talkfold-steering-2026-12-31/README.md](../studies/colab-wave3-talkfold-steering-2026-12-31/README.md)),
a single reused `T4 (HIGH_RAM)` Colab MCP session (`~2.12 CU/hr` observed
average / `~2.17 CU/hr` snapshot, after `L4` allocation timed out at 3 min) ran
all 3 Boltz-2 v2.2.1 caches + cached ColabFold MSAs, 6 steered rollouts, and 3
copied NO-OP controls (`18` steered + `9` unsteered NO-OP samples + `3`
baselines, `0` OOMs) for `4.4709 CU` (`<= 15.0 CU` ceiling, `0` VMs active
afterward), with Biopython `1.89` PDB scoring performed locally in an ephemeral
`/tmp` virtual environment and mixed prespecified gate outcomes (`CCR5` 5/5
pass; `BCL-xL` `baseline_already_near_target` + bidirectional pass; `TadA-8e`
failed forward/bidirectional thresholds — see study README). All
Colab structural predictions, docking/CNN scores, short MD trajectories, and
Boltz-2 affinity-surrogate scores remain strictly `in_silico_or_synthetic_only`
(`confirmatory_claim_allowed: false`,
`clinical_or_cosmetic_intervention_authorized: false`,
`scientific_review: not_established_by_this_tool`) and are never measured IC50,
Ki, or Kd values.

## Modal (documented, not auto-invoked)

Modal runs an OCI image on serverless GPUs. The realistic workbench use is a
self-hosted OpenFold3 NIM on an L40S-class card, not a remote MCP tool. The
published L40S, CPU, and memory rates give a rough **$2.84 per billable hour**
(about $0.047/minute) before startup, parameter download, storage, or region
premium. At $30/month of Starter credit that is roughly ten GPU-hours if
nothing else consumes the allowance, not a measured cost per prediction.

Operational rules:

- Put `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET` in Modal secrets or the local
  Modal profile, never in this repo. API tokens use `ak-` and `as-` prefixes;
  proxy tokens use `wk-`/`ws-` and are not interchangeable.
- `scan_secrets.py` already recognizes the `ak-`/`as-` pair, plus NVIDIA,
  JapanFold, and OMTX prefixes, so a pasted token should fail a staged scan.
- Set a workspace budget, keep the container warm only for a campaign, and
  scale to zero. Modal bills application load and the default 60-second
  post-request retention.
- NIM developer-program licensing covers research/development/testing;
  production use is a separate NVIDIA AI Enterprise discussion.

## JapanFold and OMTX

JapanFold is the clearest public low-cost API: async job IDs, $0.26 per
processor-hour with no queue charge, a $100 starter credit, and 30-day file
retention. Its current `openfold3` route rejects small-molecule ligands;
`openbind` is the separate ligand-capable checkpoint. It publishes a
1664-residue live limit. Use `regen fold-japanfold submit|wait|collect` with a
new output directory; `--no-msa` avoids the external MSA server for a
single-sequence fold.

OMTX's public route list includes asynchronous OpenFold3 jobs; the configured
account's authenticated pricing manifest returned $1.50 per job on 2026-10-03.
Treat that as a dated snapshot. The OMTX virtual-cell adapter (`regen omtx`)
requires HTTPS, refuses redirects, polls only the same origin, and reads
`OMTX_ENDPOINT_URL` and `OMTX_API_KEY` strictly from the process environment
(never `.env`).

### Verified vendor APIs vs custom opt-in wire contracts

- **Verified vendor APIs / documented schemas:** `regen fold-nvidia` (NVIDIA
  BioNeMo NIM OpenFold3, with 2026-10-03 `1UBQ`/`1YCR` benchmark runs),
  `regen boltz2` (NVIDIA BioNeMo NIM Boltz-2 schema; offline/mocked only),
  `regen fold-japanfold` (JapanFold OpenFold3 async API, with 2026-10-03
  `1UBQ`/`1YCR` benchmark runs), and `regen biohub` (public CELLxGENE Discover
  API).
- **Custom opt-in endpoint wire contracts:** `regen cellgemma`, `regen vc`
  (`arc-state-st`, `arc-state-se`, `arc-stack`, `tahoe-x1`, `luna`,
  `c2s-scale`, `bionemo-nim`), and `regen omtx` (`omtx-screen-request/1`
  wrapping `/v2/hub/<model>/start` + async polling). These use custom
  request/response JSON contracts against explicit opt-in endpoint env vars
  (`CELLGEMMA_ENDPOINT_URL`, `ARC_STATE_ENDPOINT_URL`, `ARC_STACK_ENDPOINT_URL`,
  `TAHOE_X1_ENDPOINT_URL`, `LUNA_ENDPOINT_URL`, `C2S_SCALE_ENDPOINT_URL`,
  `OMTX_ENDPOINT_URL`, `BIONEMO_NIM_ENDPOINT_URL`) and have no live hosted
  runs in this checkout.

## Secrets and verification

| Secret | Accepted by | Prefix | Where it belongs |
|---|---|---|---|
| NVIDIA API Catalog key | `regen fold-nvidia`, `regen boltz2`, NVIDIA NIM routes | `nvapi-` | host `.env` or injected process env |
| JapanFold key | `regen fold-japanfold` | `jf_live_` / `jf_test_` | host `.env` |
| OMTX key & endpoint | `regen omtx`, OMTX virtual-cell adapter | `omtx_` (`OMTX_API_KEY`) | process env (`OMTX_API_KEY`, `OMTX_ENDPOINT_URL`) |
| Opt-in virtual-cell / NIM endpoints | `regen cellgemma`, `regen vc` | — | process env (`*_ENDPOINT_URL`) |
| TalkFold Boltz-2 cache & host LLM keys | `regen talkfold` (`status`, `run-local` on host only) | `sk-` / `AIza` (optional API keys) | process env (`TALKFOLD_BOLTZ2_CACHE`, `OPENAI_API_KEY`, `GEMINI_API_KEY`); never read `.env`, never upload keys to Colab; `ANTHROPIC_API_KEY` forbidden & stripped per `LicenseRef-MITNC-1.0` |
| Modal token ID/secret | Modal CLI/SDK | `ak-` / `as-` | Modal profile or secret |
| NGC container key | Local NIM image pulls only | — | host `.env` or `docker login nvcr.io` |

No key belongs in a notebook, request JSON, fixture, manifest, receipt, or git.
`.env` stays ignored. Any hosted result remains an in-silico hypothesis; none of
these routes establishes binding, efficacy, safety, or rejuvenation.

## Related pages

- [DOCKING.md](../DOCKING.md) — docking, OpenFold3, hosted folding, benchmarks
- [MANUAL_ACCOUNTS.md](../MANUAL_ACCOUNTS.md) — account setup and paid limits
- [notebooks/README.md](../notebooks/README.md) — Colab-on-demand pattern
- [MCP_SETUP.md](../MCP_SETUP.md) — local MCP client wiring
