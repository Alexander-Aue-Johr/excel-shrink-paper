"""Prepare small native controls with the real NFRL stylesheet and an explicit red-fill negative."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')
ROOT = WORK / 'empty-fill-v60-native-fixture-inputs-20261201'
assert not ROOT.exists()
ROOT.mkdir()
diagnostic = WORK / 'case7238-redundant-fill-fixture-20261201'
with zipfile.ZipFile(diagnostic / 'before.xlsx') as package:
    original_styles = package.read('xl/styles.xml')
with zipfile.ZipFile(diagnostic / 'private-normalized.xlsx') as package:
    normalized_styles = package.read('xl/styles.xml')

fill_table = re.search(rb'<fills\b[^>]*>.*?</fills>', normalized_styles, re.DOTALL)
fills = list(re.finditer(rb'<fill\b[^>]*>.*?</fill>', fill_table[0], re.DOTALL))
second = fills[1]
red_fill = b'<fill><patternFill patternType="solid"><fgColor rgb="FFFF0000"/><bgColor indexed="64"/></patternFill></fill>'
red_table = fill_table[0][:second.start()] + red_fill + fill_table[0][second.end():]
negative_styles = normalized_styles[:fill_table.start()] + red_table + normalized_styles[fill_table.end():]
cell_table = re.search(rb'<cellXfs\b[^>]*>.*?</cellXfs>', negative_styles, re.DOTALL)
entries = list(re.finditer(rb'<xf\b[^>]*>', cell_table[0]))
entry = entries[37]
assert b'fillId="0"' in entry[0] and b'applyFill=' not in entry[0]
changed_entry = entry[0].replace(b'fillId="0"', b'fillId="1" applyFill="1"', 1)
changed_table = cell_table[0][:entry.start()] + changed_entry + cell_table[0][entry.end():]
negative_styles = negative_styles[:cell_table.start()] + changed_table + negative_styles[cell_table.end():]

namespace = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
relationships = 'http://schemas.openxmlformats.org/package/2006/relationships'
office_relationships = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
source_receipt = json.loads((WORK / 'production-v58-worker5-batch0005-next200-20261201/case-007238/receipt.json').read_text())
with zipfile.ZipFile(source_receipt['original']) as package:
    theme = package.read('xl/theme/theme1.xml')
common = {
    '[Content_Types].xml': b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/></Types>',
    '_rels/.rels': f'<Relationships xmlns="{relationships}"><Relationship Id="rId1" Type="{office_relationships}officeDocument" Target="xl/workbook.xml"/></Relationships>'.encode(),
    'xl/workbook.xml': f'<workbook xmlns="{namespace}" xmlns:r="{office_relationships[:-1]}"><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>'.encode(),
    'xl/_rels/workbook.xml.rels': f'<Relationships xmlns="{relationships}"><Relationship Id="rId1" Type="{office_relationships}worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{office_relationships}styles" Target="styles.xml"/><Relationship Id="rId3" Type="{office_relationships}theme" Target="theme/theme1.xml"/></Relationships>'.encode(),
    'xl/theme/theme1.xml': theme,
    'xl/worksheets/sheet1.xml': f'<worksheet xmlns="{namespace}"><sheetFormatPr defaultRowHeight="18"/><cols><col min="1" max="4" width="18" customWidth="1"/></cols><sheetData><row r="1"><c r="A1" s="37"><v>0.123</v></c></row><row r="2"><c r="A2" s="37" t="inlineStr"><is><t>Fill control</t></is></c></row><row r="3"><c r="A3" s="37"><v>4000</v></c></row></sheetData></worksheet>'.encode(),
}
records = []
for name, styles in [('original', original_styles), ('normalized', normalized_styles), ('paint-negative', negative_styles)]:
    path = ROOT / (name + '.xlsx')
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as package:
        for part, payload in {**common, 'xl/styles.xml': styles}.items():
            package.writestr(part, payload)
    records.append({'name': name, 'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
(ROOT / 'reference-plan.json').write_text(json.dumps([{'sheet': 'Data', 'range': 'A1:D6'}]))
(ROOT / 'inputs.json').write_text(json.dumps({'fixtures': records, 'scope': 'Real styles in a small synthetic workbook; independent native plan and a deliberately red painted-cell negative. No production inputs changed.'}, indent=2))
print(str(ROOT), flush=True)
