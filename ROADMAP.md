# Biomedical development roadmap

Code and repository review: 2026-10-06. Prioritize stem cells, organoids and
tissue regeneration, with ectogenesis as a substantial theoretical research
area. This is an implementation plan; unchecked milestones are future work.

The [research programs](RESEARCH_PROGRAMS.md) connect this backlog to four
scientific programs: ectogenesis interfaces/transitions, functional tissue
regeneration, aging-state/identity confounding, and age-acquired damage/repair.
Their D1–D6 milestones extend R1–R5 through competing hypotheses, dataset
eligibility and frozen evaluation plans. New source/data candidates remain
proposed until qualified and reviewed.

## Current verified baseline and next milestone

ResearchDesk already has an ectogenesis blueprint, stage-aware campaign
starters, receipt-checked artificial-womb reports, experiment cards, append-only
imported analysis-run history, separate current pointers by analysis kind, linked
artifacts and dossier exports. It can display TEBV measured-data reanalysis
and import blinded organoid pilot/repeat-agreement audits. These capabilities
should be extended rather than rebuilt.

Existing integrity protections require transport/mechanics reports to match
their receipt's model family and annotation re-imports to compare the receipt
itself as well as outputs. Receipt and CSV interpretation use the same bounded
bytes that were checked and retained. The UI explains unavailable forecast
intervals and displays mechanics verification plus the seven-regime transport
matrix, including its near-degenerate case. Jobs already retain canonical
campaign/parameter submission snapshots. The Study design view now stores
content-hashed question, dataset-card and analysis-plan drafts, exact revision
links and stale-plan detection. Ectogenesis intake can now optionally hash
local source bytes beneath an explicit root and report matches without copying
the data. Plan freezes, a hash-chained holdout-access ledger and evaluation
bindings to sibling receipts (2026-10-07) record when a plan was pinned and how
a held-out group was touched. They are self-reported procedural bookkeeping, not
a review, and they bind a plan to a receipt file rather than to a job submitted
through the Desk. Source-review decisions, rights checks and binding of
Desk-submitted jobs to revisions remain open. The next
integrated milestone is one human-reviewed organoid measurement case carried
from source images through frozen masks, grouped evaluation and a portable
ResearchDesk dossier. In parallel, qualify placental/interface and paired
aging-state datasets and freeze one discriminating question for each eligible
pilot. Review agreement, morphology, model accuracy and biological function
must remain separately labeled.

## R1 — Preserve reviewed evidence and campaign revisions

- Store immutable source observations and campaign revisions, each with a
  content digest, source version/locator and reviewer identity/date/rationale.
- Pin a run or dossier to the reviewed revision, not just a mutable campaign
  ID. Preserve supersession and show changed links as stale until refreshed.
- Extend ectogenesis observations with actual species-specific intervals,
  explicit source class, measured endpoint, adverse/null results and excluded
  inference. A stage label alone is insufficient evidence for an interval.
- Keep conclusions and hypotheses distinct from source-transcribed facts.
  Repeated citations to one dataset do not create independent evidence.

**Acceptance:** rebuilding an archived dossier resolves its original campaign
and source revisions; revisions and reviewer decisions remain inspectable;
incompatible species,
stages or outcome contexts cannot silently become one comparison.

## R2 — Verify and reproduce a dossier outside this workstation

Coordinate the bundle contract with
[artificial-womb-models](https://github.com/dylanstechmann/artificial-womb-models/blob/main/ROADMAP.md).

**Progress (2026-10-07):** `regen verify-dossier` is implemented as a
standalone, standard-library-only verifier. It checks the inventory, member-path
safety, symlink entries, duplicate members and size limits before reading,
recomputes every SHA-256, requires the core documents, validates the document
shapes without a schema library, and resolves each linked experiment manifest
and model receipt declared in `dossier.json` against the archived bytes. Exports
now carry `reproduction-plan.json` with the workbench revision (explicitly
`unknown` without git, flagged when the tree was dirty), Python version, declared
verification and rerun dependencies, commands, hashed inputs and expected
outputs. The report keeps archive integrity, ancestry resolution, scientific
review and reproduction as separate statuses, and `--strict` fails on
undeclared members and run outputs that did not match their run manifest at
export time. Relocation and renaming do not change the result. Fifteen negative
and positive cases plus an end-to-end export check cover it.

A fifth status, `scientific_lineage`, was added later the same day. It re-hashes
every archived research revision, checks that plan-freeze pins resolve to
unchanged archived revisions, walks each holdout-access hash chain and
recomputes the frozen-evaluation claim state outside the Desk. Lineage problems
fail the overall `verified` flag and the exit code but do not flip
`bytes_verified`. The lineage checks need `frozen_evaluation.py` beside the
verifier; without it the status is `not_checked`, never silently passed.

- Done 2026-11-28: Desk search and PubChem exports now collect only the canonical
  `desk-fetch` receipts named by their retained snapshot results. Dossier metadata
  links each run/provider to the archived redacted snapshot and receipt bytes and
  records unavailable or refused receipts explicitly. Exact-byte retention requires
  a complete canonical declaration matching the source hash; malformed declarations
  still undergo redaction. The standalone verifier reconstructs expected lineage
  from original run results, independently recomputes both hashes, checks the
  receipt action/run/provider, and resolves its output only by safe basename within
  the declared run. Strict relocation, omission, false-legacy, result-binding,
  deletion, modification, wrong-binding and absolute-path cases are covered.
  These receipts attest the retained redacted, reserialized snapshots,
  not original wire bytes, source quality or scientific validity.
- Remaining: copy other source receipts into the archive when ancestry is claimed
  for a run output. Run outputs without declared snapshot references retain an
  explicit `not_declared`/`unavailable` state; no ancestry is fabricated.
- Include a reproduction plan with exact input locations, commands,
  environment and expected outputs. Verification and rerunning are distinct
  statuses; missing data/dependencies must be reported explicitly. **Implemented
  for the plan contract above.** The narrow standalone rerun harness
  (`tools/rerun_check.py`) recorded on 2026-10-08 supports one allowlisted entry
  point (`regenbench-regress/1`, `regenbench regress` from a pinned commit), reads
  no command from data, and reports a separate `rerun.status`. That recorded
  standalone run reproduced the vendored NIST receipt within tolerance
  (`studies/frozen-evaluation-example/derived/nist_rerun_report.json`); the
  2026-10-08 result stands as recorded and was not re-executed by later dossier
  work.
- Implemented 2027-01-02: immutable, content-hashed `rerun_spec` Study design
  records (strict JSON shape, portable bare repository name and relative input/
  receipt paths; declared metadata only, never executed by the Desk). Dossier
  exports always carry `rerun_specs` and `rerun_spec_issues`: stored specs that
  fail content hashes or portability become explicit issues (at most 200 entries),
  and at most 16 current specs are exported (extra current specs are omitted with
  one `too_many_specs` issue). Export pins matching workspace input/receipt bytes
  (first segment `data/`, `studies/` or `projects/`; private `data/research-desk/`
  is not archived) at the canonical
  `rerun/<32-hex revision_id>/{input,receipt}/<basename>` path with
  `rerun_artifact: true`; hash mismatches, missing files and refused reads
  become explicit issues without archiving, and an overlong rewritten path
  becomes an `invalid_archive_path` issue.
  `rerun_check.py --dossier ... --producer-root ...` requires a non-empty
  `rerun_specs` list (old plans without the key have none), resolves each path
  from an exact archive member first and otherwise from producer source
  extracted at the pinned commit, and runs the fixed `python -I -B` child. The
  verifier validates spec/issue shapes and canonical pinned bindings (external
  and producer-relative paths stay allowed), reports a `rerun_specs` block, and
  optionally binds a supplied single-spec or dossier report with
  `--rerun-report` into `reproduction` and `reproduction_report` (default
  `not_attempted`). Binding is separate from byte verification, ancestry,
  scientific lineage and scientific review.
- Remaining: more entry points; no automatic Desk-triggered rerun or status
  panel beyond the stored `rerun_spec` records and the verifier report; a local
  git producer checkout at `<producer-root>/<producer.repository>` containing the
  pinned commit and its dependencies is required (even when input/receipt bytes
  are archived); bound rerun reports are self-reported, unauthenticated JSON and
  matching fields do not prove `rerun_check.py` actually ran.
- Copy source receipts when ancestry is claimed, including the simulation
  receipt for observability and pilot/manifest/plan/mask bindings for
  annotation-derived records when licensed and authorized for the archive.
- Distinguish output integrity, resolved source lineage and human scientific
  review. A receipt hash is not proof that an annotation was accepted.

**Acceptance:** a relocated synthetic dossier verifies without the original
absolute paths and reproduces in a clean environment; changed/missing inputs
produce actionable failures. A real-data dossier declares licensed download
steps or private dependencies instead of pretending to contain them.

## R3 — Unify archive limits and strict integrity checks

**Progress (2026-10-07):** `tools/archive_collector.py` is now the one collector
for every archive entry. It applies safe canonical names (the same rule the
standalone verifier uses, kept in agreement by a test), duplicate and
case-variant detection, a 20 MB per-file limit, a 20,000-member limit and a
98 MB uncompressed budget that includes the reproduction plan and the index.
Each run-folder file is read once without following symbolic links or reparse
points, with the inventory hash computed from the exact archived bytes, and a
file that changes while being read is refused. Unsuitable run files are
excluded and listed in `archive-index.json` (`complete: false`); the verifier
warns, and fails under `--strict`. Thirty-five tests cover the collector, the
Desk export and the verifier's handling of a forged index.

- Done 2026-10-08: the run list and each run's `submission.json` in `export()` now
  go through the collector's single bounded read. A symlinked, oversized, unparsable
  or id-mismatched `run.json`, or an unsafe `submission.json`, is left out and listed
  in the dossier's `run_records_excluded` and the archive index (`complete: false`),
  and the submission's parsed content and its checked hash come from the same bytes
  (they were two separate reads before). Five tests cover it.
- Done 2026-11-15: experiment manifests, schemas and local artifacts now use the
  collector's bounded, no-follow regular-file read. One validation caches each
  canonical source, retains only local `analysis_output` bytes within the 98 MB
  output budget, and returns a frozen `ValidatedExperimentSnapshot` containing the
  exact manifest and selected output bytes. ZIP containers are read once and opened
  from memory; member names, duplicates and uncompressed sizes are checked before
  the bounded member read. Canonical source/member keys cache parsed directories and
  extracted members. A separate 98 MB validation-work ceiling, with source-cache and
  decompressed-byte sublimits, bounds unique validation reads without changing the
  retained-output budget. Malformed compressed streams become validation errors.
  ResearchDesk confines the selected manifest path lexically and passes it unresolved
  so original symlink components remain visible to the validator. It archives the
  snapshot bytes instead of reopening selected files, while retaining preflight,
  fresh revalidation and change detection. Invalid selected inputs fail before
  archive assembly.
- Remaining: the snapshot is not an atomic filesystem transaction. A same-size
  rewrite on a filesystem with coarse modification times can still evade the
  collector's during-read check, and no claim of absolute filesystem race immunity
  is made.
- Remaining: refused-versus-excluded policy is a design choice. A run folder
  with too many files or a total over budget refuses the export, while a single
  unsuitable file is excluded and flagged. Revisit if either proves wrong in use.
- Remaining: extend source-receipt collection beyond the narrow Desk snapshot
  references implemented in R2; do not turn this into generic provenance import.

**Acceptance:** every archive entry obeys the same rules, no partial archive
is presented as verified, and portable verification catches each negative case.
Met for the cases above; a rerun harness (D6) is separate.

## R4 — Make comparisons useful for researchers

- Replace manual artifact-ID text fields with validated selectors showing
  source, run kind, context, review state and stale-link warnings.
- Introduce typed quantities with units, missingness, calibration and
  independent-unit hierarchy (for example donor → well → image → object).
- Build side-by-side comparisons that retain model assumptions and simpler
  baselines, group counts and errors. Never silently pool species, stages,
  outcomes, scales or repeated observations.
- Deduplicate papers/datasets without deleting distinct measured outcomes.
  Prefer narrow, reviewable computations over adding a generic chat surface.

**Acceptance:** users can select compatible records without copying IDs;
incompatible records show why they cannot be pooled; plots/tables preserve
source locators, units, denominators and missing observations.

## R5 — Complete the organoid case end to end

The local `organoid-phenotyping` package is the methods owner. Its first
source is the [Bonn kidney-tubuloid dataset](https://doi.org/10.60507/FK2/OM25XQ)
and [associated study](https://doi.org/10.1186/s12860-026-00591-x).

1. Preserve the implemented load/save task-switch guards and polygon
   creation/removal; add completed-contour editing, genuine full-resolution
   review and dispositions for
   empty/ambiguous/unusable images. Zooming the current 1600-pixel overview
   does not recover source-image detail.
2. Freeze submitted masks; record independent review, adjudication and accepted
   revisions before calling geometry reviewed. Different pseudonyms alone do
   not demonstrate independent review.
3. Recover original well/ROI/scale/track metadata where possible; otherwise
   preserve missingness. Freeze preprocessing and group split before touching
   the final-test source kidney.
4. Run morphology and instance-level agreement with appropriate source-group
   denominators. Foreground Dice alone misses count and split/merge errors.
5. Link review audit, accepted-mask receipt, geometry receipt, grouped benchmark
   results and source/license card into one independently verifiable dossier.
   The D4 registry now accepts the package's development-only agreement-audit
   receipt through the `organoid-agreement/1` adapter; that binding records
   procedural annotation agreement, not a confirmatory or biological result, and
   the freeze clock remains self-reported.

**Acceptance:** a reviewer can follow every displayed number to the accepted
input, source field and declared grouping hierarchy. Source kidney IDs are
grouping identifiers, not verified donors; retain unresolved independence
and restrict inference when biological-unit identities are absent. Report
descriptive image geometry if original
measurement identities are unavailable; do not label it an exact reproduction
of the paper's selected-object analysis or a biological treatment effect.

## Supporting repositories: next empirical or engineering milestone

These packages retain separate histories and methods ownership. Their current
README/method reports were inspected; their analyses were not rerun for this
roadmap. Use source-linked receipts as the integration boundary.

| Repository | Next milestone | Completion evidence |
| --- | --- | --- |
| [regen-benchmark-kit](https://github.com/dylanstechmann/regen-benchmark-kit) | A second reviewed real benchmark beyond the limited three-well NIST case; group-safe regression uncertainty where group counts support it. | Frozen targets/splits, every prediction, equal-group errors and simple baselines; adequate independent units. |
| Local organoid-phenotyping | Review lifecycle, full-resolution annotation, first accepted-mask development case, then reproducible package publication. | Immutable reviewed masks, dispositions, source/scale/group provenance, clean-install example and linked dossier. |
| [organoid-oxygen-lab](https://github.com/dylanstechmann/organoid-oxygen-lab) | Measured oxygen profiles/uptake with explicit units, boundary records and repeat IDs; fit a limited parameter subset. | Withheld-profile evaluation, identifiability and data/parameter uncertainty. A source audit is the deliverable if no eligible data exist. |
| [perfusion-calibration-lab](https://github.com/dylanstechmann/perfusion-calibration-lab) | First eligible native measured-trace case; the existing intake audit found no eligible public traces. | Run-linked measurement evidence, retained exclusions, repeat and systematic uncertainty. Third-party analysis does not commission the user's pump. |
| [open-perfusion-rig](https://github.com/dylanstechmann/open-perfusion-rig) | Discrete pulse/quantization simulation and a board-toolchain build compared with the real sketch. | Pulse-count, start/stop/idle/rollover and sequencing checks; later nonbiological characterization kept separate from simulation. |
| [cell-fate-transport](https://github.com/dylanstechmann/cell-fate-transport) | Preserve the existing LARRY held-out-clone result; label the secondary neighbor comparator, then freeze an independent-experiment evaluation. | Clone-level calibration, support/batch checks and transport sensitivity; source-experiment holdout with untouched outcomes. |
| [senescence-module-score](https://github.com/dylanstechmann/senescence-module-score) | Investigate the existing real-data ranking failure on an independent cohort with donor/experiment metadata and orthogonal state evidence. | Frozen contrasts/preprocessing, random-panel comparisons and explicit inflammation/quiescence confounding. |
| [cell-protocol-compiler](https://github.com/dylanstechmann/cell-protocol-compiler) | Auditable source transcription and reviewer signoff; repair the quarantined hepatocyte record only from verified primary material. | Source locations for each rule, reviewer decisions and a collaborator-reviewed result record with unmeasured/deviation gates preserved. |
| [diffmedia-loop](https://github.com/dylanstechmann/diffmedia-loop) | First real retrospective planning replay or measured collaborator campaign. | Frozen endpoints/candidates, equal-budget policy comparisons, held-back measurements, failed wells and batch/unit provenance; applicability checked beyond factor bounds. |
| [brightfield-colony-qc](https://github.com/dylanstechmann/brightfield-colony-qc) | Reviewed real-image rubric and model separate from the synthetic demo. | Source-group split, untouched acquisition/cohort holdout, abstention coverage, disagreements and domain-specific errors. |
| [geroscience-compound-atlas](https://github.com/dylanstechmann/geroscience-compound-atlas) | New prospectively qualified assay dataset after the existing negative external holdout. | Source/structure overlap exclusions, frozen assay/threshold/model plan, untouched evaluation, calibration and descriptor/fingerprint/prevalence baselines. |

Do not discard real negative results by retuning against the same holdout.
Do not convert organoid 2D mask area directly into spherical radius, oxygen
uptake or biological function. Any cross-package physical input needs measured
units, reviewed assumptions and propagated uncertainty.

**Habitat resource bookkeeping (2026-11-29, agent-run):** ResearchDesk now
curates four synthetic habitat cards for local water collection, a shared site
electricity bus, three-level construction stocks, and a dimensionless
support-interface handoff. They are interval-ledger bookkeeping over invented
schedules and one-time construction quantities; `sustainability` remains
`not_assessed`. The three-level BUNKER-01 concept remains non-habitable and
construction-blocked with unresolved human gates, and its quantities never
become recurring operating demand. The support-interface acceptance is shape
validation only, not a life-support, gestation or biological result. Next:
replace invented site inputs with measured, provenance-recorded data and
qualified engineering review.

**Cross-project evidence receipt intake (2026-11-29, agent-run):**
`tools/cross_project_receipts.py` adds a standard-library-only verifier and
SHA-256 bundler (`regen-workbench/cross-project-intake/1`) for five sibling
receipt families: `base-editing-evidence` (`baseevidence-desk-receipt/1`),
`reversible-iris-color-change` (`reversible-iris-color-change/desk-receipt/2`, legacy `iris-color-without-contacts/desk-receipt/1`),
`organoid-oxygen-lab` (`mesh-sensitivity/1` and
`phenotyping-size-sensitivity/1`, including the live `organoid-phenotyping`
size-interval chain), `bioprinting-workbench` (`inert-custody-receipt/1`), and
`humanoid-robotics` (`task-audit/1`, `readiness-audit/1`, `variant-audit/1`).
It enforces regular non-symlink bounded reads, duplicate-key rejection, finite
numbers, and producer epistemic guardrails, keeping `scientific_review:
not_established_by_this_tool`, `confirmatory_claim_allowed: false`, and
`physical_or_clinical_authorization: false` on every record. The additive
snapshot `studies/cross-portfolio-receipts-2026-11-29/` pins eight live
agent-run receipts in `cross-portfolio-intake-index.json` while leaving the
28 curated ResearchDesk progress cards and pinned `domain-rollup.json`
untouched.

**Cross-project wave 5 and the three-state Desk display (2026-11-30,
agent-run):** The Desk display and offline validation label every progress
entry with three separate states: byte/pin verification (`bytes_verified`),
artifact availability (`available`/`unavailable` with per-artifact failure
reasons), and scientific review (`not_established_by_this_tool`, shown as
`unrecorded_in_catalog` on the public cards). The farm storm receipt adapter
accepts the producer's additive missing-record markers (`yard_tasks_status:
"missing"`, `yard_totals_complete: false`) fail-closed, so missing task records
are never read as a complete zero, while receipts without markers keep their
previously recorded intake. The additive snapshot
`studies/cross-portfolio-wave5-2026-11-30/` pins two fresh reviewed receipts
(the new iris desk receipt with `strata_reporting_audit.status_carriage` and a
farm missing-day receipt); the wave 4 bundle still re-verifies unchanged.

**Reversible Iris Color Change Waves 1–6 sync (2026-12-07, agent-run):**
The companion personal hobby and learning repository
[`reversible-iris-color-change`](https://github.com/dylanstechmann/reversible-iris-color-change)
(AI-assisted synthesis, modeling, and verification; external credits to
`GSE199013`, RCSB PDB, AlphaFold DB `AF-P14679-F1` hypothesis-only, Sarna &
Swartz 1988, CIE 1931, `RDKit`, `SciPy`, `NumPy`, `AnnData`, and `Matplotlib`)
has merged Waves 1–5 onto `main` (`5a6012b`, PR #10) with the standalone offline
explorer `docs/iris-research-explorer.html` **live on GitHub Pages** at
<https://dylanstechmann.github.io/reversible-iris-color-change/>: 9-state
prodrug ocular-PK ODE and coupled Sarna & Swartz (1988) optics (`OpticsV1Model`
/ CIEDE2000), seeded LHS/PRCC parameter uncertainty sweeps
(`analysis/simulate_pk_optics_uncertainty.py`), `GSE199013` and
`HERC2 rs12913832` audits, RDKit prodrug library & additive Gate G0b
(`analysis/g0b_gate_criteria.json`, 19 `PROPOSED` criteria), a Waves 1–4
adversarial audit, an owner-reviewable CRO pre-review package (`$0` committed
spend, `0` quotes sent), and the SHA-256 verifier
`analysis/verify_wave_receipts.py --check-explorer`. Wave 6
(`agy/settlement-007` and open Wave 6 PR) adds pulsed-dosing, carried-drug
recycling `q`, and decoupled eumelanin/pheomelanin + IPE optical stress tests
(`analysis/simulate_structural_regimen_stress.py`), strict duplicate-key /
non-finite JSON receipt verification across 11 runs, and inline SVG favicon
polish. Existing `studies/cross-portfolio-*` SHA-256 snapshots and
`tools/data/research-progress.json` pins in `regen-workbench` remain unchanged.

## Development sequence

1. **Questions and eligible inputs:** D1–D3/R1/R4 scientific revisions,
   dataset cards and frozen competing-prediction plans; ectogenesis E1–E3;
   reprogramming/senescence qualification; annotation review alongside.
2. **Measured demonstrator:** D4 input/preprocessing/split/method binding before
   runs; reviewed organoid development case and one eligible interface or
   paired-omics analysis with source-faithful baselines.
3. **Reproduction and challenge:** D5–D6/R2/R3 portable dossiers, untouched
   group/source evaluation, independent review and scoped failure reports.
4. **After those gates:** one justified next mechanism or reusable method,
   a concise methods report, reproducible figures and contributor tasks.

Each release should have a tagged revision, passing relevant checks, exact
inputs/reproduction instructions and an inspectable failure example. Genuine
human annotation/review, real measurements and external feedback remain
required inputs; generated files cannot substitute for them.

Prioritize these existing repositories over new ones. A new repository is
justified when it has a distinct method, usable data, an independent interface
and a falsifiable question. These outputs support personal learning and
exploratory research, with reproducible methods and explicit limitations.
