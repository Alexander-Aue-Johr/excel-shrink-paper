"""Freeze a disjoint next native batch without changing existing queues or inputs."""
import argparse
import collections
import gzip
import hashlib
import json
import time
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK = Path('G:/deltasieve-work/post-icde2027')


def legacy_certificate_deferral_keys(deferred_rows):
    """Only a missing historical certificate may be replaced by a fresh native run."""
    reason = 'epoch560_reuse_certificate_pending_current_qualification'
    return {(row['corpus'], row['name']) for row in deferred_rows if row['reason'] == reason}


def select_target_workbook(rows, target):
    selected = [row for row in rows if (row['corpus'], row['name']) == tuple(target)]
    if len(selected) != 1:
        raise ValueError('Target must identify exactly one workbook in the frozen inventory')
    return selected


def pending_revision_rows(rows, coverage, assigned, deferred, retry_missing_worksheet_inventory=False,
                          retry_resource_reserve=False):
    completed = {
        'native_current_workflow_completed_no_differences',
        'native_current_workflow_completed_with_findings',
        'producer_payload_reused_native_no_differences',
        'producer_payload_reused_native_with_findings',
        'identity_verified_native_original_rebuilt_duplicate_omitted',
    }
    pending = {
        'awaiting_evidence_or_native_comparison',
        'payload_identity_reuse_not_yet_admitted',
        'retained_evidence_requires_scope_qualification',
        'changed_output_requires_native_repeat',
        'native_attempt_requires_investigation',
        'input_identity_verified_native_attempt_requires_investigation',
    }
    declaration_retry_status = 'producer_revision_native_done_sheet_declarations_unresolved'
    if retry_missing_worksheet_inventory:
        pending.add(declaration_retry_status)
    if retry_resource_reserve:
        pending.update(('native_opening_requires_investigation',
                        'native_infrastructure_requires_investigation'))
    eligible = []
    held = collections.Counter()
    for row in rows:
        key = (row['corpus'], row['name'])
        observed = coverage[key]
        identity = (*key, row.get('original_sha256'), row.get('sheetshrink_sha256'))
        if identity[2:] != (observed.get('original_sha256'), observed.get('sheetshrink_sha256')):
            raise ValueError('Coverage and current producer inventory refer to different bytes')
        status = observed['sheetshrink_validation_status']
        if retry_missing_worksheet_inventory and status != declaration_retry_status:
            continue
        if not row.get('sheetshrink') or status in completed or identity in assigned:
            continue
        lineage = row.get('producer_revision_lineage', {})
        prior_identity = (*key, row.get('original_sha256'), lineage.get('prior_candidate_sha256'))
        if lineage.get('zip_part_payloads_identical') is True and prior_identity in assigned:
            # This reserves work; it does not admit a validation result. The
            # observed old archive still needs explicit direct payload reuse.
            held['payload_equivalent_native_assignment_already_frozen'] += 1
            continue
        if key in deferred or status not in pending:
            held[status] += 1
            continue
        if row.get('original_sha256') == row.get('sheetshrink_sha256'):
            # Exact identity needs an original-only native opening/rebuild control.
            # The paired path can legitimately stop before opening Excel.
            held['exact_identity_requires_native_original_control'] += 1
            continue
        eligible.append(row)
    # Highest worksheet or workbook reduction first; growth and zero reduction
    # remain in the frontier instead of disappearing from a percentage filter.
    def priority(row):
        worksheet_reduction = max((sheet.get('reduction_percent') or 0 for sheet in row.get('worksheets', [])), default=0)
        reduction = max(row.get('workbook_reduction_percent') or 0, worksheet_reduction)
        saved = row.get('original_bytes', 0) - row.get('sheetshrink_bytes', 0)
        return (-reduction, -saved, row['corpus'], row['name'])
    return sorted(eligible, key=priority), dict(held)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--released-assignment-proof', type=Path, action='append', default=[])
    parser.add_argument('--retry-resource-reserve-proof', type=Path, action='append', default=[])
    parser.add_argument('--worker', type=int, required=True)
    parser.add_argument('--count', type=int, required=True)
    parser.add_argument('--pool', required=True)
    parser.add_argument('--slots', type=int, required=True)
    parser.add_argument('--runtime-version', choices=['45', '46', '47', '48', '51', '52', '58', '61', '65', '68', '72', '74'], default='47')
    parser.add_argument('--sequence', type=int, default=1)
    parser.add_argument('--unchanged-inventory', type=Path)
    parser.add_argument('--changed-revision-inventory', type=Path)
    parser.add_argument('--pending-revision-inventory', type=Path)
    parser.add_argument('--prior-coverage', type=Path)
    parser.add_argument('--retry-missing-worksheet-inventory', action='store_true',
                        help='Repeat only completed comparisons whose sheet declarations require the v74 native inventory.')
    parser.add_argument('--retry-legacy-certificate-deferrals', action='store_true',
                        help='Run current native comparisons for cases held only for an unqualified epoch560 certificate.')
    parser.add_argument('--target-workbook', nargs=2, metavar=('CORPUS', 'NAME'),
                        help='Restrict a pending current-revision comparison to one exact workbook.')
    args = parser.parse_args()
    assert not args.retry_resource_reserve_proof or (
        args.pending_revision_inventory and args.runtime_version == '74'
        and not args.retry_missing_worksheet_inventory
        and not args.retry_legacy_certificate_deferrals and not args.target_workbook)
    assert sum(bool(value) for value in [args.unchanged_inventory, args.changed_revision_inventory, args.pending_revision_inventory]) <= 1
    assert bool(args.changed_revision_inventory or args.pending_revision_inventory) == bool(args.prior_coverage)
    assert not args.pending_revision_inventory or args.runtime_version in ('61', '65', '68', '72', '74')
    assert not args.retry_missing_worksheet_inventory or (
        args.pending_revision_inventory and args.runtime_version == '74')
    assert not args.retry_legacy_certificate_deferrals or (
        args.pending_revision_inventory and args.runtime_version == '74'
        and not args.retry_missing_worksheet_inventory)
    assert not args.target_workbook or (
        args.pending_revision_inventory and args.runtime_version == '74'
        and not args.retry_missing_worksheet_inventory
        and not args.retry_legacy_certificate_deferrals)
    assert args.worker > 0 and 0 < args.count <= 200 and 2 <= args.slots <= 128 and args.slots % 2 == 0 and args.sequence > 0
    sequence = '' if args.sequence == 1 else f'-batch{args.sequence:04d}'
    name = f'production-v{args.runtime_version}-worker{args.worker}{sequence}-next{args.count}-20261201'
    script_path = BASE / ('run-' + name + '.py')
    assert not script_path.exists(), 'Batch already prepared; inspect its state instead of recreating'
    assert not (WORK / name).exists()
    assigned = set()
    assigned_versions = set()
    assigned_current_method = set()
    current_binaries = set()
    if args.pending_revision_inventory:
        # A newer bounded selector must not duplicate already-frozen work under
        # the compatible conservative selector. Failed assignments remain in
        # the coverage matrix for explicit, cause-specific retry preparation.
        assignment_manifests = ['runtime-empty-fill-identity-v61-20261201.json']
        if args.runtime_version in ('65', '68', '72', '74'):
            assignment_manifests.append('runtime-custom-property-background-v65-20261201.json')
        if args.runtime_version in ('65', '68', '72', '74'):
            assignment_manifests.append('runtime-profile-code-cache-v68-20261202.json')
        if args.runtime_version in ('72', '74'):
            assignment_manifests.append('runtime-full-grid-preflight-v72-20261202.json')
        if args.runtime_version == '74':
            assignment_manifests.append('runtime-native-worksheet-inventory-v74-20261202.json')
        current_binaries = {json.loads((BASE / name).read_text())['binary_sha256']
                            for name in assignment_manifests}
        if args.retry_missing_worksheet_inventory:
            # Older completed comparisons did not collect these properties.
            # Only a frozen v74 assignment reserves this narrowly scoped retry.
            manifest = BASE / 'runtime-native-worksheet-inventory-v74-20261202.json'
            current_binaries = {json.loads(manifest.read_text())['binary_sha256']}
    from native_assignment_release import load_release, load_resource_retry
    released = dict(load_release(path) for path in args.released_assignment_proof)
    resource_retry_identities = set()
    for path in args.retry_resource_reserve_proof:
        queue, retry_indices, identity = load_resource_retry(path)
        released.setdefault(queue, set()).update(retry_indices)
        resource_retry_identities.add(identity)
    indices = []
    for path in BASE.glob('production-v*-worker*-20261201-queue.jsonl.gz'):
        batch_summary = BASE / path.name.replace('-queue.jsonl.gz', '-summary.json')
        batch = json.loads(batch_summary.read_text())
        with gzip.open(path, 'rt', encoding='utf-8') as stream:
            for row in map(json.loads, stream):
                if row['queue_index'] in released.get(str(path.resolve()), set()):
                    indices.append(row['queue_index'])
                    continue
                assigned.add((row['corpus'], row['name']))
                assigned_versions.add((row['corpus'], row['name'], row['sheetshrink_sha256']))
                if batch.get('runtime_binary_sha256') in current_binaries:
                    assigned_current_method.add((row['corpus'], row['name'], row['original_sha256'], row['sheetshrink_sha256']))
                indices.append(row['queue_index'])
    plan_path = BASE / 'production-v43-20261201-plan.json'
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    deferred = {(row['corpus'], row['name']) for row in plan['deferred']}
    census = BASE / 'missing-current-native-v43-20261201.jsonl.gz'
    with gzip.open(census, 'rt', encoding='utf-8') as stream:
        remaining = [row for row in map(json.loads, stream)
                     if (row['corpus'], row['name']) not in assigned | deferred]
    inventory_binding = None
    eligible = remaining
    if args.pending_revision_inventory:
        from producer_revision_evidence import load_closed_audit, verify_revision_binding, verify_current_files
        with gzip.open(args.pending_revision_inventory, 'rt', encoding='utf-8') as stream:
            revised = list(map(json.loads, stream))
        with gzip.open(args.prior_coverage, 'rt', encoding='utf-8') as stream:
            coverage = {(row['corpus'], row['name']): row for row in map(json.loads, stream)}
        selected_deferrals = set()
        if args.retry_legacy_certificate_deferrals:
            selected_deferrals = legacy_certificate_deferral_keys(plan['deferred'])
            revised = [row for row in revised if (row['corpus'], row['name']) in selected_deferrals]
        if args.target_workbook:
            revised = select_target_workbook(revised, args.target_workbook)
        if args.retry_resource_reserve_proof:
            revised = [row for row in revised if (
                row['corpus'], row['name'], row.get('original_sha256'), row.get('sheetshrink_sha256')
            ) in resource_retry_identities]
            if len(revised) != len(resource_retry_identities):
                raise ValueError('Resource retry inputs do not match the current producer inventory')
        eligible, held = pending_revision_rows(
            revised, coverage, assigned_current_method, deferred - selected_deferrals,
            retry_missing_worksheet_inventory=args.retry_missing_worksheet_inventory,
            retry_resource_reserve=bool(args.retry_resource_reserve_proof))
        audits = {}
        for row in eligible[:args.count]:
            lineage = row['producer_revision_lineage']
            binding = lineage['closed_audit']
            audit_key = (binding['path'], binding['sha256'])
            if audit_key not in audits:
                audits[audit_key] = load_closed_audit(binding)
            verify_revision_binding(row, audits[audit_key][row['name']])
            verify_current_files(row)
        inventory_binding = {
            'path': str(args.pending_revision_inventory),
            'sha256': hashlib.sha256(args.pending_revision_inventory.read_bytes()).hexdigest(),
            'coverage': str(args.prior_coverage),
            'coverage_sha256': hashlib.sha256(args.prior_coverage.read_bytes()).hexdigest(),
            'held_for_targeted_investigation': held,
            'retry_missing_worksheet_inventory': args.retry_missing_worksheet_inventory,
            'retry_legacy_certificate_deferrals': args.retry_legacy_certificate_deferrals,
            'target_workbook': args.target_workbook,
            'resource_reserve_retry_proofs': [
                {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
                for path in args.retry_resource_reserve_proof],
            'scope': 'All pending current producer outputs, including unchanged payloads, growth and zero reduction. Older failed methods do not block one attempt under the current admitted runtime. Current-runtime assignments remain disjoint.',
        }
    if args.unchanged_inventory:
        inventory_binding = {
            'path': str(args.unchanged_inventory),
            'sha256': hashlib.sha256(args.unchanged_inventory.read_bytes()).hexdigest(),
            'scope': 'Only exact candidate-byte matches in the staged producer revision; no payload-equivalence inference.',
        }
        with gzip.open(args.unchanged_inventory, 'rt', encoding='utf-8') as stream:
            staged = {(row['corpus'], row['name']): row for row in map(json.loads, stream)}
        eligible = [row for row in remaining
                    if staged[(row['corpus'], row['name'])]['sheetshrink_sha256'] == row['sheetshrink_sha256']
                    and staged[(row['corpus'], row['name'])]['original_sha256'] == row['original_sha256']
                    and staged[(row['corpus'], row['name'])].get('producer_revision_lineage', {}).get('exact_candidate_bytes_identical') is True]
    if args.changed_revision_inventory:
        from producer_revision_evidence import load_closed_audit, verify_revision_binding, verify_current_files
        with gzip.open(args.changed_revision_inventory, 'rt', encoding='utf-8') as stream:
            revised = list(map(json.loads, stream))
        with gzip.open(args.prior_coverage, 'rt', encoding='utf-8') as stream:
            prior = {(row['corpus'], row['name']): row for row in map(json.loads, stream)}
        audited = {}
        eligible = []
        completed = {'native_current_workflow_completed_no_differences', 'native_current_workflow_completed_with_findings'}
        for row in revised:
            key = (row['corpus'], row['name'])
            lineage = row.get('producer_revision_lineage')
            if (not lineage or lineage['zip_part_payloads_identical']
                    or (*key, row['sheetshrink_sha256']) in assigned_versions
                    or key in deferred or prior[key]['sheetshrink_validation_status'] not in completed):
                continue
            old = prior[key]
            if (old['original_sha256'], old['sheetshrink_sha256']) != (row['original_sha256'], row['prior_sheetshrink_sha256']):
                raise ValueError('Prior coverage does not refer to the audited prior producer')
            corpus = row['corpus']
            if corpus not in audited:
                audited[corpus] = load_closed_audit(lineage['closed_audit'])
            if verify_revision_binding(row, audited[corpus][row['name']]):
                raise ValueError('A payload-identical candidate entered the changed-output queue')
            eligible.append(row)
        for row in eligible[:args.count]:
            verify_current_files(row)
        inventory_binding = {
            'path': str(args.changed_revision_inventory),
            'sha256': hashlib.sha256(args.changed_revision_inventory.read_bytes()).hexdigest(),
            'prior_coverage': str(args.prior_coverage),
            'prior_coverage_sha256': hashlib.sha256(args.prior_coverage.read_bytes()).hexdigest(),
            'scope': 'Changed producer payloads with completed prior native comparisons; distinct input/candidate tuples, freshly hashed before freezing.',
        }
    selected = []
    start = max(indices, default=-1) + 1
    for index, row in enumerate(eligible[:args.count], start):
        item = {key: row[key] for key in (
            'corpus', 'name', 'original', 'sheetshrink', 'original_sha256',
            'sheetshrink_sha256', 'workbook_reduction_percent')}
        item.update(queue_index=index,
                    maximum_worksheet_reduction_percent=max(
                        (sheet.get('reduction_percent') or 0 for sheet in row['worksheets']), default=0),
                    worksheet_declaration_issues=[sheet for sheet in row['worksheets'] if sheet.get('issue')])
        if args.changed_revision_inventory or args.pending_revision_inventory:
            item['producer_revision_lineage'] = row['producer_revision_lineage']
        selected.append(item)
    assert selected, 'No unassigned cases remain in this census'
    queue = BASE / (name + '-queue.jsonl.gz')
    with gzip.open(queue, 'wt', encoding='utf-8') as stream:
        for row in selected:
            stream.write(json.dumps(row) + '\n')
    summary = json.loads((BASE / 'production-v45-worker3-next200-20261201-summary.json').read_text())
    summary.pop('global_production_workers', None)
    if inventory_binding:
        if args.pending_revision_inventory:
            summary['producer_revision_inventory'] = inventory_binding
        elif args.changed_revision_inventory:
            summary['changed_producer_revision_inventory'] = inventory_binding
        else:
            summary['unchanged_producer_revision_inventory'] = inventory_binding
    summary['launcher_support_sha256'] = hashlib.sha256((BASE / 'native_job_receipts.py').read_bytes()).hexdigest()
    summary['scratch_cleanup_sha256'] = hashlib.sha256((BASE / 'native_scratch_cleanup.py').read_bytes()).hexdigest()
    summary['resource_guard_support_sha256'] = hashlib.sha256((BASE / 'native_resource_guard.py').read_bytes()).hexdigest()
    summary['launcher_template_sha256'] = hashlib.sha256((BASE / 'native-production-template-20261201.py').read_bytes()).hexdigest()
    summary.update(total=len(selected), queue_sha256=hashlib.sha256(queue.read_bytes()).hexdigest(),
                   shared_profile_pool=str(Path(args.pool)), profile_slot_limit=args.slots, worker_count=args.slots // 2,
                   corpora=dict(collections.Counter(row['corpus'] for row in selected)),
                   scope='Frozen disjoint next batch. Verify prior owners ended before reusing a pool. Current input hashes are rechecked before every attempt.')
    (BASE / (name + '-summary.json')).write_text(json.dumps(summary, indent=2), encoding='utf-8')
    template = (BASE / 'native-production-template-20261201.py').read_text(encoding='utf-8')
    script = template.replace('production-v45-worker3-next200-20261201', name)
    if args.runtime_version != '45':
        build_name = {'46':'runtime-width-only-tail-v46-20261201',
                      '47':'runtime-full-extent-verdict-v47-20261201',
                      '48':'runtime-profile-path-recovery-v48-20261201',
                      '51':'runtime-default-width-v51-20261201',
                      '52':'runtime-single-visible-window-v52-20261201',
                      '58':'runtime-profile-capacity-v58-20261201',
                      '61':'runtime-empty-fill-identity-v61-20261201',
                      '65':'runtime-custom-property-background-v65-20261201',
                      '68':'runtime-profile-code-cache-v68-20261202',
                      '72':'runtime-full-grid-preflight-v72-20261202',
                      '74':'runtime-native-worksheet-inventory-v74-20261202'}[args.runtime_version]
        manifest = json.loads((BASE / (build_name + '.json')).read_text())
        admission_specs = {
            '74': ('runtime-native-worksheet-inventory-v74-admission-20261202.json', 'native-worksheet-inventory-v74-native-qualification-proof-20261202.json'),
            '72': ('runtime-full-grid-preflight-v72-admission-20261202.json', 'full-grid-preflight-v72-native-qualification-proof-20261202.json'),
            '68': ('runtime-profile-code-cache-v68-admission-20261202.json', 'profile-code-cache-v68-native-qualification-proof-20261202.json'),
            '58': ('runtime-profile-capacity-v58-admission-20261201.json', 'profile-capacity-v58-native-qualification-proof-20261201.json'),
            '61': ('runtime-empty-fill-identity-v61-admission-20261201.json', 'empty-fill-v61-native-qualification-proof-20261201.json'),
            '65': ('runtime-custom-property-background-v65-admission-20261201.json', 'custom-property-background-v65-native-qualification-proof-20261201-r2.json'),
        }
        if args.runtime_version in admission_specs:
            admission_name, qualification_name = admission_specs[args.runtime_version]
            admission_path = BASE / admission_name
            admission = json.loads(admission_path.read_text())
            assert admission['status'] == 'qualified_for_local_production'
            assert admission['build_manifest_sha256'] == hashlib.sha256((BASE / (build_name + '.json')).read_bytes()).hexdigest()
            assert admission['binary_sha256'] == manifest['binary_sha256']
            assert admission['qualification_proof_sha256'] == hashlib.sha256((BASE / qualification_name).read_bytes()).hexdigest()
            summary['runtime_admission_sha256'] = hashlib.sha256(admission_path.read_bytes()).hexdigest()
        else:
            assert manifest['admission_status'] == 'qualified_for_local_production'
        binary = Path(manifest['runtime']) / 'deltasieve.exe'
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == manifest['binary_sha256']
        script = script.replace('runtime-bounded-full-grid-v45-20261201', build_name)
        if args.runtime_version in ('51', '52', '58', '61', '65', '68', '72', '74'):
            summary['runtime_binary_sha256'] = manifest['binary_sha256']
            summary['runtime_manifest_sha256'] = hashlib.sha256((BASE / (build_name + '.json')).read_bytes()).hexdigest()
            (BASE / (name + '-summary.json')).write_text(json.dumps(summary, indent=2), encoding='utf-8')
            guard = "\n".join([
                f"runtime_manifest_path = BASE / '{build_name}.json'",
                "assert hashlib.sha256(runtime_manifest_path.read_bytes()).hexdigest() == EXPECTED['runtime_manifest_sha256']",
                "assert json.loads(runtime_manifest_path.read_text())['admission_status'] == 'qualified_for_local_production'",
                "assert hashlib.sha256(BINARY.read_bytes()).hexdigest() == EXPECTED['runtime_binary_sha256']",
            ])
            if args.runtime_version in admission_specs:
                guard = guard.replace(
                    "assert json.loads(runtime_manifest_path.read_text())['admission_status'] == 'qualified_for_local_production'",
                    "\n".join([
                        f"admission_path = BASE / '{admission_name}'",
                        "assert hashlib.sha256(admission_path.read_bytes()).hexdigest() == EXPECTED['runtime_admission_sha256']",
                        "admission = json.loads(admission_path.read_text())",
                        "assert admission['status'] == 'qualified_for_local_production'",
                        "assert admission['build_manifest_sha256'] == EXPECTED['runtime_manifest_sha256']",
                        "assert admission['binary_sha256'] == EXPECTED['runtime_binary_sha256']",
                    ]),
                )
                script = script.replace(
                    "EXCEL_SHRINK_CAPTURE_DIR=str(ASSETS),",
                    "EXCEL_SHRINK_CAPTURE_DIR=str(ASSETS),\n                   EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY=str(EXPECTED['profile_slot_limit']),",
                )
            script = script.replace('assert not ROOT.exists()', guard + '\nassert not ROOT.exists()')
            script = script.replace("        record['finished'] = time.time()", "        if 'TASKPANE_CONTEXT_CHANGED' in record.get('failure', {}).get('error', ''):\n            record['infrastructure_stopped'] = True\n        record['finished'] = time.time()")

    script_path.write_text(script, encoding='utf-8')
    plan.setdefault('subsequent_batches', []).append({
        'name':name, 'count':len(selected), 'indices':[start,start+len(selected)-1],
        'queue_sha256':summary['queue_sha256'], 'created':time.time()})
    if args.pending_revision_inventory:
        plan['unassigned_current_revision_frontier'] = len(eligible) - len(selected)
    elif args.changed_revision_inventory:
        plan['unassigned_changed_previously_validated_revision_candidates'] = len(eligible) - len(selected)
    else:
        plan['unassigned'] = len(remaining) - len(selected)
    plan_path.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(json.dumps({'name':name, 'count':len(selected), 'corpora':summary['corpora'],
                      'indices':[start,start+len(selected)-1],
                      'unassigned_in_selected_scope':len(eligible)-len(selected)}))


if __name__ == '__main__':
    main()
