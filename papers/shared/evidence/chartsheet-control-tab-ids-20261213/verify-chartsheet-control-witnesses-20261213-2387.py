"""Exercise the independent checker against real sources and targeted mutations."""

import copy
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

from chartsheet_control_source_evidence_v1 import (
    CONTROL, PACKAGE_REL, REL, check_control, digest, verify_chartsheet_controls,
)

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/chartsheet-control-witnesses-20261213-2387')
INPUTS = Path('I:/deltasieve-work/post-icde2027/chartsheet-checkable-id-candidate-20261213-2377/inputs.json')


def mutated_package(source, destination, part, change):
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(destination, 'w') as after:
        for info in before.infolist():
            data = before.read(info.filename)
            if info.filename == part:
                root = ET.fromstring(data)
                change(root)
                data = ET.tostring(root, encoding='utf-8', xml_declaration=True)
            after.writestr(copy.copy(info), data)


def replace_tab_relationship(root, **attributes):
    relationship = next(item for item in root if item.get('Id') == 'rId4')
    relationship.attrib.update(attributes)


def remove_content_type(root):
    item = next(item for item in root if item.get('PartName') == '/xl/chartsheets/sheet1.xml')
    root.remove(item)


def main():
    ROOT.mkdir()
    inputs = json.loads(INPUTS.read_bytes())
    witnesses = [verify_chartsheet_controls(row['source'], row['source_sha256']) for row in inputs]
    assert all(len(row['chartsheets']) == 6 and len(row['controls']) == 3 for row in witnesses)
    source = inputs[0]['source']
    control = 'xl/ctrlProps/ctrlProp1.xml'
    mutations = [
        ('missing-checked', control, lambda root: root.attrib.pop('checked')),
        ('unknown-binding', control, lambda root: root.set('fmlaLink', 'NYMEX!A1')),
        ('checkbox-first-button', control, lambda root: root.set('firstButton', '1')),
        ('radio-mixed', control, lambda root: root.attrib.update(objectType='Radio', checked='Mixed')),
        ('invalid-flag', control, lambda root: root.set('lockText', 'yes')),
        ('unknown-control', control, lambda root: root.set('objectType', 'Spin')),
        ('foreign-attribute', control, lambda root: root.set('{urn:unknown}sheetId', '4')),
        ('nested-content', control, lambda root: ET.SubElement(root, '{' + CONTROL + '}child')),
        ('text-content', control, lambda root: setattr(root, 'text', 'unexpected')),
        ('missing-chart-content-type', '[Content_Types].xml', remove_content_type),
        ('wrong-chart-root', 'xl/chartsheets/sheet1.xml', lambda root: setattr(root, 'tag', '{urn:wrong}worksheet')),
        ('chart-id-reference', 'xl/chartsheets/sheet1.xml', lambda root: root.set('sheetId', '4')),
        ('wrong-rels-root', 'xl/chartsheets/_rels/sheet1.xml.rels', lambda root: setattr(root, 'tag', '{urn:wrong}Relationships')),
        ('macro-tab', 'xl/_rels/workbook.xml.rels', lambda root: replace_tab_relationship(root, Type=REL + '/xlMacrosheet')),
        ('wrong-tab-directory', 'xl/_rels/workbook.xml.rels', lambda root: replace_tab_relationship(root, Target='worksheets/sheet1.xml')),
        ('external-tab', 'xl/_rels/workbook.xml.rels', lambda root: replace_tab_relationship(root, TargetMode='External')),
    ]
    rejected = []
    for label, part, change in mutations:
        destination = ROOT / (label + '.xlsx')
        mutated_package(source, destination, part, change)
        identity = digest(destination)
        try:
            verify_chartsheet_controls(destination, identity)
        except ValueError as error:
            rejected.append(dict(label=label, path=str(destination), sha256=identity, reason=str(error)))
        else:
            raise AssertionError('Mutation accepted: ' + label)
        assert digest(destination) == identity
    # Exercise other legal enum/Boolean spellings independently of real inputs.
    positives = []
    for kind, checked in [('CheckBox', 'Mixed'), ('Radio', 'Unchecked')]:
        root = ET.Element('{' + CONTROL + '}formControlPr', objectType=kind, checked=checked,
                          lockText='false', noThreeD='true')
        assert check_control(root) == kind
        positives.append(dict(kind=kind, checked=checked))
    assert all(digest(row['source']) == row['source_sha256'] for row in inputs)
    paths = [Path(__file__), INPUTS, BASE / 'chartsheet_control_source_evidence_v1.py']
    proof = dict(at=time.time(), witnesses=witnesses, rejected=rejected, positive_controls=positives,
                 bindings={str(path): digest(path) for path in paths}, coverage_credit=False,
                 scope='Typed chartsheet/control reference closure supplements existing full package/source gates. No chart-equality or researcher-review claim.')
    with (BASE / 'chartsheet-control-source-witnesses-20261213-2387.json').open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, indent=2)
    print('Two source witnesses and sixteen rejected mutations; no coverage credit.')


if __name__ == '__main__':
    main()
