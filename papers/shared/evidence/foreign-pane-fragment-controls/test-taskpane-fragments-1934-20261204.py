"""Exercise ownership and foreign-metadata preservation without launching Excel."""
import hashlib
import json
import subprocess
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = Path(__file__).parent
ROOT = Path('V:/deltasieve-work/post-icde2027/taskpane-fragment-package-tests-1934-20261204')
MODULE = Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust/excel-shrink-cli/office-capture/CaptureTaskpanePackage.psm1')
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOC = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
EXT = 'http://schemas.microsoft.com/office/webextensions/webextension/2010/11'
PANE = 'http://schemas.microsoft.com/office/webextensions/taskpanes/2010/11'
TYPE = 'http://schemas.microsoft.com/office/2011/relationships/'
MANIFEST = 'bf5d4fb8-dbf4-40d0-81ca-2f9e5e9f531a'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payloads(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def write(path, parts):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in parts.items():
            archive.writestr(name, value)


def invoke(path, remove=False, expected=0, manifest=MANIFEST):
    operation = (f"Remove-OwnedCaptureTaskpane '{path}' '{path}' '{manifest}'" if remove else
                 f"Add-OwnedCaptureTaskpane '{path}' '{manifest}' '1.0.0.0'")
    result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command',
                             f"$ErrorActionPreference='Stop'; Import-Module '{MODULE}'; {operation}"],
                            capture_output=True, timeout=30)
    if expected == 0:
        assert result.returncode == 0, result.stderr.decode(errors='replace')
    else:
        assert result.returncode != 0, 'Expected fail-closed rejection'


def fixture(foreign=False):
    root = f'<Relationships xmlns="{REL}">'
    if foreign:
        root += f'<Relationship Id="rId1" Type="{TYPE}webextensiontaskpanes" Target="/xl/webextensions/taskpanes.xml"/>'
    parts = {
        '_rels/.rels': root + '</Relationships>',
        '[Content_Types].xml': '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>',
        'xl/workbook.xml': '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>',
    }
    if foreign:
        parts.update({
            'xl/webextensions/taskpanes.xml': f'<taskpanes xmlns="{PANE}"><taskpane dockstate="left" width="777"><webextensionref xmlns:r="{DOC}" r:id="rId1"/></taskpane></taskpanes>',
            'xl/webextensions/_rels/taskpanes.xml.rels': f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Type="{TYPE}webextension" Target="webextension1.xml"/></Relationships>',
            'xl/webextensions/webextension1.xml': f'<webextension xmlns="{EXT}" id="foreign-instance"><reference id="foreign-addin"/><properties><property name="map" value="original-map"/></properties></webextension>',
        })
    return parts


def main():
    assert not ROOT.exists()
    ROOT.mkdir()
    outcomes = []
    for foreign in (False, True):
        path = ROOT / ('foreign.xlsx' if foreign else 'ordinary.xlsx')
        write(path, fixture(foreign))
        original = payloads(path)
        invoke(path)
        injected = payloads(path)
        owned = next(n for n in injected if n.startswith('xl/webextensions/capture-'))
        # Simulate Excel assigning a different part name and relationship ID.
        renamed = 'xl/webextensions/webextension99.xml'
        injected[renamed] = injected.pop(owned)
        relpart = 'xl/webextensions/_rels/taskpanes.xml.rels'
        injected[relpart] = injected[relpart].replace(owned.encode(), renamed.encode())
        relation_tree = ET.fromstring(injected[relpart])
        relation = next(n for n in relation_tree if n.attrib['Target'].endswith('webextension99.xml'))
        old_id = relation.attrib['Id']
        relation.attrib['Id'] = 'rIdRenumbered'
        injected[relpart] = ET.tostring(relation_tree)
        injected['xl/webextensions/taskpanes.xml'] = injected['xl/webextensions/taskpanes.xml'].replace(old_id.encode(), b'rIdRenumbered')
        if foreign:
            injected['xl/webextensions/webextension1.xml'] = injected['xl/webextensions/webextension1.xml'].replace(b'original-map', b'updated-by-native-save')
        write(path, injected)
        invoke(path, remove=True)
        cleaned = payloads(path)
        assert cleaned['xl/workbook.xml'] == original['xl/workbook.xml']
        assert renamed not in cleaned
        if foreign:
            assert cleaned['xl/webextensions/webextension1.xml'] == injected['xl/webextensions/webextension1.xml']
            panes = ET.fromstring(cleaned['xl/webextensions/taskpanes.xml'])
            assert len(panes) == 1 and panes[0].attrib['width'] == '777'
            relations = ET.fromstring(cleaned[relpart])
            assert len(relations) == 1 and relations[0].attrib['Target'] == 'webextension1.xml'
        else:
            assert not any(n.startswith('xl/webextensions/') for n in cleaned)
        outcomes.append(dict(test='foreign-renumbered-save' if foreign else 'ordinary-renumbered-save', passed=True))

    for name, mutation in (
        ('dangling', lambda p: p.update({'xl/webextensions/_rels/taskpanes.xml.rels': f'<Relationships xmlns="{REL}"/>'})),
        ('dtd', lambda p: p.update({'_rels/.rels': '<!DOCTYPE x [<!ENTITY a "x">]><Relationships/>'})),
    ):
        path = ROOT / f'{name}.xlsx'
        parts = fixture(True)
        mutation(parts)
        write(path, parts)
        before = sha(path)
        invoke(path, expected=1)
        assert sha(path) == before
        assert not Path(str(path) + '.taskpane-owner.json').exists()
        outcomes.append(dict(test=name + '-rejected-before-mutation', passed=True))

    path = ROOT / 'unowned.xlsx'
    write(path, fixture())
    invoke(path)
    before = sha(path)
    invoke(path, remove=True, expected=1, manifest='different-manifest')
    assert sha(path) == before
    outcomes.append(dict(test='wrong-owner-rejected-without-mutation', passed=True))
    relation_part = 'xl/drawings/_rels/drawing1.xml.rels'
    for foreign in (False, True):
        path = ROOT / ('fragment-foreign.xlsx' if foreign else 'fragment-ordinary.xlsx')
        parts = fixture(foreign)
        parts['xl/drawings/drawing1.xml'] = '<drawing/>'
        parts[relation_part] = f'<Relationships xmlns="{REL}"><Relationship Id="link" Type="{DOC}/hyperlink" Target="#anchor"/></Relationships>'
        write(path, parts)
        before = payloads(path)
        invoke(path)
        invoke(path, remove=True)
        after = payloads(path)
        for part in ('xl/drawings/drawing1.xml', relation_part):
            assert after[part] == before[part]
        if foreign:
            assert after['xl/webextensions/webextension1.xml'] == before['xl/webextensions/webextension1.xml']
        outcomes.append(dict(test='foreign-fragment-preserved' if foreign else 'same-part-fragment-preserved', passed=True))

    for label in ('owned-fragment', 'remote-fragment', 'strict-pane-fragment', 'query-target'):
        path = ROOT / (label + '.xlsx')
        write(path, fixture())
        invoke(path)
        parts = payloads(path)
        owned = next(name for name in parts if name.startswith('xl/webextensions/capture-'))
        if label == 'strict-pane-fragment':
            part = 'xl/webextensions/_rels/taskpanes.xml.rels'
            tree = ET.fromstring(parts[part])
            relation = next(iter(tree))
            relation.set('Target', relation.get('Target') + '#anchor')
            parts[part] = ET.tostring(tree)
        else:
            target = '/' + owned + '#anchor' if label == 'owned-fragment' else ('http://outside.invalid/drawing.xml#anchor' if label == 'remote-fragment' else 'drawing.xml?query=1')
            parts[relation_part] = f'<Relationships xmlns="{REL}"><Relationship Id="link" Type="{DOC}/hyperlink" Target="{target}"/></Relationships>'.encode()
        write(path, parts)
        before = sha(path)
        invoke(path, remove=True, expected=1)
        assert sha(path) == before
        outcomes.append(dict(test=label + '-rejected-without-mutation', passed=True))

    proof = dict(at=time.time(), module=str(MODULE), module_sha256=sha(MODULE), outcomes=outcomes,
                 scope='Package fixtures only; no Excel opening, native coexistence, or runtime admission.')
    (BASE / 'taskpane-fragment-package-tests-1934-20261204.json').write_text(json.dumps(proof, indent=2))
    print(json.dumps(proof))


if __name__ == '__main__':
    main()
