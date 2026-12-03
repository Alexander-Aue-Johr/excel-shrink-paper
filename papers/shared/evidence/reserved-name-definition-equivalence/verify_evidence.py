"""Verify the complete portable producer-guard evidence; no native claims."""
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    manifest = json.loads((ROOT / 'manifest.json').read_bytes())
    for relative, identity in manifest['files'].items():
        path = (ROOT / relative).resolve()
        assert path.is_relative_to(ROOT)
        assert path.stat().st_size == identity['bytes']
        assert digest(path) == identity['sha256'], relative
    proof = json.loads((ROOT / 'proofs/reserved-name-actual-producer-proof-760-20261203.json').read_bytes())
    for result in proof['results']:
        folder = ROOT / 'cases' / str(result['case'])
        roles = ['original', 'prior', 'guarded']
        expected = [result['input_sha256'], result['prior_candidate_sha256'], result['candidate_sha256']]
        for role, identity in zip(roles, expected):
            assert digest(folder / (role + '.xlsx')) == identity
        with zipfile.ZipFile(folder / 'original.xlsx') as original, zipfile.ZipFile(folder / 'prior.xlsx') as prior, zipfile.ZipFile(folder / 'guarded.xlsx') as guarded:
            assert set(prior.namelist()) == set(guarded.namelist())
            changed = [name for name in prior.namelist() if prior.read(name) != guarded.read(name)]
            assert changed == result['changed_zip_payloads']
            workbooks = [archive.read('xl/workbook.xml') for archive in [original, prior, guarded]]
            assert [hashlib.sha256(data).hexdigest() for data in workbooks] == result['workbook_xml_sha256']
            namespace = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            names = [ET.fromstring(data).findall('s:definedNames/s:definedName', namespace) for data in workbooks]
            assert [len(records) for records in names] == result['defined_name_counts']
            if result['case'] == 19782:
                assert changed == ['xl/workbook.xml']
                assert workbooks[0] == workbooks[2]
                assert [len(records) for records in names] == [17, 10, 17]
            else:
                assert result['case'] == 20066 and changed == []
                assert [len(records) for records in names] == [647, 646, 646]
    for phase in ['compile', 'focused', 'core']:
        receipt = json.loads((ROOT / 'tests' / (phase + '.receipt.json')).read_bytes())
        assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    assert '6 passed; 0 failed; 0 ignored' in (ROOT / 'tests/focused.log').read_text(encoding='utf-8')
    assert '332 passed; 0 failed; 1 ignored' in (ROOT / 'tests/core.log').read_text(encoding='utf-8')
    tests = json.loads((ROOT / 'proofs/reserved-name-definition-guard-test-proof-756-20261203.json').read_bytes())
    assert digest(ROOT / 'source/workbook-after.rs') == tests['source_sha256']
    print(json.dumps({'artifacts_verified': len(manifest['files']), 'actual_triples_verified': 2, 'native_visual_comparison_claimed': False}))


if __name__ == '__main__':
    main()
