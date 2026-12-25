"""Apply the user's conditional decision only where its native control is exact."""
import copy
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import shutil

ATLAS = Path('G:/deltasieve-work/atlas-v2-minimum50-20261224-085')
WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'sheetshrink-followup-decisions-8571'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def publish(path, data):
    pending = path.with_suffix(path.suffix + '.pending')
    assert not pending.exists()
    pending.write_bytes(data)
    pending.replace(path)


def main():
    ROOT.mkdir()
    controls_path = ATLAS / 'sheetshrink-followup-controls.json'
    controls = read(controls_path)
    assert controls['counts'] == {'not_reproduced': 6, 'fixed_value_equal': 54, 'extent_unresolved': 1}
    sensitivity_path = WORK / 'sheetshrink-saved-state-sensitivity-audit-8564.json'
    sensitivity = read(sensitivity_path)
    assert sensitivity['status'] == 'all_deliberate_value_changes_detected'
    assert len(sensitivity['records']) == 3 and all(row['changed_rgba_pixels'] > 0 for row in sensitivity['records'])
    grouping = read(ATLAS / 'sheetshrink-grouped-review.json')
    records = {row['id']: row for row in grouping['records']}
    catalog_path = ATLAS / 'atlas-data/catalog.json.gz'
    reviews_path = ATLAS / 'atlas-reviews.json'
    catalog = json.loads(gzip.decompress(catalog_path.read_bytes()))
    before_catalog = copy.deepcopy(catalog)
    reviews = read(reviews_path)
    books = {book['id']: book for book in catalog['books']}
    event = {'schema': 1, 'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'assessment_method': 'user_conditional_review_plus_separate_controlled_revalidation',
        'user_decision': 'Groups 4-6 may be reviewed only if identical cached values substituted in both XML copies make the differences disappear without rebuild. Group 1 requires investigation, not an invented human review.',
        'controls_sha256': sha(controls_path), 'sensitivity_audit_sha256': sha(sensitivity_path),
        'before': {'catalog': sha(catalog_path), 'reviews': sha(reviews_path)},
        'records': [], 'controlled_records': [], 'unresolved_records': [], 'previous_annotations': []}
    selected = {}
    for control in controls['records']:
        record = records[control['id']]
        assert control['source_report_sha256'] == record['reportSha']
        assert control['candidate_sha256'] == record['candidate']
        if control['status'] == 'extent_unresolved':
            event['unresolved_records'].append(control)
            continue
        key = (record['bookId'], record['finding']['sheet'])
        selected.setdefault(key, []).append((record, control))
    for (book_id, sheet), members in selected.items():
        book = books[book_id]
        assert book['reduction']['candidate_sha256'] == members[0][0]['candidate']
        # A sheet annotation must not clear another untested finding on that sheet.
        all_ids = {row['id'] for row in records.values() if row['bookId'] == book_id and row['finding']['sheet'] == sheet}
        assert all_ids == {row['id'] for row, _ in members}, (book_id, sheet, all_ids)
        statuses = {control['status'] for _, control in members}
        assert len(statuses) == 1
        controlled = statuses == {'not_reproduced'}
        sources = sorted({row['reportSha'] for row, _ in members})
        annotation = {
            'category': 'not_reproduced' if controlled else 'volatile',
            'review_status': 'controlled_revalidation' if controlled else 'researcher_reviewed',
            'researcher_reviewed': not controlled,
            'assessment_method': 'native_source_view_preserving_revalidation' if controlled
                else 'explicit_user_conditional_review_fixed_value_native_control',
            'note': ('Not reproduced in source-view-preserving native controls, including Full Rebuild and SaveCopy. Historical capture-context effects are demonstrated; their exclusive cause is not proved separately for every old observation. No SheetShrink change was needed and no human review is claimed.' if controlled else
                'Researcher reviewed under the explicit conditional decision: explained formula/environment variation; identical fixed-value XML controls have exact RGBA, image-size and geometry equality without rebuild or save. Joint dependency intervention; no claim that each volatile root was isolated.'),
            'source_report_sha256': sources[0], 'source_report_sha256s': sources,
            'observed_candidate_sha256': members[0][0]['candidate'],
            'reviewed_finding_ids': [row['id'] for row, _ in members] if not controlled else [],
            'controlled_finding_ids': [row['id'] for row, _ in members] if controlled else [],
            'review_event': 'followup-decision-event-8571.json',
            'control_report_sha256': members[0][1]['control_report_sha256'],
            'control_equality_verified': True,
            'control_gallery': 'sheetshrink-followup-controls.html',
        }
        review = reviews['workbooks'].setdefault(book['original_identity'], {
            'candidate_sha256': members[0][0]['candidate'], 'sheets': {}})
        assert review['candidate_sha256'] == members[0][0]['candidate']
        event['previous_annotations'].append({'original_identity': book['original_identity'],
            'sheet': sheet, 'annotation': copy.deepcopy(review['sheets'].get(sheet))})
        review['sheets'][sheet] = annotation
        book['review'] = copy.deepcopy(review)
        for record, control in members:
            decision = {'id': record['id'], 'book_id': book_id,
                'source_report_sha256': record['reportSha'], 'candidate_sha256': record['candidate'],
                'category': annotation['category'], 'assessment_method': annotation['assessment_method'],
                'label': 'Not reproduced in controlled revalidation' if controlled else
                    'Researcher reviewed - explained formula/environment variation; fixed-value control identical',
                'control_report_sha256': control['control_report_sha256']}
            event['controlled_records' if controlled else 'records'].append(decision)
    strip = lambda value: [{key: item for key, item in book.items() if key != 'review'} for book in value['books']]
    assert strip(catalog) == strip(before_catalog)
    assert len(event['records']) == 54 and len(event['controlled_records']) == 6 and len(event['unresolved_records']) == 1
    for path in [catalog_path, reviews_path, ATLAS / 'sheetshrink-grouped-review.json', ATLAS / 'atlas-assets/model.js']:
        target = ROOT / 'before' / path.relative_to(ATLAS)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    publish(catalog_path, gzip.compress(json.dumps(catalog, ensure_ascii=False).encode(), mtime=0))
    publish(reviews_path, json.dumps(reviews, indent=2, ensure_ascii=False).encode())
    event['after'] = {'catalog': sha(catalog_path), 'reviews': sha(reviews_path)}
    event['raw_source_finding_flags_changed'] = False
    payload = json.dumps(event, indent=2, ensure_ascii=False).encode()
    publish(ROOT / 'event.json', payload)
    publish(ATLAS / 'followup-decision-event-8571.json', payload)
    shutil.copyfile(Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust/excel-shrink-cli/office-capture/sheet-atlas/model.js'), ATLAS / 'atlas-assets/model.js')
    print(json.dumps({'conditional_reviews': 54, 'controlled_revalidations_without_human_review': 6, 'unresolved': 1}))


if __name__ == '__main__':
    main()
