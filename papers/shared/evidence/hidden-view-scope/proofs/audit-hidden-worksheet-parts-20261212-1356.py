"""Read declared hidden worksheet parts; do not infer native pixel equality."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import time
import zipfile
import xml.etree.ElementTree as ET

BASE = Path(__file__).parent
CENSUS = BASE / 'hidden-worksheet-scope-census-20261212-1355.json'
OUTPUT = BASE / 'hidden-worksheet-part-audit-20261212-1356.json'


def main():
    assert not OUTPUT.exists()
    census = json.loads(CENSUS.read_bytes())
    wanted = [item for item in census['worksheets']
              if item['worksheet'].get('kind') == 'worksheet'
              and item['worksheet']['validation_status'] == 'qualified_native_workflow_no_pixel_observation']
    keys = {(item['corpus'], item['name']) for item in wanted}
    books = {}
    with gzip.open(census['matrix'], 'rt', encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if (row['corpus'], row['name']) in keys:
                books[(row['corpus'], row['name'])] = row
    assert len(books) == len(keys)
    records = []
    total_bytes = 0
    for item in wanted:
        row = books[(item['corpus'], item['name'])]
        sheet = item['worksheet']
        part = sheet['part']
        sides = {}
        for side in ['original', 'sheetshrink']:
            with zipfile.ZipFile(row[side]) as package:
                info = package.getinfo(part)
                if info.file_size > 8 * 1024**2:
                    sides[side] = dict(status='part_exceeds_read_budget', bytes=info.file_size)
                    continue
                total_bytes += info.file_size
                assert total_bytes <= 256 * 1024**2
                content = package.read(info)
            assert b'<!DOCTYPE' not in content and b'<!ENTITY' not in content
            root = ET.fromstring(content)
            namespace = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            cells = list(root.findall('.//s:sheetData/s:row/s:c', namespace))
            populated = [cell for cell in cells if any(
                cell.find('s:' + name, namespace) is not None for name in ['f', 'v', 'is'])]
            sides[side] = dict(status='part_read_only_inspected', bytes=len(content),
                               sha256=hashlib.sha256(content).hexdigest(),
                               root_tag=root.tag, cells=len(cells),
                               value_or_formula_nodes=len(populated),
                               formula_nodes=len(root.findall('.//s:f', namespace)))
        identical = (sides['original'].get('sha256') is not None and
                     sides['original'].get('sha256') == sides['sheetshrink'].get('sha256'))
        records.append(dict(corpus=item['corpus'], name=item['name'], sheet=sheet['name'],
                            state=sheet['state'], part=part, sides=sides,
                            direct_part_payload_identical=identical,
                            original_sha256=row['original_sha256'],
                            candidate_sha256=row['sheetshrink_sha256']))
    result = dict(at=time.time(), status='bounded_hidden_direct_part_inventory_not_a_capture_waiver',
                  census_sha256=hashlib.sha256(CENSUS.read_bytes()).hexdigest(),
                  matrix_sha256=census['matrix_sha256'], books=len(books), records=records,
                  direct_part_payload_identical=sum(item['direct_part_payload_identical'] for item in records),
                  total_part_bytes=total_bytes,
                  scope='Direct ZIP-part metadata only; no formula execution or input changes. '
                        'Does not verify all source-file hashes, indirect styles/dependencies, '
                        'native view support or rendered equality. No coverage credit or human clearance.')
    with OUTPUT.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False)
    print(json.dumps({key: result[key] for key in ['status', 'books', 'direct_part_payload_identical', 'total_part_bytes']}))


if __name__ == '__main__':
    main()
