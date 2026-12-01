# Provenance

Agent-run on 2026-12-01 (UTC) as an AI-assisted personal hobby and learning
snapshot. The hub balance report was produced in the sibling
`habitat-resource-sandbox` repository, copied byte-for-byte into this study
directory, and pinned with SHA-256. No sibling file was edited, staged, or
committed by this step. No network request, credential, Docker service, or
deployment was used.

## Source revision

- **Hub repository:** `habitat-resource-sandbox`
- **Branch:** `agy/settlement-001`
- **Commit:** `ea23ff228a1db6fe7e653e00b0723de48c5c994a`
- **Schema:** `settlement-balance-report/1` (for `scenario_id: "settlement-001"`)

## Vendored and reference digests

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `balance-report.json` | Vendored byte-exact in this study | 138,831 | `738b3e269be66335c4808309abc289da21cbb8b15ed03d208cdf08b0543756e8` |
| `balance-report.md` | Hub reference companion (commit `ea23ff22`) | 24,684 | `b7966ef19718fcc2232c57a8f5d60a287810037f0356ff60141e67fe1dd9ce8d` |
| `balance.csv` | Hub reference companion (commit `ea23ff22`) | 690 | `1f316d2cb7da83cb782042406801cd2b065cad6a9f2cc16baf88fc4cb5bbc594` |
| `scenario.json` | Canonical `settlement-scenario/1` (vendored at `examples/settlement-001/scenario.json`) | 6,432 | `7f0afd3e4553a3ba2560fba8256aba6ba68c4c8fb0c75b495e51cb2317f73e00` |
| `examples/settlement-001/contribution.json` | Embedded `regen-workbench` Phase 2 contribution pin | 10,057 | `d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435` |

`balance-report.json` is canonical sorted-key UTF-8 JSON with LF line endings
and no CR bytes (`\r`).

## Upstream repositories credited (14 contributions across 10 zones)

- **Operational participation class (`operational`, 11):** `aerial-workload-study`,
  `bioprinting-workbench`, `follow-me-drone-agent`, `habitat-resource-sandbox`,
  `humanoid-robotics`, `open-construction-equipment`, `organoid-oxygen-lab`,
  `organoid-phenotyping`, `regen-workbench`, `rural-florida-agriculture`,
  `uniStemCourseSimulators`.
- **Evidence or dimensionless only participation class (`evidence_or_dimensionless_only`, 3):**
  `artificial-womb-models`, `base-editing-evidence`,
  `iris-color-without-contacts`. These repositories emit all nine physical
  resources as `not_assessed` by design; those entries are epistemic boundaries
  rather than operational data gaps.

## Copy and verification

`balance-report.json` was copied byte-for-byte from the hub balance artifact
distributed from `habitat-resource-sandbox` commit
`ea23ff228a1db6fe7e653e00b0723de48c5c994a`, verified with `cmp`, `sha256sum`,
and `wc -c`, and pinned in `tests/test_settlement_balance_study.py`.

## Research Desk catalog registration status (deferred)

This study directory adds **no** new entry to
`tools/data/research-progress.json` (which remains at `29` entries and `52`
pinned artifacts, all `bytes_verified`). Registering a Research Desk card in
`tools/data/research-progress.json` is intentionally deferred for two reasons:

1. Preserved WIP `tests/test_public_desk.py` pins `29` catalog entries
   (`catalog["count"] == 29`).
2. Hub commit `ea23ff228a1db6fe7e653e00b0723de48c5c994a` pins the frozen Phase 2
   `29`-card `examples/settlement-001/contribution.json` snapshot
   (`d44da09bf3ebc6291b437c8daa4632021b94ddb799e4478367f9882a0bc33435`), whose
   workload parameters are computed live from `tools/data/research-progress.json`.

Registering a Research Desk card for the settlement balance study is an owner
decision for a future `settlement-002` wave.

## Boundary

All numbers, resource balances, participation classes, and cross-zone service
links in `balance-report.json` are synthetic and illustrative. Byte pins
verify only that this local file matches the exact hub output from commit
`ea23ff228a1db6fe7e653e00b0723de48c5c994a`.

- `BG-001..015` remain **UNRESOLVED** (`constructionBlocked=true`,
  `nonHabitable=true`, human authority required).
- `sustainability` remains **`not_assessed`**.
- `scientific_review` remains **`not_established_by_this_tool`**
  (`confirmatory_claim_allowed: false`).
- No physical, habitation, life-support, clinical, therapeutic, regenerative,
  anti-aging, biological, agronomic, or construction readiness is claimed.
