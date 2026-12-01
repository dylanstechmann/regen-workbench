# Provenance

Agent-run on 2026-12-01 (UTC) as an AI-assisted hobby/learning snapshot. The
producer report was generated in a sibling working tree, copied byte-for-byte
into this study, and pinned with SHA-256. No sibling file was edited, staged or
committed. No network request, credential, Docker service or deployment was
used.

## Source revision

The report was captured from the base-editing-evidence working tree at base
`efd4361c00026bafff5c43e53d0df6435ca101a7`. The [producer review revision](https://github.com/dylanstechmann/base-editing-evidence/blob/3a85d6642ee5473bb4947eda9e3f82b3423fcb4b/examples/plant-agriculture-rollup/report.json) holds the byte-identical report.

Executed code (SHA-256):

- `base-editing-evidence/src/baseevidence/agriculture_rollup.py` —
  `d44defcc4a9cbb111b58e4249e13e31394a3335f876e97ecdf288c1b33bd735b`
- `base-editing-evidence/src/baseevidence/cli.py` —
  `f17612edf084f6094ceddd33d0e0a9257542efa157872e4a5a6ed6204158f9da`

Producer input pins embedded in the report (SHA-256), re-verified against the
sibling data files on 2026-12-01:

- `base-editing-evidence/data/outcomes.json` —
  `aaca627e4df181ced100fe5d3fd7e775390abbb48f182131829234ea2323729f`
- `base-editing-evidence/data/studies.json` —
  `1ab4ad29c47f7001cd88eddfed709a8286f6b9ed00764d05bd961486cd98fb58`
- `base-editing-evidence/data/plant_addendum.json` —
  `bffc1c0e10a1daa4ee3d374d4dacef9c87bcde2fa93da81ac6663b0994917880`

## Command and output

```sh
# Run from the base-editing-evidence repository root.
PYTHONPATH=src python3 -B -m baseevidence.cli audit-plant-agriculture --out /tmp/plant-rollup-verify
```

Result: exit 0. `/tmp/plant-rollup-verify/report.json` →
`plant-agriculture-rollup.json`, 8,706 bytes, SHA-256
`33c218d1abbd2c7f30a800bf0a78c8cfe6cb5cb39ebc21b159fbdb97debf8e1e`.
The fresh regeneration is byte-identical to both the sibling snapshot
`examples/plant-agriculture-rollup/report.json` and the copy vendored here.
The file is sorted-key UTF-8 JSON with LF line endings and no CR bytes.

## Copy and verification

The file was copied with `cp` from the sibling snapshot and re-hashed in this
study directory; `sha256sum` and `wc -c` produced the pin recorded in
[SUMMARY.md](SUMMARY.md) and in `tools/data/research-progress.json`. The
independent regeneration above reproduced the same bytes, so the pin is
reproducible from the executed producer code.

## Boundary

Byte pins establish that these exact local documents are the reviewed ones.
They do not establish authenticity, scientific review, agronomic or field
efficacy, yield, food safety, environmental-control sufficiency or any
biological, clinical or habitat outcome. The rollup is descriptive catalog
arithmetic over abstract-only indexed metadata; missing denominators remain
undocumented and are never coerced to zero.
