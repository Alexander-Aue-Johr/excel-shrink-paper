"""Verify foreign package metadata while retaining native pixel findings."""
import hashlib
import json
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BASE = Path(__file__).parent
PACKAGE = 'production-v106-worker1-batch0002-next4-20261204'
PARTS = {'xl/webextensions/webextension1.xml', 'xl/webextensions/taskpanes.xml', 'xl/webextensions/_rels/taskpanes.xml.rels'}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def foreign_metadata(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), 'Duplicate ZIP members'
        assert archive.testzip() is None
        selected = {name: archive.read(name) for name in names if 'webextension' in name.lower()}
        assert set(selected) == PARTS, 'Unexpected foreign or instrumentation parts'
        assert ET.fromstring(selected['xl/webextensions/webextension1.xml']).get('id')
        selected['_rels/.rels'] = archive.read('_rels/.rels')
        selected['[Content_Types].xml'] = archive.read('[Content_Types].xml')
        canonical = {}
        for name, data in selected.items():
            tree = ET.fromstring(data)
            canonical[name] = ET.canonicalize(data.decode('utf-8'), rewrite_prefixes=True, strip_text=False)
    return canonical, {name: hashlib.sha256(data).hexdigest() for name, data in selected.items()}


def compare_packages(before, saved):
    source, source_hashes = foreign_metadata(before)
    current, current_hashes = foreign_metadata(saved)
    equality = {name: current[name] == source[name] for name in source}
    assert all(equality.values()), ('Foreign metadata changed', equality)
    return dict(before_sha256=digest(before), saved_sha256=digest(saved), semantic_equality=equality, source_part_sha256=source_hashes, saved_part_sha256=current_hashes)


def qualify(root):
    receipt_path = root / 'receipt.json'
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['status'] in ('completed_no_differences', 'completed_with_findings')
    for phase in ('native', 'retention'):
        assert receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0
    manifest = json.loads((BASE / 'color-scale-extent-build-proof-1804-20261204.json').read_bytes())
    assert set(receipt['binary_hashes'].values()) == {manifest['binary_sha256']}
    assert manifest['binary_sha256'] == 'b7cf80b15cda9c2393fcc3b0610b9129cc582199e65733c115caa91e321a37bf'
    raw = root / 'comparison'
    for role, name in [('original', 'original.before-save.xlsx'), ('sheetshrink', 'default.before-save.xlsx')]:
        assert digest(receipt[role]) == digest(raw / name) == receipt[role + '_sha256']
    bundle_root = root / 'retained'
    bundle = json.loads((bundle_root / 'bundle.json').read_bytes())
    report = json.loads((bundle_root / 'report.json').read_bytes())
    assert report['capture_policy'] == 'targeted-content-grid-v70'
    assert report['execution_strategy'] == 'paired-inplace-rebuild-v1'
    assert report['workbook_inventory']['complete'] is True
    for name, expected in {'report.json': bundle['report'], **bundle['images'], **bundle.get('artifacts', {})}.items():
        path = bundle_root / name
        assert path.resolve().is_relative_to(bundle_root.resolve())
        assert path.stat().st_size == expected['bytes'] and digest(path) == expected['sha256']
    comparisons = []
    for saved, before in [('original.xlsx', 'original.before-save.xlsx'), ('OR-rebuilt.xlsx', 'original.before-save.xlsx'), ('default.xlsx', 'default.before-save.xlsx'), ('SDR-rebuilt.xlsx', 'default.before-save.xlsx')]:
        comparisons.append(dict(saved=saved, before=before, **compare_packages(raw / before, raw / saved)))
    return dict(receipt=str(receipt_path), receipt_sha256=digest(receipt_path), raw_status=receipt['status'], raw_differences=receipt['differences'], bundle_sha256=digest(bundle_root / 'bundle.json'), saved_states=comparisons, researcher_reviewed=False)


def main():
    output = BASE / 'policy70-taskpane-native-package-qualification-1856-20261204.json'
    assert not output.exists()
    summary = json.loads((BASE / (PACKAGE + '-summary.json')).read_bytes())
    root = Path(summary['physical_work_root'])
    receipts = sorted(root.glob('case-*/receipt.json'))
    assert len(receipts) == summary['total'] == 4
    records = [qualify(path.parent) for path in receipts]
    proof = dict(at=time.time(), status='four_current_input_foreign_taskpane_native_packages_verified', records=records,
        scope='Four exact pairs and sixteen saved states, closed jobs and retained bundles. Existing native findings remain findings. Package preservation alone does not establish foreign WebView loading, registry/profile coexistence, recovery, production admission, corpus coverage or researcher review.')
    output.write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(dict(status=proof['status'], cases=len(records))))


if __name__ == '__main__':
    main()
