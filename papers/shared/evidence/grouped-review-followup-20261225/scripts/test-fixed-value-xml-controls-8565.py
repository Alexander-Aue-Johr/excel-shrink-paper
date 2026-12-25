"""Exercise the counterfactual writer's preservation and typing boundaries."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('fixed_xml_controls', WORK / 'freeze-formula-control-values-8554.py')
fixed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixed)
M = fixed.M


class FixedValueControls(unittest.TestCase):
    def test_string_encoding_and_style_preservation(self):
        cell = ET.fromstring(f'<c xmlns="{M[1:-1]}" r="A1" s="17" t="str"><f>CELL("filename")</f><v>old</v></c>')
        text = '  C:/a & b/"quoted"/Ünicode.xlsx  '
        result = fixed.frozen_cell(cell, ('string', text))
        serialized = ET.tostring(result)
        decoded = ET.fromstring(serialized)
        self.assertEqual(decoded.get('s'), '17')
        self.assertEqual(decoded.find(M + 'is/' + M + 't').text, text)
        self.assertIsNone(decoded.find(M + 'f'))
        self.assertEqual(cell.find(M + 'v').text, 'old')

    def test_scalar_types_are_not_coerced_to_strings(self):
        for kind, value in [('n', '0.000000000123'), ('b', '1'), ('e', '#N/A')]:
            cell = ET.fromstring(f'<c xmlns="{M[1:-1]}" r="A1" s="3"><f>RAND()</f><v>0</v></c>')
            result = fixed.frozen_cell(cell, (kind, value))
            self.assertEqual(result.get('t', 'n'), kind)
            self.assertEqual(result.find(M + 'v').text, value)
            self.assertEqual(result.get('s'), '3')

    def test_self_closing_neighbor_and_shared_group_members(self):
        with tempfile.TemporaryDirectory(dir=WORK) as directory:
            source, target = Path(directory) / 'source.xlsx', Path(directory) / 'fixed.xlsx'
            parts = {
                'xl/workbook.xml': f'<workbook xmlns="{M[1:-1]}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="S" sheetId="1" r:id="r1"/></sheets><calcPr calcMode="auto"/></workbook>',
                'xl/_rels/workbook.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
                '[Content_Types].xml': '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
                'xl/worksheets/sheet1.xml': f'<worksheet xmlns="{M[1:-1]}"><cols><col min="1" max="3" width="19"/></cols><sheetData><row r="1" ht="25" customHeight="1"><c r="A1" s="4"/><c r="B1" s="7"><f t="shared" si="0" ref="B1:C1">RAND()</f><v>0.25</v></c><c r="C1" s="8"><f t="shared" si="0"/><v>0.75</v></c></row></sheetData></worksheet>',
                'xl/styles.xml': '<untouched-style-payload/>',
            }
            with zipfile.ZipFile(source, 'w') as archive:
                for name, value in parts.items():
                    archive.writestr(name, value)
            book = fixed.read_book(source)
            fixed.write_control(source, book, target, {('S', 'B1'): ('n', '0.25'), ('S', 'C1'): ('n', '0.75')})
            result = fixed.read_book(target)
            self.assertEqual(result['parts']['xl/styles.xml'], book['parts']['xl/styles.xml'])
            self.assertEqual(ET.tostring(result['cells'][('S', 'A1')]), ET.tostring(book['cells'][('S', 'A1')]))
            for address, style in [('B1', '7'), ('C1', '8')]:
                self.assertIsNone(result['cells'][('S', address)].find(M + 'f'))
                self.assertEqual(result['cells'][('S', address)].get('s'), style)
            worksheet = ET.fromstring(result['parts']['xl/worksheets/sheet1.xml'])
            self.assertEqual(worksheet.find(M + 'sheetData/' + M + 'row').get('ht'), '25')
            self.assertEqual(worksheet.find(M + 'cols/' + M + 'col').get('width'), '19')


if __name__ == '__main__':
    unittest.main(verbosity=2)
