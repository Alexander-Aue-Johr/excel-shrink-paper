"""Preserve the actual native declaration method across observation replay."""
import copy
import hashlib
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from native_direct_declaration_coverage import DECLARATION_METHODS, attach_declaration_evidence

BASE = Path(__file__).parent
SOURCE = BASE / 'build-producer-revision-coverage-empty-tail-1576-20261204.py'
spec = importlib.util.spec_from_file_location('builder', SOURCE)
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class DeclarationReplayTests(unittest.TestCase):
    def fixture(self, method):
        identity = method == 'native_identity_empty_veryhidden_materialization_verified'
        row = dict(corpus='fixture', name='book.xlsx', original_sha256='a', sheetshrink_sha256='a' if identity else 'b', sheetshrink_validation_status='producer_revision_native_done_sheet_declarations_unresolved', evidence_candidates=[], worksheets=[dict(name='Hidden', issue='empty_sheet_relationship_id', state='veryHidden', relationship_id=''), dict(name='Visible')])
        record = dict(corpus='fixture', name='book.xlsx', original_sha256='a', candidate_sha256=row['sheetshrink_sha256'], status=method, declaration_names=['Hidden'], source_audit_sha256='proof')
        attach_declaration_evidence(row, record)
        observations = [dict(different_regions=1, sheet_observations={'Visible': dict(pixel_comparisons=1, differences=1)})]
        return row, observations

    def replay(self, row, observations):
        with patch.object(builder, 'revalidate_extents', return_value=dict(historical_by_sheet={}, remaining_by_sheet={})):
            builder.attach_observations(row, observations, reused=False)

    def test_all_three_actual_method_labels_are_preserved(self):
        for method, (_, expected) in DECLARATION_METHODS.items():
            with self.subTest(method=method):
                row, observations = self.fixture(method)
                self.replay(row, observations)
                self.assertEqual(row['worksheets'][0]['validation_status'], expected)
                self.assertEqual(row['worksheets'][0]['pixel_comparisons_recorded'], 0)

    def test_replay_is_idempotent(self):
        for method in DECLARATION_METHODS:
            row, observations = self.fixture(method)
            self.replay(row, observations)
            previous = copy.deepcopy(row)
            self.replay(row, observations)
            self.assertEqual(row, previous)

    def test_visible_pixel_finding_is_preserved(self):
        row, observations = self.fixture('paired_native_empty_veryhidden_officejs_properties_verified')
        self.replay(row, observations)
        self.assertEqual(row['worksheets'][1]['validation_status'], 'visual_review_required')
        self.assertEqual(row['sheetshrink_validation_status'], 'native_current_workflow_completed_with_findings')

    def test_wrong_input_identity_stays_unresolved(self):
        row, observations = self.fixture('paired_native_empty_veryhidden_officejs_properties_verified')
        row['sheetshrink_sha256'] = 'another-input'
        self.replay(row, observations)
        self.assertEqual(row['worksheets'][0]['validation_status'], 'sheet_declaration_requires_investigation')

    def test_wrong_visibility_stays_unresolved(self):
        row, observations = self.fixture('paired_native_empty_veryhidden_officejs_properties_verified')
        row['worksheets'][0]['state'] = 'hidden'
        self.replay(row, observations)
        self.assertEqual(row['worksheets'][0]['validation_status'], 'sheet_declaration_requires_investigation')


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(DeclarationReplayTests))
    if not result.wasSuccessful():
        raise SystemExit(1)
    proof = BASE / 'declaration-method-replay-tests-1577-20261204.json'
    assert not proof.exists()
    proof.write_text(json.dumps(dict(status='native_declaration_method_replay_controls_passed', tests=result.testsRun, source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(), scope='Synthetic declaration labels, identity/state failures and preservation of existing pixel findings. No native observation, scientific coverage or researcher review.'), indent=2), encoding='utf-8')
