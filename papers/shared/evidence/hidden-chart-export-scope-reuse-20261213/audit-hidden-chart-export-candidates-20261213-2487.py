"""Locate real hidden-chart exports without granting current-source reuse."""
import gzip
import hashlib
import json
from pathlib import Path
import time

from PIL import Image

from worksheet_view_package_evidence_v1 import digest

ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-chart-export-candidates-20261213-2487')
SCOPE = Path('I:/deltasieve-work/post-icde2027/hidden-view-scope-reconciliation-20261213-2429/hidden-contexts.jsonl.gz')
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261213-r195.jsonl.gz')


def image_record(root, name):
    path = (root / name).resolve()
    assert path.is_relative_to(root.resolve()) and path.is_file()
    with Image.open(path) as image:
        assert image.width > 0 and image.height > 0 and image.width * image.height * 4 <= 64 * 1024**2
        rgba = image.convert('RGBA')
        return dict(path=str(path), file_sha256=digest(path), width=image.width, height=image.height,
                    rgba_sha256=hashlib.sha256(rgba.tobytes()).hexdigest())


def main():
    ROOT.mkdir()
    with gzip.open(SCOPE, 'rt', encoding='utf-8') as stream:
        contexts = [row for row in map(json.loads, stream)
                    if row['category'] == 'native_hidden_chartsheet_coverage_requires_audit']
    assert len(contexts) == 141
    keys = {(row['corpus'], row['name']) for row in contexts}
    rows = {}
    with gzip.open(MATRIX, 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            key = row['corpus'], row['name']
            if key in keys:
                rows[key] = row
    assert set(rows) == keys
    reports = {}
    images = {}
    results = []
    for context in contexts:
        row = rows[context['corpus'], context['name']]
        candidates, errors = [], []
        for evidence in row.get('evidence_candidates', []):
            try:
                report_path = Path(evidence['report'])
                key = str(report_path), evidence['report_sha256']
                if key not in reports:
                    assert digest(report_path) == evidence['report_sha256']
                    reports[key] = json.loads(report_path.read_bytes())
                report = reports[key]
                assert evidence['original_sha256'] == context['original_sha256']
                assert evidence.get('effective_candidate_sha256', evidence['candidate_sha256']) == context['candidate_sha256']
                for comparison in report.get('comparisons', []):
                    if comparison['left'] != 'OR' or comparison['right'] != 'SDR':
                        continue
                    for chart in comparison.get('charts', []):
                        if chart.get('sheet') != context['worksheet'] or chart.get('kind') != 'chart_sheet':
                            continue
                        if not (chart.get('pixels_compared') is True
                                and chart.get('left_rendering') == 'captured'
                                and chart.get('right_rendering') == 'captured'):
                            continue
                        pair = []
                        for side in ('left', 'right'):
                            name = chart[side + '_image']
                            image_key = str(report_path.parent), name
                            if image_key not in images:
                                images[image_key] = image_record(report_path.parent, name)
                            pair.append(images[image_key])
                        equal = all(pair[0][field] == pair[1][field]
                                    for field in ('width', 'height', 'rgba_sha256'))
                        if chart['pixels_differ'] is False:
                            assert equal
                        candidates.append(dict(report=str(report_path), report_sha256=evidence['report_sha256'],
                                               native_candidate_sha256=evidence['candidate_sha256'],
                                               effective_candidate_sha256=context['candidate_sha256'],
                                               chart=chart['chart'], pixels_differ=chart['pixels_differ'],
                                               decoded_pair_equal=equal, images=pair))
            except (OSError, ValueError, AssertionError, KeyError) as error:
                errors.append(repr(error))
        results.append(dict(context=context, paired_export_candidates=candidates, errors=errors,
                            current_source_qualified=False, coverage_credit=False))
    with gzip.open(ROOT / 'contexts.jsonl.gz', 'wt', encoding='utf-8') as stream:
        for result in results:
            stream.write(json.dumps(result, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), contexts=len(results),
                 with_paired_export=sum(bool(row['paired_export_candidates']) for row in results),
                 contexts_with_errors=sum(bool(row['errors']) for row in results),
                 matrix_sha256=digest(MATRIX), scope_sha256=digest(SCOPE),
                 results_sha256=digest(ROOT / 'contexts.jsonl.gz'),
                 scope='Actual retained hidden-chart exports and decoded images only. Current raw source, producer reuse and observation-context closure remain pending; no new coverage.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('contexts', 'with_paired_export', 'contexts_with_errors')}))


if __name__ == '__main__':
    main()
