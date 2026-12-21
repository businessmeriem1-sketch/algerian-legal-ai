#!/usr/bin/env python3
"""Compute metrics ONLY from filled HUMAN_* columns. Blank columns => 'NOT REVIEWED' (never invented)."""
import csv, json, collections
from pathlib import Path
D = Path('/Users/sa/projects/algerian_legal_ai/artifacts_final/evaluation/validation_sample')
def prf(y_true, y_pred):
    labels = sorted(set(y_true) | set(y_pred)); cm = collections.Counter(zip(y_true, y_pred)); out = {}
    for l in labels:
        tp = cm[(l, l)]; fp = sum(cm[(t, l)] for t in labels if t != l); fn = sum(cm[(l, p)] for p in labels if p != l)
        pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
        out[l] = {'precision': round(pr, 3), 'recall': round(rc, 3), 'f1': round(2 * pr * rc / (pr + rc), 3) if pr + rc else 0.0, 'support': tp + fn}
    acc = sum(cm[(l, l)] for l in labels) / max(1, len(y_true))
    return {'accuracy': round(acc, 3), 'per_class': out, 'confusion': {f'{t}->{p}': n for (t, p), n in sorted(cm.items())}}
def main(base=D):
    rep = {}
    rows = list(csv.DictReader(open(base/'pages_review_100.csv', encoding='utf-8-sig')))
    done = [r for r in rows if r['HUMAN_page_type'].strip()]
    rep['pages'] = {'reviewed': len(done), 'total': len(rows)}
    if done: rep['pages'].update(prf([r['HUMAN_page_type'].strip() for r in done], [r['auto_page_type'] for r in done]))
    else: rep['pages']['status'] = 'NOT REVIEWED'
    rows = list(csv.DictReader(open(base/'documents_review_100.csv', encoding='utf-8-sig')))
    rep['documents'] = {'total': len(rows)}
    for col in [c for c in rows[0] if c.startswith('HUMAN_') and c not in ('HUMAN_notes', 'HUMAN_broken_words_count')]:
        vals = [r[col].strip().upper() for r in rows if r[col].strip() and r[col].strip().upper() != 'NA']
        rep['documents'][col] = {'reviewed': len(vals), 'yes_rate': round(sum(v == 'Y' for v in vals) / len(vals), 3) if vals else 'NOT REVIEWED'}
    bw = [int(r['HUMAN_broken_words_count']) for r in rows if r['HUMAN_broken_words_count'].strip().isdigit()]
    rep['documents']['broken_words'] = {'reviewed': len(bw), 'mean_per_document': round(sum(bw) / len(bw), 2) if bw else 'NOT REVIEWED'}
    json.dump(rep, open(base/'manual_review_metrics.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(rep, ensure_ascii=False, indent=1)[:1500])
if __name__ == '__main__': main()
