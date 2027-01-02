# Regen Workbench

This is a personal hobby and learning project, developed with substantial
assistance from AI coding tools.

The [public ResearchDesk edition](PUBLIC_RESEARCH_DESK.md) exports curated
research progress and linked reports as a static GitHub Pages site. The
complete editable research workspace uses the local Python service.

Local Docker lab that covers most of the ChatGPT “Scientific Research”
plugins and DeepMind Science Skills **without** putting those vendors in
the loop for every lookup.

It is meant to be the computer that Codex / Grok Build / Antigravity
drive, instead of their small cloud sandboxes.

Research direction: prioritize exploratory molecular modeling, simulation,
and direct gene-expression and compound-data analysis for aging and
regeneration. See [Research philosophy and priorities](RESEARCH_PHILOSOPHY.md)
for the owner's ambitions and approach to scrutinizing evidence and bias.

The [dental-regeneration research track](studies/dental-regeneration-2026-10-09/README.md)
adds desk areas for teeth/gums/periodontal attachment and organoid/stem-cell
construct function. It records component-level evidence, conflicting clinical
endpoints and ten starter campaigns, including separate iPS-derived
periodontal-ligament-like cell, rat-defect and root-preseeded reattachment
tracks. The [tooth-position durability plan](studies/periodontal-attachment-restoration-2026-10-11/POSITION_STABILITY_METROLOGY_PLAN.md)
now specifies a repeatability-first measurement gate and a small known-pose
analysis runner for determining whether an injured tooth stays near its
declared baseline after temporary support is removed, plus a randomized
known-pose acquisition schedule, a post-measurement key join, and file-hash
receipt for a future phantom study. The independent
[in-situ trauma-repair blueprint](studies/periodontal-attachment-restoration-2026-10-11/IN_SITU_TRAUMA_REPAIR_BLUEPRINT.md)
separates tooth-position restoration from attachment regeneration and records
the remaining post-support durability gap. The independent
[base-editing-hub](https://github.com/dylanstechmann/base-editing-hub)
repo (successor to `base-editing-evidence`, keeping legacy receipt slugs for
pinned checks) provides general CRISPR/base-editing modality guides
([regenerative medicine & aging](https://github.com/dylanstechmann/base-editing-hub/blob/main/applications/regenerative-medicine-and-aging.md)),
in-silico PAM/window/bystander analysis, and genome-editing evidence-scope and
cell-count denominator audits.

The [native PDL matrix audit](studies/dental-regeneration-2026-10-09/PDLSC_MATURITY_MATRIX_AUDIT.md)
and [fixed-marker screen](studies/dental-regeneration-2026-10-09/PDLSC_NATIVE_MARKER_SCREEN.md)
now describe two public tissue records with explicit barcode-screen sensitivity.
Source linkage and unknown donor mappings remain visible in the reports.

The [paired transient-reprogramming analysis](studies/aging-state-2026-10-11/AGING_REPROGRAMMING_PAIRED_ANALYSIS.md)
maps all 95 GSE165177 RNA-seq columns to GEO sample records, then compares a
four-collagen transcript panel within donor, experiment and induction duration.
It separates during-induction intermediates from post-withdrawal fibroblast
endpoints and keeps repeated experiment blocks out of the donor count. The
follow-up checks those four genes in 133 healthy GSE113957 fibroblast records:
three show negative adult age correlations, but all four are near-flat in the
sampled ages 37–60. This is a limited, marker-only expression analysis, not an
age-clock or organism-level rejuvenation claim.

The [biomedical development roadmap](ROADMAP.md) prioritizes ectogenesis model
verification, reviewed organoid measurements, portable ResearchDesk dossiers
and concrete empirical milestones across the companion methods repositories.
The [research programs](RESEARCH_PROGRAMS.md) develop the next questions toward
artificial gestation and durable youthful function, with competing explanations,
eligible dataset candidates, repository ownership and release gates.

## Interactive research desk

The [research desk](RESEARCH_DESK.md) adds editable hypothesis blueprints,
literature/registry/web searches, explicitly tagged anecdote and vendor-claim
intake, PubChem structural neighbors, small-molecule analog enumeration,
property comparisons, and reproducible RDKit conformer runs. Existing API
keys stay in the gitignored `.env`; the browser receives configuration flags
and research results, never credentials.

```powershell
docker compose -f compose.research.yaml up -d --build
```

Open [http://127.0.0.1:8092](http://127.0.0.1:8092). This lightweight service
runs standalone and does not require the full scientific/folding image or sibling
repository checkouts. Runs and saved observations stay under
`data/research-desk/`; fetch receipts remain under `data/provenance/`. The
default priorities are somatic mutation repair, engineered tissues and
nanomedicine, followed by organs, senescence and structural restoration.

### CZI BioHub / CELLxGENE public metadata

`regen biohub` provides a narrow, keyless CELLxGENE Discover adapter and a static
BioHub resource catalog. It does not add a Census/H5AD client, MCP tool, bulk
download, model execution, or generic remote runner. Census, Virtual Cells
Platform, MLflow, model, and benchmark entries are link-only; model-specific
licenses and terms still require review.

```bash
python -B tools/regen.py biohub resources --out data/provenance/biohub/resources-new
python -B tools/regen.py biohub collection 63d03351-06be-478e-a0db-f7a653b6b19b --out data/provenance/biohub/collection-new
```

Both commands require a new nonsymlink directory below the ignored
`data/provenance/biohub/` root. `resources` performs no fetch and writes no
receipt. `collection` performs only the fixed public detail GET, then writes
`source.json`, a deterministic `manifest_only` manifest, and a real-fetch
receipt. UUID search uses that detail endpoint; text search uses only the
PUBLIC list endpoint and client-side matching. List stubs may omit dataset
titles and cell counts, but never identities, versions, or H5AD assets. Bounds
include 1,000 collections per list response, 500 datasets per collection, eight
H5AD assets per dataset, and 1–10 hits per provider query. ResearchDesk keeps
its separate 1–8 provider selection cap.

The manifest retains declared remote sizes, not observed local sizes. It always
marks `downloaded: false`, `asset_fetch_attempted: false`,
`measurements_imported: false`, and `scientific_review: not_established`.
Source/attribution review remains required despite the portal policy link.
Unit, provider, CLI, and exchange transport tests are mocked except for the
single successful public validation below; no asset URL is called and no H5AD
bytes or measurements are imported or scientifically reviewed.

**Observed public metadata validation (2026-11-16):** the final confined GET of
`https://api.cellxgene.cziscience.com/curation/v1/collections/63d03351-06be-478e-a0db-f7a653b6b19b`
returned HTTP 200 at `2026-11-16T02:57:23.016303+00:00`. Strict parsing retained
collection version `60d22a69-22f7-41d5-b704-fd77b3d2d83d`, six datasets, six
H5AD asset descriptions, and 3,004,233,496 declared remote bytes. The ignored
outputs are `data/provenance/biohub/public-collection-smoke-2026-11-16/source.json`
(30,486 bytes; SHA-256
`9254d95524241d4110c8b9627f5dd1564e4c035c87810e88d578757994ef8688`) and
`manifest.json` (20,542 bytes; SHA-256
`6503b1fd857c0ff3d99b24f1e9e9391f17706af4819bf7878a13bb4367847475`).
Receipt: `data/provenance/1794797843049417721_cellxgene.json`. These hashes cover
metadata JSON only, not H5AD content. The directory contains exactly those two
JSON files and no H5AD file. NVIDIA hosted inference was not run in this phase.

The **Study design** view stores content-hashed, append-only question,
dataset-card, analysis-plan and `rerun_spec` revisions. Dataset metadata includes
source-file inventory, unit hierarchy, exact quantities, missingness and
exclusions; plans link exact revisions and require competing predictions and a
falsifier. `rerun_spec` records are immutable declared metadata for the one
allowlisted entry point (`regenbench-regress/1`): a bare producer repository
name, pinned 40-hex commit, relative input/receipt paths with SHA-256 digests,
and validated arguments. The Desk exports at most 16 current specs and never
executes them. The records are included in dossier exports. Their presence does
not establish source review, data eligibility or a completed analysis.

Three further record types **freeze a plan before it is run**. A *plan freeze*
pins one plan revision, the question and dataset-card revisions it links, a
method revision and a development / final-test split. A *holdout-access ledger*
is a hash-chained list of every recorded touch of those groups. An *evaluation
binding* checks one sibling-repository receipt (regen-benchmark-kit metrics, or a
generic receipt format) against the freeze: pinned inputs, the same split,
whether a sealed group was used in training, producer-reported overlap, the
method revision and timing. From these the Desk derives a claim state such as
`holdout_sealed`, `single_final_evaluation_recorded`,
`holdout_reused_not_independent` or `retrospective_not_confirmatory`. This is
procedural bookkeeping. The freeze clock, the "results already inspected" answer
and ledger actors are self-reported; a binding does not show that an analysis was
correct or that a receipt is genuine; nothing here runs a model. The
[worked example](studies/frozen-evaluation-example/) applies it to the committed
NIST iPSC benchmark receipt (a retrospective, development-only record: its
leave-one-well-out design cannot be a final test of any well) and to one labeled
synthetic fixture.

### Verify an exported dossier somewhere else

A dossier export carries `reproduction-plan.json` beside its inventory: the
checked-out workbench revision (with an explicit `unknown` when git is absent and
a flag when the working tree was dirty), the Python version, the dependencies a
rerun would need, the commands (including `rerun_check.py --dossier`), the hashed
inputs, the expected outputs, and its current `rerun_spec` declarations
(`rerun_specs`, with issues in `rerun_spec_issues`; both are always present,
possibly empty). Workspace-referenced input or receipt bytes under `data/`,
`studies/` or `projects/` that match their declared SHA-256 are archived as
`rerun/<32-hex revision_id>/{input,receipt}/<basename>` and listed as plan inputs;
paths under private `data/research-desk/` are not archived, and invalid specs,
missing/refused reads or hash mismatches become explicit issue entries rather
than silent drops.

`regen verify-dossier <archive.zip>` checks that archive on its own, using only
the Python standard library, so a reviewer needs neither this repository nor the
machine that exported it:

```bash
python tools/verify_dossier.py path/to/dossier.zip --strict --json
```

It rejects unsafe member paths, symlink entries, duplicate members and oversize
files before reading them, recomputes every SHA-256 against the inventory,
requires the core documents, and checks that each linked experiment manifest and
model receipt declared in `dossier.json` resolves to the exact bytes archived
alongside it. Relocating or renaming the archive does not affect the result.

The report keeps these statuses apart: `bytes_verified` (archive integrity),
`ancestry_resolved` (declared sources resolve inside the archive),
`scientific_lineage` (the archived research revisions re-hash to their declared
content hashes; plan-freeze pins resolve to unchanged revisions inside the
archive; each ledger hash chain is intact; the exported claim state matches a
recomputation), `scientific_review` (always `not_established_by_this_tool`) and
`reproduction` (default `not_attempted`). It also carries `rerun_specs`,
`reproduction_report` and `reproduction_requirements` blocks.

`reproduction` stays `not_attempted` without a supplied report — verifying an
archive is not rerunning an analysis. A dossier may declare portable
`rerun_spec` records (one allowlisted entry point, `regenbench-regress/1`, at most
16 specs, from a pinned producer commit).
`python tools/rerun_check.py --dossier <archive.zip> --producer-root <dir> --out <new report.json>`
reads `reproduction-plan.json` (which must have a non-empty `rerun_specs` list; an
archive without one cannot use `--dossier`), takes each declared path from an
exact archive member or producer source extracted at the pinned commit
(hash-checked either way), and fails explicitly as `could_not_run` on missing,
private, unsafe or hash-mismatched inputs. Even archived input/receipt bytes do
not remove the need to extract producer source with `git archive` to run code.
`--producer-root` is the parent directory holding one non-symlink git checkout
per producer repository (for example `regen-benchmark-kit`) containing the pinned
commit and its dependencies; it defaults to the current directory. Passing that
report with `--rerun-report <report.json>` binds a matching single-spec or
dossier report and surfaces its status in a separate `reproduction_report` block
(and as `reproduction`), while `bytes_verified`, ancestry, `scientific_lineage`
and `scientific_review` remain separate. Every declared spec must be covered
exactly once and `rerun_specs.status` must be `declared`; an unmatched or invalid
report warns and leaves `reproduction` as `not_attempted`. The report is
self-reported, unauthenticated agent/reviewer-supplied JSON; matching fields do
not prove `rerun_check.py` actually ran, and binding it is not scientific review.

Lineage needs `frozen_evaluation.py` beside the verifier and is `not_checked`
without it. `python tools/verify_dossier.py` needs `rerun_check.py` and
`archive_collector.py` beside it to validate/bind rerun specs; without a
compatible `rerun_check.py`, `rerun_specs.status` is `not_checked` with a warning
and reports cannot match. `--strict` also fails on members the inventory does not
declare, on run outputs that did not match their run manifest at export time, and
on an archive whose index lists source files excluded at export (a symbolic link,
a special file, an oversize or concurrently changed file); without it, those are
reported as warnings.

The dated [API and chemistry campaign report](RESEARCH_RUN_2026-09-28.md) is a
historical snapshot:
57 runs, 173 provider records before deduplication, 236 verified artifact
hashes, four compared dipeptides, six structural hypotheses and 30 converged
conformers. Run counts are not independent studies or efficacy evidence.

New local activities: [compare expression datasets and explore compound
conformers](EXPLORATION.md), with runnable examples, sensitivity diagnostics,
3D SDF outputs, and reproducible input/parameter records. Use
`regen expression-contrast --help`, `regen compound-screen --help`, and
`regen pipeline --help` (chained contrast -> source-labeled module scoring -> grouped, fold-local benchmark evaluation with cryptographic provenance wiring).

Structure-based exploration includes local, provenance-recorded Vina and
optional GNINA CNN-rescoring CLI/MCP runners plus an on-demand OpenFold3 preview
container profile. GNINA is installed explicitly into the shared cache with a
version-pinned, checksum-verified asset. See [DOCKING.md](DOCKING.md) for input
preparation boundaries, commands, and the status of the other small-molecule
and protein/peptide docking engines. The control-aware docking benchmark
reports active/inactive-control ROC AUC, enrichment, and optional
symmetry-aware pose RMSD; it does not claim biological activity. OpenFold3
predicts complex structures; it does not replace docking.

The separate `regen boltz2 predict REQUEST.json --out
data/structures/boltz2/NEW_DIR` CLI supports a strictly bounded hosted Boltz-2
MVP: one protein, zero or one ligand, one inline mmCIF diffusion sample, and
optional ligand-affinity prediction. It refuses redirects, never automatically
retries a POST, preserves the complete bounded raw successful response, hashes
local artifacts, and retains parallel score/model arrays without positional
best-sample selection. Affinity output is predicted, not measured IC50/Ki/Kd.
Run directories stay under ignored `data/structures/boltz2/`; failures retain
only canonical request/status artifacts and a sanitized local receipt. There is
no MCP, ResearchDesk, Bioprint exchange, or generic provider integration.

**Validation status:** all Boltz-2 requests, responses, and hosted transport
paths in the tests were offline/mocked, with loopback-only redirect tests. No
NVIDIA network call or hosted inference was run, and no key was used. Hosted
model version (`null` in manifests), service limits, MSA behavior, runtime,
charges, and inference results were not observed. Any future live use requires
private key rotation and prior terms/data-flow review; see [DOCKING.md](DOCKING.md)
and [MANUAL_ACCOUNTS.md](MANUAL_ACCOUNTS.md).

Read-only virtual-cell and structural foundation-model routing is available via
`regen models catalog|route|check` (`config/foundation-models.json`), paired
with opt-in, pure-stdlib CLI request validators and adapters (`regen cellgemma`,
`regen vc`, and `regen omtx` backed by `config/virtual-cell-adapters.json` and
offline dry-run fixtures under `examples/virtual_cells/`). All model adapters
read endpoints and API keys strictly from explicit process environment variables
(never `.env`), confine outputs under ignored `data/virtual_cells/`, are never
invoked by MCP or ResearchDesk browser buttons, and remain bounded to
`in_silico_or_synthetic_only` (`scientific_review: not_established_by_this_tool`).

Opt-in **TalkFold** natural-language distogram steering (`arXiv:2612.45825`,
external `holymollyhao/talkfold` install only under `LicenseRef-MITNC-1.0` with
non-Anthropic backends only) is integrated via `regen talkfold
status|validate|plan|run-local|package|verify`, starter fixtures under
`examples/talkfold/`, and secret-safe split Colab MCP GPU execution
(`tools/talkfold_colab_runner.py`, keeping LLM API keys off Colab). Packaged
bundles under ignored `data/structures/talkfold/` are displayed read-only inside
ResearchDesk's **Models & tools** tab after fail-closed SHA-256 receipt
verification, remaining strictly `in_silico_or_synthetic_only`.

The mutation-repair pilot includes a deterministic regeneration script for
selected body-map, skin, and NanoSeq supplementary-table summaries. It verifies
all six workbook snapshots against pinned sizes and SHA-256 values before
writing aggregate tables; it does not model or demonstrate mutation repair.
See [`MUTATION_REPAIR_PILOT.md`](MUTATION_REPAIR_PILOT.md).

The pilot also includes a reproducible HGPS TEBV vasodilation benchmark. A
versioned 1.4 [experiment manifest schema](tools/schemas/experiment-manifest.schema.json)
links protocol, raw assay data, analysis/model, and calibration status;
`docker compose exec workbench python /lab/workbench/tools/validate_experiment_manifest.py PATH`
checks the schema, linked artifact IDs, safe repository paths, and local
SHA-256/byte counts. The current
public study has one HGPS donor, so its donor-held-out validation is marked
`not_testable`.

Manifests can also enumerate functional, cell-identity, viability,
genome-stability, adverse-effect, and durability outcomes as measured, planned,
not assessed, or unavailable. `not_assessed` means the study explicitly did not
collect that outcome; `not_available` means this manifest lacks supporting
evidence. A measured outcome must link to assay data, and all six domains must
be represented when this section is present.

Schema 1.3 also distinguishes measured, planned, and unavailable assays. A
measured assay must link its data artifact; planned or unavailable assays can
be described without inventing a raw-data link. ResearchDesk displays assay
status alongside its endpoint and sample-count description. The kidney
tubuloid cyst-induction image inventory is an example: the public archive has
images but no masks or object tracks in this local record, so the analysis is
marked unavailable pending reviewed annotations. Schema 1.4 records the model
system's species and developmental interval separately from run history, and
preserves imported runs with explicit current-analysis pointers. The local
annotation plan and the package's zero-mask receipt remain separate, hash-linked
records; re-imports append history instead of replacing previous outputs.

The [simulation-toolchain fixture](studies/simulation-toolchain/README.md) links
protocol constraints, synthetic media-planner observations, an illustrative
oxygen transient, and a synthetic calibration report across the sibling methods
repositories. Its local validator checks all artifact hashes. It is software
verification only and makes no wet-lab, physical calibration, or biological claim.

The synthetic [settlement-001 Research Desk contribution](docs/settlement-001.md)
(`tools/settlement_contribution.py`) vendors the canonical `settlement-scenario/1`
contract from `habitat-resource-sandbox`, computes a live Research Desk
bio/medical evidence-stream coverage summary (preserving separate availability,
byte-verification, and unrecorded scientific-review states), and emits
`examples/settlement-001/contribution.json` for the `medical-research` zone
(`evidence_desk` provider). All workload figures are synthetic declared
assumptions, unmodeled physical resources stay `not_assessed`, `BG-001..015`
remain UNRESOLVED, and `sustainability` remains `not_assessed`.

The synthetic [settlement-002 multi-site Research Desk contribution and handoff validator](docs/settlement-002.md)
(`tools/settlement_multisite.py`) vendors the canonical `settlement-scenario/2`
7-site contract from `habitat-resource-sandbox`, emits
`examples/settlement-002/contribution.json` across all 7 modeled sites (6 crewed
sites at `0.84` crew-h/day and `1.41` kWh/day; uncrewed `satellite-platform` in
remote static mirror-only mode at `0.0` crew-h/day and `0.24` kWh/day; 7
unmodeled resources `not_assessed` on every site; `deep-space-ship` deferred),
and provides `validate-desk-handoff` to check sibling `settlement-desk-handoff/1`
packets fail-closed (`scientific_review: not_established_by_this_tool`,
`confirmatory_claim_allowed: false`, `BG-001..015` UNRESOLVED, `sustainability: not_assessed`).

The synthetic [settlement-003 operations and longevity contribution](docs/settlement-003.md)
(`tools/settlement_operations_contribution.py` and `regen emit-settlement-003`,
using the byte-exact vendored `tools/settlement_operations.py` validator and
`examples/settlement-003/scenario.json` contract from `habitat-resource-sandbox`)
emits `examples/settlement-003/operations-contribution.json` for `medical-research`
with an `S0_software_only` `evidence_desk` software-agent capability (`40` h/wk
across the 8 non-deferred sites), 2 weekly Research Desk tasks (`3` h/wk
`S0_software_only` SHA-256 verification and `2` h/wk `S3_crew_judgement_only`
curation/governance across the 7 crewed and Rural Florida field sites), and 6
`literature_evidence_only` longevity links grounded in existing Desk/study files
(`BG-001..015` UNRESOLVED, `sustainability: not_assessed`, `deep-space-ship`
`exploratory_deferred`, no clinical or therapeutic claims).

The synthetic [settlement-004 operations and longevity contribution](docs/settlement-004.md)
(`tools/settlement_004_contribution.py` and `regen emit-settlement-004`, using
the byte-exact vendored `tools/settlement_004_contract.py` validator and
`examples/settlement-004/scenario.json` `settlement-operations-scenario/2`
contract from `habitat-resource-sandbox`) emits
`examples/settlement-004/operations-contribution.json` (`operations-contribution/2`,
`9` sites, `20` repositories) extending the `evidence_desk` software-agent
capability (`40` h/wk) across all 9 sites and the 2 weekly Research Desk tasks
(`3` h/wk `S0_software_only` + `2` h/wk `S3_crew_judgement_only`) across all 8
active crewed, field, and `comparative_transit_ledger` `deep-space-ship` sites,
adding structured `evidence_depth` grades (`2 × E1_in_vitro_or_correlative`,
`1 × E2_target_engagement`, `3 × E3_in_vivo_model`, `0 × E4_human_or_lifespan`)
to the 6 `literature_evidence_only` longevity links, and cross-linking the 5
newly integrated sibling longevity repositories (`anagen`,
`geroscience-compound-atlas`, `regen-benchmark-kit`, `senescence-module-score`,
`senolytic-likeness-screen`) while keeping `BG-001..015` UNRESOLVED,
`sustainability: not_assessed`, `physical_flight_ready: false`, and
`habitability_assessed: false`.

Subsequent synthetic operations and longevity waves extend the same
`evidence_desk` contract (`BG-001..015` UNRESOLVED, `sustainability: not_assessed`,
`scientific_review: not_established_by_this_tool`, zero `E4_human_or_lifespan`
claims):
- [settlement-005](docs/settlement-005.md) (`tools/settlement_005_contribution.py`,
  `operations-contribution/3`): adds `13` pending-review longevity links and
  negative-control/denominator-audit tracking across `14` active repos (`6`
  retired recorded read-only).
- [settlement-006](docs/settlement-006.md) (`tools/settlement_006_contribution.py`,
  `operations-contribution/4`): adds read-only virtual-cell catalog routing,
  epigenetic safety-denominator locking (`E1_in_vitro_or_correlative`), and the
  non-authorizing `examples/settlement-006/owner-s3-worksheet.json`.
- [settlement-007](docs/settlement-007.md) (`tools/settlement_007_contribution.py`,
  `operations-contribution/5`): adds `9` `in_silico_or_synthetic_only`
  `virtual_cell_tool_hooks` (`wet_lab_validation_required: true`,
  `clinical_or_therapeutic_authorized: false`) without elevating empirical
  `longevity_links`.

## What you get after bootstrap

| Layer | Contents |
|---|---|
| Workbench image | Python 3.11, JupyterLab, RDKit, Open Babel, Open-source PyMOL, Biopython, Scanpy, Nextflow, MAFFT/MUSCLE/ClustalO, BLAST, MMseqs2, Foldseek, HMMER, FastQC, MultiQC, seqkit, samtools, minimap2, AutoDock Vina, fair-esm, `regen` CLI |
| Sibling images (optional) | Official ColabFold CUDA image; OpenFold3 preview image on the `openfold3` profile |
| Volumes | `projects/` (git repos), `data/` (fetched files), `studies/` (reproducible analyses), `cache/` (weights) |
| GPU | `--gpus all` + 16 GB `/dev/shm` |
| MCP server | Allowlisted research tools exposed to MCP-capable coding agents |

What is **not** baked into the workbench image: OpenFold3 weights (cached on
first use by its optional profile), the optional GNINA binary (explicitly
downloaded into shared cache), DiffDock, RosettaDock, licensed commercial
suites, full AF2 genetic databases, RFdiffusion weights, or wet-lab robots.
See `MANUAL_ACCOUNTS.md` and `DOCKING.md`.

## Laptop prerequisites

- Docker Engine + Compose v2
- NVIDIA driver + [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) for GPU workloads
- Enough disk for images + caches (budget 40–80 GB the first week)

## Start

```bash
chmod +x scripts/*.sh tools/regen tools/regen.py tools/regen_mcp.py
./scripts/host-setup.sh
./scripts/bootstrap.sh          # start workbench, Jupyter, and MCP service
```

On Windows (PowerShell, no Git Bash/WSL needed):

```powershell
.\scripts\Host-Setup.ps1
.\scripts\Bootstrap.ps1          # start workbench, Jupyter, and MCP service
```

For GPU workloads, check GPU support and start with the GPU override:

```bash
./scripts/host-setup.sh --gpu
./scripts/bootstrap.sh --gpu    # also pull ColabFold
```

Then:

```bash
docker compose exec workbench bash
regen doctor
regen uniprot P04637
regen afdb P04637
regen pubmed "AK2 splice variant iPSC" --retmax 8
```

The default workbench starts without a GPU reservation. Use `--gpu` when
running GPU workloads; to enable GPU access on an existing installation,
run `./scripts/bootstrap.sh --gpu` again. The MCP service remains CPU-only.

Jupyter: http://127.0.0.1:8888 (loopback only; keep Jupyter's token enabled).

## MCP tools for coding agents

The startup script runs a dedicated `mcp` service without published ports,
host credentials, or a Docker socket. Configure Codex, Cline, or a local
Antigravity client that supports custom stdio servers
to launch the allowlisted stdio server through the laptop's Docker Compose
CLI. See [`MCP_SETUP.md`](MCP_SETUP.md) for client-specific setup.

Tools cover PubMed, EuropePMC, OpenAlex, UniProt, InterPro, Ensembl,
AFDB/PDB fetches, STRING, ChEMBL, PubChem, local sequence alignment, RDKit
descriptors, batch compound conformers, Vina docking and optional GNINA CNN
rescoring on prepared PDBQT files, docking validation, expression contrasts,
PyMOL rendering, fold routing, and diagnostics. The server also
exposes read-only MCP **resources**: the `tools.yaml` capability map and the
provenance receipt log, so agents can inspect what the workbench supports and
what data has already been fetched. The server has no arbitrary shell tool and
does not run folding models. Fetch/render calls write provenance under
`data/provenance/`.

Hosted OpenFold3 runs use a separate, one-off `remote-fold` Compose profile:
`regen fold-japanfold` for protein/RNA/DNA inputs and `regen fold-nvidia` for
native NVIDIA requests, followed by `regen compare-structures` for a reference
check. The profile reads only the two provider keys from the ignored host
`.env`, mounts `./config` and `./examples` read-only, mounts host `./data` at
`/lab/data` (so container `--out` flags use `/lab/data/structures/...`, saving
under ignored `data/structures/`), and exits after each command. It does not
expose inference through MCP or the research desk. See
[DOCKING.md](DOCKING.md) for commands, provider limits, and public benchmarks,
and [docs/COMPUTE_PROVIDERS.md](docs/COMPUTE_PROVIDERS.md) for the full route
matrix. Colab has an opt-in manual ADC CLI wrapper (`tools/colab_dispatch.py`)
and manual notebook (`notebooks/openfold3-colab.ipynb`), while Modal is
documented-only overflow; neither is auto-invoked or exposed via MCP or the
research desk.

Saved desk-run integrity can be checked without changing data or making
network calls:

```bash
python tools/research_audit.py --root data/research-desk
```

This fails on missing or malformed manifests, hash mismatches, unlisted files,
or orphan runs. Older saved runs from before manifest finalization was added
are reported rather than silently marked verified.

## How to use this with paid agents

1. Keep this container running.
2. Open the repo you want improved **inside** `/projects`.
3. Configure the selected agent with the MCP instructions in `MCP_SETUP.md`.
4. Paste `agent/AGENT_BRIEFING.md` as standing project guidance.
5. Review diffs and `data/provenance/`; keep one agent on a repo at a time.

Your 64 GB / 16 GB machine will beat a typical vendor sandbox on
Scanpy, RDKit, MSA, and modest folds. Their cloud box still wins at
unattended multi-hour jobs if you close the laptop — so do not start a
4-hour Boltz job on battery.

## Layout

```
regen-workbench/
  docker-compose.yml
  .dockerignore           # excludes secrets/data/projects from image context
  docker/workbench.Dockerfile
  tools/regen.py          # plugin stand-in CLI
  tools/regen_mcp.py      # allowlisted MCP stdio server (tools + resources)
  tests/test_regen_mcp.py # protocol/security tests
  MCP_SETUP.md            # Codex, Cline, Antigravity client setup
  config/tools.yaml       # capability map
  scripts/host-setup.sh   # Linux/macOS/Git Bash
  scripts/bootstrap.sh    # Linux/macOS/Git Bash
  scripts/Host-Setup.ps1  # PowerShell (Windows)
  scripts/Bootstrap.ps1   # PowerShell (Windows)
  agent/AGENT_BRIEFING.md
  agent/PROJECT_SEEDS.md
  MANUAL_ACCOUNTS.md
  projects/               # your GitHub checkouts
  data/                   # fetched biology artifacts
  cache/                  # model weights, ColabFold cache
```

## Development checks

The CLI and MCP regression tests use the Python standard library, mock remote
APIs, and do not require database credentials, a GPU, or the full scientific
image. From this repository in the shared workspace, run:

```powershell
docker compose -f ../compose.yaml run --rm --no-deps dev python3 -B -m unittest discover -s regen-workbench/tests -v
```

For a standalone checkout with Python 3.11+ available, run
`python -B -m unittest discover -s tests -v` from the repository root. The core
CLI and MCP suites use only the Python standard library; optional schema,
configuration, and chemistry tests additionally use `jsonschema`, `PyYAML`, and
`rdkit` when installed (skipped cleanly when absent).

The MCP server returns protocol errors for malformed resource requests and
unreadable resource files, keeping the session available for later requests.
Oversized input lines are discarded in bounded chunks. Individual resource
files are read only up to the output limit before a truncation marker is added.

Implementation notes: the signed Fridman score subtracts independently
control-adjusted raw DOWN expression from raw UP expression; training folds
normalize that contrast only after subtraction, matching the standalone
scorer's direction convention. Stage 3 honors the requested expression-bin count
and marker pseudocount. Simulation manifests validate in any sibling workspace,
while standalone contract tests require no sibling clone. Experiment manifest
version 1.0 remains supported; environmental fields require version 1.1.

## Frozen cohort check

`studies/frozen_cohort/PROTOCOL.md` is the estimand. The runner wires
`regen expression-contrast`, an explicit Welch/BH view, a GiWi window fixture,
and a group-aware morphology holdout. Age is aliased with donor on purpose.
A shared batch id is refused instead of scored. `atlas_link.json` carries the
phenotype manifest hash for a later compound-atlas citation. The hash is not
an activity label.

```bash
PYTHONPATH=tools python3 studies/frozen_cohort/run_study.py --out artifacts/frozen-cohort
```

The output directory must be new. The cohort is synthetic.

## License

Scripts in this folder are CC0. Third-party tools keep their own licenses
(RDKit BSD, PyMOL BSD-like open-source build, ColabFold / AF2 weights
Apache + DeepMind terms, Boltz separate, NCBI data use policies).
Read those before you publish a paper off this stack.
