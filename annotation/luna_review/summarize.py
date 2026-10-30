#!/usr/bin/env python3
"""Collect read-only reviewer reports and verify protected files are unchanged."""
import collections
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    counts = collections.Counter()
    flagged, observations, errors, missing, reports = [], [], [], [], []
    for batch in manifest['batches']:
        path = Path(batch['directory']) / 'report.json'
        if not path.exists():
            missing.append(batch['batch'])
            continue
        try:
            report = json.loads(path.read_text())
        except (ValueError, OSError) as exc:
            errors.append(f'{path}: {exc}')
            continue
        rows = report.get('reviews', [])
        ids = [r.get('question_id') for r in rows]
        if collections.Counter(ids) != collections.Counter(batch['question_ids']):
            errors.append(f"Batch {batch['batch']}: reviewed IDs differ from assigned IDs")
        per_batch = collections.Counter()
        for row in rows:
            status = row.get('status')
            if status not in ('correct', 'doubt', 'incorrect'):
                errors.append(f"{row.get('question_id')}: invalid status {status!r}")
                continue
            per_batch[status] += 1
            if not row.get('reason') or not row.get('evidence', {}).get('filters_or_method'):
                errors.append(f"{row.get('question_id')}: missing reasoning or inspection method")
            if status != 'correct':
                if not row.get('findings'):
                    errors.append(f"{row.get('question_id')}: flag lacks explicit findings")
                flagged.append({'batch': batch['batch'], **row})
            elif row.get('findings'):
                observations.append({'batch': batch['batch'], **row})
        declared = report.get('counts', {})
        if any(declared.get(k, 0) != per_batch.get(k, 0) for k in ('correct', 'doubt', 'incorrect')):
            errors.append(f"Batch {batch['batch']}: declared counts differ from per-question statuses")
        counts.update(per_batch)
        reports.append({'batch': batch['batch'], 'rows': len(rows), 'counts': dict(per_batch), 'path': str(path)})
    changed = []
    for name, expected in manifest['protected_sha256'].items():
        path = Path(name)
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if actual != expected:
            changed.append(name)
    result = {'reviewer_model': manifest['model'], 'expected_questions': 150,
              'reviewed_questions': sum(counts.values()), 'counts': dict(counts),
              'missing_batches': missing, 'report_errors': errors,
              'protected_files_unchanged': not changed, 'changed_protected_files': changed,
              'batch_reports': reports, 'flagged_questions': flagged,
              'nonblocking_observations': observations,
              'note': 'Reviewer opinions, not official truth. Answers have not been changed by this review.'}
    (ROOT / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['reviewed_questions', 'counts', 'missing_batches', 'report_errors', 'protected_files_unchanged']}, indent=2))


if __name__ == '__main__':
    main()
