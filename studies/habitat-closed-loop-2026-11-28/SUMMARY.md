# Habitat closed-loop bookkeeping (2026-11-28 wave)

Agent-run, synthetic comparisons copied from the `habitat-resource-sandbox`
working tree, with a dimensionless handoff consumed once by
`artificial-womb-models`. Re-pinned on 2026-11-29 after the upstream
independent-budget dedup fix in `shared_bus.py` and the revision-label
disclosure change in `multilevel_import.py`; the three affected artifacts were
replaced and the superseded 2026-11-28 pins are recorded in the provenance.
Every input is invented, every number is software bookkeeping, and nothing here
establishes life support, safe habitation, sustainability or a biological
result. Exact commands, source revisions and byte pins are in
[PROVENANCE.md](PROVENANCE.md).

Source revisions: `habitat-resource-sandbox`
`23e66cb916db0cd67814a7fe464780dd641468b4`, `artificial-womb-models`
`7a35a4712598ae727c48ae80b03505808509a52d`, and
`open-construction-equipment` `961e6d598c27c6a6e5b3364d493246cc449f9e48`.
Both sibling trees were dirty from the wave and fix-wave patches; the executed code hashes,
exact commands and expected-versus-actual output hashes are in the provenance.

## Local water collection at 2 kWh per litre

`collection-30-cycles.json` runs the 30-day comparison with
`--collection-kwh-per-l 2`. Earth collects all 360 L of its modeled potential
under both autonomy delivery modes. The Moon collects 99 of 180 L and first becomes
electricity-limited at hour 84; Mars collects 186 of 360 L and first becomes
limited at hour 36. Collection is an alternative use of leftover autonomy
electricity, not a water-quality or potable-supply result.

## One shared site electricity bus

`shared-bus-30-cycles.json` dispatches one invented generation/storage budget
across seven demand categories. The fix wave's independent-budget dedup
correction changed the report bytes and added per-category deduplicated totals,
but not the served/requested values quoted here. All three sites first leave a modeled demand
unserved at hour 12 in both maintenance spare-delivery modes. Air scrubbing, water
treatment and thermal rejection are served before base autonomy, farm lighting,
collection and maintenance lift. With maintenance spare deliveries enabled, Earth serves
2,556 kWh of 4,577.49 requested; the Moon and Mars each serve 2,196 kWh (of
4,220.85 and 4,544.08 requested). The bus couples electricity only; it has no
thermal, reliability, protection or construction-to-operation coupling.

## Three-level construction stocks

`multilevel-30-cycles.json` consumes the real OCE multi-level export at its
pinned SHA-256 and recomputes 3 levels, 56.8695 m³ gross concrete, 246 kWh
modeled-only construction energy and a separate 12 kWh modeled-only vertical
transport allowance. Fourteen work packages and one fleet entry remain
unknown, and all 15 human gates stay unresolved. The concept is non-habitable,
construction-blocked and not authorized; no construction quantity becomes
recurring habitat demand.

`multilevel-fixture-30-cycles.json` is the same comparison against the
invented miniature fixture. After the fix wave it pins at
`88e4825be4f4c9c0917546cab1c66b63451431b993f530640848718c8923188e`;
the real-export run pins at
`710e360285f3295e197124e311a09cc421767504846e06c994e08d0a28de6a9f`.
The superseded 2026-11-28 pins were
`bcd4bf5bc7afe26aec20b4e2607d37d5940445bf510f0c8cdf1b97d2f051a7a4`
for the miniature fixture and
`b716f8dc80525c6d3553f93c1f258f66cc07aad009bd6c2ab5188bc0d68dde47`
for the real OCE export. Both exact outputs are retained. The fix wave also
added `revision_verification`, which records that producer revision labels are
not recomputed and that the full-file SHA-256 pin is the binding.

## Dimensionless support-interface handoff

`support-interface-input.json` is the bounded
`synthetic-habitat-support-interface-input/1` export from the habitat
comparison. The `artificial-womb-models` consumer accepted it and wrote
`womb-support-interface-summary.json` and `womb-support-interface-receipt.json`.
Across the three sites the summary records one service-degraded site and two
shortfall sites, with mean service fraction 0.2222 and maximum shortfall ratio
0.6667. Acceptance is shape validation only: the consumer defines no
atmosphere, thermal, water, food, pressure, radiation or occupancy setpoint and
maps nothing to gestational time, physiology or clinical outcome.

## Artifact pins

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `collection-30-cycles.json` | 11,403 | `b735a2ba78f3980db2193a302210e5cc0961c8b5391d08c7e0904930022b1dbe` |
| `shared-bus-30-cycles.json` | 699,978 | `da0ab712f7068dce6d51aafe300eb698e518ea5c5ff3800309a4e6ab51e341aa` |
| `multilevel-30-cycles.json` | 708,234 | `710e360285f3295e197124e311a09cc421767504846e06c994e08d0a28de6a9f` |
| `multilevel-fixture-30-cycles.json` | 707,357 | `88e4825be4f4c9c0917546cab1c66b63451431b993f530640848718c8923188e` |
| `support-interface-input.json` | 9,075 | `73837c5223455ddabe10d529d04e39c3eeaa98e4da652424ea1613ba56c67ba3` |
| `womb-support-interface-summary.json` | 4,442 | `455e566df6611fa66c9f87ec51d66c10c0f22a14da690d67fad8da799558f7e8` |
| `womb-support-interface-receipt.json` | 7,737 | `1bf3aeedf60c09baefd55236e9af0408f53555e815ec64978ca8dab47a1f09fe` |

Superseded 2026-11-28 pins (kept for audit): shared bus
`a64ee659bfff39badc8acfc87d217b7f167ffe358ed7c0a7547015846c3f16b6`
(692,204 bytes), real export
`b716f8dc80525c6d3553f93c1f258f66cc07aad009bd6c2ab5188bc0d68dde47`
(699,064 bytes) and miniature fixture
`bcd4bf5bc7afe26aec20b4e2607d37d5940445bf510f0c8cdf1b97d2f051a7a4`
(698,187 bytes).

## Boundary

These are interval-ledger and shape checks over invented schedules and
invented construction quantities. `sustainability` remains `not_assessed`.
They do not assess water quality, power availability, reliability, structural
adequacy, egress, fire safety, life-support closure, occupancy safety or
biology. The multi-level
concept remains non-habitable and construction-blocked. The support-interface
acceptance is a software-contract result, not evidence of a support device,
gestation or clinical outcome.

## Next useful step

Replace the invented site water potentials, generation traces, storage limits,
priority rules and construction gates with measured, provenance-recorded data
and qualified engineering review before reading any value as a design input.
