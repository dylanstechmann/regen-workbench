# Frozen-evaluation worked example

This folder shows what ResearchDesk's freeze, holdout ledger and receipt
binding do, using one real existing benchmark receipt and one clearly labeled
synthetic fixture. It is part of a personal hobby and learning project developed
with substantial assistance from AI coding tools (see the repository README).

It **runs no model and measures no biology**. Every status below is computed by
the Desk from stored records and one bounded read of each receipt.

## Run it

From the repository root:

```bash
python3 studies/frozen-evaluation-example/run_example.py --out <new directory>
```

Python standard library only. The script refuses an existing output directory
and does all of its Desk and receipt writes inside a throwaway directory, so it
never touches your real ResearchDesk workspace. Revision IDs are random and
timestamps differ on every run; the statuses, hashes of the inputs and
conclusions below do not. `tests/test_frozen_evaluation_example.py` re-runs it
and asserts those conclusions.

The committed `derived/` folder is the receipt of one execution
(`workflow_result.json` records the time, Python version and workbench
revision):

| File | Contents |
| --- | --- |
| `REPORT.md` | Short human-readable summary of the results below |
| `workflow_result.json` | Every freeze, binding and check, with statuses and hashes |
| `dossier.zip` | The exported ResearchDesk dossier containing the records |
| `verification_report.json` | `verify_dossier.py --strict` run on that dossier |
| `nist_rerun_report.json` | Standalone `rerun_check.py` run (2026-10-08) on the Part A receipt |
| `synthetic_receipt.json` | The made-up receipt used by Part B only |

The derived artifacts are regenerated with the current runner so the dossier
includes the `rerun_spec` declaration. Regeneration does not execute a new
rerun, and the 2026-10-08 recorded result in `nist_rerun_report.json` still
stands.

## Part A — a real development receipt (retrospective)

Input: `inputs/nist_ipsc_regression_metrics.json`, a byte-identical copy of the
metrics receipt that [regen-benchmark-kit](https://github.com/dylanstechmann/regen-benchmark-kit)
committed for its NIST iPSC example (192 tiles from three source wells, one per
seeding density; leave-one-well-out). The receipt carries no timestamp of its
own; its first commit there is dated 2026-09-24. `inputs/PROVENANCE.json`
records the exact commits it was copied from and first added in, and
`SOURCE_NOTICE.md` carries the NIST data terms and the citation to the source
data (Asmar et al. 2023, v1.1.0, doi:10.18434/mds2-2960).

That receipt existed before any plan was written here, so the freeze is
attested as **retrospective** and can never be confirmatory.

| Question | Result |
| --- | --- |
| Does the receipt agree with the plan that describes it (all three wells are development groups)? | `bound_retrospective` |
| If `training_high` had been sealed as a final-test well, could this receipt be its **development** run? | `mismatch` |
| ...could it be the **final-test** evaluation? | `mismatch` |
| Claim state of that what-if freeze | `holdout_compromised` |

Leave-one-well-out uses every well in training, so the receipt cannot be a
confirmatory evaluation of any one of them. regen-benchmark-kit's own report says
so in prose; here the Desk derives it from the receipt's recorded fold
assignments (`final_test_not_in_training` fails: `training_high` appears in
training folds). The negative result is the point: this existing benchmark is a
development benchmark, and the record says so mechanically.

## Part B — SYNTHETIC clean path (not a measurement)

Part B walks the prospective path once with made-up groups (`synthetic-a`,
`synthetic-b` for development; `synthetic-c` sealed) and a made-up receipt
(`synthetic_receipt.json`, producer `synthetic-fixture`). The dataset card,
plan, freeze, ledger events and receipt are all labeled SYNTHETIC in their
titles and citation fields. The expected outcome is a `confirmatory` freeze, a
`bound_prospective` binding and claim state `single_final_evaluation_recorded`.
That demonstrates what a correct procedure looks like in the record. No biology
is implied.

## Part C — can the Part A receipt be reproduced? (separate from verification)

The exported `reproduction-plan.json` carries a portable `rerun_spec`
declaration in `rerun_specs`. That record is immutable declared metadata: the
workspace receipt is archived under
`rerun/<revision_id>/receipt/nist_ipsc_regression_metrics.json` and hash-checked,
while the input table stays in the producer repository at the pinned commit (it
is not copied here) and is read by `tools/rerun_check.py` from the source
extracted at that commit. Verification validates the spec and its bindings
(`verify_dossier.py` needs `rerun_check.py` and `archive_collector.py` beside
it), and `reproduction` defaults to `not_attempted` because verifying an
archive is not rerunning an analysis.

As a separate step, run from the repository root, `tools/rerun_check.py` reads
the dossier plan and runs one allowlisted entry point (`regenbench regress`,
entry point `regenbench-regress/1`) from the producing repository's source
**at the pinned commit** (`git archive`, so the checkout is not touched), on the
feature table whose SHA-256 the receipt names, and compares the new
`metrics.json` with the vendored receipt, ignoring the `environment` block:

```bash
python tools/rerun_check.py --dossier studies/frozen-evaluation-example/derived/dossier.zip --producer-root .. --out <new report.json>
```

Run from the repository root, `--producer-root ..` requires a real local git
checkout of `regen-benchmark-kit` at `../regen-benchmark-kit` containing the
pinned commit and its dependencies. (`--producer-root` is the parent directory
holding one checkout per producer repository and defaults to the current
directory; the repository directory must be a non-symlink under that root.)
The input CSV stays in the producer repository: even when input or receipt
bytes are archived, producer source is extracted at the pinned commit to run
its code. Producer source is extracted with Git line-ending conversion disabled
(`-c core.autocrlf=false`) so declared SHA-256 hashes refer to committed bytes.

The older standalone `rerun_nist.py` path remains equivalent:

```bash
python studies/frozen-evaluation-example/rerun_nist.py --kit ../regen-benchmark-kit --out <new report.json>
```

Standalone result recorded on 2026-10-08 in `derived/nist_rerun_report.json`:
**`reproduced_within_tolerance`**. 107 numbers compared; 78 are bit-identical and 29
(all Ridge values) differ in the last digits, at most 2.5e-14 relative, against a tolerance of
1e-9. The receipt was made with Python 3.12.14, numpy 2.3.5 and scikit-learn 1.8.0; that rerun
used Python 3.12.3, numpy 1.26.4 and scikit-learn 1.4.1.post1. Both are recorded in the report.
That is the recorded result of that standalone run, not a claim that it was
rerun today.

A supplied report can be bound to the dossier's declarations:

```bash
python tools/verify_dossier.py studies/frozen-evaluation-example/derived/dossier.zip --strict --rerun-report <new report.json>
```

`reproduction` defaults to `not_attempted`. A matched supplied report surfaces
its status (for example `reproduced_within_tolerance`) in a separate
`reproduction_report` block while `bytes_verified`, ancestry, scientific lineage
and `scientific_review` remain separate statuses. The report is
agent/reviewer-supplied, self-reported and unauthenticated JSON: matching fields
do not prove that `rerun_check.py` actually ran. Binding it changes none of
those other statuses and the bound status is still not scientific review.

This shows that the pinned code and the hashed table give these numbers again. It is not
scientific review, not evidence that the method works outside these three wells, and not a
rerun of anything but this one receipt. Only the one allowlisted entry point can run: unknown
entry points, shell-like arguments and unpinned commits are refused before anything runs, and
missing or private inputs fail explicitly instead of being invented.

## What this does not show

- A freeze time is the Desk's clock. It shows when a plan was pinned, not that
  nobody looked at the data earlier. The "results inspected before freeze"
  answer and ledger actors are self-reported and unauthenticated.
- A binding shows that a receipt agrees with a plan. It does not show the
  analysis was correct, that the receipt is genuine, or that any biological
  claim follows. `scientific_review` remains `not_established_by_this_tool`;
  `reproduction` remains `not_attempted` unless a separate rerun report is
  supplied and bound with `--rerun-report`, and that bound status is still not
  scientific review.
- Three wells cannot support a group interval, and seeding density is fully
  confounded with well.
- The adapter reads only the receipt fields it documents; it does not execute
  anything named in a record.
