# TR-2026-13 release bundle — E1: column-level data lineage in the prompt and text-to-SQL accuracy

WACE Technical Report TR-2026-13. This bundle holds the per-call records of experiment E1, the gold annotations, the
synthetic pipelines and data generator, the scripts as run, the pre-registration, and a separate recomputation script (it does not import the scorer) that
recomputes every value of the official scorer output from the public files (using the official outcome flags for the 396
redacted SQL calls; after `scripts/rehydrate.py` it recomputes those outcomes from rows).

**Pre-registration and publication.** The pre-registration was fixed in an internal record only (file written
2026-12-04 14:16:10 KST, nine minutes before the official run; SHA-256 recorded by a private automatic backup and a
private session log). No public or third-party record was made before the run, and the decision to publish was made on
2026-12-05, after the results were known (report Sections 4 and 7). It fixed no verdict lines or predictions. A reader
can compare the released pre-registration with its hash but cannot verify from a third-party record that it was fixed
before the results.

**No code or data files of the dbt Labs repositories are included** (the Apache-2.0 licence text of `jaffle_shop` is included as its licence requires). Of the four public example repositories used, only
`jaffle_shop` has a licence (Apache-2.0). For the 22 questions and 396 SQL calls on the other three, result rows are
replaced by their row count and SHA-256 values; `scripts/rehydrate.py` rebuilds them from the repositories. Table and column names, short transformation descriptions, questions, gold SQL and model outputs that refer to those repositories are included; their code and seed data are not.

## What E1 asked

For 60 business questions over 15 small pipelines (8 public, 7 synthetic manufacturing), two models wrote one DuckDB query
each under (a) schema only, (b) schema plus the lineage of the pipeline's target columns that the same model extracted
from the pipeline code, (c) schema plus the gold lineage. Models: Qwen3.8 27B (Ollama `qwen3.8:27b`, Q4_K_M, no additional
training) and `claude-sonnet-5-5`; three runs each. Main result (execution accuracy, all 60 questions):

| Model | (a) | (b) | (c) | (b) − (a), 95% interval |
| --- | --- | --- | --- | --- |
| Qwen3.8 27B | 0.833 | 0.900 | 0.917 | +0.067 [+0.011, +0.128] |
| claude-sonnet-5-5 | 0.956 | 1.000 | 0.978 | +0.044 [0.000, +0.100] |

Public and synthetic subsets, extraction accuracy, ratings and the deviations from the pre-registration are in the report.

## Layout

| Path | Content |
| --- | --- |
| `fixed/E1_사전등록_2026-12-04.md` | Pre-registration (Korean), byte-identical; SHA-256 `fb87e611aaa863d8a67d6366f6395556195a8698382a0a33a4e016678dce54e4` |
| `fixed/history/` | Runner and scorer as written before the run, reconstructed from the author's session log |
| `tools/` | Scripts as run: `build_db.py`, `gold_spec.py`, `freeze_gold.py`, `run_e1.py`, `score_e1.py`, `rate_e1.py`, `spark_probe.py` |
| `synthetic/internal_mfg/` | Synthetic data generator (seed 42) and the seven synthetic pipelines |
| `data/gold_public.json` | 60 gold items (lineage, question, gold SQL, gold result or its hashes) |
| `data/sources.json` | Repository addresses, commits, licence status, original hashes, redaction rule |
| `results/calls_public.jsonl.gz` | 1,442 call records (360 extraction, 1,080 SQL, 2 test calls) |
| `results/ratings.jsonl`, `results/scores.json` | 720 model ratings and the official scorer output, byte-identical |
| `results/check_output.json`, `check_output_full.json`, `tables.json`, `tables_full.json` | Outputs of the scripts below (bundle and full mode) |
| `results/rehydrate_output.txt` | Output of one rebuild with `scripts/rehydrate.py` (2026-12-05) |
| `scripts/check.py`, `tables.py`, `rehydrate.py` | Separate recomputation, exploratory counts, rebuild |

The internal tool paths in `tools/` expect the original working layout (`work/`, `src/`); `scripts/rehydrate.py` creates
it in a temporary folder.

## Rerunning the checks

Python 3 (tested with 3.15.2); the check needs only the standard library.

```
python3 scripts/check.py --out /tmp/check.json          # bundle mode: 376 values, 0 differences expected
python3 scripts/tables.py --out /tmp/tables.json
```

Full mode needs `git`, network access and `pip install duckdb==2.0.1 jinja2==3.1.6`:

```
python3 scripts/rehydrate.py --work /tmp/e1      # clones the 4 repositories at the stated commits, rebuilds the database
python3 scripts/check.py --gold /tmp/e1/work/gold.json --calls /tmp/e1/work/calls.jsonl --out /tmp/check_full.json
```

DuckDB sums floating-point values in parallel, so a rebuild can change the last digits of some values; the scripts compare
them after the scorer's normalisation (numbers rounded to two decimals).

## Scope

This is not peer-reviewed. It concerns two specific models, three runs each, 60 questions on small example and synthetic
pipelines; it says nothing about production pipelines, larger schemas or fine-tuned extractors. Gold annotations, the
synthetic pipelines and this bundle's scripts were written with LLM coding agents; the transformation and aggregation
scores come from two model raters, not people.

## Licence

Code (`.py`): MIT. Everything else: CC BY 4.0, except values derived from the `jaffle_shop` example data (Apache-2.0).
Licence texts are in `LICENSES/`. This release does not grant any licence under patents of WACE Inc., including Korean
patents No. 10-2904772, No. 10-3003470 and No. 10-3044060, or under any pending or future patent application of WACE Inc.
