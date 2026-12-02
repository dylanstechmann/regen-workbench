# Provenance — Settlement-006 Unified Owner S3 Adjudication Packet

Agent-compiled on `2026-12-02` (UTC) as an AI-assisted personal hobby and learning
synthesis (`settlement-006` Phase 4.3) inside `regen-workbench`. All 5 Phase-2
`owner-s3-adjudication-worksheet/1` JSON files and the Phase-3 Hub `allocation.json`
and `longevity-coverage.csv` files were copied byte-for-byte into `worksheets/` and
`hub/`, validated fail-closed via `tools/settlement_006_contract.py`, and compiled
deterministically using pure Python standard library code with zero network calls,
zero credentials, zero ML methods packages, and zero host workspace paths.

## Vendored Input Digests (Byte-Identical Copies)

| Local Path in Study | Source Repository | Source Commit | Bytes | SHA-256 (UTF-8, LF) |
| --- | --- | --- | ---: | --- |
| `hub/allocation.json` | `habitat-resource-sandbox` | `24eaaff2` | 1,591,911 | `11127cd0a0a0f653bbcb14db79ed32e3640648114fc91735d5bfc87c67a21d4e` |
| `hub/longevity-coverage.csv` | `habitat-resource-sandbox` | `24eaaff2` | 13,079 | `7df1952b27ee1e6623a5ac17c5002b920808d7d28c0dd65e2ad851b358a15e9a` |
| `worksheets/geroscience-compound-atlas.json` | `geroscience-compound-atlas` | `87aaf821` | 93,098 | `b108d2d8f0e3f2cb08eb6bea75eebfcaa51245b53ee5b523a00cc8b8603cc525` |
| `worksheets/regen-workbench.json` | `regen-workbench` | `66080b4a` | 42,326 | `2caa9b5173a16a0d8f7d4fd167508e79563cc95ddb1179d1db71c6e273034382` |
| `worksheets/bioprinting-workbench.json` | `bioprinting-workbench` | `50303105` | 30,560 | `515fb1c03aebfdffa2bf866221cd38dd97b76b4a2f81cd0802a19d5524585f01` |
| `worksheets/base-editing-evidence.json` | `base-editing-evidence` | `c5be84bc` | 26,538 | `af3cb36c4112879be691a948268aea6a4bb8dd89bb3e8cd219aa00961437a484` |
| `worksheets/anagen.json` | `anagen` | `55100d0b` | 14,631 | `fe13e87d5aab6bf2ee6c2afa48babeee40363ab8749c6c5a048f28dbff5b79e5` |

## Local `regen-workbench` Cross-Pinned Inputs (Read-Only, Unmodified)

| Repo-Relative Path | Bytes | SHA-256 (UTF-8, LF) |
| --- | ---: | --- |
| `examples/settlement-006/scenario.json` | 16,069 | `ede4fbba0218b1fc2a05c4cf329e0730f952c81094161a45395d13ed16e92ff8` |
| `examples/settlement-006/operations-contribution.json` | 25,580 | `031f6673a3eff198f99d18cff82133aaa762c834e871d28d0f45d340b9709400` |
| `examples/settlement-006/owner-s3-worksheet.json` | 42,326 | `2caa9b5173a16a0d8f7d4fd167508e79563cc95ddb1179d1db71c6e273034382` |

## Fail-Closed Verification Invariants

- `authorizing`: `false`
- `human_adjudication_required`: `true`
- `agent_self_sign_forbidden`: `true`
- `agent_self_signs_detected`: `0`
- `links_pending_owner_review`: `34` (`100%` 1-to-1 match with Hub `allocation.json`)
- `links_reviewed`: `0`
- `links_not_applicable_synthetic_or_curriculum`: `5` (`34 + 5 = 39` unique total)
- `e4_links_count`: `0`
- `receipt_pin_entries_checked`: `153` (`27` local `regen-workbench` pins verified on disk)
- `zero_workspace_host_paths_verified`: `true`

## Reproducibility

```bash
python3 -B studies/settlement-006-owner-s3-review-packet-2026-12-02/compile_and_verify_packet.py emit
python3 -B studies/settlement-006-owner-s3-review-packet-2026-12-02/compile_and_verify_packet.py check
```

## Boundary

This study is an AI-assisted, synthetic, illustrative personal hobby and learning
evidence-governance packet. It does not authorize clinical, therapeutic, anti-aging,
wet-lab protocol, flight, or habitation actions (`BG-001..015` UNRESOLVED,
`sustainability: not_assessed`, `physical_flight_ready=false`, `habitability_assessed=false`,
`confirmatory_claim_allowed=false`, `scientific_review: not_established_by_this_tool`).
