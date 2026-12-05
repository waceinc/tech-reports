# TR-2026-13 release bundle - MANIFEST

WACE Technical Report TR-2026-13. Experiment E1: column-level data lineage in the prompt and text-to-SQL execution accuracy; 60 questions over 15 pipelines (30 public, 30 synthetic), two models, three conditions, three runs.

The pre-registration was fixed in an internal record only (written 2026-12-04 14:16:10 KST, SHA-256 `fb87e611aaa863d8a67d6366f6395556195a8698382a0a33a4e016678dce54e4`); no public or third-party record was made before the run, and the decision to publish was made on 2026-12-05, after the results were known (report Sections 4 and 7).

## Public scope

Released: the pre-registration (byte-identical), the runner and scorer as written before the run, the scripts as run, the synthetic generator and pipelines, the gold annotations, all call records, ratings and the official scorer output, the separate recomputation script (does not import the scorer), the table script and the rebuild script with their outputs. No file is over 5 MB; the repository copy and the Zenodo release bundle hold the same files.

Not released: any code or data file of the dbt Labs repositories `jaffle_shop`, `jaffle-shop`, `mrr-playbook` and `attribution-playbook` (the reader obtains them from GitHub at the commits in `data/sources.json`; only the Apache-2.0 licence text of `jaffle_shop` is included, as its licence requires); query results of the last three, which have no licence (replaced by row count and SHA-256 values; `scripts/rehydrate.py` restores them); the DuckDB file; the internal results document beyond its pre-registration section; run logs; the session log.

## Search for sensitive strings

All files and the decompressed content of the `.gz` file were searched for absolute user paths, home-relative paths, cloud-sync and working-folder names, private IP addresses, internal host and account names, e-mail addresses other than bangdk@wace.me, token-like strings and staff names. Matches: the byte-identical pre-registration contains the author's name and one home-relative folder path of the original raw data (line 7), and the header comment of `tools/gold_spec.py` names the author; these files are kept as run. The pre-registration also names in-house systems and machines and quotes an internal instruction; it is kept because the file is byte-identical. No other match. A positive control (planted path, IP address, e-mail, token and a planted path inside the `.gz`) was caught by the same search.

## Reproduce

`python3 scripts/check.py --out <file>` recomputes all 376 values of `results/scores.json` from the bundle, using the official outcome flags for the 396 redacted SQL calls (0 differences expected); after the rebuild it recomputes those outcomes from rows. Full mode: `python3 scripts/rehydrate.py --work <folder>`, then `python3 scripts/check.py --gold <folder>/work/gold.json --calls <folder>/work/calls.jsonl --out <file>`. See README.md.

## Files

| File | Licence | Bytes | SHA-256 | Content |
| --- | --- | --- | --- | --- |
| `LICENSES/Apache-2.0.txt` | (licence text) | 11,357 | `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1` | Licence text of `jaffle_shop` (dbt Labs), copied from its LICENSE file at commit fd7bfac; applies to values derived from that repository's example data. |
| `LICENSES/CC-BY-4.0.txt` | (licence text) | 18,657 | `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411` | Licence text. |
| `LICENSES/MIT.txt` | (licence text) | 1,091 | `63cc5a767e0477f40ff06276be84c82852a7a183d8d53dd7bde845b2dd5cf367` | Licence text. |
| `README.md` | CC BY 4.0 | 5,697 | `f6195faa526d37e7bbf57fddc02743c0bf98ebd377f9191dfebe2032793c5390` | Bundle guide, how to rerun the checks, scope. |
| `data/gold_public.json` | CC BY 4.0; jaffle_shop values Apache-2.0 | 65,655 | `7823c5624dcf7de473e9c5417327929ed77934bed1a51d2b382c47679951d364` | 60 gold items; gold result replaced by row count and SHA-256 values for the 22 items on the three unlicensed repositories. |
| `data/sources.json` | CC BY 4.0 | 2,384 | `d2d76e43e096e453c10a7675f3a312ec4ee0559fb6662499b18e8caca3c24f29` | Repository addresses, commits, licence status, original file SHA-256 values, redaction rule. |
| `fixed/E1_사전등록_2026-12-04.md` | CC BY 4.0 | 5,985 | `fb87e611aaa863d8a67d6366f6395556195a8698382a0a33a4e016678dce54e4` | Pre-registration (Korean), byte-identical to the file as written 2026-12-04 14:16:10 KST. |
| `fixed/history/run_e1_before_run.py` | MIT | 8,489 | `9b753cb5a92dab80850245f79d58fc704105f614ed232c1e9a10595e66ab5280` | Runner as written before the run (14:09 KST), reconstructed from the author's session log. |
| `fixed/history/score_e1_before_run.py` | MIT | 4,922 | `e928d2ab38fc818e606a82b15d8f02d64da0fdfbc8642f98dd1d918c1c92a635` | Scorer as written before the run (14:11 KST), reconstructed from the author's session log. |
| `results/calls_public.jsonl.gz` | CC BY 4.0; jaffle_shop values Apache-2.0 | 116,203 | `092daec67505fd6e65559a7285459dc27b531e84609ec4ee4d19916d9a4136bf` | 1,442 call records; result rows replaced by row count, SHA-256 values and the official outcome for the 396 SQL calls on the unlicensed repositories. Uncompressed 1,083,625 bytes, SHA-256 `a7633a0d159c56da5b2ae4fb5b46a1d676fbb1f0e512eaeaa8d4cbdbec66484a`; gzip -9, mtime 0, no file name. |
| `results/check_output.json` | CC BY 4.0 | 9,499 | `fc936b4278857b0d4d4463a8cfc5a413511f233b60ae88e517bdebde01bb4969` | Output of scripts/check.py, bundle mode. |
| `results/check_output_full.json` | CC BY 4.0 | 9,499 | `d123ce74eda2c6aa0cab8575a12a0d06745cd9f599f44237cb3a2dd48fb38b15` | Output of scripts/check.py, full mode (after scripts/rehydrate.py). |
| `results/ratings.jsonl` | CC BY 4.0 | 135,631 | `a3d6079ec557d3535d4c4991a2003d8e9371c76a3b7e3844691baf01bd2dcc5c` | 720 model ratings (byte-identical). |
| `results/rehydrate_output.txt` | CC BY 4.0 | 751 | `7aed28937638a5a09f4ca4ad6a2ce36f5808a85c7b9c7f5a5f7361546c139c69` | Output of scripts/rehydrate.py from one rebuild on 2026-12-05; folder paths replaced by <work> and <bundle>. |
| `results/scores.json` | CC BY 4.0 | 9,323 | `59494d3d0efe4af6da353c0f558de4912e44053f661e05508c55a29107066bee` | Official scorer output (byte-identical). |
| `results/tables.json` | CC BY 4.0 | 43,031 | `637587447d12bcaf0e6b383df93fab0d90da5430b195f8d36b5402b96bb77b68` | Output of scripts/tables.py (exploratory counts), bundle mode. |
| `results/tables_full.json` | CC BY 4.0 | 43,713 | `e96a948cc91860818cf095b39e6171cbe5b4773914cc72a63563eeb048028d47` | Output of scripts/tables.py in full mode (after scripts/rehydrate.py); adds the unit sensitivity of Section 7. |
| `scripts/check.py` | MIT | 10,748 | `2270d6373227072aa8c6f605f76ec1380bc21b043c9498988fcdadc84ad59d92` | Separate recomputation of every value in scores.json (standard library only; does not import the scorer). |
| `scripts/rehydrate.py` | MIT | 5,966 | `08a88b39d228e61a4a4f980904b307923e36472eead2a8d151b660913d7e109c` | Rebuilds the database, gold answers and redacted results from the public repositories. |
| `scripts/tables.py` | MIT | 10,851 | `2d804adeb137bbc3b4d4397767496abbf9426e769bae703bca23935daaee7d13` | Exploratory counts used in the report. |
| `synthetic/internal_mfg/gen_data.py` | MIT | 4,618 | `cc0ab15c4fd8bdc11800c7650d66b623aff748312a8474293cee136145b4c717` | Synthetic manufacturing data generator, seed 42. |
| `synthetic/internal_mfg/pipelines/m01_daily_line_output.sql` | CC BY 4.0 | 785 | `12db4054c0fe9d9f9df1bd7eb12b7b0c2d9edd0abd02deaecf2eb3960df0bf84` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m02_equipment_availability.sql` | CC BY 4.0 | 1,021 | `a90e976b0d573363fdb72fb2d3d6f3476e348d6e61d8132b00df619ee4a74304` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m03_defect_pareto.py` | MIT | 1,352 | `998ac386844bc4f0ecbd29ad627cb2ebc9182ff302cdf60c891054b83c61c7af` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m04_material_consumption.sql` | CC BY 4.0 | 775 | `ab9b4c97eb4686b04a2d74491f7c0ca67e6a693d4ee17668dd8cf9c6e961145b` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m05_shift_kpi.py` | MIT | 1,197 | `150c293ebf3ec013f25590c39ac3eb37f40e12d339ce9685559f2a7f5080e6cb` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m06_work_order_status.sql` | CC BY 4.0 | 902 | `ec78a7a320414e46f71cf39629505001cbed7beee0ff510456480091dfcda5fd` | Synthetic pipeline. |
| `synthetic/internal_mfg/pipelines/m07_supplier_quality.sql` | CC BY 4.0 | 1,144 | `ad3955da90914d7b46cc9d680bb6c35db50c1190e59c7d1e0dd128b3a9c579c3` | Synthetic pipeline. |
| `tools/build_db.py` | MIT | 4,011 | `076c3b22f464f539e3bed4e42b55081f0dc354c5008f1f93cb699b8382f0e2d7` | Builds the DuckDB file from the four repositories and the synthetic generator (as run). |
| `tools/freeze_gold.py` | MIT | 1,526 | `45f7f649a665cec06c9f0cced9cbe070bd0120e03a08fcb918cc282ebaaa2de2` | Executes the gold SQL and writes work/gold.json (as run). |
| `tools/gold_spec.py` | MIT | 27,819 | `b22d8c7b6aca8dcd30ef5240e68497c49b97d6b00a9038937b322da8ccc60c38` | Gold annotations: lineage, question and gold SQL for 60 target columns (as run). |
| `tools/rate_e1.py` | MIT | 2,532 | `13bca7104a82cffface87670c6ffaf653c2f5fc5e3b6e5c9ea4ab96c70b76d67` | Model rater script (as run; first written 2026-12-04 14:43 KST, after the Claude results were scored; no pre-run version). |
| `tools/run_e1.py` | MIT | 8,544 | `3bbbf66557dd02039caeb94f10c34b6cb998a03b92c79fe4537bf81d5f5b49c6` | Runner: extraction and SQL calls, prompts, execution (as run; differences from the pre-run version in report Section 4.2). |
| `tools/score_e1.py` | MIT | 6,669 | `a97d47450a1ffc3b3c08ef6942e46e710ed2f8ebb63911efe534dd4884758c1c` | Official scorer (as run). |
| `tools/spark_probe.py` | MIT | 262 | `1cab1f69a0195953b715140dbb5254237a1efa33598045d032b4fe176f4ddfcf` | Test call used to check the open-model server (as run). |

Total 35 files, 582,609 bytes (without this MANIFEST).

Licences: code (`.py`) MIT; everything else CC BY 4.0, except values derived from the `jaffle_shop` example data (Apache-2.0). Hash-fixed files carry no licence notice inside; this table declares it. No patent licence is granted (see README.md).
