"""Create a finite native paint control with real worksheet-property payload bytes."""
import gzip
import hashlib
import json
import posixpath
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(r'J:\deltasieve-work\post-icde2027\paper-aligned')
WORK = Path(r'G:\deltasieve-work\post-icde2027')
NAME = 'custom-property-background-v65-finite-paint-native-r2-20261201'
INPUTS = WORK / (NAME + '-inputs')
INPUTS.mkdir()
SHEET = 'Lfd.Nr. 2010-2015_3'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


source_proof = json.loads((BASE / 'custom-property-background-v65-native-20261201-input-proof.json').read_text())
source = Path(source_proof['rows'][0]['original'])
assert digest(source) == source_proof['rows'][0]['original_sha256']
with zipfile.ZipFile(source) as archive:
    relationships = ET.fromstring(archive.read('xl/worksheets/_rels/sheet29.xml.rels'))
    target = next(item.attrib['Target'] for item in relationships if item.attrib['Type'].endswith('/customProperty'))
    source_property = posixpath.normpath(posixpath.join('xl/worksheets', target))
    payload = archive.read(source_property)

parts = {
    '[Content_Types].xml': '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/customProperty1.bin" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.customProperty"/>
</Types>''',
    '_rels/.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="workbook" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>''',
    'xl/workbook.xml': f'''<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{SHEET}" sheetId="1" r:id="sheet"/></sheets><calcPr calcMode="manual"/></workbook>''',
    'xl/_rels/workbook.xml.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="sheet" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="styles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''',
    'xl/worksheets/sheet1.xml': '''<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><dimension ref="A1:B9"/><sheetViews><sheetView workbookViewId="0" showGridLines="0"/></sheetViews><sheetFormatPr defaultRowHeight="15"/><cols><col min="1" max="16384" width="10" style="1"/></cols><sheetData><row r="1"><c r="A1" s="1" t="inlineStr"><is><t>Closed custom-property background control</t></is></c></row><row r="9"><c r="A9" s="1"><v>2010</v></c></row></sheetData><customProperties><customPr name="GUID" r:id="property"/></customProperties></worksheet>''',
    'xl/worksheets/_rels/sheet1.xml.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="property" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/customProperty" Target="../customProperty1.bin"/></Relationships>''',
    'xl/customProperty1.bin': payload,
}


def write_fixture(path, color):
    styles = f'''<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="{color}"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="0" fillId="2" borderId="0" xfId="0" applyFill="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, value in {**parts, 'xl/styles.xml': styles}.items():
            archive.writestr(name, value)


original, negative = INPUTS / 'original.xlsx', INPUTS / 'red-background.xlsx'
write_fixture(original, 'FFFFFFFF')
write_fixture(negative, 'FFFF0000')
row = {
    'queue_index': 993005, 'corpus': 'synthetic', 'name': 'finite-custom-property-red-background.xlsx',
    'original': str(original), 'sheetshrink': str(negative),
    'original_sha256': digest(original), 'sheetshrink_sha256': digest(negative),
    'diagnostic_scope': 'Synthetic closed custom-property schema, real opaque property payload, deliberate solid white-to-red inherited fill. No producer output or corpus coverage.',
}
queue = BASE / (NAME + '-queue.jsonl.gz')
assert not queue.exists()
with gzip.open(queue, 'wt') as stream:
    stream.write(json.dumps(row) + '\n')
manifest_path = BASE / 'runtime-custom-property-background-v65-20261201.json'
manifest = json.loads(manifest_path.read_text())
summary = json.loads((BASE / 'custom-property-background-v65-native-20261201-summary.json').read_text())
summary.update(total=1, queue_sha256=digest(queue), shared_profile_pool=str(WORK / 'custom-property-background-v65-finite-paint-native-20261201-profiles'),
               profile_slot_limit=2, worker_count=1, corpora={'synthetic': 1},
               runtime_manifest_sha256=digest(manifest_path), runtime_binary_sha256=manifest['binary_sha256'],
               scope='Isolated finite paint negative; one small worksheet; two private profile slots; not production admission.')
(BASE / (NAME + '-summary.json')).write_text(json.dumps(summary, indent=2))
script = (BASE / 'run-custom-property-background-v65-native-20261201.py').read_text()
script = script.replace('custom-property-background-v65-native-20261201', NAME)
script = script.replace("'-OperationTimeoutSeconds', '600'", "'-OperationTimeoutSeconds', '180'")
script = script.replace("'-CaptureIdleTimeoutSeconds', '600'", "'-CaptureIdleTimeoutSeconds', '180'")
(BASE / ('run-' + NAME + '.py')).write_text(script)
(BASE / (NAME + '-fixture-proof.json')).write_text(json.dumps({
    'row': row, 'property_source': source_property,
    'property_sha256': hashlib.sha256(payload).hexdigest(),
    'only_intended_visual_change': 'solid inherited fill white to red; custom metadata and all other ZIP part payloads equal',
}, indent=2))
print(json.dumps({'script': str(BASE / ('run-' + NAME + '.py')), 'queue': str(queue)}))
