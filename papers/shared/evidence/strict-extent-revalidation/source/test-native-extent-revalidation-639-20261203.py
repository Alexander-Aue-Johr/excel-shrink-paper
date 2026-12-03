"""Exercise strict legacy-extent discharge, including both actual current pairs."""
import copy
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from native_extent_revalidation import revalidate

BASE = Path(__file__).parent


def write_report(root, name, finding):
    path = root / (name+'.json')
    path.write_text(json.dumps({'comparisons':[{'left':'OR','right':'SDR','findings':[finding]}]}))
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


class ExtentRevalidationTests(unittest.TestCase):
    def fixture(self, root, mutate=None):
        for name,height in [('left',6),('right',9)]:
            Image.new('RGBA',(8,height),(89,89,89,255)).save(root/(name+'.png'))
        geometry = {'left':0,'top':0,'width':6,'height':4.5}
        old = {'sheet':'S','cell':'A1:B5','left_png':'left.png','right_png':'right.png',
               'left_geometry':geometry,'right_geometry':{**geometry,'height':6.75},
               'pixels_compared':True,'pixels_differ':False,'geometry_differs':False,
               'capture_extent_ignored':True,'blank_margin_ignored':False,'empty_geometry_ignored':False,
               'left_rendering':'captured','right_rendering':'captured'}
        current = copy.deepcopy(old)
        current.update(pixels_differ=True,geometry_differs=True,capture_extent_ignored=False)
        if mutate:
            mutate(current)
        old_path,old_sha = write_report(root,'old',old)
        path,sha = write_report(root,'current',current)
        observations = [
            {'report':str(old_path),'report_sha256':old_sha,'original_sha256':'o','candidate_sha256':'old',
             'effective_candidate_sha256':'c','methodology_status':'native_reused_via_identical_zip_payloads',
             'capture_policy':'targeted-content-grid-v45','different_regions':0,
             'sheet_observations':{'S':{'unproved_capture_extent_exclusions':1}}},
            {'report':str(path),'report_sha256':sha,'original_sha256':'o','candidate_sha256':'c',
             'methodology_status':'current_native_verified_workflow','capture_policy':'targeted-content-grid-v69',
             'different_regions':1,'sheet_observations':{'S':{'unproved_capture_extent_exclusions':0}}}]
        return observations, {'original_sha256':'o','sheetshrink_sha256':'c'}

    def test_exact_strict_recapture_resolves_coverage_without_mutating_findings(self):
        with tempfile.TemporaryDirectory() as folder:
            observations,row = self.fixture(Path(folder))
            before = copy.deepcopy(observations)
            result = revalidate(observations,row)
            self.assertEqual(result['remaining_by_sheet'],{'S':0})
            self.assertEqual(len(result['resolved_regions']),1)
            self.assertTrue(result['resolved_regions'][0]['raw_difference_retained'])
            self.assertEqual(observations,before)

    def test_missing_strict_evidence_keeps_obligation(self):
        with tempfile.TemporaryDirectory() as folder:
            observations,row = self.fixture(Path(folder))
            self.assertEqual(revalidate(observations[:1],row)['remaining_by_sheet'],{'S':1})

    def test_non_strict_foreign_or_mismatched_captures_do_not_discharge(self):
        changes = [lambda f:f.update(pixels_compared=False), lambda f:f.update(pixels_differ=False),
                   lambda f:f.update(geometry_differs=False), lambda f:f.update(capture_extent_ignored=True),
                   lambda f:f.update(blank_margin_ignored=True), lambda f:f.update(empty_geometry_ignored=True),
                   lambda f:f.update(left_rendering='zero-area-range'), lambda f:f.update(cell='A2:B6'),
                   lambda f:f.update(sheet='Other'), lambda f:f['left_geometry'].update(top=1)]
        for index,change in enumerate(changes):
            with self.subTest(case=index), tempfile.TemporaryDirectory() as folder:
                observations,row = self.fixture(Path(folder),change)
                self.assertEqual(revalidate(observations,row)['remaining_by_sheet'],{'S':1})
        with tempfile.TemporaryDirectory() as folder:
            observations,row = self.fixture(Path(folder))
            observations[1]['candidate_sha256']='foreign'
            self.assertEqual(revalidate(observations,row)['remaining_by_sheet'],{'S':1})

    def test_changed_whole_image_pixels_do_not_discharge(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            observations,row = self.fixture(root,lambda f:f.update(left_png='changed.png'))
            Image.new('RGBA',(8,6),(90,89,89,255)).save(root/'changed.png')
            self.assertEqual(revalidate(observations,row)['remaining_by_sheet'],{'S':1})

    def test_partial_recapture_leaves_remaining_extent_open(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            observations,row = self.fixture(root)
            path=Path(observations[0]['report']);report=json.loads(path.read_bytes())
            extra=copy.deepcopy(report['comparisons'][0]['findings'][0]);extra['cell']='A6:B10'
            report['comparisons'][0]['findings'].append(extra);path.write_text(json.dumps(report))
            observations[0]['report_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
            observations[0]['sheet_observations']['S']['unproved_capture_extent_exclusions']=2
            self.assertEqual(revalidate(observations,row)['remaining_by_sheet'],{'S':1})

    def test_report_tampering_and_path_escape_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            observations,row=self.fixture(Path(folder))
            observations[0]['report_sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'identity changed'):
                revalidate(observations,row)
        with tempfile.TemporaryDirectory() as folder:
            observations,row=self.fixture(Path(folder),lambda f:f.update(left_png='../foreign.png'))
            with self.assertRaisesRegex(ValueError,'escapes'):
                revalidate(observations,row)

    def test_actual_snowshoe_rows_become_complete_with_findings_and_keep_all_observations(self):
        spec=importlib.util.spec_from_file_location('reconciler',BASE/'build-producer-revision-coverage-v83-r3-20261203.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        count=0
        with gzip.open(BASE/'coverage-matrix-column-geometry-v73-20261203-r28.jsonl.gz','rt') as stream:
            for row in map(json.loads,stream):
                if row['sheetshrink_validation_status']!='producer_revision_native_capture_extent_requires_review':
                    continue
                original=copy.deepcopy(row['evidence_candidates'])
                module.attach_observations(row,row['evidence_candidates'],False)
                self.assertEqual(row['sheetshrink_validation_status'],'native_current_workflow_completed_with_findings')
                self.assertFalse(row['capture_extent_review_required'])
                self.assertEqual(row['evidence_candidates'],original)
                self.assertEqual(len(row['capture_extent_revalidation']['resolved_regions']),2)
                self.assertEqual(next(s for s in row['worksheets'] if s['name']=='2010')['validation_status'],'visual_review_required')
                count+=1
        self.assertEqual(count,2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
