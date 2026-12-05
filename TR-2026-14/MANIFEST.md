# TR-2026-14 release bundle - MANIFEST

WACE Technical Report TR-2026-14. Experiment E3: path-level tool exposure for an LLM planner. 20 flows x 2 catalogue versions x conditions (a) top-8 BM25 and (b) path, 3 runs, 2 planners (`qwen3.8:27b`, `claude-sonnet-5-5`): 480 episodes; condition (c) path with cache measured as exposure and path-computation cost. Mock environment, fictional v2 revision, no live server.

The pre-registration was written into an internal record before the run; its hash was not committed to any repository before the run, and the decision to publish was made on 2026-12-05, after the results were known (report Sections 3.7 and 7).

## Public scope

Released: every file the run used and produced - the mock environment, catalogue, flows, retrieval and path code, exposure table, runner, all episode records, the official scorer and its output - plus the pre-registration copies, the independent check and its output. Not released: the planner models (one hosted, one served locally) and the experiment plan and post-run internal record. The AAS Studio source is public at github.com/waceinc/vexplor-aas, commit d3f4e80.

No file is over 5 MB; the repository copy and the Zenodo release bundle hold the same files.

## Search for sensitive strings

All files and the zip were searched for absolute local paths, cloud-sync folder names, internal host names and private addresses, account names, e-mail addresses other than bangdk@wace.me and token-like strings. No match. The pre-registration copies contain internal notes (the author's instruction, machine names, a home-relative working path `~/Documents/vw-eval/...`); they are kept byte-identical. `run_e3.py` names the local model address `127.0.0.1:11434` and the CLI flags used; these are part of the method. A positive control was caught by the same search.

## Reproduce

Run from this folder (Python 3.10+, standard library only):

```
python3 scripts/check.py --regen --out /tmp/check_output.json && cmp /tmp/check_output.json results/check_output.json
```

## Files

| File | Licence | Bytes | sha256 | Notes |
| --- | --- | --- | --- | --- |
| `LICENSES/CC-BY-4.0.txt` | CC BY 4.0 | 18,657 | `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411` | CC BY 4.0 licence text (everything except code). |
| `LICENSES/MIT.txt` | CC BY 4.0 | 1,091 | `63cc5a767e0477f40ff06276be84c82852a7a183d8d53dd7bde845b2dd5cf367` | MIT licence text (code). |
| `README.md` | CC BY 4.0 | 6,606 | `30bf744e980e53fae72926dd16f32e8b759cae0523aa647e422242e6310cdf19` | Bundle guide (English). |
| `e3/tools/catalog.py` | MIT | 20,066 | `80631aadaef350616a4b2a1abacb14d7afebe812ef86429ffec386d1e8212440` | Catalogue v1 and fictional v2, distractor generation, tool specification text. As run; prefix 80631aadaef35061 recorded in the pre-registration. |
| `e3/tools/engine.py` | MIT | 7,726 | `0cf5d73b29513eb588b5de3f7546663bd26e70e763ef1f33a8eb312ce3c3c0c3` | Executor, BM25 retrieval, path closure, cache signature, mock self-test. As run; prefix 0cf5d73b29513eb5 recorded in the pre-registration. |
| `e3/tools/env.py` | MIT | 14,245 | `d8c80c974fd4854b4d30828fd57ee927fc19eb71c1b7387d422b7072d3730e22` | Mock environment (50 modelled tools). As run; prefix d8c80c974fd4854b recorded in the pre-registration. |
| `e3/tools/expo.py` | MIT | 2,162 | `76e1b3fac46e40ef22459f99e5505d267aac88316b1098e24c7912c83159f2db` | Exposure computation. As run; prefix 76e1b3fac46e40ef recorded in the pre-registration. |
| `e3/tools/flows.py` | MIT | 13,873 | `aff0787352bfe171064e600dca7f8ceabf45f8427af796c1fff9afb709c4309e` | 20 flows, goal predicates, reference paths. As run; prefix aff0787352bfe171 recorded in the pre-registration. |
| `e3/tools/run_e3.py` | MIT | 5,919 | `9348532d207bb78bfb48c94cec7aec5e8aed4fe758bce7d33c4ed2dafa70af41` | Runner (prompts, planner calls, one rewrite). As run; prefix 9348532d207bb78b recorded in the pre-registration. |
| `e3/tools/score_e3.py` | MIT | 3,547 | `5965ecc31b2053e70c27406f92583afd38ded89ee30dceae55bb53b6c8882b71` | Official scorer as run; not hash-fixed before the run. Reference only - the check does not use it. |
| `e3/work/aas_routes_d3f4e80.txt` | CC BY 4.0 | 5,234 | `bfe9b0d88da670ca9ae86ce4ff52238c3dfa33ee5feba9da382bf74e49dc1890` | 156 route registrations (method, pattern) extracted from github.com/waceinc/vexplor-aas commit d3f4e80 (Apache-2.0 source). |
| `e3/work/exposure.json` | CC BY 4.0 | 51,362 | `82aac1fe7e09c3093f9094fdbb01a4e471f4f823679b01deced4aecdd854f16c` | Exposed tools per flow x version x condition. As run; prefix 82aac1fe7e09c309 recorded in the pre-registration. |
| `e3/work/runs.jsonl` | CC BY 4.0 | 522,439 | `e9d90f788c4d604a18219f33556573619f901f2e5fcbd38c23b6f9c5f269fc07` | All 480 episodes as written by the runner (byte-identical). |
| `e3/work/scores.json` | CC BY 4.0 | 15,121 | `e3e99ecd717b21187bb17b4322253f6749166e5504f009a59b80f9bbbc588cbd` | Official scorer output (byte-identical). |
| `preregistration/E3_사전등록_2026-12-04_1841.md` | CC BY 4.0 | 9,000 | `6ac896dbd855e10236cc67b3452afadac14c419fd1466c0b1a7d337691a83132` | Internal experiment record as of 18:41 KST, 2026-12-04 (Korean), byte-identical copy; Section 1 is the pre-registration. No repository record of this hash exists from before the run. |
| `preregistration/history/E3_사전등록_2026-12-04_1841_earlier.md` | CC BY 4.0 | 8,962 | `0f8a58d1383e6f651a67807a31e3a5779fb49543a2a3a2a4c9be1b2633b32537` | Earlier copy from the same minute, before a wording-only edit (Korean), byte-identical. |
| `results/check_output.json` | CC BY 4.0 | 15,346 | `808544f76d7c23fecb092dbcf3ca47c94396dd7312c63e0d06c50e4b85cee635` | Output of scripts/check.py --regen: 327 of 327 values equal to scores.json; exposure regenerated byte-identical; self-test [PASS]. |
| `scripts/check.py` | MIT | 16,714 | `e4e2133a5740702aa72b52591d52784e1397e9dfda6d18e8226b9cfefab04acd` | Independent check of every number in the report (standard library; does not import the scorer). |

Total 18 files, 738,070 bytes (without this MANIFEST).

Licences: code (`.py`) MIT; everything else CC BY 4.0. Byte-identical files carry no licence notice inside; this table declares it. No patent licence is granted (see README.md and the report).
