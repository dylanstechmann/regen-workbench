# Where the editing evidence records an independent-unit count

The Research Desk uses this AI-assisted inventory to track a reporting question for the owner's regenerative medicine and aging learning projects. A count belongs to a particular observation. Two endpoints from the same cohort may count the same individuals.

In this agent-run replay, the source catalog contains 54 observation rows across 23 studies. Of these rows, 27 name a number of independent units and 27 leave it undocumented. Six of seven adverse-event rows give a count. The remaining row, `car-t-pik3cd-safety-panels`, carries the source-reported no-signal label.

## Aging-model example

The source catalog associates these seven observations with `progeria-mice-2021`. Three have a recorded count. Four leave it undocumented. The mouse model and its individual outcomes have distinct scopes. These inventory counts establish neither benefit in humans nor whole-body rejuvenation. [Cataloged source, Koblan and colleagues](https://pubmed.ncbi.nlm.nih.gov/33408413/)

| Catalog observation | Independent-unit count as recorded |
| --- | --- |
| `progeria-molecular-correction` | Undocumented |
| `progeria-vascular-response` | Undocumented |
| `progeria-survival` | 22 |
| `progeria-earlier-cohort-survival` | 23 |
| `progeria-necropsy-liver-tumors` | 9 |
| `progeria-vector-integration` | Undocumented |
| `progeria-liver-snv-composition` | Undocumented |

## Reproduction

Run the evidence producer from the base-editing-evidence checkout with the denominator-coverage update. The Desk stores the exact generated report under `domain-rollup.json`. The table selects observation records by the study ID above.

```sh
PYTHONPATH=src python3 -B -m baseevidence.cli rollup-domains data/outcomes.json --studies data/studies.json --out /tmp/editing-coverage
```

| Input or output | SHA-256 |
| --- | --- |
| `data/outcomes.json` | `aaca627e4df181ced100fe5d3fd7e775390abbb48f182131829234ea2323729f` |
| `data/studies.json` | `1ab4ad29c47f7001cd88eddfed709a8286f6b9ed00764d05bd961486cd98fb58` |
| `src/baseevidence/outcomes.py` | `1f19c6a3cbf32c7effa19e7d12edd30dcff20f150e093e635b208181163285bd` |
| `domain-rollup.json` | `0373c0861d8019452e34b9c729861c8a0cf29452aaf8359279b133a2dbc26b1d` |

This replay uses the metadata already curated in base-editing-evidence. Human scientific review is unrecorded.
