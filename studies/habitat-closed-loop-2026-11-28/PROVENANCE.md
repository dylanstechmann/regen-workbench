# Provenance

Agent-run on 2026-11-29 (UTC) for the 2026-11-28 wave and re-pinned by the
2026-11-29 fix wave, as an AI-assisted hobby/learning analysis. Outputs were generated in `/tmp` by read-only
execution of sibling working trees, copied byte-for-byte into this study, and
pinned with SHA-256. No sibling file was edited, staged or committed. No
network request, credential, Docker service or public deployment was used.

## Source revisions

| Repository | HEAD | Working-tree state used |
| --- | --- | --- |
| `/workspace/habitat-resource-sandbox` | `23e66cb916db0cd67814a7fe464780dd641468b4` | Dirty: 47 changed/untracked paths from the wave-1/2 patch and the fix-wave edits; `site_comparison.py`, `shared_bus.py` and `multilevel_import.py` are untracked, so HEAD alone does not identify the executed code. |
| `/workspace/artificial-womb-models` | `7a35a4712598ae727c48ae80b03505808509a52d` | Dirty: 10 changed/untracked paths from the wave-1 patch, including `src/wombmodels/habitat_interface.py`. |
| `/workspace/open-construction-equipment` | `961e6d598c27c6a6e5b3364d493246cc449f9e48` | Consumed only through the explicit multi-level export path; not edited. |

Executed code hashes (SHA-256):

- `habitat-resource-sandbox/site_comparison.py` —
  `942ab02eb9c2cca31c9999b87c52cee0f4de78c23be898b2efe5046a864cc081`
- `habitat-resource-sandbox/multilevel_import.py` —
  `a8ed21ad47404705c070fe8bd35452c730f410c75fe1c5b51b7993d6caf63468`
  (fix wave; original wave was
  `49c58610d8e82e0e712b5e0d9af0dc4ac2e7dd418c8be347e5038ca03aabc1d9`)
- `habitat-resource-sandbox/shared_bus.py` —
  `e8ce7f98669f3b2e8d6fcc582b9f39efa2d9424790df30e57a99d846f0546093`
  (fix wave; original wave was
  `581977e732842f839d0be30269f367d72a09b47f4e3a74fc184126875b9a4bcd`)
- `habitat-resource-sandbox/occupancy_study.py` —
  `eb40c8ab025bc3a76405194ae2443b4c0f2c4910ab76846b28f97949d6eb6cc1`
- `artificial-womb-models/src/wombmodels/habitat_interface.py` —
  `c71db9aeef7d8c28c6a24d60e143e1a960bdae552308764ff2cc6ac99a2b137c`
- `artificial-womb-models/src/wombmodels/cli.py` —
  `6e613bf7636b9d16a7f45d2c51805ee0a1220e2e95290055dec6f08c5ff577be`

Key inputs (SHA-256):

- `habitat-resource-sandbox/examples/shared-bus-profiles.json` —
  `1055a9977f2f97fc65a2bd16ade558f7bd92821ab0239ba9f80cebbb785eeddc`
- `habitat-resource-sandbox/examples/multilevel-bunker-profiles.json` —
  `e888c72b563173ba9e9c7ab994783b223403dc90f91eb9f8ad5bab0b43aab599`
- `habitat-resource-sandbox/examples/multilevel-construction-resources.json` —
  `8b6f44444593df345fa7ba8c2e1fbe6a935e6a2c7df1355ddf67ff8f8e2d4f8d`
- `/workspace/open-construction-equipment/builds/bunker01/construction-resources-multilevel.json` —
  `22771174f8ef9579cba1342fef72c12320a517ddf0de2d28fc430d0bf0eaacfc`

Interpreter: `python3` 3.12.3 (system) for both repositories.

## Commands and outputs

All commands ran with the working directory shown. Outputs were redirected to
`/tmp`; no output file was written inside a sibling repository.

### a. Local water collection

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 --collection-kwh-per-l 2 > /tmp/hab-a.json
```

Result: exit 0. `/tmp/hab-a.json` → `collection-30-cycles.json`, 11,403 bytes,
SHA-256 `b735a2ba78f3980db2193a302210e5cc0961c8b5391d08c7e0904930022b1dbe`.
Matches the expected pin.

### b. Shared electricity bus

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --shared-bus examples/shared-bus-profiles.json > /tmp/hab-b.json
```

Result: exit 0. `/tmp/hab-b.json` → `shared-bus-30-cycles.json`, 692,204 bytes,
SHA-256 `a64ee659bfff39badc8acfc87d217b7f167ffe358ed7c0a7547015846c3f16b6`.
Matches the expected pin.

### c. Multi-level construction

The requested real-export command:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --shared-bus examples/multilevel-bunker-profiles.json \
  --multilevel-construction /workspace/open-construction-equipment/builds/bunker01/construction-resources-multilevel.json \
  --expect-multilevel-sha256 22771174f8ef9579cba1342fef72c12320a517ddf0de2d28fc430d0bf0eaacfc \
  > /tmp/hab-c.json
```

Result: exit 0, expected input SHA verified. `/tmp/hab-c.json` →
`multilevel-30-cycles.json`, 699,064 bytes, SHA-256
`b716f8dc80525c6d3553f93c1f258f66cc07aad009bd6c2ab5188bc0d68dde47`.
This does **not** match the task's expected
`bcd4bf5bc7afe26aec20b4e2607d37d5940445bf510f0c8cdf1b97d2f051a7a4`.

The task's expected value is reproduced by the documented miniature-fixture
variant:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --shared-bus examples/multilevel-bunker-profiles.json \
  --multilevel-construction examples/multilevel-construction-resources.json \
  --expect-multilevel-sha256 8b6f44444593df345fa7ba8c2e1fbe6a935e6a2c7df1355ddf67ff8f8e2d4f8d \
  > /tmp/hab-c2.json
```

Result: exit 0. `/tmp/hab-c2.json` → `multilevel-fixture-30-cycles.json`,
698,187 bytes, SHA-256
`bcd4bf5bc7afe26aec20b4e2607d37d5940445bf510f0c8cdf1b97d2f051a7a4`.
Both exact outputs are retained so the discrepancy is visible rather than
silently forced. The real export and the miniature fixture have different
source SHAs, sizes and unresolved-gate counts, so a different output is
expected; the wave-2 note's combined pin corresponds to the miniature fixture.

### d. Dimensionless support-interface handoff

Habitat export:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --support-interface-out /tmp/support-input.json > /tmp/hab-d.json
```

Result: exit 0. `/tmp/support-input.json` → `support-interface-input.json`,
9,075 bytes, SHA-256
`73837c5223455ddabe10d529d04e39c3eeaa98e4da652424ea1613ba56c67ba3`.
Matches the expected pin. `/tmp/hab-d.json` is the comparison document that
declares the export; it is not vendored separately.

Consumer run:

```sh
cd /workspace/artificial-womb-models
PYTHONPATH=src python3 -B -m wombmodels habitat-interface /tmp/support-input.json \
  --out /tmp/womb-iface
```

Result: exit 0, output `input_sha256`
`73837c5223455ddabe10d529d04e39c3eeaa98e4da652424ea1613ba56c67ba3`.
Vendored files:

- `womb-support-interface-summary.json`, 4,442 bytes, SHA-256
  `455e566df6611fa66c9f87ec51d66c10c0f22a14da690d67fad8da799558f7e8`.
- `womb-support-interface-receipt.json`, 7,737 bytes, SHA-256
  `1bf3aeedf60c09baefd55236e9af0408f53555e815ec64978ca8dab47a1f09fe`.

Both match the expected pins.

### e. Fix-wave re-runs (2026-11-29)

After the original wave, the upstream working tree gained an independent-budget
deduplication correction in `shared_bus.py` and a revision-label disclosure
change in `multilevel_import.py`. Re-running the three affected commands changed
the report bytes but not the inputs or the default/collection/support-interface
outputs. The three affected files were replaced; `collection-30-cycles.json`,
`support-interface-input.json` and the two `womb-*` files remain byte-identical.

Shared electricity bus:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 --shared-bus examples/shared-bus-profiles.json \
  > /tmp/hab-b-fix.json
```

Result: exit 0. 699,978 bytes, SHA-256
`da0ab712f7068dce6d51aafe300eb698e518ea5c5ff3800309a4e6ab51e341aa`.
Matches the expected fix-wave pin. The 2026-11-28 pin
`a64ee659bfff39badc8acfc87d217b7f167ffe358ed7c0a7547015846c3f16b6` is superseded.

Real OCE multi-level export:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --shared-bus examples/multilevel-bunker-profiles.json \
  --multilevel-construction /workspace/open-construction-equipment/builds/bunker01/construction-resources-multilevel.json \
  --expect-multilevel-sha256 22771174f8ef9579cba1342fef72c12320a517ddf0de2d28fc430d0bf0eaacfc \
  > /tmp/hab-c-fix.json
```

Result: exit 0, expected input SHA verified. 708,234 bytes, SHA-256
`710e360285f3295e197124e311a09cc421767504846e06c994e08d0a28de6a9f`.
Matches the expected fix-wave pin. The 2026-11-28 pin
`b716f8dc80525c6d3553f93c1f258f66cc07aad009bd6c2ab5188bc0d68dde47` is superseded.

Miniature fixture:

```sh
cd /workspace/habitat-resource-sandbox
python3 -B site_comparison.py --days 30 \
  --shared-bus examples/multilevel-bunker-profiles.json \
  --multilevel-construction examples/multilevel-construction-resources.json \
  --expect-multilevel-sha256 8b6f44444593df345fa7ba8c2e1fbe6a935e6a2c7df1355ddf67ff8f8e2d4f8d \
  > /tmp/hab-c2-fix.json
```

Result: exit 0. 707,357 bytes, SHA-256
`88e4825be4f4c9c0917546cab1c66b63451431b993f530640848718c8923188e`.
Matches the expected fix-wave pin. The 2026-11-28 pin
`bcd4bf5bc7afe26aec20b4e2607d37d5940445bf510f0c8cdf1b97d2f051a7a4` is superseded.

All three actual values equal the expected fix-wave values; no value was
forced. The new `deduplicated_*` and `independent_budget.raw_*` fields are the
dedup correction's visible effect. The multi-level reports also gain
`revision_verification`, which records that producer revision labels are not
recomputed and that the full-file SHA-256 pin is the binding.

## Copy and verification

Files were copied with `cp` from `/tmp` and re-hashed in this study directory.
`sha256sum` and `wc -c` in the study directory produced the pins in
[SUMMARY.md](SUMMARY.md); the pinned values are also the exact-byte
`sha256_lf_text` / `bytes_utf8_lf` fields in
`tools/data/research-progress.json`. All files use LF line endings. The fix
wave re-copied only the three affected JSON files and re-hashed them in place;
the other four study files were left byte-identical. The existing
`studies/habitat-occupancy-2026-11-27/` JSON files were not touched.

## Expected-versus-actual summary

Original 2026-11-28 wave (superseded rows are retained for audit):

| Run | Expected SHA-256 | Actual SHA-256 | Status |
| --- | --- | --- | --- |
| collection | `b735a2ba…b1dbe` | `b735a2ba…b1dbe` | match |
| shared bus | `a64ee659…f16b6` | `a64ee659…f16b6` | match, superseded |
| multilevel, real OCE export | `bcd4bf5b…1a7a4` (task) | `b716f8dc…8dde47` | mismatch; expected value belongs to miniature fixture, superseded |
| multilevel, miniature fixture | `bcd4bf5b…1a7a4` (documented) | `bcd4bf5b…1a7a4` | match, superseded |
| support input | `73837c52…67ba3` | `73837c52…67ba3` | match |
| womb summary | `455e566d…f7e8` | `455e566d…f7e8` | match |
| womb receipt | `1bf3aeed…09fe` | `1bf3aeed…09fe` | match |

Fix wave 2026-11-29:

| Run | Expected SHA-256 | Actual SHA-256 | Status |
| --- | --- | --- | --- |
| shared bus | `da0ab712…51e341aa` | `da0ab712…51e341aa` | match |
| multilevel, real OCE export | `710e3602…28de6a9f` | `710e3602…28de6a9f` | match |
| multilevel, miniature fixture | `88e4825b…8923188e` | `88e4825b…8923188e` | match |
| collection, support input, womb summary/receipt | unchanged | unchanged | byte-identical |

## Boundary

Byte pins establish that these exact local documents are the reviewed ones.
They do not establish authenticity, engineering review, physical validation,
life-support sufficiency, sustainability, occupancy safety or any biological
or clinical outcome. The multi-level quantities remain non-habitable and
construction-blocked; the support-interface acceptance is a shape check only.
