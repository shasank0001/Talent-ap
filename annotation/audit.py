#!/usr/bin/env python3
"""Independent mechanical review of provisional annotations (not a semantic judge)."""
import argparse
import collections
import json
import re
import unicodedata

import tools

CURRENCY = re.compile(r'(?:₹|₨|\brs\.?|\binr)\s*([0-9][0-9,]*(?:\.[0-9]+)?)(k\b)?|([0-9][0-9,]*(?:\.[0-9]+)?)(k\b)?\s*(?:/-|rupees?\b|rupaye\b|rs\b|inr\b)', re.I)


def amounts(text):
    result = set()
    for m in CURRENCY.finditer(unicodedata.normalize('NFKC', text)):
        value, multiplier = (m[1], m[2]) if m[1] else (m[3], m[4])
        result.add(float(value.replace(',', '')) * (1000 if multiplier else 1))
    return result


def audit(split):
    rows = tools.read_jsonl(tools.output_path(split))
    cat = {p['product_id']: p for p in tools.catalogue()}
    qs = tools.questions(split)
    policy = tools.sections()
    flags = []
    for row in rows:
        qid, text = row['question_id'], row['reference_answer']
        cited = set(re.findall(r'\bSKU-[A-Z0-9]+\b', text))
        unknown = cited - set(cat)
        if unknown:
            flags.append({'question_id': qid, 'issue': 'unknown_reference_product', 'ids': sorted(unknown)})
        if row['expected_action'] == 'answer':
            fact_products = {f['product_id'] for f in row['required_facts']}
            missing_citations = fact_products - cited
            if missing_citations:
                flags.append({'question_id': qid, 'issue': 'missing_reference_fact_citations', 'ids': sorted(missing_citations)})
            elif row['acceptable_product_ids'] and not cited and not row['policy_sections']:
                flags.append({'question_id': qid, 'issue': 'missing_reference_product_citation'})
        if row['expected_action'] == 'answer' and row['policy_sections']:
            policy_ids = {s for group in row['policy_sections'] for s in group.split('|')}
            if not any(re.search(r'(?<!\d)' + re.escape(s) + r'(?!\d)', text) for s in policy_ids):
                flags.append({'question_id': qid, 'issue': 'missing_reference_policy_citation'})
        allowed = set()
        for pid in cited & set(cat):
            p = cat[pid]
            allowed.update([p['price_inr'], p['mrp_inr'], p['mrp_inr'] - p['price_inr']])
        for group in row['policy_sections']:
            for section in group.split('|'):
                if section in policy:
                    allowed.update(amounts(policy[section]['text']))
        history = [q['question_text'] for q in qs if q['conversation_id'] == row['conversation_id'] and int(q['turn']) <= row['turn']]
        # Shopper numbers can be echoed as constraints. This permissive audit flags
        # unsupported amounts, but does not establish correct product association.
        for utterance in history:
            for number in re.findall(r'\b\d[\d,]*(?:\.\d+)?k?\b', utterance, re.I):
                allowed.add(float(number.lower().rstrip('k').replace(',', '')) * (1000 if number.lower().endswith('k') else 1))
        invalid = amounts(text) - allowed
        if invalid:
            flags.append({'question_id': qid, 'issue': 'unverified_reference_amount', 'amounts': sorted(invalid)})
        typ = row.get('question_type', '')
        if typ and not typ.startswith(row['expected_action'] + '_'):
            flags.append({'question_id': qid, 'issue': 'action_type_disagreement', 'action': row['expected_action'], 'question_type': typ})
        if row['expected_action'] == 'answer' and not row['required_facts'] and not row['policy_sections'] and re.search(r"cannot confirm|doesn.t (?:say|specify)|not specified|no .*field|missing attribute", text + ' ' + row['notes'], re.I):
            flags.append({'question_id': qid, 'issue': 'possible_missing_information_answer', 'note': 'Review whether action should be refuse.'})
        if len(cited) > 10:
            flags.append({'question_id': qid, 'issue': 'long_reference_answer', 'product_citations': len(cited)})
        if row['expected_action'] == 'answer' and row.get('question_type') == 'answer_compare' and len({f['product_id'] for f in row['required_facts']}) < 2:
            flags.append({'question_id': qid, 'issue': 'comparison_missing_both_products'})
        if row['expected_action'] == 'answer' and len(row['acceptable_product_ids']) > 1:
            query = row['question_text'].lower()
            candidates = [cat[pid] for pid in row['acceptable_product_ids'] if pid in cat]
            browse = re.search(r'dikha|show|options|under|andar|chahiye|se kam', query)
            if not browse and re.search(r'stock|available|abhi milega', query):
                availability = {p['stock_status'] != 'out_of_stock' for p in candidates}
                if len(availability) > 1:
                    flags.append({'question_id': qid, 'issue': 'possible_stock_ambiguity', 'note': 'Multiple variants disagree on orderability. Review clarify action.'})
    report = {
        'split': split, 'rows': len(rows),
        'structural_validation': tools.validate(rows, split, require_complete=True),
        'action_counts': dict(collections.Counter(r['expected_action'] for r in rows)),
        'flags': flags,
        'limitations': 'Mechanical checks only. No guarantee of correct action, complete candidate sets, relevant citations, supported prose, or agreement with hidden truth. Labels remain provisional.'}
    if split == 'test':
        checks = json.loads((tools.ROOT / 'annotation' / 'review_checks.json').read_text())['checks']
        by_id = {r['question_id']: r for r in rows}
        checked, disagreements = 0, []
        for check in checks:
            row = by_id.get(check['question_id'])
            if not row:
                continue
            checked += 1
            if row['expected_action'] != check['action']:
                disagreements.append({'question_id': check['question_id'], 'issue': 'spot_check_action_disagreement',
                                      'generated': row['expected_action'], 'review': check['action']})
            if 'candidate_ids' in check and set(row['clarify_candidate_ids']) != set(check['candidate_ids']):
                disagreements.append({'question_id': check['question_id'], 'issue': 'spot_check_candidate_disagreement',
                                      'generated': row['clarify_candidate_ids'], 'review': check['candidate_ids']})
            if 'field' in check and row['expected_action'] == 'answer':
                found = any(f['product_id'] == check['product_id'] and f['field'] == check['field'] and tools.same_value(f['value'], check['value']) for f in row['required_facts'])
                # An explicit discount or both catalogue prices can express the same fact.
                if check['field'] == 'discount_inr':
                    price_fields = {f['field'] for f in row['required_facts'] if f['product_id'] == check['product_id']}
                    found = found or {'price_inr', 'mrp_inr'} <= price_fields
                if not found:
                    disagreements.append({'question_id': check['question_id'], 'issue': 'spot_check_required_fact_missing', 'expected': check})
        report['independent_spot_checks'] = {'completed': checked, 'total': len(checks), 'disagreements': disagreements}
    path = tools.RESULTS / f'{split}_audit.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=['dev', 'test'], required=True)
    args = parser.parse_args()
    tools.emit(audit(args.split))
