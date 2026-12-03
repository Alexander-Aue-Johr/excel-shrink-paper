"""Verify portable native lifecycle evidence with Python and Pillow."""
import gzip
import hashlib
import json
from pathlib import Path, PureWindowsPath

from PIL import Image

ROOT = Path(__file__).resolve().parent


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_files():
    manifest = read('manifest.json')
    for relative, expected in manifest['files'].items():
        path = (ROOT / relative).resolve()
        assert path.is_relative_to(ROOT)
        assert path.stat().st_size == expected['bytes']
        assert digest(path) == expected['sha256'], relative
    return manifest


def verify_production_receipts():
    reuse = read('proofs/native94-profile-reuse-proof-1171-20261203.json')
    expected = {item['receipt_sha256']: item for item in reuse['executions']}
    observed = set()
    with gzip.open(ROOT / 'native-execution-receipts.jsonl.gz', 'rt', encoding='utf-8') as stream:
        for line in stream:
            item = json.loads(line)
            raw = item['receipt_utf8'].encode('utf-8')
            identity = hashlib.sha256(raw).hexdigest()
            assert identity == item['receipt_sha256'] and identity in expected
            receipt = json.loads(raw)
            for phase in ('native', 'retention'):
                assert receipt[phase]['returncode'] == 0
                assert receipt[phase]['job_counters']['active_processes'] == 0
            assert set(receipt['binary_hashes'].values()) == {reuse['binary_sha256']}
            assert (receipt['corpus'], receipt['name']) == (expected[identity]['corpus'], expected[identity]['name'])
            observed.add(identity)
    assert observed == set(expected) and len(observed) == 597
    assert len({(item['corpus'], item['name']) for item in expected.values()}) == 597
    for package, identities in reuse['packages'].items():
        summary_path = ROOT / f'production/{package}-summary.json'
        launcher_path = ROOT / f'production/run-{package}.py'
        summary = json.loads(summary_path.read_bytes())
        assert digest(summary_path) == identities['summary_sha256']
        assert digest(launcher_path) == identities['launcher_sha256'] == summary['launcher_template_sha256']
        assert summary['profile_slot_limit'] == 4


def verify_sequence_and_pixels():
    sequence = read('proofs/native94-fault-sequence-proof-1164-20261203.json')
    prefix_path = ROOT / 'proofs/native94-abort-timeout-recovery-proof-1159-20261203.json'
    assert digest(prefix_path) == sequence['prefix_proof_sha256']
    prefix = json.loads(prefix_path.read_bytes())
    assert digest(ROOT / 'source/test-native94-abort-timeout-recovery-1159-20261203.py') == prefix['harness_sha256']
    attempts = sequence['attempts'] + sequence['additional_attempts']
    assert len(attempts) == 8
    assert [item['returncode'] for item in attempts] == [124, 0, 1, 0, 1, 0, 0, 0]
    assert all(item['job_counters']['active_processes'] == 0 for item in attempts)
    reports = {}
    for attempt in attempts:
        if attempt['returncode'] != 0:
            continue
        path = ROOT / f"native/{attempt['label']}/report.json"
        assert digest(path) == attempt['report_sha256']
        reports[attempt['label']] = json.loads(path.read_bytes())
    b = reports['different-workbook']
    assert {sheet['name'] for sheet in b['workbook_inventory']['sheets']} == {'Sheet1'}
    assert not any(comparison['findings'] for comparison in b['comparisons'])
    telemetry = read('native/different-workbook/telemetry.json')
    for lane in telemetry['lanes']:
        assert not lane['recent_captures'] and lane['captures_done'] == 0
        assert lane['current_sheet'] in (None, 'Sheet1')
        if lane['id'] in ('CP', 'CPR'):
            assert lane['lifecycle'] == 'unavailable' and lane['pid'] is None
            assert lane['captures_total'] is None
        else:
            assert lane['captures_total'] == 0 and lane['lifecycle'] == 'closed'
    source_pairs = read('proofs/native94-independent-recovery-pixels-1173-20261203.json')['pairs']
    pairs = read('pixel-pairs.json')
    assert len(pairs) == len(source_pairs) == 24
    for source, pair in zip(source_pairs, pairs):
        assert {k: v for k, v in source.items() if k not in ('left', 'right')} == {
            k: v for k, v in pair.items() if k not in ('left', 'right')
        }
        findings = [item for comparison in reports[pair['attempt']]['comparisons'] for item in comparison['findings']]
        matched = [item for item in findings if item['sheet'] == pair['sheet']
                   and item.get('range', item['cell']) == pair['region']]
        assert len(matched) == 1
        assert PureWindowsPath(matched[0]['left_png']) == PureWindowsPath(source['left'])
        assert PureWindowsPath(matched[0]['right_png']) == PureWindowsPath(source['right'])
        paths = [ROOT / pair[key] for key in ('left', 'right')]
        assert digest(paths[0]) == pair['left_sha256'] and digest(paths[1]) == pair['right_sha256']
        with Image.open(paths[0]) as left, Image.open(paths[1]) as right:
            a, b = left.convert('RGBA'), right.convert('RGBA')
            assert list(a.size) == pair['dimensions'] == list(b.size)
            assert a.tobytes() == b.tobytes()


def main():
    manifest = verify_files()
    verify_production_receipts()
    verify_sequence_and_pixels()
    print(json.dumps(dict(status='portable_lifecycle_evidence_verified',
                          files=len(manifest['files']), native_attempts=8,
                          independently_equal_image_pairs=24, closed_production_books=597)))


if __name__ == '__main__':
    main()
