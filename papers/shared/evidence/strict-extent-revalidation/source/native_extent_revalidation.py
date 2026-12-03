"""Discharge historical extent holes only through identical strict recaptures.

This never changes an image finding, observation, or researcher-review status.
"""
import collections
import hashlib
import json
from pathlib import Path
from PIL import Image


def revalidate(observations, row):
    historical = collections.Counter()
    for observation in observations:
        for sheet, facts in observation['sheet_observations'].items():
            historical[sheet] += facts.get('unproved_capture_extent_exclusions', 0)
    historical = +historical
    remaining = historical.copy()
    resolved = []
    if not historical:
        return {'historical_by_sheet':{}, 'remaining_by_sheet':{}, 'resolved_regions':[]}
    expected = row['original_sha256'], row['sheetshrink_sha256']
    reports = {}
    pixels = {}

    def matching_tuple(observation):
        return (observation['original_sha256'], observation.get('effective_candidate_sha256',
                observation['candidate_sha256'])) == expected

    def report(observation):
        path = Path(observation['report'])
        if observation['report_sha256'] not in reports:
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != observation['report_sha256']:
                raise ValueError('Extent revalidation report identity changed')
            reports[observation['report_sha256']] = json.loads(raw)
        return reports[observation['report_sha256']]

    def image_identity(observation, reference):
        root = Path(observation['report']).parent.resolve()
        path = (root / reference).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Extent image escapes its retained package')
        raw_sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if raw_sha not in pixels:
            with Image.open(path) as image:
                if not 0 < image.width * image.height <= 32_000_000:
                    return None
                rgba = image.convert('RGBA')
                pixels[raw_sha] = {'width':rgba.width,'height':rgba.height,
                    'rgba_sha256':hashlib.sha256(rgba.tobytes()).hexdigest()}
        return pixels[raw_sha]

    strict = []
    for observation in observations:
        if (observation.get('methodology_status') != 'current_native_verified_workflow'
                or observation.get('capture_policy') != 'targeted-content-grid-v69'
                or not matching_tuple(observation)):
            continue
        for pair in report(observation)['comparisons']:
            if (pair.get('left'), pair.get('right')) != ('OR','SDR'):
                continue
            for finding in pair['findings']:
                if (all(finding.get(key) is True for key in ['pixels_compared','pixels_differ','geometry_differs'])
                        and all(finding.get(key) is False for key in ['capture_extent_ignored','blank_margin_ignored','empty_geometry_ignored'])
                        and all(finding.get(key) == 'captured' for key in ['left_rendering','right_rendering'])):
                    strict.append((observation, finding))
    if not strict:
        return {'historical_by_sheet':dict(historical),'remaining_by_sheet':dict(remaining),'resolved_regions':[]}
    for old in observations:
        if not matching_tuple(old):
            continue
        if not any(s.get('unproved_capture_extent_exclusions') for s in old['sheet_observations'].values()):
            continue
        for pair in report(old)['comparisons']:
            if (pair.get('left'), pair.get('right')) != ('OR','SDR'):
                continue
            for finding in pair['findings']:
                if finding.get('capture_extent_ignored') is not True:
                    continue
                for current, recapture in strict:
                    if current['report_sha256'] == old['report_sha256']:
                        continue
                    if (recapture['sheet'], recapture['cell']) != (finding['sheet'], finding['cell']):
                        continue
                    if any(not isinstance(finding.get(key),dict) or not {'left','top','width','height'} <= finding[key].keys()
                           or finding[key] != recapture.get(key) for key in ['left_geometry','right_geometry']):
                        continue
                    identities = []
                    for side in ['left_png','right_png']:
                        if not finding.get(side) or not recapture.get(side):
                            break
                        before = image_identity(old, finding[side])
                        after = image_identity(current, recapture[side])
                        if before is None or before != after:
                            break
                        identities.append({'side':side, **before})
                    if len(identities) != 2:
                        continue
                    remaining[finding['sheet']] -= 1
                    if remaining[finding['sheet']] < 0:
                        raise ValueError('Extent facts disagree with retained observation counts')
                    resolved.append({'sheet':finding['sheet'],'range':finding['cell'],
                        'old_report_sha256':old['report_sha256'],'strict_report_sha256':current['report_sha256'],
                        'whole_image_identities':identities,'raw_difference_retained':True})
                    break
    return {'historical_by_sheet':dict(historical),'remaining_by_sheet':dict(remaining),'resolved_regions':resolved}
