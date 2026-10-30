#!/usr/bin/env python3
"""Apply the orchestrator's evidence-backed reference-wording review.

No model calls. Preserves the completed model output on first execution. Does not
change action labels or candidate/fact sets; those remain provisional model labels.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import tools


def render(product):
    return (f"{product['title']} [{product['product_id']}] — ₹{product['price_inr']:,} "
            f"({product['stock_status'].replace('_', ' ')})")


def examples(row, cat, clarify=False):
    ids = row['clarify_candidate_ids'] if clarify else row['acceptable_product_ids']
    products = sorted((cat[pid] for pid in ids), key=lambda p: (p['price_inr'], p['product_id']))
    if clarify:
        unique = {}
        for p in products:
            unique.setdefault(p['price_inr'], p)
        products = list(unique.values())
        indexes = sorted({0, len(products) // 2, len(products) - 1})
        selected = [products[i] for i in indexes]
    else:
        selected = products[:3]
    text = '; '.join(render(p) for p in selected) + '.'
    return ('Several products match: ' + text + ' Which product or variant do you mean?') if clarify else 'Some matching options: ' + text


def apply(split):
    path = tools.output_path(split)
    snapshot = path.with_name(f'{split}_model_output_before_prose_review.jsonl')
    if not snapshot.exists():
        shutil.copy2(path, snapshot)
    rows = tools.read_jsonl(path)
    cat = {p['product_id']: p for p in tools.catalogue()}
    updates, changelog = [], []
    clarify_ids = {'Q-7QL6AVO5', 'Q-AMWY5I08', 'Q-VXWTLL2Y', 'Q-Q98R0V79', 'Q-QS00G3B4'}
    comparison_ids = {'Q-CSW3VJPS', 'Q-RQGDGOTG'}
    for row in rows:
        qid = row['question_id']
        reason = None
        if split == 'dev' and qid == 'Q-7H7GW2B2':
            row['reference_answer'] = examples(row, cat)
            reason = 'Replaced uncited price list with three explicitly cited catalogue examples; full acceptable set retained.'
        elif split == 'test':
            if qid == 'Q-QLBUSRQ0':
                row['reference_answer'] = examples(row, cat)
                reason = 'Replaced uncited range endpoint with cited 1.5 L examples; all 10 acceptable IDs retained.'
            elif qid in clarify_ids:
                row['reference_answer'] = examples(row, cat, clarify=True)
                reason = 'Replaced uncited price ranges with three cited examples spanning prices; exhaustive candidate set retained.'
            elif qid in comparison_ids:
                ids = sorted({f['product_id'] for f in row['required_facts']})
                products = sorted((cat[pid] for pid in ids), key=lambda p: p['price_inr'])
                assert len(products) == 2
                row['reference_answer'] = '; '.join(render(p) for p in products) + f". {products[0]['title']} [{products[0]['product_id']}] is cheaper."
                reason = 'Kept both source prices and cheaper-product conclusion; removed cross-product rupee subtraction flagged by evaluator.'
            elif qid == 'Q-WCXL9NPW':
                row['reference_answer'] = "I don't have running shoes below ₹500 in this catalogue."
                reason = 'Removed an uncited alternative price; retained requested-budget no-match refusal.'
            elif qid == 'Q-QHOASXQA':
                if '(Policy 1.5).' not in row['reference_answer']:
                    row['reference_answer'] += ' (Policy 1.5).'
                reason = 'Added explicit policy citation to refund-timeline prose.'
            elif qid == 'Q-R9E7Q5VL':
                row['reference_answer'] = "I don't have Lakme lipstick in this catalogue."
                reason = 'Removed unsupported suggestion of other-brand lipsticks; no lipstick subcategory exists.'
            elif qid == 'Q-LXMCLJUW':
                row['reference_answer'] = 'No. Sootli KiteGrip 26 cm kadai [SKU-837CLLX8] is listed as dishwasher_safe=false.'
                reason = 'Kept explicit dishwasher-safe negative; removed washing advice not established by that field.'
            elif qid == 'Q-CSR04HLM':
                row['reference_answer'] = "I don't have red kids' school shoes in this catalogue."
                reason = 'Kept exact-colour no-match refusal; removed unnecessary uncited catalogue-wide colour claims.'
            elif qid == 'Q-MKR7R76E':
                row['reference_answer'] = "I don't have a 10-litre air fryer in this catalogue."
                reason = 'Kept capacity no-match refusal; removed unnecessary uncited alternative-capacity claims.'
            elif qid == 'Q-D4ASFWGU':
                row['reference_answer'] = "The supplied policy does not specify credit-card EMI options, so I cannot confirm whether EMI is available."
                row['policy_sections'] = []
                reason = 'Kept policy-gap refusal; removed tangential COD claim/citations.'
        if reason:
            row['reference_review'] = {'reviewer': 'Codex orchestrator', 'scope': 'reference wording/citation review only', 'reason': reason}
            updates.append(row)
            changelog.append({'question_id': qid, 'reason': reason})
    patch_file = tools.RESULTS / f'{split}_reference_review_patches.json'
    patch_file.write_text(json.dumps(updates, ensure_ascii=False, indent=2) + '\n')
    subprocess.run([sys.executable, str(Path(tools.__file__)), 'save', '--split', split, '--input', str(patch_file)], check=True)
    return changelog


if __name__ == '__main__':
    changes = {split: apply(split) for split in ('dev', 'test')}
    (tools.RESULTS / 'reference_review_log.json').write_text(json.dumps(changes, ensure_ascii=False, indent=2) + '\n')
    tools.emit(changes)
