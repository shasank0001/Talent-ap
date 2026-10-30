#!/usr/bin/env python3
"""Assemble source-based Terra reviews without changing the original answer key."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from annotation.tools import validate  # noqa: E402


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def dump_lines(path, rows):
    path.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows))


def main():
    manifest = json.loads((HERE / 'manifest.json').read_text())
    active_key = ROOT / 'annotation/results/test_provisional_truth.jsonl'
    original_key = ROOT / manifest.get('original_key_snapshot', str(active_key.relative_to(ROOT)))
    for path, digest in manifest['sources'].items():
        source = original_key if ROOT / path == active_key else ROOT / path
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest, path
    original = read_lines(original_key)
    expected_ids = {row['question_id'] for row in original}
    reviews = []
    independent = []
    for folder in sorted(HERE.glob('batch_*')):
        questions = json.loads((folder / 'questions.json').read_text())
        ids = {q['question_id'] for q in questions}
        batch = read_lines(folder / 'reviews.jsonl')
        blind = read_lines(folder / 'independent_expectations.jsonl')
        assert len(batch) == len(ids) == len(blind) == 50, folder
        assert {r['question_id'] for r in batch} == ids, folder
        assert {r['question_id'] for r in blind} == ids, folder
        check = validate(blind, 'test')
        assert check['valid'], check['errors']
        independent.extend(blind)
        for row in batch:
            assert row['verdict'] in ('correct', 'needs_correction', 'ambiguous'), row
            assert row['severity'] in ('none', 'minor', 'major'), row
            assert row['evidence'], row['question_id']
            assert row['proposed_annotation']['question_id'] == row['question_id'], row
            row['reviewer'] = folder.name
            reviews.append(row)
    assert len(reviews) == len(expected_ids) == 150
    by_id = {r['question_id']: r for r in reviews}
    assert len(by_id) == 150 and set(by_id) == expected_ids
    adjudications_path = HERE / 'adjudications.json'
    adjudications = json.loads(adjudications_path.read_text()) if adjudications_path.exists() else []
    decisions = {r['question_id']: r for r in adjudications}
    final_reviews, corrected = [], []
    for old in original:
        qid = old['question_id']
        review = dict(by_id[qid])
        decision = decisions.get(qid)
        if decision:
            review['initial_verdict'] = review['verdict']
            review['adjudication'] = decision
            review['verdict'] = decision['final_verdict']
            review['severity'] = decision.get('severity', review['severity'])
            if review['verdict'] != 'correct' and not review['issues']:
                review['issues'] = [decision['reason']]
            proposal = decision.get('final_annotation', review['proposed_annotation'])
            review['proposed_annotation'] = proposal
        else:
            proposal = review['proposed_annotation']
        if review['verdict'] in ('correct', 'ambiguous'):
            # Unresolved interpretation questions retain the original label.
            proposal = dict(old)
        else:
            proposal = dict(proposal)
        assert all(proposal.get(k) == old[k] for k in ('question_id', 'conversation_id', 'turn', 'question_text')), qid
        changed = [k for k in old if k not in ('provenance', 'review_provenance') and old[k] != proposal.get(k)]
        review['accepted_changed_fields'] = changed
        review['original_action'] = old['expected_action']
        review['final_action'] = proposal['expected_action']
        proposal['provenance'] = dict(old.get('provenance', {}))
        proposal['provenance']['status'] = ('source_review_ambiguous' if review['verdict'] == 'ambiguous' else 'source_reviewed_provisional')
        proposal['review_provenance'] = {
            'model': 'gpt-6.1-terra', 'reviewer': review['reviewer'],
            'verdict': review['verdict'], 'official': False, 'human_reviewed': False,
            'cross_reviewed': bool(decision),
        }
        corrected.append(proposal)
        final_reviews.append(review)
    check = validate(corrected, 'test', require_complete=True)
    assert check['valid'], check['errors']
    dump_lines(HERE / 'question_reviews.jsonl', final_reviews)
    dump_lines(HERE / 'test_reviewed_provisional_truth.jsonl', corrected)
    totals = collections.Counter(r['verdict'] for r in final_reviews)
    counts = {key: totals[key] for key in ('correct', 'needs_correction', 'ambiguous')}
    action_changes = [r['question_id'] for r in final_reviews if r['original_action'] != r['final_action']]
    summary = {
        'question_count': 150, 'verdict_counts': counts,
        'initial_verdict_counts': dict(collections.Counter(r['verdict'] for r in reviews)),
        'severity_counts': dict(collections.Counter(r['severity'] for r in final_reviews)),
        'corrected_records': sum(bool(r['accepted_changed_fields']) for r in final_reviews),
        'action_changes': action_changes,
        'original_action_counts': dict(collections.Counter(r['expected_action'] for r in original)),
        'reviewed_action_counts': dict(collections.Counter(r['expected_action'] for r in corrected)),
        'cross_reviewed_records': len(decisions),
        'original_and_source_hashes_unchanged': True,
        'validation': check,
        'limitation': 'Source-based AI review; official hidden test truth is unavailable. Ambiguous labels retained unchanged.',
    }
    (HERE / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    with (HERE / 'question_reviews.csv').open('w', newline='') as stream:
        fields = ['question_id', 'question_text', 'verdict', 'severity', 'original_action', 'final_action', 'changed_fields', 'issues', 'adjudication']
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        for old, r in zip(original, final_reviews):
            writer.writerow({
                'question_id': r['question_id'], 'question_text': old['question_text'],
                'verdict': r['verdict'], 'severity': r['severity'],
                'original_action': r['original_action'], 'final_action': r['final_action'],
                'changed_fields': ', '.join(r['accepted_changed_fields']),
                'issues': json.dumps(r['issues'], ensure_ascii=False),
                'adjudication': r.get('adjudication', {}).get('reason', ''),
            })
    lines = [
        '# Terra review of the 150 provisional test answers', '',
        'This is a source-based AI review, not an official score or human review. Three Terra reviewers independently derived expectations for 50 questions each before inspecting the existing key. Conversations stayed together. The catalogue, store policy and supplied task rules were the evidence sources.', '',
        f"Final verdicts: **{counts.get('correct', 0)} correct**, **{counts.get('needs_correction', 0)} need correction**, **{counts.get('ambiguous', 0)} ambiguous**.", '',
        f"Corrected records: {summary['corrected_records']}. Action changes: {len(action_changes)}. Cross-reviewed records: {len(decisions)}. All 150 IDs and structured facts validate. The pre-review key snapshot and source hashes are unchanged.", '',
        'Ten corrections concern explanatory notes or reference wording. One correction concerns scoring metadata: Q-G3SQO6UW now requires selling price and MRP, which lets the supplied evaluator accept either those values or the equivalent discount. Both valid response forms scored 0.9 with the previous key and 1.0 with the corrected key in a focused evaluator check (`discount_scoring_check.json`). No product values or answer/clarify/refuse labels changed.', '',
        'The separate reviewed key applies accepted corrections. Unresolved ambiguous records retain their original labels and carry an ambiguity status. All records remain provisional because the official hidden test answers are unavailable.', '',
        '## Review provenance and limits', '',
        'All ten first-pass flags were checked by a different Terra reviewer. Sixteen initially correct records received an additional risk-based check. The orchestrator compared independent expectations with the existing key, found the discount representation difference, obtained two Terra confirmations, and verified both equivalent answers with the supplied evaluator. This gives 27 distinct records with a second Terra review.', '',
        'Batch 02 initially saved 33 expectation records with blank rationale notes. Its original snapshot is preserved as `batch_02/independent_expectations_initial.jsonl`; the reviewer completed those notes after comparison. The initial structured expectations were retained. These are AI-derived expectations and the second-pass samples do not independently recheck all 150 records.', '',
        '## Findings', '',
    ]
    application_path = HERE / 'application.json'
    if application_path.exists():
        application = json.loads(application_path.read_text())
        lines += ['## Applied corrections', '',
                  f"The user authorized applying the {len(application['corrected_question_ids'])} corrections to `annotation/results/test_provisional_truth.jsonl`. The active key now contains the reviewed annotations. The original key is preserved at `{application['backup_path']}`. Details and hashes are recorded in `application.json`.", '']
    for old, r in zip(original, final_reviews):
        if r['verdict'] == 'correct':
            continue
        lines += [f"### {r['question_id']} — {r['verdict']}", '', f"Question: {old['question_text']}", '']
        lines.extend('- ' + issue for issue in r['issues'])
        if r.get('adjudication'):
            lines += ['', 'Adjudication: ' + r['adjudication']['reason']]
        lines += ['', 'Accepted changed fields: ' + (', '.join(r['accepted_changed_fields']) or 'none; original retained'), '']
    lines += ['## Files', '',
              '- `question_reviews.jsonl`: per-question evidence, initial proposals and adjudications.',
              '- `question_reviews.csv`: compact review table.',
              '- `test_reviewed_provisional_truth.jsonl`: separate reviewed key.',
              '- `batch_*/independent_expectations.jsonl`: independently derived expectations.',
              '- `manifest.json`: original key and source fingerprints.',
              '- `summary.json`: coverage, verdict counts and validation.', '']
    (HERE / 'REPORT.md').write_text('\n'.join(lines))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
