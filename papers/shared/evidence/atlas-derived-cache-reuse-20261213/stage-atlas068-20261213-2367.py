"""Stage a new Atlas with sealed payloads and proven byte-stable inherited caches."""
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

import psutil

BASE = Path(__file__).parent
OLD = Path('V:/deltasieve-work/atlas-v2-current-20261213-067')
ROOT = Path('V:/deltasieve-work/atlas-v2-current-20261213-068')
PLAN = Path('I:/deltasieve-work/post-icde2027/atlas068-storage-plan-20261213-2366')
DELTA = Path('I:/deltasieve-work/post-icde2027/atlas068-delta-qualification-20261213-2362/proof.json')
MATRIX = Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261213-r194.jsonl.gz')
STATE = BASE / 'atlas068-stage-20261213-2367-state.json'
ARCHIVES = Path('I:/deltasieve-work/post-icde2027/atlas068-stage-20261213-2367/shared-archives.json')
RUN_ID = 'current-full-corpus-local-20261213-068'
SUCCESS = {
    'native_current_workflow_completed_no_differences',
    'native_current_workflow_completed_with_findings',
    'producer_payload_reused_native_no_differences',
    'producer_payload_reused_native_with_findings',
}


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def reserve():
    for drive, gib in [('C', 8), ('D', 4), ('E', 4), ('F', 4), ('G', 8), ('I', 4), ('J', 4), ('V', 4), ('R', 4)]:
        if shutil.disk_usage(drive + ':/').free < gib * 2**30 + (64 * 2**20 if drive == 'V' else 0):
            raise RuntimeError('Atlas staging reserve reached on ' + drive)


def publish(**fields):
    pending = STATE.with_suffix('.next')
    value = {'at': time.time()}
    value.update(fields)
    pending.write_text(json.dumps(value), encoding='utf-8')
    pending.replace(STATE)


def write_json(name, value):
    target = ROOT / name
    assert target.resolve().is_relative_to(ROOT.resolve()) and not target.exists()
    target.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def main():
    assert not ROOT.exists() and not STATE.exists() and not ARCHIVES.parent.exists()
    psutil.Process().ionice(psutil.IOPRIO_VERYLOW)
    plan_path = PLAN / 'proof.json'
    plan = json.loads(plan_path.read_bytes())
    delta = json.loads(DELTA.read_bytes())
    assert plan['status'] == 'immutable_old_evidence_and_cache_inventory_closed'
    assert delta['status'] == '3_current_workflow_bundles_requalified'
    assert digest(MATRIX) == delta['matrix_sha256']
    matrix_proof = json.loads(MATRIX.with_name(MATRIX.name.replace('.jsonl.gz', '-proof.json')).read_bytes())
    assert matrix_proof['output_sha256'] == delta['matrix_sha256']
    assert digest(plan['manifest']) == plan['manifest_sha256']
    assert all(digest(OLD / name) == identity for name, identity in plan['old_metadata_seal'].items())
    assert OLD.resolve().drive == ROOT.resolve().drive == 'V:'
    reserve()
    # The measured plan includes old cache hardlink metadata, exact predicted
    # hardlink-limit copy data, independent uncompressed root metadata and margin.
    # The proven existing cache path keeps all prior observation-source contexts.
    assert plan['budget_fits'] is True
    assert delta['additional_local_bytes'] <= plan['additional_delta_bytes']
    budget = plan['total_budget_bytes']
    assert shutil.disk_usage('V:/').free - budget >= 4 * 2**30
    ARCHIVES.parent.mkdir()
    ROOT.mkdir()
    # Clear compression inheritance on this still-empty new directory only.
    # No recursive compression command ever touches inherited evidence links.
    import subprocess
    assert not list(ROOT.iterdir())
    subprocess.run(['C:/Windows/System32/compact.exe', '/U', '/I', '/Q', str(ROOT)], check=True)
    assert not (ROOT.stat().st_file_attributes & 0x800)
    write_json('.incomplete', {'phase': 'staging', 'run_id': RUN_ID, 'matrix_sha256': delta['matrix_sha256']})
    copied = linked = verified = 0
    identities = {}
    evidence_proof = ARCHIVES.parent / 'retained-files.jsonl.gz'

    def retain(source, relative, identity, stream, kind="immutable_retained"):
        nonlocal copied, linked, verified
        reserve()
        source = Path(source)
        target = ROOT / relative
        assert target.resolve().is_relative_to(ROOT.resolve())
        assert source.is_file() and not source.is_symlink() and not source.is_junction()
        assert not target.exists()
        stat = source.stat()
        key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
        if key not in identities:
            identities[key] = digest(source)
        assert identities[key] == identity
        target.parent.mkdir(parents=True, exist_ok=True)
        used_link = False
        if source.resolve().drive == ROOT.resolve().drive:
            assert source.resolve().is_relative_to(OLD.resolve())
            try:
                os.link(source, target)
                used_link = True
            except OSError as error:
                if getattr(error, 'winerror', None) != 1142:
                    raise
                shutil.copy2(source, target)
        else:
            shutil.copy2(source, target)
        if used_link:
            assert os.path.samefile(source, target)
            linked += 1
        else:
            assert digest(target) == identity
            copied += 1
        verified += 1
        stream.write(json.dumps(dict(source=str(source), relative=relative, sha256=identity, hardlinked=used_link, kind=kind)) + '\n')
        if verified % 250 == 0:
            publish(status='staging_immutable_payloads', verified_files=verified, linked=linked, copied=copied)

    with gzip.open(evidence_proof, 'xt', encoding='utf-8') as retained:
        with gzip.open(plan['manifest'], 'rt', encoding='utf-8') as entries:
            for line in entries:
                item = json.loads(line)
                retain(OLD / item['relative'], item['relative'], item['sha256'], retained, item['kind'])
        # The sealed067manifest also includes reusable pair HTML/detail caches.
        for item in delta['records']:
            source = Path(item['source_package'])
            bundle = json.loads((source / 'bundle.json').read_bytes())
            assert digest(source / 'bundle.json') == item['bundle_sha256']
            for name in item['local_files']:
                if name == 'report.json':
                    identity = item['report_sha256']
                elif name == 'bundle.json':
                    identity = item['bundle_sha256']
                else:
                    identity = {**bundle['images'], **bundle.get('artifacts', {})}[name]['sha256']
                retain(source / name, 'pairs/' + item['pair_id'] + '/' + name, identity, retained)
            # The normal-route fixture generated these exact three new pages
            # from the same immutable reports with the same frozen viewer.
            page = Path('I:/deltasieve-work/post-icde2027/atlas068-label-route-controls-20261213-2363/pairs') / item['pair_id'] / 'index.html'
            assert digest(page.parent / 'report.json') == item['report_sha256']
            retain(page, 'pairs/' + item['pair_id'] + '/index.html', digest(page), retained, 'new_pair_html')
    run = json.loads((OLD / 'run.json').read_bytes())
    # Preserve the actual source run/signature of every inherited observation.
    # Existing merge traversal then keeps old detail files byte-identical while
    # the new global snapshot and its three unwrapped observations get a new ID.
    original_run_sha256 = digest(OLD / 'run.json')
    inherited_source = {
        'source_run_sha256': original_run_sha256,
        'run_id': run['run_id'],
        'config': run.get('config'),
        'validation_signature': json.loads(json.dumps(run['validation_signature'])),
        'previous_merge': run.get('merge'),
    }
    for pair in run['pairs']:
        pair['merge_source'] = {
            'source_run_sha256': original_run_sha256,
            'previous': pair.get('merge_source'),
        }
    run['merge'] = {'sources': [inherited_source]}
    cohort = json.loads((OLD / 'cohort.json').read_bytes())
    labels = json.loads((OLD / 'atlas-labels.json').read_bytes())
    reductions = json.loads((OLD / 'atlas-reductions.json').read_bytes())
    reviews = json.loads((OLD / 'atlas-reviews.json').read_bytes())
    provenance = json.loads((OLD / 'source-provenance.json').read_bytes())
    old_reviews = json.loads(json.dumps(reviews))
    by_key = {(entry['corpus'], entry['name']): entry for entry in cohort['workbooks']}
    additions = collections.defaultdict(list)
    for item in delta['records']:
        additions[(item['corpus'], item['name'])].append(item)
    statuses = collections.Counter()
    updated = 0
    with gzip.open(MATRIX, 'rt', encoding='utf-8') as incoming:
        for line in incoming:
            row = json.loads(line)
            key = row['corpus'], row['name']
            entry = by_key[key]
            statuses[row['sheetshrink_validation_status']] += 1
            assert row['original_sha256'] == entry['original_sha256']
            if key not in additions:
                assert entry['coverage_status'] == row['sheetshrink_validation_status']
                continue
            assert row['sheetshrink_validation_status'] in SUCCESS
            entry['coverage_status'] = row['sheetshrink_validation_status']
            entry['validation_exception'] = None
            updated += 1
    assert updated == 3 and len(by_key) == 40600
    assert dict(statuses) == matrix_proof['counts_after']
    old_archive_path = Path('I:/deltasieve-work/post-icde2027/atlas067-stage-20261213-2276/shared-archives.json')
    archives = json.loads(old_archive_path.read_bytes())
    for item in delta['records']:
        report = json.loads((ROOT / 'pairs' / item['pair_id'] / 'report.json').read_bytes())
        run['pairs'].append({
            'id': item['pair_id'],
            'name': item['name'],
            'status': report['status'],
            'errors': [],
            'error': None,
            'completion_qualification': {
                'receipt': item['receipt'],
                'receipt_sha256': item['receipt_sha256'],
                'report_sha256': item['report_sha256'],
                'scope': 'Closed native and retention execution; scientific limitations remain.',
            },
            'report': 'pairs/' + item['pair_id'] + '/report.json',
            'different_regions': report['portable_report']['different_regions'],
            'coverage_status': by_key[(item['corpus'], item['name'])]['coverage_status'],
        })
        labels[item['pair_id']] = {
            'corpus': item['corpus'],
            'variant': 'SheetShrink',
            'variant_group': 'current-full-corpus-local-20261201',
        }
        provenance_fields = [
            'pair_id', 'corpus', 'name', 'report', 'report_sha256', 'source_package',
            'original_sha256', 'observed_candidate_sha256', 'effective_candidate_sha256',
        ]
        provenance['observations'].append({key: item[key] for key in provenance_fields})
        bundle = json.loads((Path(item['source_package']) / 'bundle.json').read_bytes())
        for name in item['shared_archives']:
            artifact = bundle['artifacts'][name]
            archives['archives']['pairs/' + item['pair_id'] + '/' + name] = {
                'source_package': item['source_package'],
                'relative': name,
                'sha256': artifact['sha256'],
                'bytes': artifact['bytes'],
            }
    assert len(run['pairs']) == len(provenance['observations']) == 27087
    assert len({pair['id'] for pair in run['pairs']}) == 27087
    run.update(run_id=RUN_ID, status='incomplete_validation_snapshot')
    run['validation_signature']['coverage_matrix_sha256'] = delta['matrix_sha256']
    run['summary'].update(
        total=40600, retained_observations=27087,
        coverage_status_counts=dict(statuses), completion_metadata={'qualified': 27087},
    )
    run['selection']['scope_note'] = (
        'Complete 40600-input cohort, 39945/40106 supported observed, 161 pending. '
        'Workbook observation is not complete hidden-view pixel coverage. Shared XML '
        'archives and inherited immutable payloads require preserved local sources. '
        'No researcher review or completed corpus inferred.'
    )
    reviews['run_id'] = RUN_ID
    assert reviews['workbooks'] == old_reviews['workbooks']
    provenance['coverage_matrix_sha256'] = delta['matrix_sha256']
    archives['run_id'] = RUN_ID
    documents = [
        ('run.json', run), ('cohort.json', cohort), ('atlas-labels.json', labels),
        ('atlas-reductions.json', reductions), ('atlas-reviews.json', reviews),
        ('source-provenance.json', provenance),
    ]
    for name, value in documents:
        write_json(name, value)
    shutil.copy2(MATRIX, ROOT / 'coverage-matrix.jsonl.gz')
    assert digest(ROOT / 'coverage-matrix.jsonl.gz') == delta['matrix_sha256']
    for source in OLD.glob('atlas-reviews-history-*.json'):
        shutil.copy2(source, ROOT / source.name)
        assert digest(ROOT / source.name) == digest(source)
    ARCHIVES.write_text(json.dumps(archives), encoding='utf-8')
    from shared_xml_archives import SharedXmlArchives
    SharedXmlArchives(ARCHIVES, digest(ARCHIVES))
    write_json('shared-evidence-presentation.json', {
        'schema': 2,
        'self_contained_portable_export': False,
        'archive_count': len(archives['archives']),
        'archive_manifest_sha256': digest(ARCHIVES),
        'note': (
            'Images/reports/bundles/thumbnails are immutable hash-verified same-volume '
            'hardlinks where possible. Writable metadata and derived outputs are '
            'independent. Shared XML archives are allowlisted and verified on access. '
            'Do not edit inherited evidence.'
        ),
    })
    write_json('immutable-evidence-link-provenance.json', {
        'schema': 1,
        'old_root': str(OLD),
        'old_metadata_seal': plan['old_metadata_seal'],
        'pilot_sha256': plan['pilot_sha256'],
        'cache_control_sha256': plan['cache_control_sha256'],
        'retained_files_manifest': str(evidence_proof),
        'retained_files_manifest_sha256': digest(evidence_proof),
        'linked_files': linked,
        'copied_files': copied,
        'scope': (
            'Closed evidence and proven byte-stable old HTML/detail caches are shared. '
            'Root metadata and changed derived outputs are independent; full post-derivation hash validation '
            'is mandatory. Not OS-enforced write protection.'
        ),
    })
    assert all(digest(OLD / name) == identity for name, identity in plan['old_metadata_seal'].items())
    reserve()
    (ROOT / '.incomplete').rename(ROOT / '.atlas-build-pending')
    proof = {
        'at': time.time(),
        'status': 'staged_pending_derivation_and_full_post_hash_audit',
        'root': str(ROOT),
        'stager_source_sha256': digest(Path(__file__)),
        'matrix_sha256': delta['matrix_sha256'],
        'storage_plan_sha256': digest(plan_path),
        'delta_sha256': digest(DELTA),
        'pairs': 27087,
        'books': 40600,
        'immutable_files': verified,
        'hardlinked': linked,
        'copied': copied,
        'stage_budget_bytes': budget,
        'old_reviews_unchanged': True,
        'shared_archives_sha256': digest(ARCHIVES),
        'retained_files_manifest_sha256': digest(evidence_proof),
        'browser_click_verified': False,
        'scope': (
            'New local incomplete Atlas snapshot reflecting the independently qualified three-workbook coverage increase. No further scientific verdict, '
            'researcher review, publication or Origin change.'
        ),
    }
    (BASE / 'atlas068-staged-20261213-2367.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    publish(**proof)
    print(json.dumps(proof))


if __name__ == '__main__':
    main()
