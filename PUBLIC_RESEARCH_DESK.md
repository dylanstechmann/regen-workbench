# Public ResearchDesk on GitHub Pages

ResearchDesk has a static public edition and a local working edition. The
public edition can run on GitHub Pages without a Python server or a connection
to the owner's computer. Its intended address is
<https://dylanstechmann.github.io/regen-workbench/> once Pages is enabled and
the deployment succeeds.

## What is published

The public edition contains only the entries explicitly listed in
`tools/data/research-progress.json` and their declared, matching study text
files. Each entry keeps its evidence type, limits and next useful step. Reports
and JSON/CSV/TSV results have a text reader, original-text download and a link
to their source at the exact build commit. Readers can filter entries by area,
evidence type and text; filters and entry links can be shared in the address.
All entries and reports remain readable with JavaScript disabled.

The builder checks every declared artifact's canonical UTF-8/LF size and SHA-256
before writing anything. A changed or missing artifact fails the whole new build.
The previously deployed snapshot remains online until a replacement succeeds;
its displayed source revision identifies that older snapshot. These checks
establish file integrity, not biological validity or human benefit.

No recursive directory export occurs. The build does not open the local Desk
store, personal notes, API credentials, caches, uncurated studies, raw source
downloads or sibling-repository artifacts. Exported reports are already part
of the public repository. Adding an artifact to the catalog is a publishing
decision: review its full content before adding or updating its pin.

## What needs a server

The complete app at <http://127.0.0.1:8092/> uses Python routes and writable local
storage for searches, chemistry jobs, campaign/blueprint/observation editing,
study-design records, run history and dossier exports. GitHub Pages cannot run
that backend. The public edition has no backend controls, API calls, browser
storage, analytics or remote dependencies; it does not try to reach localhost.

To host the complete app later, deploy a separately secured backend and connect
the frontend to it. Authentication, per-user storage, provider credentials,
job execution and resource limits would need explicit hosted designs. Exposing
the current local service directly is not the deployment mechanism here.

GitHub documents [Pages as static hosting](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
and [custom Actions deployment](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

## Build and inspect locally

Run the offline catalog preflight to verify the current files against every
curated text pin before preparing a public edition.

```sh
python3 -B tools/research_progress.py
```

The command returns 1 if any pinned file is unavailable or changed.
`unavailable_entries` lists affected cards and artifact IDs. The offline
`artifact_failures` field associates each affected ID with one reason
(`missing`, `unreadable`, `unsafe_path`, `too_large`, `invalid_utf8` or
`pin_mismatch`) so an operator can locate the cause without exposing file
paths or contents in the report. An invalid or empty catalog returns 2
with an explicit error. The audit writes no files. Matching pins establish
local file integrity, and scientific review remains a separate step.

The report labels the three states separately: `bytes_verified_entry_count`
counts entries whose declared bytes and pins were verified,
`unavailable_entries` and `artifact_failures` describe missing or unavailable
evidence, and `scientific_review` is always `not_established_by_this_tool` with
`confirmatory_claim_allowed: false`. An unavailable artifact is never counted as
byte-verified. The local Desk cards and the built public edition carry the same
three states as separate labeled lines (`byte_verification`, `availability` and
`scientific_review`), so a missing artifact can never read as a verified zero or
as scientifically reviewed.

From this repository, supply an exact public source commit and a new output
directory. The builder deliberately never overwrites an existing directory.

```powershell
$researchRevision = git rev-parse HEAD
python -B tools/build_public_desk.py --output tmp/public-desk-preview --revision $researchRevision
python -m http.server 8093 --bind 127.0.0.1 --directory tmp/public-desk-preview
```

Open <http://127.0.0.1:8093/>. A local build from modified files is a preview;
its source links point to the supplied commit and only match after those
changes are committed. Deployment builds run from a clean checked-out commit.

### Local validation recorded 2026-11-27

The prepared continuation was checked locally without provider traffic or
publication. `python3 -B tools/research_progress.py` reported **23 entries, 23
available entries and no unavailable artifact IDs**. The focused
research-progress, catalog-comparison and public-desk modules passed **21
tests**. The full suite passed **949 tests with 100 declared
optional-dependency skips** in the existing dependency-equipped Python 3.12.3
environment.

A new ignored scratch build used revision
`a57116c3d4a389d25eff462938658dfa88f42303` and produced **23 entries, 42
artifacts and 89 files** under
`tmp/public-desk-validation-a57116c3-2026-11-27/`. The three habitat cards
retained `evidence_kind: illustrative_model`, their complete curated metadata,
and exact UTF-8/LF size and SHA-256 pins. In a separate temporary repository
copy, flipping one byte of `atmosphere-report` while leaving its declared
9,737-byte size and SHA-256 unchanged made the builder exit 1 with `Study text
differs from the reviewed catalog version`; no output directory was created.
These are software-integrity results, not scientific review.

The scratch site was **not deployed**. Publication remains owner-gated on
review of the complete curated content and evidence labels, a committed source
revision that actually contains those files, and an explicitly enabled,
successful Pages deployment. A local preview built over modified files does
not make the supplied historical revision contain those modifications.

## Publish and update

The workflow `.github/workflows/public-desk.yml` builds and uploads only the
generated `public-site/` directory. It does not upload the repository root.
It runs the export-boundary tests, pins source links to `GITHUB_SHA`, and
deploys with GitHub's Pages actions using `pages: write` and `id-token: write`
only in the deployment job. No personal token or research API key is needed.

In repository **Settings → Pages → Build and deployment → Source**, choose
**GitHub Actions**. Run **Publish public ResearchDesk** in Actions or push a
relevant change to `main`. Confirm the deployment succeeded before treating
the intended address as live. Deployment uses the `github-pages` environment;
the repository owner can restrict that environment to `main`.

To update the public research, review and update the curated catalog and its
artifact pins, then push to `main`. Changes under `studies/` also trigger a build
so a stale pin stops publication. The source catalog remains shared with the
local Desk; the public frontend is separate because the working frontend
depends on server APIs and absolute local routes.

Validation:

```powershell
python -B -m unittest discover -s tests -p test_public_desk.py -v
node --check tools/public_desk/app.js
python -B -m unittest discover -s tests -v
```

## Compare catalog revisions offline

Use two versions of the curated source catalog to see which findings, evidence
labels, stated limits, next steps and file pins changed. For example, from the
repository root in a POSIX shell, save a historical catalog to a temporary file
and compare it with the current one.

```sh
previous_catalog=$(mktemp)
git show 5fdcf38:tools/data/research-progress.json > "$previous_catalog"
python3 -B tools/compare_progress.py "$previous_catalog" tools/data/research-progress.json
```

The command matches stable entry and artifact IDs and reports old and new values.
Reordering entries or files has no effect. A changed SHA-256 identifies a new
text pin even when the summary still reads the same. By default the comparison reads only
the two supplied catalogs. Add `--verify-after-root .` to check every declared
artifact in the newer catalog against the chosen checkout using the public
builder’s canonical UTF-8/LF rules. The JSON includes the number checked and
identifies stale or unavailable files by entry and artifact ID. Either issue
gives exit status 1 alongside the metadata comparison. Matching files establish
local file integrity. Scientific review is recorded separately. The public site
builder separately verifies the linked files when creating a snapshot.

Availability-state note (2026-12-01): the local Desk cards now label
`availability.state` as `available`, `pin_mismatch` when every failing declared
file is present but cannot be the reviewed version (`pin_mismatch`,
`invalid_utf8` or `too_large`), or `unavailable` when evidence is genuinely
missing, unreadable or unsafe-path. A card that mixes a byte mismatch with
missing evidence reports `unavailable`; per-artifact reasons stay in
`artifact_failures`, and `byte_verification` remains a separate state that a
pin-mismatched card never satisfies.

## Sibling Explorer & Cross-Portfolio Sync Note (2026-12-07)

The companion personal hobby and learning repository
[`reversible-iris-color-change`](https://github.com/dylanstechmann/reversible-iris-color-change)
(developed with AI-assisted modeling and audit tooling; crediting `GSE199013`,
RCSB PDB, AlphaFold DB, Sarna & Swartz 1988, CIE 1931, `RDKit`, `SciPy`,
`NumPy`, `AnnData`, and `Matplotlib`) has merged Waves 1–5 onto `main`
(`5a6012b`, PR #10) — including the 9-state PK-optics model, seeded LHS/PRCC
parameter uncertainty sweeps, `analysis/g0b_gate_criteria.json`, Waves 1–4
adversarial audit, owner-reviewable CRO pre-review drafts (`$0` committed spend,
`0` quotes sent), and the standalone offline explorer
`docs/iris-research-explorer.html` now **live on GitHub Pages** at
<https://dylanstechmann.github.io/reversible-iris-color-change/>. Wave 6
(`agy/settlement-007` and open Wave 6 PR) adds piecewise-Radau pulsed-dosing,
carried-drug recycling `q`, and decoupled eumelanin/pheomelanin + IPE optical
stress tests (`analysis/simulate_structural_regimen_stress.py`), inline SVG
favicon polish eliminating `/favicon.ico` 404s, and strict duplicate-key /
non-finite JSON verification across 11 runs in
`analysis/verify_wave_receipts.py --check-explorer`. In `regen-workbench`, all
`tools/data/research-progress.json` and `studies/cross-portfolio-*` SHA-256
pins remain unchanged, and all sibling outputs keep
`scientific_review: not_established_by_this_tool`.
