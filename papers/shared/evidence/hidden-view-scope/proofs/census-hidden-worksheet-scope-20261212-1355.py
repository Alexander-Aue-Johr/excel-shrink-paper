"""Inventory declared hidden views without equating metadata to pixel coverage."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import time

BASE = Path(__file__).parent
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261212-r171.jsonl.gz')
OUTPUT = BASE / 'hidden-worksheet-scope-census-20261212-1355.json'


def main():
    assert not OUTPUT.exists()
    with MATRIX.open('rb') as stream:
        identity = hashlib.file_digest(stream, 'sha256').hexdigest()
    assert identity == 'b42526f2e1b13a557f5e8f628774b42d6326405f3fc23cabbf491dfa06ea31da'
    counts = collections.Counter()
    workbooks = collections.Counter()
    sheets = []
    with gzip.open(MATRIX, 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            hidden = [sheet for sheet in row.get('worksheets', [])
                      if sheet.get('state') in ['hidden', 'veryHidden']]
            if hidden:
                workbooks[row['corpus']] += 1
            for sheet in hidden:
                category = (row['corpus'], sheet['state'],
                            str(sheet.get('validation_status')),
                            str(sheet.get('pixel_comparisons_recorded')))
                counts[category] += 1
                sheets.append(dict(corpus=row['corpus'], name=row['name'],
                                   workbook_status=row['sheetshrink_validation_status'],
                                   original_sha256=row['original_sha256'],
                                   candidate_sha256=row.get('sheetshrink_sha256'),
                                   worksheet=sheet))
    result = dict(at=time.time(), status='declared_hidden_view_metadata_inventoried_not_cleared',
                  matrix=str(MATRIX), matrix_sha256=identity,
                  workbooks_by_corpus=dict(workbooks), worksheet_count=len(sheets),
                  groups=[dict(corpus=key[0], state=key[1], validation_status=key[2],
                               pixel_comparisons_recorded=key[3], count=count)
                          for key, count in sorted(counts.items())],
                  worksheets=sheets,
                  scope='Metadata census only. Neither a capture-gap count nor a waiver. '
                        'Zero pixel comparisons can reflect input identity or a qualified '
                        'deterministic decision; every unresolved hidden-view decision needs '
                        'source-bound report and native inventory scrutiny before stage completion.')
    with OUTPUT.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False)
    print(json.dumps({key: result[key] for key in ['status', 'workbooks_by_corpus', 'worksheet_count', 'groups']}))


if __name__ == '__main__':
    main()
