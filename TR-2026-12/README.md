# TR-2026-12 release bundle — company-document question answering with and without a search tool

WACE Technical Report TR-2026-12. This bundle holds **aggregate tables only**: for every run, whether it was correct,
whether it hit the 12-minute limit and how long it took, plus the cost assumptions and the counts of fabricated answers
without a tool. An independent script recomputes every count, median and 90th percentile in the report from these tables.

**Not reproducible.** The questions, the answers, the scoring rules, the search tool and the company documents are not
released. The results are the company's own measurements; a reader can recount them but cannot rerun or rescore them.

**No public pre-registration.** The measurement plans were written only in internal documents, and the decision to
publish was made after the earlier results were known and before the main batch finished (report Section 4).

## Layout

| Path | Content |
| --- | --- |
| `results/runs.csv` | One line per run: `condition`, `model` (see `results/conditions.json`; GFM = Claude Opus 5.5, OSS-27B = qwen3.8:27b, OSS-27B-ST1/ST2 = qwen3.8:27b with the Section 5.5 adapter, OSS-36-27B-D and OSS-36-35B-D = qwen3.6:27b and qwen3.6:35b-a3b in the main batch, OSS-36-27B, OSS-36-35B and OSS-GPTOSS = earlier runs of qwen3.6:27b, qwen3.6:35b-a3b and gpt-oss:120b with a 65,536-token context), `setup` (`no_tool` or `search_tool`), `tool_version` (A–D, `-` without a tool), `question` (Q01–Q16; Q15 and Q16 are the two questions whose correct answer is that no such record exists), `repetition` (1–3), `correct` (0/1), `timed_out_12min` (0/1), `seconds` |
| `results/conditions.json` | Model name and setup for each condition label |
| `results/cost.json` | Per-run API cost of the global foundation model (mean and median over runs with a usage record), list prices, exchange rate, and the power, run-time and electricity assumptions for the open-source LLM, with sources |
| `results/fabrication_no_tool.csv` | Section 5.6 counts, made by reading all 96 no-tool answers (answers not released) |
| `results/check_output.json` | Output of `scripts/check.py` |
| `scripts/check.py` | Recomputes the per-condition counts, medians and 90th percentiles, the per-question counts, the company-fact and "no record" splits and the run-by-run pair comparison from `runs.csv` (Python standard library) |
| `MANIFEST.md` | SHA-256, size and licence of every file |
| `LICENSES/` | CC BY 4.0 and MIT licence texts |

## Rerun the check

```
python3 scripts/check.py
```

Run from the bundle root. It rewrites `results/check_output.json`; the released file is its output.

## Condition labels

| Label | Meaning |
| --- | --- |
| `none_gfm`, `none_oss` | No tool (Section 5.1) |
| `D_gfm`, `D_oss`, `D_qwen36_35b`, `D_qwen36_27b` | Main batch: fixed copy of the search tool (version D), thinking off and 131,072-token context for the open-source models (Sections 5.1, 5.2) |
| `A_gfm`, `A_oss`, `B_gfm`, `B_oss`, `C_gfm`, `C_oss` | Earlier search-tool versions A, B, C (Section 5.3) |
| `D_oss_live` | qwen3.8:27b on version D's code but on the deployment in use, not the fixed copy (Section 5.2) |
| `C_oss_repeat` | Repeat of `C_oss` on the second deployment of version C (Section 5.3) |
| `I_gfm` | Search tool version I, global foundation model only (no valid pair; Section 5.3) |
| `A_oss_selftrain1`, `A_oss_selftrain2` | qwen3.8:27b with an adapter trained on its own filtered answers (Section 5.5) |
| `A_qwen36_35b`, `A_qwen36_27b`, `A_gptoss_120b` | Earlier runs with a 65,536-token context window; reference values only (Appendix B) |

## Licence

`scripts/check.py` is under the MIT licence; every other file is under CC BY 4.0 (see `LICENSES/`). Copyright (c) 2026
WACE Inc. No licence is granted under any patent of WACE Inc.
