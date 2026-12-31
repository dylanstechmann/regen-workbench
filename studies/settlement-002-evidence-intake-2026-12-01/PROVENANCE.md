# Provenance

Agent-run on 2026-12-01 (UTC) as an AI-assisted personal hobby and learning
evidence-intake snapshot. The 7-site hub balance report was produced in the
sibling `habitat-resource-sandbox` repository, and the four bio/ocular
`settlement-desk-handoff/1` packets were produced in their respective sibling
repositories, then copied byte-for-byte into this study directory and pinned
with SHA-256. No sibling file was edited, staged, or committed by this step.
No network request, credential, Docker service, or deployment was used.

## Source revisions

- **Hub balance repository:** `habitat-resource-sandbox`
  - **Branch:** `agy/settlement-002`
  - **Commit:** `2feab69d06a23e8ac1e15c232879393cad516d17`
  - **Schema:** `settlement-multisite-balance/2` (for `scenario_id: "settlement-002"`)
- **Bio/ocular `settlement-desk-handoff/1` source repositories (branch `agy/settlement-002`):**
  - `bioprinting-workbench` — commit `d92b2a35523e33a2604df89223332ed207885871` (`zone_id: "bio-lab"`, `service_id: "tissue_model_research"`)
  - `iris-color-without-contacts` — commit `ed717d2764cf5da48a6231c5ec7eb4bb4a2d296a` (`zone_id: "medical-research"`, `service_id: "ocular_pharmacology_evidence"`)
  - `organoid-oxygen-lab` — commit `aac786f3634d6453e59dce66c158e605d24d88a3` (`zone_id: "bio-lab"`, `service_id: "oxygen_transport_modeling"`)
  - `organoid-phenotyping` — commit `378fc09f13ea5e1f8d031829b7073c07232b6bf6` (`zone_id: "bio-lab"`, `service_id: "organoid_phenotype_readout"`)

## Vendored and companion digests

### Multi-site balance ledger and hub companions

| File | Role | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | ---: | --- |
| `multisite-balance.json` | Vendored byte-exact in this study | 720,262 | `4fe6768685526a8d5005e8c58a54e7e8ad267840a3a6e5f7844d7a89258eb736` |
| `multisite-balance.md` | Hub reference companion (commit `2feab69d`) | 35,362 | `d37b887a7867fa9a225ddf4fc8703bbc2eee6e3c7fe64c5af28afa94b78854d4` |
| `multisite-balance.csv` | Hub reference companion (commit `2feab69d`) | 6,556 | `69cc79ec72242a33ae59ce1be3ca4ec757ac9fb83f8facecf94d3d624debc133` |
| `site-summary.csv` | Hub reference companion (commit `2feab69d`) | 945 | `69d83fcdc2fd104a902ecb43b885813c4e6a98acb0128f0215e8840536a3f9e5` |
| `scenario.json` | Canonical `settlement-scenario/2` (vendored at `examples/settlement-002/scenario.json`) | 9,129 | `6ea84242c01b3dfdb44ce62723e6de99651c0ccab531f7f120cfd0ea1b35e9ea` |
| `examples/settlement-002/contribution.json` | Embedded `regen-workbench` Phase 2 contribution pin (commit `1fd2b734`) | 38,049 | `3faf18434a4f4f99cb564e738e40a53df59b9b258ffab2e0f8400a87162f41bf` |

### Vendored `settlement-desk-handoff/1` packets (all 4 validated fail-closed)

| Local file | Source repo | Source commit (`agy/settlement-002`) | Zone / Service | Pinned artifacts | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | --- | --- | ---: | ---: | --- |
| `desk-handoffs/bioprinting-workbench.json` | `bioprinting-workbench` | `d92b2a35523e33a2604df89223332ed207885871` | `bio-lab` / `tissue_model_research` | 6 | 3,445 | `fb164ff1811960b9cdee932cb393d420ad0e5445eaf37fc2c2923c3fa6cc28a0` |
| `desk-handoffs/iris-color-without-contacts.json` | `iris-color-without-contacts` | `ed717d2764cf5da48a6231c5ec7eb4bb4a2d296a` | `medical-research` / `ocular_pharmacology_evidence` | 9 | 6,872 | `6e3906297aff72e51ddd613659abb2f2478fb1cba0e1aedb5227f963e72ba244` |
| `desk-handoffs/organoid-oxygen-lab.json` | `organoid-oxygen-lab` | `aac786f3634d6453e59dce66c158e605d24d88a3` | `bio-lab` / `oxygen_transport_modeling` | 4 | 3,341 | `dc2e05241825e0216aa81fb50b7fc07610398e86d5f8714cee544c7d735192b4` |
| `desk-handoffs/organoid-phenotyping.json` | `organoid-phenotyping` | `378fc09f13ea5e1f8d031829b7073c07232b6bf6` | `bio-lab` / `organoid_phenotype_readout` | 3 | 3,401 | `ae61651829d99dc58c50ce016e5264be4b26f2c533bc5305e771211be848c875` |

All five vendored JSON files are canonical sorted-key UTF-8 JSON with LF line
endings and no CR bytes (`\r`).

## Upstream repositories credited (14 contributions across 10 zones)

- **Operational participation class (`operational`, 11):** `aerial-workload-study`,
  `bioprinting-workbench`, `follow-me-drone-agent`, `habitat-resource-sandbox`,
  `humanoid-robotics`, `open-construction-equipment`, `organoid-oxygen-lab`,
  `organoid-phenotyping`, `regen-workbench`, `rural-florida-agriculture`,
  `uniStemCourseSimulators`.
- **Evidence or dimensionless only participation class (`evidence_or_dimensionless_only`, 3):**
  `artificial-womb-models`, `base-editing-evidence`,
  `iris-color-without-contacts`. These repositories emit all nine physical
  resources as `not_assessed` across all seven sites by design; those entries
  are epistemic boundaries rather than operational data gaps.

## Copy and verification

`multisite-balance.json` and all four `desk-handoffs/*.json` packets were copied
byte-for-byte from the Phase 3/4 distribution directory, checked with `cmp`,
`sha256sum`, and `wc -c`, validated offline via
`python3 -B tools/settlement_multisite.py validate-desk-handoff <packet>`, and
pinned in `tests/test_settlement_002_intake.py`.

## Research Desk catalog registration status (deferred)

This study directory adds **no** new entry to
`tools/data/research-progress.json` (which remains unchanged at `29` curated
entries and `52` pinned text artifacts, `29/29` available and `bytes_verified`).
Registering new Research Desk cards in `tools/data/research-progress.json` for
the `settlement-002` balance or the four archived bio/ocular handoff packets
remains explicitly deferred for two reasons:

1. Preserved WIP `tests/test_public_desk.py` pins `29` catalog entries
   (`catalog["count"] == 29`).
2. Hub commits `ea23ff228a1db6fe7e653e00b0723de48c5c994a` (`settlement-001`)
   and `2feab69d06a23e8ac1e15c232879393cad516d17` (`settlement-002`) pin the
   frozen Phase 2 `29`-card `regen-workbench` contribution snapshots
   (`examples/settlement-001/contribution.json` and
   `examples/settlement-002/contribution.json`), whose workload parameters are
   computed live from `tools/data/research-progress.json`.

Curating new entries into `tools/data/research-progress.json` requires explicit
owner review once preserved WIP pins are reconciled.

## Boundary

All numbers, 7-site resource balances, participation classes, cross-zone
service links, and desk-handoff summaries in this study are AI-assisted,
synthetic, and illustrative personal hobby and learning prototypes. Byte pins
and schema checks verify local file integrity and declared boundary metadata
only.

- `BG-001..015` remain **UNRESOLVED** (`constructionBlocked=true`,
  `nonHabitable=true`, human authority required).
- Integrated `deep-space-ship` remains **deferred** pending the five physical
  ledgers recorded in `habitat-resource-sandbox/examples/spaceship-concept-boundary.json`.
- `sustainability` remains **`not_assessed`** across all 7 modeled sites.
- `scientific_review` remains **`not_established_by_this_tool`**
  (`unrecorded_in_catalog` in Desk cards and handoff packets;
  `confirmatory_claim_allowed: false`).
- Non-clinical, non-operational framing: no clinical, therapeutic,
  regenerative, anti-aging, ocular-delivery, biological, agronomic, habitation,
  life-support, or physical construction/actuation readiness is claimed.
