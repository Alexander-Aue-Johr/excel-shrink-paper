"""Derive Atlas068 with preserved old source contexts and unchanged inherited caches."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import time

BASE = Path(__file__).parent
ROOT = Path('V:/deltasieve-work/atlas-v2-current-20261213-068')
JOB = Path('I:/deltasieve-work/post-icde2027/atlas068-derivation-job-20261213-2368')
STAGED = BASE / 'atlas068-staged-20261213-2367.json'
OUTPUT = BASE / 'atlas068-derived-20261213-2368.json'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require_closed(path):
    receipt = json.loads(Path(path).read_bytes())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0


def main():
    assert not OUTPUT.exists() and not JOB.exists()
    defaults_path = BASE / 'atlas068-preserved-source-cache-controls-20261213-2364.json'
    defaults = json.loads(defaults_path.read_bytes())
    assert defaults['status'] == 'ordinary_atlas_reuses_pages_and_details_with_original_source_provenance'
    require_closed(Path('I:/deltasieve-work/post-icde2027/typed-id-source-packages-20261213-2350/atlas068-preserved-source-cache.receipt.json'))
    stage = json.loads(STAGED.read_bytes())
    assert stage['status'] == 'staged_pending_derivation_and_full_post_hash_audit'
    assert Path(stage['root']).resolve() == ROOT.resolve()
    assert (ROOT / '.atlas-build-pending').is_file()
    stage_receipt = Path('I:/deltasieve-work/post-icde2027/atlas068-staging-job-20261213-2367/atlas068-stage.receipt.json')
    require_closed(stage_receipt)
    closure = json.loads((ROOT / 'immutable-evidence-link-provenance.json').read_bytes())
    assert digest(closure['retained_files_manifest']) == stage['retained_files_manifest_sha256']
    old_root = Path(closure['old_root'])
    assert all(digest(old_root / name) == identity for name, identity in closure['old_metadata_seal'].items())
    reviews = json.loads((ROOT / 'atlas-reviews.json').read_bytes())
    previous_reviews = json.loads((old_root / 'atlas-reviews.json').read_bytes())
    assert reviews['workbooks'] == previous_reviews['workbooks']
    assert reviews['run_id'] == 'current-full-corpus-local-20261213-068'
    assert digest(ROOT / 'coverage-matrix.jsonl.gz') == stage['matrix_sha256']
    runtime_path = BASE / 'formula-dependency-atlas-build-proof-1490-20261204.json'
    runtime = json.loads(runtime_path.read_bytes())
    assert runtime['purpose'] == 'offline_atlas_formula_dependency_suspicion_only'
    binary = Path(runtime['binary'])
    assert digest(binary) == runtime['binary_sha256']
    assert all(digest(binary.parent / name) == identity for name, identity in runtime['files'].items())
    ui_path = BASE / 'atlas053-ui-bindings-4430-20261208.json'
    template_path = BASE / 'atlas043-ui-bindings-2203-20261204.json'
    ui = json.loads(ui_path.read_bytes())
    template = json.loads(template_path.read_bytes())
    assert ui['purpose'] == 'local_ui_patch_only_not_derivation_template'
    ui_root = Path(ui['source_root'])
    template_root = Path(template['source_root'])
    assert digest(ui_root / 'index.html') == ui['index_sha256']
    assert digest(template_root / 'index.html') == template['index_sha256']
    assert all(digest(ui_root / 'atlas-assets' / name) == identity for name, identity in ui['assets'].items())
    # Existing details and pair pages have preserved source contexts and were
    # already staged. Only the small delta, overview and catalogue may grow.
    assert shutil.disk_usage('V:/').free - 128 * 2**20 >= 4 * 2**30
    cache_before_path = JOB / 'reused-cache-before.jsonl.gz'
    specification = importlib.util.spec_from_file_location('bounded', BASE / 'bounded-file-experiment-1315-20261203.py')
    bounded = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(bounded)
    bounded.ROOT = JOB
    bounded.native.RESERVES = [
        (drive, 8 if drive in ['C', 'G'] else 4)
        for drive in ['C', 'G', 'I', 'E', 'F', 'D', 'J', 'V', 'R']
    ]
    bounded.native.RESERVES = [(drive, 4.0625 if drive == 'V' else minimum) for drive, minimum in bounded.native.RESERVES]
    JOB.mkdir()
    (JOB / 'temp').mkdir()
    cache_before = {}
    with gzip.open(closure['retained_files_manifest'], 'rt', encoding='utf-8') as incoming, gzip.open(cache_before_path, 'xt', encoding='utf-8') as outgoing:
        for line in incoming:
            item = json.loads(line)
            if item.get('kind') not in {'reusable_pair_html', 'reusable_observation_detail', 'viewer_asset'}:
                continue
            path = ROOT / item['relative']
            info = path.stat()
            stamp = {'inode': info.st_ino, 'mtime_ns': info.st_mtime_ns, 'size': info.st_size}
            cache_before[item['relative']] = stamp
            outgoing.write(json.dumps({'relative': item['relative'], **stamp}) + '\n')
    assert len(cache_before) == 54171
    bounded.run([str(binary), 'atlas', str(ROOT), '--cohort', str(ROOT / 'cohort.json')], 'derive-atlas', timeout_seconds=10800)
    receipt_path = JOB / 'derive-atlas.receipt.json'
    require_closed(receipt_path)
    for relative, expected in cache_before.items():
        info = (ROOT / relative).stat()
        assert {'inode': info.st_ino, 'mtime_ns': info.st_mtime_ns, 'size': info.st_size} == expected, relative
    with gzip.open(ROOT / 'atlas-data/catalog.json.gz', 'rt', encoding='utf-8') as stream:
        catalog = json.load(stream)
    assert len(catalog['books']) == 40600
    assert {item['id'] for item in catalog['variants']} == {'d7fd8ce0f219248fa1cbc276c0ff5f2ed0f74465b8401ed5e4d8cb488516ab61'}
    run = json.loads((ROOT / 'run.json').read_bytes())
    assert len(run['pairs']) == stage['pairs'] == 27087
    for relative, identity in ui['assets'].items():
        shutil.copy2(ui_root / 'atlas-assets' / relative, ROOT / 'atlas-assets' / relative)
        assert digest(ROOT / 'atlas-assets' / relative) == identity
    html = (template_root / 'index.html').read_text(encoding='utf-8')
    pattern = r'<span id="publication-status"[^>]*>.*?</span>'
    assert len(re.findall(pattern, html)) == 1
    replacement = (
        '<span id="publication-status" title="39,945 of 40,106 supported workbooks '
        'observed; 161 pending. Prior review annotations retained; new findings unreviewed. Workbook '
        'observation is not full hidden-worksheet pixel coverage. Shared XML evidence '
        'requires the local archive server; immutable payloads must not be edited.">'
        'Local snapshot R194; hidden-view scope remains open; shared XML archive</span>'
        '<br><a href="supplementary-reviews/index.html">Earlier diagnostic findings (2)</a>'
    )
    (ROOT / 'index.html').write_text(re.sub(pattern, replacement, html, count=1), encoding='utf-8')
    assert json.loads((ROOT / 'atlas-reviews.json').read_bytes()) == reviews
    assert all(digest(old_root / name) == identity for name, identity in closure['old_metadata_seal'].items())
    (ROOT / '.atlas-build-pending').rename(ROOT / '.atlas-post-hash-audit-pending')
    result = {
        'at': time.time(),
        'status': 'derived_pending_full_payload_link_archive_and_browser_audits',
        'root': str(ROOT),
        'deriver_source_sha256': digest(Path(__file__)),
        'cache_route_control_sha256': digest(defaults_path),
        'reused_cache_files_untouched': len(cache_before),
        'cache_before_manifest': str(cache_before_path),
        'cache_before_manifest_sha256': digest(cache_before_path),
        'stage_proof_sha256': digest(STAGED),
        'stage_receipt_sha256': digest(stage_receipt),
        'derivation_receipt_sha256': digest(receipt_path),
        'runtime_manifest_sha256': digest(runtime_path),
        'ui_bindings_sha256': digest(ui_path),
        'template_bindings_sha256': digest(template_path),
        'index_sha256': digest(ROOT / 'index.html'),
        'catalog_sha256': digest(ROOT / 'atlas-data/catalog.json.gz'),
        'reviews_sha256': digest(ROOT / 'atlas-reviews.json'),
        'books': 40600,
        'observations': 27087,
        'old_reviews_unchanged': True,
        'browser_click_verified': False,
        'scope': (
            'Independent local R194 presentation. Full immutable payload post-hash '
            'audit and link/shared-archive checks remain mandatory before serving. '
            'No completed corpus, researcher review, publication or Origin change.'
        ),
    }
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
