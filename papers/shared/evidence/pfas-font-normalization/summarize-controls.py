"""Bind font-normalization measurements to completed native control receipts."""
import argparse
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BASE = Path('G:/deltasieve-work/post-icde2027')
MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
AC = '{http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac}'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('batch', choices=['pfas-font-normalization-controls-20261201',
                                         'pfas-single-font-cell-controls-20261201'])
    args = parser.parse_args()
    root = BASE / args.batch
    receipt = json.loads((root / 'receipt.json').read_text())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    measurements = []
    for index, control in enumerate(receipt['controls']):
        stage = root / 'rebuild' / f'input-{index:06d}'
        prepared = json.loads((stage / 'prepared.json').read_text())
        assert prepared['name'] == control['name']
        assert prepared['source_sha256'] == control['sha256']
        assert prepared['full_rebuild'] is True
        assert prepared['producer_sha256'] == 'cfcf804719c3c9944ba5e05d5920c8f581c16b9a363526621e96600520bb7213'
        output = stage / 'converted.xlsx'
        assert digest(output) == prepared['baseline']['sha256']
        with zipfile.ZipFile(output) as archive:
            styles = archive.read('xl/styles.xml')
            tree = ET.fromstring(styles)
            fonts = tree.find(MAIN + 'fonts')
            samples = []
            for name in archive.namelist():
                if not re.fullmatch(r'xl/worksheets/sheet[0-9]+\.xml', name):
                    continue
                with archive.open(name) as stream:
                    prefix = stream.read(65536)
                row = re.search(rb'<row\b[^>]*>', prefix)
                samples.append({'part':name, 'first_row_xml':row.group().decode() if row else None,
                                'first_row_has_dyDescent':bool(row and b'x14ac:dyDescent=' in row.group())})
        measurements.append({'control':control['name'], 'source_sha256':control['sha256'],
                             'output_sha256':prepared['baseline']['sha256'],
                             'styles_sha256':hashlib.sha256(styles).hexdigest(),
                             'font_count':len(fonts), 'knownFonts':fonts.get(AC + 'knownFonts'),
                             'cell_format_count':len(tree.find(MAIN + 'cellXfs')),
                             'worksheet_first_row_samples':samples})
    result = {'created':time.time(), 'receipt_sha256':digest(root / 'receipt.json'),
              'measurements':measurements,
              'scope':'Native metadata causal controls. No visual-equality or researcher-review claim.'}
    (root / 'measurements.json').write_text(json.dumps(result, indent=2))
    print(json.dumps([{key:value for key,value in item.items() if key != 'worksheet_first_row_samples'}
                      for item in measurements], indent=2))


if __name__ == '__main__':
    main()
