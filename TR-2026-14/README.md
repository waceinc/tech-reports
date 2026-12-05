# TR-2026-14 release bundle — E3: path-level tool exposure for an LLM planner (mock environment)

WACE Technical Report TR-2026-14. This bundle holds everything experiment E3 used and produced: the mock environment
and tool catalogue, the 20 flows with their reference paths, the retrieval and path code, the exposure table, the
runner, all 480 planning episodes, the official scorer and its output, the pre-registration (internal record) and an
independent check that recomputes every number in the report from these files.

**Mock environment — fictional v2 revision — no live server.** The 50 stateful tools are our model of an HTTP API; the
107 other tools are stateless distractors; v2 is a revision we invented. No request was sent to any server. Every
number below holds only under these conditions.

**Pre-registration and publication.** The pre-registration was written as Section 1 of an internal experiment record
before the run. Its hash was not committed to any repository, public or private, before the run. Two copies of the
record from 18:41 KST on 2026-12-04, the minute in which the run started, are in `preregistration/`. The decision to
publish was made on 2026-12-05, after the results were known (report Sections 3.7 and 7).

## What E3 asked

An LLM planner must reach a business goal through an HTTP API whose tools were taken from the route registrations of
VEXPLOR AAS Studio (github.com/waceinc/vexplor-aas, Apache-2.0, commit `d3f4e80`). Condition (a) gives it the top 8 tools of a
BM25 search over the goal; (b) adds, for each of the 8, every tool that provides one of its unmet prerequisites
(recursively) and its completion-evidence tool; (c) is (b) with a path cache invalidated by a specification signature.
Two planners (`qwen3.8:27b` on a local Ollama server, thinking off; `claude-sonnet-5-5` through the Claude Code CLI)
wrote one JSON plan per episode and could rewrite once after the first error.

| Result (mock environment, fictional v2, no live server) | Value |
| --- | --- |
| Flows with every needed tool exposed, (a) / (b) / (c) | 12/20 / 20/20 / 20/20 in both versions |
| Task success (a) → (b), `qwen3.8:27b` | v1 0.533 → 0.900, v2 0.567 → 0.850 (60 episodes each) |
| Task success (a) → (b), `claude-sonnet-5-5` | v1 0.550 → 0.950, v2 0.600 → 1.000 (60 episodes each) |
| Paired difference (b) − (a), all 20 flows | +0.367, +0.283, +0.400, +0.400 (intervals in the report, Section 4.3) |
| Specification reads during path building, (b) / (c) | 893 / 251 (−72%); not counting the cache's signature computations (695 tool entries at lookups, 251 when storing); counting them, (c) read 1,197 entries against 893 for (b) (report Section 4.6) |

## Layout

| Path | Content |
| --- | --- |
| `preregistration/E3_사전등록_2026-12-04_1841.md` | Internal experiment record as of 18:41 KST (Korean), byte-identical; Section 1 is the pre-registration, Sections 0 and 2 were still empty |
| `preregistration/history/E3_사전등록_2026-12-04_1841_earlier.md` | Earlier copy from the same minute, before a wording-only edit (Korean), byte-identical |
| `e3/tools/env.py` | Mock environment: state handlers, preconditions and error codes of the 50 modelled tools |
| `e3/tools/catalog.py` | Catalogue v1 and the fictional v2; distractors generated from `e3/work/aas_routes_d3f4e80.txt`; tool specification text |
| `e3/tools/flows.py` | The 20 flows: goal sentence, initial state, goal predicate, reference path per version |
| `e3/tools/engine.py` | Plan executor (`$N.field`, `[key=value]` references), BM25 retrieval, path closure, cache signature, mock self-test |
| `e3/tools/expo.py` | Exposure computation (writes `e3/work/exposure.json`) |
| `e3/tools/run_e3.py` | Runner: prompts, planner calls, one rewrite, episode records (appends to `e3/work/runs.jsonl`) |
| `e3/tools/score_e3.py` | Official scorer (writes `e3/work/scores.json`); not hash-fixed before the run |
| `e3/work/aas_routes_d3f4e80.txt` | 156 route registrations (method, pattern) extracted from the public commit `d3f4e80` |
| `e3/work/exposure.json` | Exposed tools per flow, version and condition, with the needed tools and the missing ones |
| `e3/work/runs.jsonl` | 480 episodes: key, model, version, flow, condition, run, success, executed calls with status and error, and per planner call the raw text, parsed plan, seconds, input and output tokens and reported cost |
| `e3/work/scores.json` | Official scorer output |
| `scripts/check.py` | Independent check (see below) |
| `results/check_output.json` | Output of `scripts/check.py --regen` |
| `LICENSES/` | MIT and CC BY 4.0 texts |
| `MANIFEST.md` | SHA-256, size and licence of every file |

The files under `e3/` keep the folder layout of the original run, so the tools find each other and their data. They are
byte-identical to the files used in the run; the six tool files other than the scorer and `exposure.json` match the
16-digit SHA-256 prefixes recorded in the pre-registration (Section 1-7).

## Recompute

Python 3.10+ (standard library only). From this folder:

```
python3 scripts/check.py --regen --out /tmp/check_output.json && cmp /tmp/check_output.json results/check_output.json
```

`check.py` reads `e3/work/runs.jsonl`, `e3/work/exposure.json` and the reference paths in `e3/tools/flows.py`, and does
not import the scorer. It compares 327 values with `e3/work/scores.json` (0 differences in the released output). With
`--regen` it also re-runs the exposure computation with the released code (the result must equal
`e3/work/exposure.json` byte for byte), counts the specifications read while building paths under (b) and (c) and the cache's signature reads, and runs
the mock self-test (`[PASS]`). The published output was made with Python 3.15.

The mock self-test alone: `python3 e3/tools/engine.py` (prints `selftest [PASS]`). Running `e3/tools/expo.py` or
`e3/tools/score_e3.py` directly rewrites `e3/work/exposure.json` or `e3/work/scores.json` in place; work on a copy if you
want to compare. `e3/tools/run_e3.py` calls the planners and needs access to the same models.

## Scope

This bundle does not describe AAS Studio's behaviour, any of its releases or any live server, and it does not show that
AAS Studio contains path-level tool discovery. It is not a reproduction of the studies in arXiv:2612.01375. Limitations
are listed in Section 7 of the report.

Licences: code (`.py`) MIT; everything else CC BY 4.0. Hash-fixed and byte-identical files carry no licence notice
inside; `MANIFEST.md` declares it. No patent licence is granted (see the report's Licence section).
