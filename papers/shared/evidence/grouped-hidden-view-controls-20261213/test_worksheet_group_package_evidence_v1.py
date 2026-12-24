"""Independent grouped-package controls; these do not exercise native Excel."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

import worksheet_group_package_evidence_v1 as group


class GroupPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.raw = Path(self.temp.name) / "raw.xlsx"
        self.view = Path(self.temp.name) / "view.xlsx"
        main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        self.before = (
            f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>'
            '<sheet name="Visible" sheetId="1" r:id="r1"/>'
            '<sheet name="Hidden" sheetId="2" state="hidden" r:id="r2"/>'
            '<sheet name="Secret" sheetId="3" state="veryHidden" r:id="r3"/>'
            '</sheets></workbook>'
        ).encode()
        self.after = self.before.replace(b'state="hidden"', b'state="visible"').replace(
            b'state="veryHidden"', b'state="visible"')
        relationships = ''.join(
            f'<Relationship Id="r{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, 4))
        overrides = ''.join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, 4))
        self.parts = {
            'xl/workbook.xml': self.before,
            'xl/_rels/workbook.xml.rels': (
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                + relationships + '</Relationships>').encode(),
            '[Content_Types].xml': (
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                + overrides + '</Types>').encode(),
        }
        for i in range(1, 4):
            self.parts[f'xl/worksheets/sheet{i}.xml'] = f'<worksheet xmlns="{main}"/>'.encode()
        self.write(self.raw, self.parts)
        self.write(self.view, {**self.parts, 'xl/workbook.xml': self.after})
        self.targets = [
            {'name': 'Hidden', 'stored_visibility': 'hidden', 'index': 2},
            {'name': 'Secret', 'stored_visibility': 'veryHidden', 'index': 3},
        ]
        self.evidence = {
            'source_sha256': self.sha(self.raw.read_bytes()),
            'prepared_sha256': self.sha(self.view.read_bytes()),
            'workbook_xml_before_sha256': self.sha(self.before),
            'workbook_xml_after_sha256': self.sha(self.after),
            'changed_parts': ['xl/workbook.xml'], 'preserved_member_payloads': 5,
            'worksheets': [
                {'name': target['name'], 'index': target['index'],
                 'worksheet_part': f"xl/worksheets/sheet{target['index']}.xml",
                 'worksheet_relationship_id': f"r{target['index']}"}
                for target in self.targets],
        }

    @staticmethod
    def sha(value):
        return hashlib.sha256(value).hexdigest()

    @staticmethod
    def write(path, members):
        with zipfile.ZipFile(path, 'w') as package:
            for name, value in members.items():
                package.writestr(name, value)

    def verify(self, evidence=None, targets=None):
        return group.verify_input(self.raw, self.view,
                                  self.evidence if evidence is None else evidence,
                                  worksheets=self.targets if targets is None else targets)

    def test_declared_group(self):
        self.assertEqual(self.verify()['target_count'], 2)

    def test_forged_hashes(self):
        for field in ('source_sha256', 'prepared_sha256',
                      'workbook_xml_before_sha256', 'workbook_xml_after_sha256'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                evidence = copy.deepcopy(self.evidence)
                evidence[field] = '0' * 64
                self.verify(evidence)

    def test_each_relationship_is_checked(self):
        for index in (0, 1):
            with self.subTest(index=index), self.assertRaises(ValueError):
                evidence = copy.deepcopy(self.evidence)
                evidence['worksheets'][index]['worksheet_relationship_id'] = 'wrong'
                self.verify(evidence)

    def test_outside_payload_change_even_with_matching_container_hash(self):
        self.write(self.view, {**self.parts, 'xl/workbook.xml': self.after,
                               'xl/worksheets/sheet1.xml': b'changed'})
        self.evidence['prepared_sha256'] = self.sha(self.view.read_bytes())
        with self.assertRaises(ValueError):
            self.verify()

    def test_duplicate_or_missing_targets(self):
        for targets in ([], [self.targets[0], self.targets[0]], self.targets[:1]):
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                self.verify(targets=targets)

    def test_unrelated_workbook_edit_with_rebound_hashes(self):
        changed = self.after.replace(b'name="Visible"', b'name="Other"')
        self.write(self.view, {**self.parts, 'xl/workbook.xml': changed})
        self.evidence['prepared_sha256'] = self.sha(self.view.read_bytes())
        self.evidence['workbook_xml_after_sha256'] = self.sha(changed)
        with self.assertRaises(ValueError):
            self.verify()

    def test_large_target_body_does_not_exceed_root_budget(self):
        name = 'xl/worksheets/sheet3.xml'
        root = self.parts[name].replace(b'/>', b'>')
        self.parts[name] = root + b' ' * (9 * 1024**2) + b'</worksheet>'
        self.write(self.raw, self.parts)
        self.write(self.view, {**self.parts, 'xl/workbook.xml': self.after})
        self.evidence['source_sha256'] = self.sha(self.raw.read_bytes())
        self.evidence['prepared_sha256'] = self.sha(self.view.read_bytes())
        self.assertEqual(self.verify()['target_count'], 2)

    def test_second_target_foreign_root_or_dtd_is_rejected(self):
        for value in (b'<worksheet xmlns="urn:foreign"/>',
                      b'<!DOCTYPE worksheet><worksheet/>'):
            with self.subTest(value=value):
                parts = {**self.parts, 'xl/worksheets/sheet3.xml': value}
                self.write(self.raw, parts)
                self.write(self.view, {**parts, 'xl/workbook.xml': self.after})
                self.evidence['source_sha256'] = self.sha(self.raw.read_bytes())
                self.evidence['prepared_sha256'] = self.sha(self.view.read_bytes())
                with self.assertRaises(ValueError):
                    self.verify()


if __name__ == '__main__':
    unittest.main()
