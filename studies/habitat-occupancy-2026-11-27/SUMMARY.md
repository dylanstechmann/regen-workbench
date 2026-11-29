# Habitat occupancy subsystem studies (2026-11-27)

Agent-run comparisons from the `habitat-resource-sandbox` repository, copied
here for Research Desk curation. Every number is synthetic; the fixtures use
invented inputs, and nothing here establishes life support, occupancy safety
or sustainability.

- `atmosphere-30-cycles.json` — 30-day atmosphere audit, both makeup-oxygen
  modes. Without makeup oxygen the Earth fixture first breaches its oxygen
  floor at hour 84 and the Moon fixture at hour 48; the Mars fixture's stuck
  scrubber crosses its carbon-dioxide ceiling at hour 60 in both modes.
- `thermal-30-cycles.json` — 30-day heat-rejection audit. Earth holds 21 °C;
  the Moon passes its 26 °C ceiling at hour 144 on undersized radiators; Mars
  cools to its 18 °C band floor and holds.
- `maintenance-30-cycles.json` — 30-day maintenance audit, both
  spares-delivery modes. With deliveries no subsystem loses service; without
  them the scrubber, treatment and rejection loops first lose service at hours
  60, 72 and 36 in the Earth, Moon and Mars fixtures.

Boundary: interval-ledger bookkeeping over invented schedules. No partial
pressures, humidity, water quality, failure physics, reliability statistics,
nutrition or safe-habitation claim. The habitat repository's
`docs/FRONTIER_VS_ESTABLISHED.md` records the full evidence boundary.

Fix-wave note (2026-11-29): the `habitat-thermal-rejection` progress card
previously added a sentence about a one-day Earth rejection outage. No pinned
artifact in this folder contains that run, so the sentence was removed rather
than vendoring a fourth artifact. The run is reproducible with
`python3 -B thermal.py examples/thermal-profiles.json --scenario earth-underground
--cycles 30 --interrupt 0 24` (peak and final 26.3 °C), but it is not a pinned
study result here. The three JSON artifacts in this folder are unchanged.

Next useful step: replace the invented failure schedules and sink capacities
with measured, provenance-recorded site data before reading any number as a
design input.
