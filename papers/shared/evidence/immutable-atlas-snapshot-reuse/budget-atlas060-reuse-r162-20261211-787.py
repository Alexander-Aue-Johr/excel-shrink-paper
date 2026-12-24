"""Budget a confined presentation copy with explicitly separate immutable XML archives."""

import collections
import gzip
import hashlib
import json
import re
import shutil
from pathlib import Path

from atlas_completion_metadata import verified_completion

BASE = Path(__file__).parent
PREFLIGHT = Path('C:/Users/Johr/.codex/atlas060-r162-planning-20261211-762/preflight.json')
OUTPUT = Path('C:/Users/Johr/.codex/atlas060-r162-planning-20261211-762/stage-budget-787.json')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not OUTPUT.exists()
    preflight = json.loads(PREFLIGHT.read_bytes())
    old_atlas = Path('G:/deltasieve-work/atlas-v2-current-20261211-059').resolve()
    existing_images = {}
    reusable_image_bytes = 0
    checked_images = {}
    local_bytes = 0
    archive_bytes = 0
    local_count = 0
    archive_count = 0
    packages = {}
    for source, inventory in preflight['source_packages'].items():
        directory = Path(source)
        bundle_path = directory / 'bundle.json'
        assert digest(bundle_path) == inventory['bundle_sha256']
        bundle = json.loads(bundle_path.read_bytes())
        assert bundle['version'] == 1
        local = ['report.json', 'bundle.json']
        external = []
        for name in bundle['images']:
            assert name.startswith('evidence/') and '..' not in Path(name).parts
            local.append(name)
        for name in bundle.get('artifacts', {}):
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            if re.fullmatch(r'xml-changes/[a-f0-9]{64}\.jsonl\.gz', name):
                external.append(name)
            else:
                local.append(name)
        assert len(local) == len(set(local))
        local_size = sum((directory / name).stat().st_size for name in local)
        archived_size = sum((directory / name).stat().st_size for name in external)
        packages[source] = {'local_files': local, 'archive_files': external,
                            'local_bytes': local_size, 'archive_bytes': archived_size,
                            'bundle_sha256': inventory['bundle_sha256']}
    for observation in preflight['observations']:
        package = packages[observation['source_package']]
        bundle = json.loads((Path(observation['source_package'])/'bundle.json').read_bytes())
        for name, image in bundle['images'].items():
            assert re.fullmatch(r'evidence/[a-f0-9]{64}\.(?:png|webp|jpg|jpeg)',name),name
            old_file=old_atlas/'pairs'/observation['pair_id']/name
            if not old_file.is_file():
                continue
            assert not old_file.is_symlink() and not old_file.is_junction()
            assert old_file.resolve().is_relative_to(old_atlas) and old_file.resolve().drive.upper()=='G:'
            key=str(old_file)
            if key not in checked_images:
                checked_images[key]=digest(old_file)
            assert checked_images[key]==image['sha256']
            existing_images.setdefault(image['sha256'],str(old_file))
            reusable_image_bytes+=old_file.stat().st_size
        local_bytes += package['local_bytes']
        archive_bytes += package['archive_bytes']
        local_count += len(package['local_files'])
        archive_count += len(package['archive_files'])

    # Reuse the already-qualified old snapshot only for exactly unchanged
    # observations. Their actual report/bundle/image identities remain freshly
    # checked above, and their closed receipt hashes are checked below.
    old_planning = Path('C:/Users/Johr/.codex/atlas059-r159-planning-20261211-601')
    old_preflight_path = old_planning / 'preflight.json'
    old_budget_path = old_planning / 'stage-budget.json'
    old_preflight = json.loads(old_preflight_path.read_bytes())
    old_budget = json.loads(old_budget_path.read_bytes())
    old_job_path = Path('I:/deltasieve-work/post-icde2027/atlas059-budget-job-20261211-602/native-integration.receipt.json')
    old_job = json.loads(old_job_path.read_bytes())
    assert old_job['returncode'] == 0 and old_job['job_counters']['active_processes'] == 0
    assert digest(old_preflight_path) == old_budget['preflight_sha256']
    assert not old_budget['unresolved_completion_pair_ids']
    old_provenance_path = old_atlas / 'source-provenance.json'
    old_provenance = json.loads(old_provenance_path.read_bytes())
    old_binding = json.loads((BASE / 'atlas059-review-bindings-20261211-609.json').read_bytes())
    assert digest(old_provenance_path) == old_binding['provenance_sha256']
    assert digest(old_atlas / 'coverage-matrix.jsonl.gz') == old_preflight['matrix_sha256']
    assert old_provenance['coverage_matrix_sha256'] == old_preflight['matrix_sha256']
    old_by_id = {item['pair_id']: item for item in old_preflight['observations']}
    published_old = {item['pair_id']: item for item in old_provenance['observations']}
    current_by_id = {item['pair_id']: item for item in preflight['observations']}
    assert len(old_by_id) == 27020 and len(current_by_id) == 27026
    assert set(old_by_id) == set(published_old)
    annotation_fields = {'producer_reuse_certificate_sha256', 'evidence_reuse'}
    for key, planned in old_by_id.items():
        published = published_old[key]
        # Review binding609 adds exactly these two producer-reuse fields;
        # every original scientific observation field must still match.
        assert set(published) == set(planned) | annotation_fields
        assert all(published[field] == value for field, value in planned.items())
        certificate = published['producer_reuse_certificate_sha256']
        if certificate is None:
            assert published['evidence_reuse'] is None
        else:
            assert isinstance(certificate, str) and re.fullmatch('[a-f0-9]{64}', certificate)
            assert published['evidence_reuse'] == 'identical_zip_part_payloads'

    assert set(old_by_id) <= set(current_by_id)
    assert all(current_by_id[key] == value for key, value in old_by_id.items())
    new_ids = set(current_by_id) - set(old_by_id)
    assert len(new_ids) == 6
    old_closure = {item['pair_id']: item for item in old_preflight['completion_receipt_leads']}
    for item in old_budget['recovered_prior_completions']:
        old_closure[item['pair_id']] = item['completion']
    assert set(old_closure) == set(old_by_id)
    completion_index = collections.defaultdict(list)
    for pair_id, observation in old_by_id.items():
        closed = old_closure[pair_id]
        key = (observation['original_sha256'], observation['observed_candidate_sha256'], observation['report_sha256'])
        completion_index[key].append(dict(original_sha256=key[0], candidate_sha256=key[1], report_sha256=key[2],
            receipt=closed['receipt'], receipt_sha256=closed['receipt_sha256']))
    import native_method_v137 as method
    method.verify_admission()
    coverage = json.loads(Path('I:/deltasieve-work/post-icde2027/coverage-ledgers/coverage-matrix-snowshoe-20261211-r162-proof.json').read_bytes())
    assert digest(Path(preflight['matrix'])) == coverage['output_sha256'] == preflight['matrix_sha256']
    additional_sources = [BASE / 'qualified-enron-chart-shape-20261211-660.jsonl.gz',
                          BASE / 'qualified-clogging-chart-dependency-20261211-755.jsonl.gz']
    new_keys = {(current_by_id[key]['original_sha256'], current_by_id[key]['observed_candidate_sha256'], current_by_id[key]['report_sha256']) for key in new_ids}
    verified_new = set()
    for path in additional_sources:
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            for record in map(json.loads, stream):
                key = tuple(record[field] for field in ['original_sha256','candidate_sha256','report_sha256'])
                assert key in new_keys
                assert method.current_native_method(record)
                completion_index[key].append(record)
                verified_new.add(key)
    assert verified_new == new_keys
    method.verify_admission()
    reused_snapshot = dict(preflight=str(old_preflight_path), preflight_sha256=digest(old_preflight_path),
        budget=str(old_budget_path), budget_sha256=digest(old_budget_path), closed_job_receipt_sha256=digest(old_job_path),
        source_provenance_sha256=digest(old_provenance_path), unchanged_observations=len(old_by_id), new_observations=len(new_ids),
        scope='Scientific qualification reused only for exact unchanged old observations; current report/bundle/image identities and every recovered closed receipt are freshly checked. New observations use the full current method gate.')
    observations = {item['pair_id']: item for item in preflight['observations']}
    recovered = []
    unresolved = []
    for pair_id in preflight['requires_prior_completion_ledger']:
        observation = observations[pair_id]
        item = {'original_sha256': observation['original_sha256'],
                'candidate_sha256': observation['observed_candidate_sha256'],
                'report_sha256': observation['report_sha256']}
        key = tuple(item[field] for field in ['original_sha256', 'candidate_sha256', 'report_sha256'])
        completion = verified_completion(item, completion_index.get(key, []))
        if completion is None:
            unresolved.append(pair_id)
        else:
            recovered.append({'pair_id': pair_id, 'completion': completion})
    # Freshly verified G: images are eligible for immutable hardlinks. Keep
    # the full-copy budget anyway: NTFS link limits or external link activity
    # may require independent verified copies. No reuse savings are deducted.
    planned = local_bytes + preflight['metadata_allowance_bytes'] + preflight['derived_allowance_bytes']
    planned += Path(preflight['matrix']).stat().st_size
    free = shutil.disk_usage('G:/').free
    result = {
        'status': 'shared_archive_budget_checked_no_files_staged',
        'budget_scope':'staging_only_derivation_held',
        'derivation_requires_closed_compression_and_fresh_actual_reserve':True,
        'preflight_sha256': digest(PREFLIGHT), 'matrix_sha256': preflight['matrix_sha256'],
        'presentation_file_bytes': local_bytes, 'presentation_file_count': local_count,
        'shared_xml_archive_bytes': archive_bytes, 'shared_xml_archive_count': archive_count,
        'planned_additional_bytes': planned, 'destination_drive':'G:', 'free_bytes_G': free,
        'reserve_bytes_G': 8 * 2**30, 'fits_G_with_reserve': free - planned >= 8 * 2**30,
        'source_packages': packages, 'recovered_prior_completions': recovered,
        'same_volume_verified_image_links':existing_images, 'reusable_image_bytes':reusable_image_bytes,
        'old_atlas_root':str(old_atlas),
        'additional_completion_sources':{str(path):digest(path) for path in additional_sources},
        'reused_completion_snapshot':reused_snapshot,
        'cross_volume_policy':'Conservative full-copy budget retained even for freshly verified same-G immutable image links. Link-limit fallbacks do not rely on projected reuse savings.',
        'unresolved_completion_pair_ids': unresolved,
        'scope': 'Budget and closure audit only. Existing same-volume content-addressed image files are freshly hashed for possible immutable hardlinks; no links or source changes have been made. Reports, bundles, metadata and UI assets must be independent copies. No source deletion or new Atlas exists yet. A shared-archive presentation is not a self-contained portable evidence bundle; each archived file needs an exact allowlist binding and verification on access.',
    }
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ['source_packages', 'recovered_prior_completions','same_volume_verified_image_links']}))


if __name__ == '__main__':
    main()


