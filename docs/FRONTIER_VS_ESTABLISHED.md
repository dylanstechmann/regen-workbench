# Frontier versus established

**2026-11-27; updated 2026-11-29**

This note separates reproducible Research Desk software behavior from scientific
questions that remain open. The checks below were agent-run against local,
explicitly curated files and synthetic fixtures.

## Established software behavior

- The existing dependency-equipped Python 3.12.3 environment completed **958
  tests**, with **100 declared optional-dependency skips** and no failures or
  errors. Focused research-progress, compare and public-desk modules passed
  **21 tests** with no skips. The focused Desk, dossier-verifier, archive and
  research-progress modules passed **115 tests** with **6** optional skips.
- The offline audit reported **23 of 23 catalog entries available** and an empty
  `unavailable_entries` object. Its tests require every unavailable entry and
  artifact ID to be listed, and an empty catalog to fail explicitly with exit 2.
  Audit JSON is diagnostic only and is not a scientific-review result.
- Offline catalog comparison visibly reports old and new metadata values while
  matching entries and artifacts by stable IDs.
- A new scratch build at explicit revision
  `a57116c3d4a389d25eff462938658dfa88f42303` produced **23 entries, 42 artifacts
  and 89 files**. Whole-card/public-export tests confirmed all three habitat
  entries retain `illustrative_model`, complete curated metadata and exact
  UTF-8/LF size/SHA-256 pins.
- In a temporary repository copy, a one-byte mutation of habitat
  `atmosphere-report` with its declared 9,737-byte size and SHA-256 unchanged was
  rejected with exit 1 **before any output directory was created**. The source
  artifact and catalog pins remained unchanged. The catalog metadata diff stayed
  separate from that publication-integrity gate.
- ResearchDesk search/PubChem dossier exports retain declared `desk-fetch`
  receipts beside their exact redacted, reserialized snapshots. The standalone
  verifier checks run/provider/action and same-run digest bindings after archive
  relocation; missing or modified receipts and forged absolute output paths do
  not resolve as run-source ancestry.
- Synthetic bioprinting intake verified its declared local artifact, previewed
  six records without conflicts, and left the Desk store unchanged. Preview does
  not apply records or publish them.

These results support reproducible software integrity and curation behavior.
They do not upgrade the evidence label of any linked research artifact.

## Frontier and not established

- Source quality, source-to-conclusion linkage, and biological validity of the
  curated research remain separate scientific-review questions.
- File hashes, metadata diffs, synthetic intake, and passing software tests do
  not establish scientific review or independent biological replication. Desk
  fetch receipts attest retained redacted, reserialized snapshots—not original
  wire bytes, source quality or scientific validity.
- Docker and `regen doctor` were not run in this continuation; no container
  health or provider readiness result is claimed. No provider/network call or
  public deployment was made.
- The scratch build was not published. Publication remains owner-gated on full
  content/evidence review, a commit containing the reviewed files, and explicit
  successful Pages deployment; the supplied current revision does not by itself
  contain uncommitted preview changes.
- No clinical benefit, tissue regeneration, rejuvenation, or durable youthful
  function is established by these checks.

## Habitat closed-loop curation (2026-11-29, agent-run)

- Four new `illustrative_model` cards curate exact-byte copies of fresh
  synthetic outputs: `habitat-water-collection`, `habitat-shared-electricity`,
  `habitat-multilevel-construction` and `habitat-support-interface`. The catalog
  now has **27 entries and 49 artifacts**; `python3 -B tools/research_progress.py`
  reports **27 of 27 available** with no artifact failures. A scratch public
  build produced **27 entries, 49 artifacts and 103 files**.
- The existing 2026-11-27 habitat pins remain unchanged
  (`9274b757…50d2`, `a984750c…cd3e5`, `c58cbb66…41819`).
- The original 2026-11-28 wave recorded a mismatch: the real-OCE multi-level
  run produced `b716f8dc…8dde47`, while `bcd4bf5b…1a7a4` belonged to the
  documented miniature fixture. The 2026-11-29 fix wave re-ran both after the
  upstream independent-budget dedup and revision-label changes and re-pinned
  them at `710e3602…28de6a9f` (real export) and `88e4825b…8923188e` (fixture).
  The superseded pins remain in the study provenance for audit; no value was
  forced.
- The shared-bus artifact was re-pinned from `a64ee659…f16b6` to
  `da0ab712…51e341aa` after the dedup correction. The collection,
  support-interface and `womb-*` artifacts stayed byte-identical.
- The support-interface input (`73837c52…67ba3`), consumer summary
  (`455e566d…f7e8`) and receipt (`1bf3aeed…09fe`) match their expected pins.
  Consumer acceptance is shape validation only.
- In the original wave, with system `python3` 3.12.3, the full suite ran
  **974 tests: 817 passed, 144 skipped and 13 failed** (12 errors and one
  failure from missing `jsonschema`; one error from missing `PyYAML`). The
  read-only `uniStemCourseSimulators/.venv` interpreter supplies `jsonschema`
  but not `PyYAML`: after the fix-wave tests were added it ran **980 tests:
  879 passed, 100 skipped and 1 error**. The PyYAML-only JapanFold test still
  fails. No package was installed.
- Focused `test_frozen_evaluation`, `test_research_progress` and
  `test_public_desk` passed **63 tests** with system `python3`, and the Node
  Research Desk UI regression passed.
- The 2026-11-29 scratch build was not deployed. Publication remains
  owner-gated on reviewed content and a committed source revision.

These are synthetic interval-ledger and shape checks. `sustainability` remains
`not_assessed`; the three-level concept is non-habitable and
construction-blocked with unresolved human gates; construction quantities never
become recurring operating demand; and support-interface acceptance is not
life-support, gestation, biology or clinical evidence.

## Update when evidence changes

Update this note whenever a new result changes one of these boundaries. Record
exact commands, source revisions, environment and skips for software changes.
For scientific changes, identify the independently reviewed source, biological
unit, measured endpoint and limitations; do not substitute a software receipt
for that evidence. Record Docker or `regen doctor` status only after actually
running it in a compatible environment.
