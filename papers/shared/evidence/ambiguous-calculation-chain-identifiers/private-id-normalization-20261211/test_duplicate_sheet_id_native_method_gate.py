"""Independent shape and mutation controls for private sheet-ID provenance."""
import copy
import json
from pathlib import Path
import unittest
from duplicate_sheet_id_native_method_gate import valid_id_preparation

class IdPreparationTests(unittest.TestCase):
    def setUp(self):
        raw = json.loads(Path('I:/deltasieve-work/post-icde2027/id-csharp-private-20261211-555/preparation.json').read_text(encoding='utf-8-sig'))[0]['preparation']
        import re
        def snake(value):
            return re.sub(r'(?<!^)(?=[A-Z])', '_', value).lower()
        self.value = {snake(k): v for k, v in raw.items()}
        self.value['sheets'] = [{snake(k): v for k, v in s.items()} for s in self.value['sheets']]
        self.value.update(version=1, policy='closed-local-sheet-id-normalization-v1')
        self.source = self.value['source_sha256']

    def test_complete_present_and_absent_chain(self):
        self.assertTrue(valid_id_preparation(self.value, self.source))
        value = copy.deepcopy(self.value)
        value['calc_chain_removed'] = False
        value['changed_parts'] = ['xl/workbook.xml']
        self.assertTrue(valid_id_preparation(value, self.source))

    def test_fields_cannot_be_omitted_or_extended(self):
        for field in self.value:
            with self.subTest(field=field):
                value = copy.deepcopy(self.value)
                del value[field]
                self.assertFalse(valid_id_preparation(value, self.source))
        value = dict(self.value, invented=True)
        self.assertFalse(valid_id_preparation(value, self.source))

    def test_wrong_types_counts_hashes_and_mapping(self):
        for field, replacement in [
            ('version', True), ('sheet_count', True), ('duplicate_ids', 0),
            ('sheet_count', 0), ('calc_chain_removed', 1), ('source_sha256', '0'*64),
            ('prepared_sha256', self.source), ('workbook_xml_sha256', None),
            ('inspected_xml_parts', 100000), ('inspected_xml_bytes', 33554433),
            ('package_parts', 4097), ('package_uncompressed_bytes', 0),
            ('changed_parts', ['xl/workbook.xml']), ('sheets', []),
            ('status', 'complete'), ('reason', 'guessed')]:
            with self.subTest(field=field, replacement=replacement):
                value = copy.deepcopy(self.value)
                value[field] = replacement
                self.assertFalse(valid_id_preparation(value, self.source))
        for field, replacement in [('replacement_id', True), ('original_id', 0),
                                    ('relationship_id', 'rId1'), ('name', 'TW Nom')]:
            value = copy.deepcopy(self.value)
            value['sheets'][1][field] = replacement
            self.assertFalse(valid_id_preparation(value, self.source))

    def test_noop_preserves_no_edit_contract(self):
        value = copy.deepcopy(self.value)
        value.update(status='not_applicable', reason='unique_sheet_ids', sheets=[],
                     changed_parts=[], calc_chain_removed=False,
                     source_sha256=None, prepared_sha256=None)
        self.assertTrue(valid_id_preparation(value, self.source))
        value['source_sha256'] = self.source
        self.assertFalse(valid_id_preparation(value, self.source))

if __name__ == '__main__':
    unittest.main()
