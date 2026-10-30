#!/usr/bin/env python3
"""Read-only catalogue tools and validated, resumable provisional annotations.

No network or third-party packages. Run `python annotation/tools.py --help`.
"""
import argparse
import collections
import csv
import difflib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PACK = next(ROOT.glob('phase-*/R3_Grounded_Shopping_Assistant'))
DATA = PACK / 'data'
RESULTS = Path(__file__).resolve().parent / 'results'
MODEL = 'opencode/deepseek-v4.1-flash-free'


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def catalogue():
    return [json.loads(s) for s in (DATA / 'catalogue.jsonl').read_text().splitlines() if s.strip()]


def questions(split):
    with (DATA / f'questions_{split}.csv').open(encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]


def field(product, key):
    if key.startswith('attributes.'):
        key = key[11:]
        return product['attributes'].get(key)
    return product.get(key, product['attributes'].get(key))


def norm(value):
    return re.sub(r'\s+', ' ', str(value).lower().replace('_', ' ')).strip()


def same_value(actual, stated):
    """Keep JSON false distinct from numeric zero and true from one."""
    if isinstance(actual, bool) or isinstance(stated, bool):
        return type(actual) is type(stated) and actual == stated
    return actual == stated


def matches(actual, condition):
    if not isinstance(condition, dict):
        condition = {'eq': condition}
    allowed = {'eq', 'in', 'contains', 'lte', 'lt', 'gte', 'gt', 'exists'}
    if set(condition) - allowed:
        raise ValueError('Unknown filter operator: ' + str(set(condition) - allowed))
    for op, wanted in condition.items():
        if op == 'exists':
            ok = (actual is not None) == wanted
        elif actual is None:
            ok = False
        elif op == 'eq':
            ok = norm(actual) == norm(wanted)
        elif op == 'in':
            ok = any(norm(actual) == norm(v) for v in wanted)
        elif op == 'contains':
            ok = any(norm(v) == norm(wanted) for v in actual) if isinstance(actual, list) else norm(wanted) in norm(actual)
        else:
            if not isinstance(actual, (int, float)) or isinstance(actual, bool):
                ok = False
            else:
                ok = {'lte': lambda: actual <= wanted, 'lt': lambda: actual < wanted,
                      'gte': lambda: actual >= wanted, 'gt': lambda: actual > wanted}[op]()
        if not ok:
            return False
    return True


def filtered(products, filters):
    known = set().union(*(set(p) | set(p['attributes']) for p in products))
    for key in filters:
        if key.removeprefix('attributes.') not in known:
            raise ValueError(f'Unknown field {key!r}; use schema to discover fields')
    return [p for p in products if all(matches(field(p, k), v) for k, v in filters.items())]


def sections():
    text = (DATA / 'policy.md').read_text()
    heads = list(re.finditer(r'^#{2,3} (\d+(?:\.\d+)?)\.? (.+)$', text, re.M))
    return {m[1]: {'title': m[2], 'text': text[m.end(): heads[i+1].start() if i+1 < len(heads) else len(text)].strip()}
            for i, m in enumerate(heads) if '.' in m[1]}


def compact(p):
    return {k: v for k, v in p.items() if k != 'description'}


def output_path(split):
    return RESULTS / f'{split}_provisional_truth.jsonl'


def validate(rows, split, require_complete=False):
    cat = {p['product_id']: p for p in catalogue()}
    qs = {q['question_id']: q for q in questions(split)}
    policy = sections()
    errors, seen = [], set()
    required = {'question_id', 'expected_action', 'acceptable_product_ids', 'required_facts',
                'clarify_candidate_ids', 'policy_sections', 'reference_answer', 'notes'}
    for i, row in enumerate(rows, 1):
        prefix = f'row {i} ({row.get("question_id", "?")})'
        def err(msg):
            errors.append(prefix + ': ' + msg)
        if required - set(row):
            err('missing keys ' + str(sorted(required - set(row))))
            continue
        qid = row['question_id']
        if qid not in qs:
            err('unknown question ID')
        if qid in seen:
            err('duplicate question ID')
        seen.add(qid)
        action = row['expected_action']
        if action not in ('answer', 'clarify', 'refuse'):
            err('invalid expected_action')
        if not isinstance(row['reference_answer'], str) or not row['reference_answer'].strip():
            err('reference_answer must be non-empty text')
        if not isinstance(row['notes'], str) or not row['notes'].strip():
            err('notes must explain supporting evidence, ambiguity, or absence')
        for key in ('acceptable_product_ids', 'clarify_candidate_ids', 'policy_sections'):
            values = row[key]
            if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                err(key + ' must be a list of strings')
                continue
            if len(values) != len(set(values)):
                err(key + ' has duplicates')
            for value in values:
                if key == 'policy_sections':
                    if any(s not in policy for s in value.split('|')):
                        err('unknown policy subsection ' + value)
                elif value not in cat:
                    err('unknown product ' + value)
        if not all(isinstance(row[k], list) for k in ('acceptable_product_ids', 'clarify_candidate_ids', 'required_facts', 'policy_sections')):
            err('product lists, policy_sections and required_facts must be arrays')
            continue
        if action == 'clarify' and len(set(row['clarify_candidate_ids'])) < 2:
            err('clarify requires at least two candidates')
        if action == 'answer' and not row['acceptable_product_ids'] and not row['policy_sections']:
            err('answer needs product or policy evidence')
        for fact in row['required_facts']:
            if not isinstance(fact, dict) or not {'product_id', 'field', 'value'} <= set(fact):
                err('malformed required fact')
                continue
            pid, key, value = fact['product_id'], fact['field'], fact['value']
            if pid not in cat:
                err('fact has unknown product ' + str(pid))
                continue
            p = cat[pid]
            actual = p['mrp_inr'] - p['price_inr'] if key == 'discount_inr' else field(p, key)
            if actual is None:
                err(f'fact {pid}.{key} is absent/null; cannot assert a value')
            elif not same_value(actual, value):
                err(f'fact mismatch {pid}.{key}: catalogue={actual!r}, stated={value!r}')
            if pid not in row['acceptable_product_ids']:
                err('required fact product must be in acceptable_product_ids')
    missing = sorted(set(qs) - seen)
    if require_complete and missing:
        errors.append(f'Missing {len(missing)} questions: {missing}')
    return {'valid': not errors, 'rows': len(rows), 'expected_rows': len(qs), 'missing_ids': missing, 'errors': errors}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('search', help='Rank candidates; search scores are NOT proof of absence or completeness')
    p.add_argument('--query', required=True)
    p.add_argument('--limit', type=int, default=15)
    p.add_argument('--filters', default='{}')
    p = sub.add_parser('filter', help='Exact exhaustive filtering, with count and IDs of ALL matches')
    p.add_argument('--filters', required=True, help='JSON e.g. {"material":"cotton","price_inr":{"lt":2000}}')
    p.add_argument('--sort-by', default='price_inr')
    p.add_argument('--descending', action='store_true')
    p.add_argument('--limit', type=int, default=15)
    p = sub.add_parser('products')
    p.add_argument('--ids', nargs='+', required=True)
    p = sub.add_parser('schema', help='Discover actual field values, brands, categories and attributes')
    p.add_argument('--field', default='sub_category')
    p.add_argument('--filters', default='{}')
    p = sub.add_parser('policy')
    p.add_argument('--sections', nargs='*')
    p = sub.add_parser('questions', help='Questions with earlier turns; never reads official dev truth')
    p.add_argument('--split', choices=['dev', 'test'], required=True)
    p.add_argument('--pending', action='store_true')
    p.add_argument('--limit', type=int, default=10)
    p.add_argument('--id')
    p = sub.add_parser('save', help='Validate and upsert annotations from JSON object/array/JSONL, then atomically save')
    p.add_argument('--split', choices=['dev', 'test'], required=True)
    p.add_argument('--input', required=True, help='Path or - for stdin')
    p = sub.add_parser('validate')
    p.add_argument('--split', choices=['dev', 'test'], required=True)
    p.add_argument('--complete', action='store_true')
    p = sub.add_parser('compare-dev', help='ORCHESTRATOR ONLY: compares generated dev annotations to official truth')
    p = sub.add_parser('status')
    args = ap.parse_args()
    cmd = args.command
    if cmd in ('search', 'filter', 'schema'):
        products = filtered(catalogue(), json.loads(args.filters))
        if cmd == 'schema':
            known = set().union(*(set(p) | set(p['attributes']) for p in catalogue()))
            if args.field.removeprefix('attributes.') not in known:
                raise ValueError('Unknown schema field')
            counts = collections.Counter()
            for p in products:
                value = field(p, args.field)
                for v in value if isinstance(value, list) else [value]:
                    counts[json.dumps(v, ensure_ascii=False)] += 1
            emit({'field': args.field, 'products': len(products), 'values': dict(counts.most_common())})
        elif cmd == 'filter':
            known = set().union(*(set(p) | set(p['attributes']) for p in catalogue()))
            if args.sort_by.removeprefix('attributes.') not in known:
                raise ValueError('Unknown sort field')
            products.sort(key=lambda p: (field(p, args.sort_by) is None, field(p, args.sort_by)), reverse=args.descending)
            emit({'count': len(products), 'all_product_ids': [p['product_id'] for p in products],
                  'products': [compact(p) for p in products[:args.limit]], 'truncated': len(products) > args.limit})
        else:
            query = re.findall(r'[a-z0-9]+', args.query.lower())
            ranked = []
            for p in products:
                doc = ' '.join(str(v) for v in (p['title'], p['brand'], p['sub_category'], p['attributes'])).lower()
                words = re.findall(r'[a-z0-9]+', doc)
                joined = ''.join(words)
                score = sum(1 if t in words else .8 if t in joined else .5 * max((difflib.SequenceMatcher(None,t,w).ratio() for w in words if abs(len(w)-len(t)) <= 2), default=0) if len(t) > 3 else 0 for t in query)
                ranked.append((score, p))
            ranked.sort(key=lambda item: item[0], reverse=True)
            emit({'warning': 'Ranked candidates only. Use filter for exhaustive matches and no-match evidence.',
                  'products': [dict(score=round(s, 3), **compact(p)) for s, p in ranked[:args.limit]]})
    elif cmd == 'products':
        cat = {p['product_id']: p for p in catalogue()}
        unknown = set(args.ids) - set(cat)
        if unknown:
            raise ValueError('Unknown product IDs: ' + str(unknown))
        emit([cat[pid] for pid in args.ids])
    elif cmd == 'policy':
        policy = sections()
        emit({s: policy[s] for s in args.sections} if args.sections else policy)
    elif cmd == 'questions':
        qs = questions(args.split)
        done = {r['question_id'] for r in read_jsonl(output_path(args.split))}
        selected = [q for q in qs if (not args.pending or q['question_id'] not in done) and (not args.id or q['question_id'] == args.id)]
        out = []
        for q in selected[:args.limit]:
            out.append({**q, 'earlier_turns': [p for p in qs if p['conversation_id'] == q['conversation_id'] and int(p['turn']) < int(q['turn'])]})
        emit({'remaining': len(selected), 'questions': out})
    elif cmd == 'save':
        raw = sys.stdin.read() if args.input == '-' else Path(args.input).read_text()
        try:
            incoming = json.loads(raw)
            incoming = incoming if isinstance(incoming, list) else [incoming]
        except json.JSONDecodeError:
            incoming = [json.loads(s) for s in raw.splitlines() if s.strip()]
        report = validate(incoming, args.split)
        if not report['valid']:
            emit(report)
            return 1
        merged = {r['question_id']: r for r in read_jsonl(output_path(args.split))}
        qs = questions(args.split)
        by_id = {q['question_id']: q for q in qs}
        for row in incoming:
            row.update({k: by_id[row['question_id']][k] for k in ('conversation_id', 'question_text')})
            row['turn'] = int(by_id[row['question_id']]['turn'])
            row['provenance'] = {'model': MODEL, 'status': 'provisional_unreviewed', 'official': False}
            merged[row['question_id']] = row
        RESULTS.mkdir(exist_ok=True)
        path = output_path(args.split)
        tmp = path.with_suffix('.tmp')
        tmp.write_text(''.join(json.dumps(merged[q['question_id']], ensure_ascii=False) + '\n' for q in qs if q['question_id'] in merged))
        tmp.replace(path)
        emit({'saved': len(incoming), 'total': len(merged), 'path': str(path)})
    elif cmd == 'validate':
        report = validate(read_jsonl(output_path(args.split)), args.split, args.complete)
        emit(report)
        return 0 if report['valid'] else 1
    elif cmd == 'status':
        emit({s: {'saved': len(read_jsonl(output_path(s))), 'total': len(questions(s))} for s in ('dev', 'test')})
    elif cmd == 'compare-dev':
        pred = {r['question_id']: r for r in read_jsonl(output_path('dev'))}
        truth = read_jsonl(DATA / 'questions_dev_truth.jsonl')
        comparisons = []
        for t in truth:
            r = pred.get(t['question_id'])
            if r is None:
                comparisons.append({'question_id': t['question_id'], 'missing': True})
                continue
            diffs = {}
            for key in ('expected_action', 'acceptable_product_ids', 'clarify_candidate_ids', 'policy_sections', 'required_facts'):
                a, b = r[key], t[key]
                if isinstance(a, list):
                    a, b = sorted(json.dumps(x, sort_keys=True) for x in a), sorted(json.dumps(x, sort_keys=True) for x in b)
                if a != b:
                    diffs[key] = {'generated': r[key], 'official': t[key]}
            comparisons.append({'question_id': t['question_id'], 'differences': diffs})
        report = {'annotated': len(pred), 'total': len(truth),
                  'action_matches': sum(pred.get(t['question_id'], {}).get('expected_action') == t['expected_action'] for t in truth),
                  'exact_structured_matches': sum(not r.get('missing') and not r.get('differences') for r in comparisons),
                  'note': 'Strict agreement diagnostic, not the official evaluate.py score. Supersets can still be valid.',
                  'questions': comparisons}
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / 'dev_comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
        emit(report)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError) as exc:
        emit({'error': str(exc)})
        sys.exit(1)
