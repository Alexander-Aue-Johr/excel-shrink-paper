"""Counterexamples for byte-exact payload reuse with distinct ZIP containers."""
import json
from pathlib import Path
import tempfile
import time
import warnings
import zipfile

from exact_zip_payload_source_binding_v1 import verify_payload_binding
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent


def write(path, members, compression):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', UserWarning)
        with zipfile.ZipFile(path, 'w', compression=compression) as package:
            for name, value in members:
                package.writestr(name, value)


def main():
    with tempfile.TemporaryDirectory(dir='I:/deltasieve-work/post-icde2027') as temp:
        original, candidate = Path(temp) / 'old.zip', Path(temp) / 'current.zip'
        members = [('xl/workbook.xml', b'<workbook/>'), ('xl/worksheets/sheet1.xml', b'<worksheet/>')]
        write(original, members, zipfile.ZIP_STORED)
        write(candidate, members, zipfile.ZIP_DEFLATED)
        original_sha = digest(original)
        assert original_sha != digest(candidate)
        positive = verify_payload_binding(original, original_sha, candidate, digest(candidate))
        rejected = []
        for label, changed in [
            ('changed_payload', [members[0], ('xl/worksheets/sheet1.xml', b'<worksheet>changed</worksheet>')]),
            ('missing_member', members[:1]),
            ('additional_member', members + [('extra', b'new')]),
            ('duplicate_member', members + [members[1]]),
        ]:
            write(candidate, changed, zipfile.ZIP_DEFLATED)
            try:
                verify_payload_binding(original, original_sha, candidate, digest(candidate))
            except ValueError:
                rejected.append(label)
            else:
                raise AssertionError('Accepted changed source payload: ' + label)
        write(candidate, members, zipfile.ZIP_DEFLATED)
        try:
            verify_payload_binding(original, '0' * 64, candidate, digest(candidate))
        except ValueError:
            rejected.append('forged_source_hash')
        else:
            raise AssertionError('Accepted forged source identity')
    proof = dict(at=time.time(), positive=positive, rejected=rejected,
                 helper_sha256=digest(BASE / 'exact_zip_payload_source_binding_v1.py'),
                 scope='Payload-binding controls only, no native or corpus credit.')
    (BASE / 'exact-payload-source-controls-20261213-2500.json').write_text(
        json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'distinct_container_equal_payload_accepted': True, 'forgeries_rejected': len(rejected)}))


if __name__ == '__main__':
    main()
