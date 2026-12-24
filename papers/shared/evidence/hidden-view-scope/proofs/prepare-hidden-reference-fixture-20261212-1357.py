"""Create closed three-view fixtures; only hidden-view title text differs."""
import hashlib
import json
from pathlib import Path
import time
import zipfile

ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-reference-fixture-20261212-1357')
NAMESPACE = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def worksheet(title):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="{NAMESPACE}">
  <dimension ref="A1:D5"/>
  <sheetViews><sheetView workbookViewId="0"/></sheetViews>
  <sheetFormatPr defaultRowHeight="20"/>
  <cols><col min="1" max="4" width="16" customWidth="1"/></cols>
  <sheetData>
    <row r="1" ht="25" customHeight="1"><c r="A1" s="1" t="inlineStr"><is><t>{title}</t></is></c></row>
    <row r="2"><c r="A2" s="2"><v>123.45</v></c></row>
    <row r="3"><c r="B3" s="1" t="inlineStr"><is><t>CELL MARKER</t></is></c></row>
  </sheetData>
  <mergeCells count="1"><mergeCell ref="A1:D1"/></mergeCells>
</worksheet>'''.encode()


def main():
    assert not ROOT.exists()
    ROOT.mkdir()
    parts = {
        '[Content_Types].xml': '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>''' + ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in [1, 2, 3]) + '</Types>',
        '_rels/.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': f'''<workbook xmlns="{NAMESPACE}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><bookViews><workbookView activeTab="0"/></bookViews><sheets><sheet name="Visible" sheetId="1" r:id="rId1"/><sheet name="Hidden" sheetId="2" state="hidden" r:id="rId2"/><sheet name="VeryHidden" sheetId="3" state="veryHidden" r:id="rId3"/></sheets><calcPr calcMode="auto"/></workbook>''',
        'xl/_rels/workbook.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in [1, 2, 3]) + '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>',
        'xl/styles.xml': f'''<styleSheet xmlns="{NAMESPACE}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FF17365D"/><sz val="14"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFBFE4D3"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="2" fontId="0" fillId="2" borderId="0" xfId="0" applyFill="1" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>''',
    }
    for role in ['original', 'candidate']:
        with zipfile.ZipFile(ROOT / (role + '.xlsx'), 'x', zipfile.ZIP_DEFLATED) as package:
            for name, value in parts.items():
                package.writestr(name, value.encode())
            for index in [1, 2, 3]:
                title = 'CHANGED 987.65' if role == 'candidate' and index > 1 else 'REFERENCE 123.45'
                package.writestr(f'xl/worksheets/sheet{index}.xml', worksheet(title))
    with zipfile.ZipFile(ROOT / 'original.xlsx') as left, zipfile.ZipFile(ROOT / 'candidate.xlsx') as right:
        changed = [name for name in left.namelist() if left.read(name) != right.read(name)]
        assert changed == ['xl/worksheets/sheet2.xml', 'xl/worksheets/sheet3.xml']
        for name in changed:
            assert left.read(name).replace(b'REFERENCE 123.45', b'CHANGED 987.65') == right.read(name)
    plan = [dict(sheet=name, range='A1:D5') for name in ['Visible', 'Hidden', 'VeryHidden']]
    with (ROOT / 'plan.json').open('x') as stream:
        json.dump(plan, stream)
    proof = dict(at=time.time(), status='closed_three_view_positive_fixture_prepared',
                 original=str(ROOT / 'original.xlsx'), candidate=str(ROOT / 'candidate.xlsx'),
                 original_sha256=sha(ROOT / 'original.xlsx'), candidate_sha256=sha(ROOT / 'candidate.xlsx'),
                 plan=str(ROOT / 'plan.json'), plan_sha256=sha(ROOT / 'plan.json'),
                 changed_parts=changed,
                 scope='Synthetic fixture only; no macros, formulas, objects or external relationships. '
                       'Visible baseline unchanged; Hidden and VeryHidden titles deliberately changed. '
                       'No native support or corpus coverage inferred before exports and image inspection.')
    with (ROOT / 'fixture.json').open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps(dict(status=proof['status'], root=str(ROOT))))


if __name__ == '__main__':
    main()
