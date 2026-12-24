"""Check chartsheet bindings and the narrow ID-independent control vocabulary.

This supplements the existing whole-package ID/Pivot footprint auditor. It does
not establish chart equality, allow macros, or open any relationship target.
"""

import hashlib
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
CONTENT = 'http://schemas.openxmlformats.org/package/2006/content-types'
CONTROL = 'http://schemas.microsoft.com/office/spreadsheetml/2009/9/main'
CHARTSHEET_TYPE = 'application/vnd.openxmlformats-officedocument.spreadsheetml.chartsheet+xml'
BOOLEANS = {'0', '1', 'false', 'true'}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, message):
    if condition is not True:
        raise ValueError(message)


def check_control(root):
    require(root.tag == '{' + CONTROL + '}formControlPr', 'Control root differs')
    kind = root.get('objectType')
    if kind == 'Button':
        require(set(root.attrib) <= {'objectType', 'lockText'}, 'Unknown button property')
    else:
        require(kind in {'Radio', 'CheckBox'}, 'Unknown control type')
        require(set(root.attrib) <= {'objectType', 'checked', 'firstButton', 'lockText', 'noThreeD'},
                'Unknown checkable-control property')
        require('firstButton' not in root.attrib or kind == 'Radio', 'Checkbox has firstButton')
        values = {'Checked', 'Unchecked', 'Mixed'} if kind == 'CheckBox' else {'Checked', 'Unchecked'}
        require(root.get('checked') in values, 'Invalid or missing checked state')
    for key in ['firstButton', 'lockText', 'noThreeD']:
        require(key not in root.attrib or root.get(key) in BOOLEANS, 'Nonboolean control flag')
    require(len(root) == 0 and not (root.text or '').strip(), 'Control has content')
    return kind


def verify_chartsheet_controls(path, expected_sha256):
    require(digest(path) == expected_sha256, 'Source identity differs')
    chartsheets = []
    controls = []
    inspected_bytes = 0
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) <= 4096 and len(names) == len(set(names)), 'Ambiguous package inventory')

        def xml(part):
            nonlocal inspected_bytes
            data = archive.read(part)
            inspected_bytes += len(data)
            require(len(data) <= 128 * 1024**2 and inspected_bytes <= 128 * 1024**2,
                    'XML budget exceeded')
            require(b'<!DOCTYPE' not in data and b'<!ENTITY' not in data, 'DTD not permitted')
            return ET.fromstring(data)

        workbook = xml('xl/workbook.xml')
        relations = xml('xl/_rels/workbook.xml.rels')
        content = xml('[Content_Types].xml')
        require(workbook.tag == '{' + MAIN + '}workbook', 'Workbook root differs')
        require(relations.tag == '{' + PACKAGE_REL + '}Relationships', 'Relationship root differs')
        require(content.tag == '{' + CONTENT + '}Types', 'Content-type root differs')
        relation_ids = [item.get('Id') for item in relations]
        require(None not in relation_ids and len(relation_ids) == len(set(relation_ids)),
                'Ambiguous workbook relationships')
        targets = set()
        for tab in workbook.findall('{' + MAIN + '}sheets/{' + MAIN + '}sheet'):
            matches = [item for item in relations if item.get('Id') == tab.get('{' + REL + '}id')]
            require(len(matches) == 1, 'Unbound tab')
            relationship = matches[0]
            kind = relationship.get('Type')
            require(kind in {REL + '/worksheet', REL + '/chartsheet'}, 'Unsupported tab type')
            folder = 'chartsheets' if kind == REL + '/chartsheet' else 'worksheets'
            target = relationship.get('Target', '')
            require(re.fullmatch(folder + r'/sheet[0-9]+\.xml', target) is not None,
                    'Tab target does not match its relationship type')
            require('TargetMode' not in relationship.attrib and target not in targets,
                    'External or repeated tab target')
            targets.add(target)
            part = 'xl/' + target
            require(part in names, 'Missing tab part')
            if folder != 'chartsheets':
                continue
            overrides = [item for item in content if item.get('PartName') == '/' + part]
            require(len(overrides) == 1 and overrides[0].get('ContentType') == CHARTSHEET_TYPE,
                    'Chartsheet content type differs')
            root = xml(part)
            require(root.tag == '{' + MAIN + '}chartsheet', 'Chartsheet root differs')
            for node in root.iter():
                require(not any(key.rsplit('}', 1)[-1] in {'sheetId', 'localSheetId'} for key in node.attrib),
                        'Unexpected tab-ID reference in chartsheet')
            rel_part = 'xl/chartsheets/_rels/' + target.rsplit('/', 1)[1] + '.rels'
            require(rel_part in names, 'Chartsheet relationships missing')
            chart_relations = xml(rel_part)
            require(chart_relations.tag == '{' + PACKAGE_REL + '}Relationships',
                    'Chartsheet relationship root differs')
            chartsheets.append(dict(part=part, name=tab.get('name'), relationship_id=relationship.get('Id')))
        bound_parts = {'xl/' + target for target in targets}
        require({name for name in names if re.fullmatch(r'xl/chartsheets/sheet[0-9]+\.xml', name)}
                <= bound_parts, 'Unbound chartsheet part')
        for part in names:
            if re.fullmatch(r'xl/ctrlProps/ctrlProp[0-9]+\.xml', part):
                controls.append(dict(part=part, kind=check_control(xml(part))))
    require(chartsheets and any(item['kind'] in {'Radio', 'CheckBox'} for item in controls),
            'No chartsheet/checkable-control case witnessed')
    require(digest(path) == expected_sha256, 'Source changed during inspection')
    return dict(source=str(path), source_sha256=expected_sha256, chartsheets=chartsheets,
                controls=controls, inspected_xml_bytes=inspected_bytes, external_targets_opened=False)
