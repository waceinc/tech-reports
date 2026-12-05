# TR-2026-12 release bundle - MANIFEST

WACE Technical Report TR-2026-12. Company-document question answering with and without a permission-scoped search tool: 16 questions x 3 repetitions per condition. Aggregate tables only.

## Public scope

Released: per-run results (correct or not, timed out or not, seconds) for every condition reported, model and setup per condition, cost assumptions, counts of fabricated answers without a tool, and an independent check script with its output.

Not released: question texts, answers, required items and the scorer, the search tool and its results, the instruction text, the company documents, token counts per run, run logs, model weights (public upstream). The results cannot be reproduced outside the company; they are the company's own measurements.

## Search for sensitive strings

All files were searched for local absolute paths, internal host and server names, network addresses, internal code-version identifiers, e-mail addresses, person and customer names, and Korean text. No match, except the company's legal name in Korean in `LICENSES/MIT.txt` (the same licence text as in the repository root). A positive control (a planted internal path) was caught by the same search.

## Reproduce

```
python3 scripts/check.py
```

Run from this folder (Python 3.8+, standard library). It rewrites `results/check_output.json`; the released file is its output.

## Files

| File | Bytes | SHA-256 | Licence |
| --- | --- | --- | --- |
| `LICENSES/CC-BY-4.0.txt` | 18657 | `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411` | CC BY 4.0 |
| `LICENSES/MIT.txt` | 1091 | `63cc5a767e0477f40ff06276be84c82852a7a183d8d53dd7bde845b2dd5cf367` | CC BY 4.0 |
| `README.md` | 3822 | `07bb26ce06754689f491f3a67529b8d908a086c0689d09b1c7ae083c838ac418` | CC BY 4.0 |
| `results/check_output.json` | 8181 | `e602681dfd1433c1a863e8509682680467c197f2d7822a1c44f8ac676ccfe36a` | CC BY 4.0 |
| `results/conditions.json` | 2245 | `6a3e2dd33e84fd4eb9bb27a9a54f6a03eb217f42e1a0cd1af24d2535fc71ba02` | CC BY 4.0 |
| `results/cost.json` | 1285 | `8de5ad07b8dd94920e903192bbc0207c55e060e5ee038d704ac85d3189633edf` | CC BY 4.0 |
| `results/fabrication_no_tool.csv` | 121 | `6ba704496e81fcc84f5468d14e0f0f58f8700640f36e962261a08697addbc94e` | CC BY 4.0 |
| `results/runs.csv` | 47138 | `5f6b3c36629aeead0574d6e4ffd0f02f3513409e892af8aef31420a0acd8f727` | CC BY 4.0 |
| `scripts/check.py` | 2754 | `62a6355fbb925be4d25b38c1de3ed6eae889ac8872cb009cbca813f94a041273` | MIT |
