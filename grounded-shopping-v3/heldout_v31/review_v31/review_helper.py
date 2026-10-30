#!/usr/bin/env python3
"""Offline fixture verification, review bundling and grade summaries. No inference."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUITE = HERE.parent
CONFIGS = {'v31': ('gemma', 'lfm', 'hybrid', 'hybrid_gemma_review'),
           'v30': ('gemma', 'lfm', 'hybrid')}
PINNED = {'questions.csv': '83a643a718815c331ff934faaabf2fe0cc034819c66016523f5b82c69467857e',
          'expectations.jsonl': '56b9389db3858b199a57ca3d642f76ca80d65c59aef3c28750048b1fca61f727'}

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify():
    manifest = json.loads((SUITE / 'manifest.json').read_text())
    checks = []
    for name, sha in PINNED.items():
        path = SUITE / name
        assert digest(path) == sha, f'Fixture hash mismatch: {path}'
    for relative, item in {**manifest['files'], **manifest['sources']}.items():
        path = ROOT / relative
        actual = digest(path)
        assert actual == item['sha256'], f'Manifest hash mismatch: {relative}'
        checks.append({'path': relative, 'sha256': actual})
    questions = list(csv.DictReader((SUITE / 'questions.csv').open()))
    expectations = read_jsonl(SUITE / 'expectations.jsonl')
    assert len(questions) == len(expectations) == manifest['question_count'] == 24
    assert [q['question_id'] for q in questions] == [e['question_id'] for e in expectations]
    source = next(ROOT / p for p in manifest['sources'] if p.endswith('catalogue.jsonl'))
    catalogue = {r['product_id']: r for r in read_jsonl(source)}
    evidence_count = 0
    for e in expectations:
        for pid, facts in e['catalogue_evidence'].items():
            actual = catalogue[pid]
            for key, value in facts.items():
                assert actual[key] == value, f'Evidence mismatch: {e["question_id"]} {pid} {key}'
            evidence_count += 1
    return {'fixture_count': len(questions), 'catalogue_entries': len(catalogue),
            'evidence_entries_verified': evidence_count, 'hash_checks': checks,
            'prediction_files_read': False}

def output_path(version, config):
    base = ROOT / 'grounded-shopping-v3/results/v31_contracts'
    return base / (Path(config) if version == 'v31' else Path('baseline_v3') / config) / 'heldout.jsonl'

def bundle():
    verify()
    questions = list(csv.DictReader((SUITE / 'questions.csv').open()))
    expectations = {e['question_id']: e for e in read_jsonl(SUITE / 'expectations.jsonl')}
    outputs, hashes = {}, []
    for version, configs in CONFIGS.items():
        for config in configs:
            path = output_path(version, config)
            rows = read_jsonl(path)
            by_id = {r['question_id']: r for r in rows}
            assert len(rows) == len(by_id) == 24, f'Incomplete/duplicate output: {path}'
            assert set(by_id) == set(expectations), f'Question mismatch: {path}'
            outputs[(version, config)] = by_id
            hashes.append({'version': version, 'config': config, 'path': str(path), 'sha256': digest(path)})
    packed = []
    for q in questions:
        qid = q['question_id']
        packed.append({'question': q, 'expectation': expectations[qid], 'outputs': [
            {'version': v, 'config': c, 'record': rows[qid]} for (v, c), rows in outputs.items()]})
    (HERE / 'review_bundle.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in packed))
    (HERE / 'output_hashes.json').write_text(json.dumps(hashes, indent=2) + '\n')
    return {'questions': len(packed), 'outputs': sum(len(r['outputs']) for r in packed), 'paths': hashes}

def summarize(path):
    rows = read_jsonl(path)
    expected = {(v, c, e['question_id']) for e in read_jsonl(SUITE / 'expectations.jsonl')
                for v, configs in CONFIGS.items() for c in configs}
    keys = [(r['version'], r['config'], r['question_id']) for r in rows]
    assert len(keys) == len(set(keys)) and set(keys) == expected, 'Review coverage must be exactly 168 unique outputs'
    statuses = {'pass', 'fail', 'not_applicable', 'uncertain'}
    for r in rows:
        assert r['grade'] in {'full', 'partial', 'fail'}
        assert r['reason'].strip() and isinstance(r['mechanisms'], list)
        assert r['source_fact_status'] in statuses and r['price_status'] in statuses
    by_key = dict(zip(keys, rows))
    totals = []
    for version, configs in CONFIGS.items():
        for config in configs:
            subset = [r for r in rows if (r['version'], r['config']) == (version, config)]
            counts = Counter(r['grade'] for r in subset)
            totals.append({'version': version, 'config': config, **{g: counts[g] for g in ('full', 'partial', 'fail')},
                           'full_rate': counts['full']/24, 'half_credit_rate': (counts['full']+.5*counts['partial'])/24,
                           'source_fact_status': dict(Counter(r['source_fact_status'] for r in subset)),
                           'price_status': dict(Counter(r['price_status'] for r in subset)),
                           'mechanisms': dict(Counter(m for r in subset for m in r['mechanisms']))})
    pairs = []
    for config in CONFIGS['v30']:
        transitions = Counter()
        changes = []
        for qid in sorted({r['question_id'] for r in rows}):
            old, new = by_key[('v30', config, qid)], by_key[('v31', config, qid)]
            transitions[old['grade'] + '->' + new['grade']] += 1
            if old['grade'] != new['grade']:
                changes.append({'question_id': qid, 'v30': old['grade'], 'v31': new['grade']})
        pairs.append({'config': config, 'transitions': dict(transitions), 'changes': changes})
    return {'records': len(rows), 'totals': totals, 'paired_v30_v31': pairs}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('verify', 'bundle', 'summarize'))
    parser.add_argument('--grades', type=Path, default=HERE / 'grades.jsonl')
    args = parser.parse_args()
    result = verify() if args.action == 'verify' else bundle() if args.action == 'bundle' else summarize(args.grades)
    print(json.dumps(result, ensure_ascii=False, indent=2))
