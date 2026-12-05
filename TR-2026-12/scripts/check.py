"""Recompute every count in TR-2026-12 Section 5 from results/runs.csv (standard library only).

Usage: python3 scripts/check.py            (run from the bundle root)
Writes results/check_output.json and prints the per-condition table.
Median and 90th percentile use the same rule as the scorer that produced the runs:
median = sorted[floor((n-1)/2)], p90 = sorted[floor(0.9 n)], both rounded to whole seconds.
"""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
rows = list(csv.DictReader(open(ROOT / 'results' / 'runs.csv', encoding='utf-8')))

out = {'conditions': {}, 'per_question': {}}
for c in sorted({r['condition'] for r in rows}):
    g = [r for r in rows if r['condition'] == c]
    s = sorted(float(r['seconds']) for r in g)
    out['conditions'][c] = {
        'runs': len(g),
        'correct': sum(int(r['correct']) for r in g),
        'timed_out_12min': sum(int(r['timed_out_12min']) for r in g),
        'median_s': round(s[(len(s) - 1) // 2]),
        'p90_s': round(s[int(len(s) * 0.9)]),
    }
    out['per_question'][c] = {
        q: sum(int(r['correct']) for r in g if r['question'] == q)
        for q in sorted({r['question'] for r in g})
    }

# Same-question, same-repetition comparison between the two models on each paired tool version
pairs = {}
for v in ['A', 'B', 'C', 'D']:
    a = {(r['question'], r['repetition']): int(r['correct']) for r in rows if r['condition'] == f'{v}_gfm'}
    b = {(r['question'], r['repetition']): int(r['correct']) for r in rows if r['condition'] == f'{v}_oss'}
    if a and b:
        pairs[v] = {
            'gfm_only_correct': sum(1 for k in a if a[k] and not b[k]),
            'oss_only_correct': sum(1 for k in a if b[k] and not a[k]),
            'both_correct': sum(1 for k in a if a[k] and b[k]),
            'neither': sum(1 for k in a if not a[k] and not b[k]),
        }
out['paired_runs'] = pairs

# Q15 and Q16 are the two questions whose correct answer is that the documents hold no such record;
# the other 14 questions ask for a company fact (42 runs per condition).
NO_RECORD = {'Q15', 'Q16'}
out['company_fact_questions_correct_of_42'] = {
    c: sum(n for q, n in v.items() if q not in NO_RECORD) for c, v in out['per_question'].items()
}
out['no_record_questions_correct_of_6'] = {
    c: sum(n for q, n in v.items() if q in NO_RECORD) for c, v in out['per_question'].items()
}

(ROOT / 'results' / 'check_output.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8')
print('condition      runs correct timeouts median_s p90_s')
for c, v in out['conditions'].items():
    print(f"{c:14s} {v['runs']:4d} {v['correct']:7d} {v['timed_out_12min']:8d} {v['median_s']:8d} {v['p90_s']:5d}")
print(json.dumps(pairs))
