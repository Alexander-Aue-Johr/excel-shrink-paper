"""Change only two visibility attributes in synthetic private fixture copies."""
import copy
import hashlib
import json
from pathlib import Path
import time
import zipfile

SOURCE = Path('I:/deltasieve-work/post-icde2027/hidden-reference-fixture-20261212-1357/fixture.json')
ROOT = Path('I:/deltasieve-work/post-icde2027/promoted-hidden-reference-fixture-20261212-1361')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert not ROOT.exists()
    source = json.loads(SOURCE.read_bytes())
    ROOT.mkdir()
    records = []
    for role in ['original', 'candidate']:
        path = Path(source[role])
        assert sha(path) == source[role + '_sha256']
        target = ROOT / (role + '.xlsx')
        with zipfile.ZipFile(path) as incoming, zipfile.ZipFile(target, 'x') as outgoing:
            for entry in incoming.infolist():
                content = incoming.read(entry)
                if entry.filename == 'xl/workbook.xml':
                    assert content.count(b' state="hidden"') == 1
                    assert content.count(b' state="veryHidden"') == 1
                    content = content.replace(b' state="hidden"', b'')
                    content = content.replace(b' state="veryHidden"', b'')
                outgoing.writestr(copy.copy(entry), content)
        with zipfile.ZipFile(path) as left, zipfile.ZipFile(target) as right:
            changed = [name for name in left.namelist() if left.read(name) != right.read(name)]
            assert changed == ['xl/workbook.xml']
            assert left.read('xl/workbook.xml').replace(b' state="hidden"', b'').replace(
                b' state="veryHidden"', b'') == right.read('xl/workbook.xml')
        assert sha(path) == source[role + '_sha256']
        records.append(dict(role=role, source_sha256=source[role + '_sha256'],
                            prepared_sha256=sha(target), changed_parts=changed))
    fixture = dict(
        at=time.time(), status='synthetic_private_visibility_control_prepared',
        original=str(ROOT / 'original.xlsx'), candidate=str(ROOT / 'candidate.xlsx'),
        original_sha256=sha(ROOT / 'original.xlsx'), candidate_sha256=sha(ROOT / 'candidate.xlsx'),
        plan=source['plan'], plan_sha256=source['plan_sha256'],
        source_fixture_sha256=sha(SOURCE), records=records,
        scope='Synthetic visibility-only private copies; all cell/style payloads remain exact. '
              'No source edits, native support claim or real workbook preparation admission. '
              'Does not establish safety for visibility-sensitive formulas, macros or objects.')
    with (ROOT / 'fixture.json').open('x') as stream:
        json.dump(fixture, stream, indent=2)
    print(json.dumps(dict(status=fixture['status'], root=str(ROOT))))


if __name__ == '__main__':
    main()
