"""Bind one legacy mojibake report name to its exact source/native tab name."""
import copy
import gzip
import json
from pathlib import Path

ROOT = Path('G:/deltasieve-work/atlas-v2-minimum50-20261224-085')
WORK = Path('G:/deltasieve-work/post-icde2027/sheetshrink-sheet-name-binding-8574')
catalog_path = ROOT / 'atlas-data/catalog.json.gz'
reviews_path = ROOT / 'atlas-reviews.json'
catalog = json.loads(gzip.decompress(catalog_path.read_bytes()))
reviews = json.loads(reviews_path.read_bytes())
controls = json.loads((ROOT / 'sheetshrink-followup-controls.json').read_bytes())
control = next(row for row in controls['records'] if row['book'].startswith('ac78'))
record = next(row for row in json.loads((ROOT / 'sheetshrink-grouped-review.json').read_bytes())['records']
              if row['id'] == control['id'])
book = next(book for book in catalog['books'] if book['id'] == record['bookId'])
assert book['reduction']['candidate_sha256'] == control['candidate_sha256']
previous, native = control['sheet'], control['native_sheet']
assert previous != native and native in {sheet['name'] for sheet in book['sheets']}
assert all(native in observation['sheets'] for observation in book['observations']
           if observation['report_sha256'] == control['source_report_sha256'])
review = reviews['workbooks'][book['original_identity']]
assert review == book['review'] and native not in review['sheets']
annotation = review['sheets'].pop(previous)
assert annotation['control_report_sha256'] == control['control_report_sha256']
annotation['source_sheet_name'] = previous
annotation['sheet_name_binding_event'] = 'sheet-name-binding-event-8574.json'
review['sheets'][native] = annotation
book['review'] = copy.deepcopy(review)
WORK.mkdir(exist_ok=True)
for path in [catalog_path, reviews_path]:
    assert not (WORK / path.name).exists()
    (WORK / path.name).write_bytes(path.read_bytes())
catalog_path.write_bytes(gzip.compress(json.dumps(catalog, ensure_ascii=False).encode(), mtime=0))
reviews_path.write_text(json.dumps(reviews, indent=2, ensure_ascii=False), encoding='utf-8')
event = {'status': 'exact_native_sheet_name_binding_corrected',
    'source_recorded_sheet': previous, 'native_sheet': native,
    'source_report_sha256': control['source_report_sha256'],
    'candidate_sha256': control['candidate_sha256'],
    'control_report_sha256': control['control_report_sha256'],
    'raw_observations_changed': False, 'researcher_review_added': False}
for path in [WORK / 'proof.json', ROOT / 'sheet-name-binding-event-8574.json']:
    path.write_text(json.dumps(event, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(event, ensure_ascii=True))
