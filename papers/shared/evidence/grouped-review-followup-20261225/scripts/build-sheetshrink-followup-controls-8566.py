"""Retain original observations beside source-bound native counterfactuals."""
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

import numpy as np
from PIL import Image

WORK = Path('G:/deltasieve-work/post-icde2027')
ATLAS = Path('G:/deltasieve-work/atlas-v2-minimum50-20261224-085')
ROOT = ATLAS / 'followup-controls'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def image_binding(path):
    path = Path(path)
    target = ROOT / (sha(path) + '.webp')
    with Image.open(path) as image:
        original = np.array(image.convert('RGBA'))
        if not target.exists():
            image.save(target, format='WEBP', lossless=True, exact=True, method=6)
    with Image.open(target) as image:
        assert np.array_equal(original, np.array(image.convert('RGBA')))
    return {'file': 'followup-controls/' + target.name, 'sha256': sha(target),
            'source_sha256': sha(path), 'width': original.shape[1], 'height': original.shape[0]}


def equal_images(left, right):
    with Image.open(left) as image:
        a = np.array(image.convert('RGBA'))
    with Image.open(right) as image:
        b = np.array(image.convert('RGBA'))
    return a.shape == b.shape and np.array_equal(a, b)


def main():
    ROOT.mkdir(exist_ok=True)
    grouped = read(ATLAS / 'sheetshrink-grouped-review.json')
    records = {record['id']: record for record in grouped['records']}
    controls = []
    chart_root = WORK / 'sheetshrink-chart-rebuild-control-8544'
    chart_observations = read(chart_root / 'observations.json')
    raw_observations = read(WORK / 'sheetshrink-chart-readonly-control-8543/observations.json')
    chart_plan = read(chart_root / 'plan.json')
    for index, plan in enumerate(chart_plan):
        record = next(record for record in records.values()
                      if record['group'] == 'chart-layout' and record['book'] == plan['book'])
        for root, observations in [(chart_root, chart_observations),
                                   (WORK / 'sheetshrink-chart-readonly-control-8543', raw_observations)]:
            receipt = read(root / 'native-control.receipt.json')
            assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
            case = {row['lane']: row for row in observations if row['case'] == index}
            left = case['original']
            for lane in ['sheetshrink', 'original_repeat']:
                right = case[lane]
                assert sha(left['image']) == left['image_sha256']
                assert sha(right['image']) == right['image_sha256']
                assert equal_images(left['image'], right['image'])
                assert left['response']['result']['geometry'] == right['response']['result']['geometry']
        case = {row['lane']: row for row in chart_observations if row['case'] == index}
        left, right = case['original'], case['sheetshrink']
        assert record['candidate'] == plan['sheetshrink']['sha256']
        assert sha(plan['original']['path']) == plan['original']['sha256']
        assert sha(plan['sheetshrink']['path']) == plan['sheetshrink']['sha256']
        control = {'id': record['id'], 'book': record['book'], 'sheet': record['finding']['sheet'],
            'native_sheet': plan['native_sheet'], 'group': record['group'],
            'status': 'not_reproduced', 'label': 'Not reproduced in controlled revalidation',
            'scope': 'Exact native RGBA and geometry equality with source startup views preserved, after Full Rebuild and SaveCopy. Raw read-only and original-repeat controls also equal. Historical capture cause is not individually proved.',
            'source_report_sha256': record['reportSha'], 'candidate_sha256': record['candidate'],
            'control_report_sha256': sha(chart_root / 'proof.json'),
            'control_images': [image_binding(left['image']), image_binding(right['image'])],
            'geometry': left['response']['result']['geometry'],
            'source_bindings': {lane: plan[lane] for lane in ['original', 'sheetshrink']}}
        controls.append(control)
    audit = read(WORK / 'sheetshrink-formula-saved-state-pixel-audit-8557.json')
    assert audit['completed_source_pairs'] == 27 and audit['assessed_regions'] == 55
    fixtures = read(WORK / 'sheetshrink-formula-frozen-copies-8555/results.json')
    for result in audit['records']:
        record = records[result['finding_id']]
        fixture = fixtures[result['index']]
        assert record['reportSha'] == result['source_report_sha256']
        reference_path = Path(result['reference'])
        reference = read(reference_path)
        region = next(region for region in reference['regions']
                      if (region['sheet'], region['range']) == (result['sheet'], result['range']))
        status = 'fixed_value_equal' if result['exact_native_equality'] else 'extent_unresolved'
        controls.append({'id': record['id'], 'book': record['book'], 'sheet': result['sheet'],
            'group': record['group'], 'status': status,
            'label': 'Identical fixed-value control' if status == 'fixed_value_equal' else 'Visual review required - residual capture extent',
            'scope': 'Same witnessed cached values in both XML copies; original formatting retained separately; manual calculation, no rebuild and no save. Joint dependency intervention does not isolate each individual volatile root.',
            'source_report_sha256': record['reportSha'], 'candidate_sha256': record['candidate'],
            'control_report_sha256': result['reference_sha256'], 'pixel_audit': result,
            'control_images': [image_binding(reference_path.parent / binding['file']) for binding in region['images']],
            'fixed_cells': fixture['fixed_cells'], 'fixed_source_bindings': fixture['outputs']})
    assert len(controls) == 61 and len({row['id'] for row in controls}) == 61
    for control in controls:
        record = records[control['id']]
        control['original_images'] = [{'file': record['imageBase'] + record['metrics'][lane],
            'sha256': sha(ATLAS / record['metrics'][lane])} for lane in ['left', 'right']]
        control['original_metrics'] = record['metrics']
        control['atlas_url'] = record['atlas_url']
        if control.get('native_sheet'):
            query = dict(parse_qsl(urlsplit(record['atlas_url']).query))
            query['sheet'] = control['native_sheet']
            control['atlas_url'] = 'index.html?' + urlencode(query)
        control['grouped_review_url'] = 'sheetshrink-grouped-review.html?group=' + record['group'] + '&case=' + str(record['index'])
    payload = {'schema': 1, 'scope': '61 follow-up observations from the 186 SheetShrink contexts; raw findings retained.',
        'counts': {status: sum(row['status'] == status for row in controls)
                   for status in ['not_reproduced', 'fixed_value_equal', 'extent_unresolved']}, 'records': controls}
    (ATLAS / 'sheetshrink-followup-controls.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(payload['counts']))


if __name__ == '__main__':
    main()
