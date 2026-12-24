"""Audit the exact payload footprint of every owned private-ID copy."""
import collections
import hashlib
import io
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path('I:/deltasieve-work/post-icde2027/id-private-provenance-20261211-573')
OUT = Path(__file__).parent / 'id-private-package-audit-20261211-575.json'
MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def namespace_declarations(data):
    return [value for event, value in ET.iterparse(io.BytesIO(data), events=['start-ns'])]


def audit(row):
    source = Path(row['source'])
    target = Path(row['private_copy'])
    assert target.resolve().parent == (ROOT / 'copies').resolve()
    assert digest(source) == row['source_sha256']
    preparation = row['preparation']
    if preparation['Status'] != 'normalized_private_sheet_ids':
        assert digest(target) == row['source_sha256']
        return dict(source_sha256=row['source_sha256'], private_sha256=digest(target),
                    status=preparation['Status'], reason=preparation['Reason'],
                    source_unchanged=True, no_edit_verified=True, preparation=preparation)
    assert preparation['SourceSha256'] == row['source_sha256']
    assert digest(target) == preparation['PreparedSha256']
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(target) as after:
        removed = set(before.namelist()) - set(after.namelist())
        expected_removed = {'xl/calcChain.xml'} if preparation['CalcChainRemoved'] else set()
        assert removed == expected_removed and not set(after.namelist()) - set(before.namelist())
        changed = [name for name in after.namelist() if before.read(name) != after.read(name)]
        assert set(changed) == set(preparation['ChangedParts'])
        assert len(before.infolist()) == preparation['PackageParts']
        assert sum(info.file_size for info in before.infolist()) == preparation['PackageUncompressedBytes']
        xml = [info for info in before.infolist() if info.filename.endswith(('.xml', '.rels', '.vml'))]
        assert len(xml) == preparation['InspectedXmlParts']
        assert sum(info.file_size for info in xml) == preparation['InspectedXmlBytes']
        raw_workbook = before.read('xl/workbook.xml')
        assert hashlib.sha256(raw_workbook).hexdigest() == preparation['WorkbookXmlSha256']
        for name in changed:
            raw, prepared = before.read(name), after.read(name)
            assert namespace_declarations(raw) == namespace_declarations(prepared)
            left, right = ET.fromstring(raw), ET.fromstring(prepared)
            if name == 'xl/workbook.xml':
                tabs = left.findall('{'+MAIN+'}sheets/{'+MAIN+'}sheet')
                expected = []
                for index, tab in enumerate(tabs, 1):
                    expected.append(dict(Name=tab.attrib['name'], RelationshipId=tab.attrib['{'+REL+'}id'],
                                         OriginalId=int(tab.attrib['sheetId']), ReplacementId=index))
                    tab.attrib['sheetId'] = str(index)
                assert expected == preparation['Sheets']
            else:
                matches = [child for child in left if (
                    name == 'xl/_rels/workbook.xml.rels' and child.get('Type') == REL+'/calcChain') or (
                    name == '[Content_Types].xml' and child.get('PartName') == '/xl/calcChain.xml')]
                assert len(matches) == 1
                left.remove(matches[0])
            assert ET.tostring(left) == ET.tostring(right), name
        scopes = 0
        external_indices = 0
        for info in xml:
            tree = ET.fromstring(before.read(info.filename))
            for node in tree.iter():
                scopes += 'localSheetId' in node.attrib
                if info.filename.startswith('xl/externalLinks/') and node.tag == '{'+MAIN+'}sheetData':
                    external_indices += 'sheetId' in node.attrib
        assert scopes == preparation['LocalScopeIndices']
        assert external_indices == preparation['ExternalCacheIndices']
        return dict(source_sha256=row['source_sha256'], private_sha256=digest(target),
                    status=preparation['Status'], source_unchanged=True,
                    changed_parts=changed, removed_parts=sorted(removed),
                    namespace_declarations_preserved=True,
                    unchanged_payload_parts=len(after.infolist())-len(changed),
                    preparation=preparation)


def main():
    assert not OUT.exists()
    source = ROOT / 'preparations.json'
    rows = json.loads(source.read_bytes())
    results = [audit(row) for row in rows]
    proof = dict(at=time.time(), status='all_private_package_footprints_verified',
                 source=str(source), source_sha256=digest(source), records=results,
                 counts=dict(collections.Counter(r['status'] for r in results)),
                 scope='Independent ZIP payload/XML/namespace audit; not native validation or corpus credit.')
    with OUT.open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps(dict(records=len(results), counts=proof['counts'], proof=str(OUT))), flush=True)


if __name__ == '__main__':
    main()
