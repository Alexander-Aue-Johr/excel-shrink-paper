"""Combine independently qualified identities without overstating visual completion."""
import collections
import gzip
import hashlib
import json
import os
import time
import zlib
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
CURRENT_NATIVE_BUILDS = {
    'targeted-content-grid-v61': 'e4978ed1c8ec7443163eb41442f1615402ba4679925aa152b258122a3f6883ad',
    'targeted-content-grid-v56': (
        'aed2760656d31a23f42b6012b39e9d0e0b211a4f57f3e6bf34f827a5b9cd150d',
        '1fd277078c763a70a5945cfd4c795e3e2f90d1d36a8491831d4708d3ed6302bc',
    ),
    'targeted-content-grid-v52': '853e35ef26b6823bf25f1bb57f36843f78fa5195d736e4939675ee1b87b7852c',
    'targeted-content-grid-v51': 'e80d54c7ca36ef612b69d81a53b838fc2d3093df030778815e4a6732a2900422',
    'targeted-content-grid-v42': '9864c2deb679777e054248bc67219d5fa79f6c2d4b8bfba9eb9766171410af96',
    'targeted-content-grid-v43': '918094691a8797145ff78b397c7a893f459f6d0f788a139fc3594731c6f4b90a',
    'targeted-content-grid-v45': '5d97edb4f75c3a9e4a7225d6832676ca3a4d8f1077d63ec8247b5865651a29d2',
    'targeted-content-grid-v46': '2d0f275307fa8943c1d79ded6874bb674635615db9efaf27839479fa254198dd',
    # v48 changes profile recovery only; its qualified capture/evaluation policy remains v47.
    'targeted-content-grid-v47': (
        '667347ae149db7f8a669a59b1ba2f52ad153152f62ac2740f72f7128df3f5677',
        '57f8e315330c9a330758c91e23c3ab1cea50dd17e5549dc74a8549452862cfdf',
    ),
}

def snapshot(name):
    final = BASE / name
    path = final if final.exists() else final.with_suffix('.partial')
    if not path.exists():
        return [], {'source': str(path), 'status': 'not_yet_available'}
    raw = path.read_bytes()
    payload = zlib.decompressobj(31).decompress(raw)
    lines = payload.splitlines()
    if not payload.endswith(b'\n'):
        lines = lines[:-1]
    return [json.loads(line) for line in lines], {'source': str(path),
        'sha256': hashlib.sha256(raw).hexdigest(), 'status': 'closed' if path == final else 'live_snapshot'}

def current_native_method(record):
    expected_binary = CURRENT_NATIVE_BUILDS.get(record.get('capture_policy'))
    if record.get('status') != 'input_and_bundle_verified' or expected_binary is None:
        return False
    receipt_path = Path(record['receipt'])
    raw = receipt_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record['receipt_sha256']:
        raise ValueError('Native receipt changed since qualification')
    receipt = json.loads(raw)
    allowed_binaries = (expected_binary,) if isinstance(expected_binary, str) else expected_binary
    if not set(allowed_binaries).intersection(receipt.get('binary_hashes', {}).values()):
        return False
    if record.get('capture_policy') in ('targeted-content-grid-v56', 'targeted-content-grid-v61'):
        admissions = {
            'aed2760656d31a23f42b6012b39e9d0e0b211a4f57f3e6bf34f827a5b9cd150d': (
                'runtime-empty-consolidation-v56-admission-20261201.json',
                'runtime-empty-consolidation-v56-20261201.json',
                'empty-consolidation-v56-native-qualification-proof-20261201.json',
            ),
            '1fd277078c763a70a5945cfd4c795e3e2f90d1d36a8491831d4708d3ed6302bc': (
                'runtime-profile-capacity-v58-admission-20261201.json',
                'runtime-profile-capacity-v58-20261201.json',
                'profile-capacity-v58-native-qualification-proof-20261201.json',
            ),
            'e4978ed1c8ec7443163eb41442f1615402ba4679925aa152b258122a3f6883ad': (
                'runtime-empty-fill-identity-v61-admission-20261201.json',
                'runtime-empty-fill-identity-v61-20261201.json',
                'empty-fill-v61-native-qualification-proof-20261201.json',
            ),
        }
        for binary in set(allowed_binaries).intersection(receipt['binary_hashes'].values()):
            admission_name, manifest_name, proof_name = admissions[binary]
            admission = json.loads((BASE / admission_name).read_text())
            if (admission['status'] != 'qualified_for_local_production'
                    or admission.get('capture_policy') != record['capture_policy']
                    or admission['qualification_proof_sha256'] != hashlib.sha256((BASE / proof_name).read_bytes()).hexdigest()
                    or admission['build_manifest_sha256'] != hashlib.sha256((BASE / manifest_name).read_bytes()).hexdigest()
                    or admission['binary_sha256'] != binary):
                raise ValueError('Native runtime admission no longer matches its frozen qualification')
    for phase in ('native','retention'):
        execution = receipt.get(phase,{})
        if execution.get('returncode') != 0 or execution.get('job_counters',{}).get('active_processes') != 0:
            return False
    report_raw = Path(record['report']).read_bytes()
    if hashlib.sha256(report_raw).hexdigest() != record['report_sha256']:
        raise ValueError('Native report changed since qualification')
    report = json.loads(report_raw)
    if record.get('capture_policy') in ('targeted-content-grid-v43', 'targeted-content-grid-v45', 'targeted-content-grid-v46', 'targeted-content-grid-v47', 'targeted-content-grid-v51', 'targeted-content-grid-v52', 'targeted-content-grid-v56', 'targeted-content-grid-v61'):
        preparations = report.get('capture_preparation', {})
        if not all(isinstance(preparations.get(lane, {}).get('legacy_shared_revision_headers_unlinked'), bool) for lane in ('O','SD')):
            return False
    return (report.get('capture_policy') == record.get('capture_policy')
            and report.get('status') == 'completed_with_limitations'
            and report.get('execution_strategy') == 'paired-inplace-rebuild-v1'
            and report.get('workbook_inventory', {}).get('complete') is True
            and record.get('rebuilt_comparison_present') is True)

def sheet_observations(report):
    found = collections.defaultdict(collections.Counter)
    for comparison in report.get('comparisons', []):
        if comparison.get('left') != 'OR' or comparison.get('right') != 'SDR':
            continue
        for finding in comparison.get('findings', []) + comparison.get('charts', []):
            item = found[finding.get('sheet')]
            item['observations'] += 1
            item['pixel_comparisons'] += finding.get('pixels_compared') is True
            item['unproved_capture_extent_exclusions'] += finding.get('capture_extent_ignored') is True
            item['differences'] += any(finding.get(k) is True for k in (
                'pixels_differ', 'geometry_differs', 'rendering_differs', 'presence_differs'))
    return {name: dict(value) for name, value in found.items()}

def choose_status(supported, identical, evidence, current_native=False, differences=False):
    if not supported:
        return 'no_supported_producer_output'
    if current_native:
        return 'native_current_workflow_completed_with_findings' if differences else 'native_current_workflow_completed_no_differences'
    if identical:
        return 'input_byte_identity_verified_native_status_separate'
    if evidence:
        return 'retained_evidence_requires_scope_qualification'
    return 'awaiting_evidence_or_native_comparison'

def run():
    identities, identity_source = snapshot('verified-unchanged-inputs-20261201.jsonl.gz')
    archives, archive_source = snapshot('qualified-archive-evidence-20261201-r3.jsonl.gz')
    natives, native_source = snapshot('qualified-native-receipts-20261201.jsonl.gz')
    recent, recent_source = snapshot('qualified-recent-native-20261201.jsonl.gz')
    certificates, certificate_source = snapshot('qualified-reuse560-20261201.jsonl.gz')
    native_identities, native_identity_source = snapshot('qualified-native-identities-20261201.jsonl.gz')
    native_com_identities, native_com_identity_source = snapshot('qualified-native-com-identities-20261201.jsonl.gz')
    native_identities += native_com_identities
    attempts, attempts_source = snapshot('native-attempt-ledger-20261201.jsonl.gz')
    attempts_by_input = collections.defaultdict(list)
    for attempt in attempts:
        attempts_by_input[(attempt['corpus'],attempt['name'])].append(attempt)
    native_identity_by_input = {(r['corpus'],r['name']):r for r in native_identities
                                if r.get('status')=='input_identity_and_native_original_rebuild_verified'}
    unchanged = {(r['corpus'], r['name']): r for r in identities if r.get('status') == 'byte_identity_verified'}
    evidence = collections.defaultdict(dict)
    for r in archives + natives + recent + certificates:
        if r.get('status') not in ('identities_and_retained_bundle_verified', 'input_and_bundle_verified', 'input_payload_and_bundle_verified'):
            continue
        key = (r['corpus'], r['name'])
        item = {k: r.get(k) for k in ('report', 'report_sha256', 'capture_policy', 'different_regions', 'original_sha256', 'candidate_sha256')}
        compatible = current_native_method(r)
        item.update(methodology_status='current_native_verified_workflow' if compatible else 'requires_scope_and_policy_qualification', researcher_reviewed=False)
        if compatible:
            item['sheet_observations'] = sheet_observations(json.loads(Path(r['report']).read_bytes()))
        previous = evidence[key].get(r['report_sha256'])
        if compatible or previous is None:
            evidence[key][r['report_sha256']] = item
    counts = collections.Counter()
    corpus = collections.defaultdict(collections.Counter)
    sheet_counts = collections.Counter()
    target = BASE / 'coverage-matrix-20261201-r2.jsonl.gz'
    pending = target.with_name(target.name + f'.{os.getpid()}.pending')
    with gzip.open(BASE / 'all-corpus-validation-inventory-20261201.jsonl.gz', 'rt', encoding='utf-8') as source, gzip.open(pending, 'wt', encoding='utf-8') as output:
        for line in source:
            row = json.loads(line)
            key = (row['corpus'], row['name'])
            matched = list(evidence.get(key, {}).values())
            for record in matched:
                if (record['original_sha256'], record['candidate_sha256']) != (row.get('original_sha256'), row.get('sheetshrink_sha256')):
                    raise ValueError('Evidence identity does not match the cohort')
            proof = unchanged.get(key)
            if proof and not row.get('frozen_byte_identity'):
                raise ValueError('Fresh byte-identity proof contradicts cohort')
            current = [r for r in matched if r['methodology_status'] == 'current_native_verified_workflow']
            status = choose_status(bool(row.get('sheetshrink')), bool(proof), bool(matched),
                                   bool(current), any(r['different_regions'] for r in current))
            extent_review = any(
                observation.get('unproved_capture_extent_exclusions', 0)
                for record in current for observation in record.get('sheet_observations', {}).values())
            row['capture_extent_review_required'] = extent_review
            native_identity = native_identity_by_input.get(key)
            if native_identity:
                if native_identity['original_sha256'] != row.get('original_sha256') or native_identity['candidate_sha256'] != row.get('sheetshrink_sha256'):
                    raise ValueError('Native identity proof differs from cohort')
                for artifact, digest_key in [('receipt','receipt_sha256'),('report','report_sha256')]:
                    if hashlib.sha256(Path(native_identity[artifact]).read_bytes()).hexdigest() != native_identity[digest_key]:
                        raise ValueError('Native identity artifact changed since qualification')
                bundle = Path(native_identity['report']).parent / 'bundle.json'
                if hashlib.sha256(bundle.read_bytes()).hexdigest() != native_identity['bundle_sha256']:
                    raise ValueError('Native identity bundle changed since qualification')
                if not proof or native_identity.get('paired_pixel_comparison_performed') is not False:
                    raise ValueError('Native identity evidence requires exact bytes and separate pixel scope')
            history = attempts_by_input.get(key, [])
            for attempt in history:
                if (attempt['original_sha256'],attempt['candidate_sha256']) != (row.get('original_sha256'),row.get('sheetshrink_sha256')):
                    raise ValueError('Native attempt identity differs from cohort')
            row['native_attempt_history'] = history
            row['native_identity_evidence'] = native_identity
            row['native_comparison_result'] = status if current else None
            if native_identity and not current:
                status = 'identity_verified_native_original_rebuilt_duplicate_omitted'
                if any(sheet.get('issue') for sheet in row.get('worksheets', [])):
                    status = 'native_identity_done_sheet_declarations_unresolved'
            if extent_review and status == 'native_current_workflow_completed_no_differences':
                status = 'native_capture_extent_requires_review'
            if current and any(s.get('issue') for s in row.get('worksheets', [])):
                status = 'native_comparison_done_sheet_declarations_unresolved'
            if history and not current and not native_identity and row.get('sheetshrink'):
                opening = any(attempt['status']=='native_opening_requires_investigation' for attempt in history)
                status = 'native_opening_requires_investigation' if opening else 'native_attempt_requires_investigation'
                if proof:
                    status = 'input_identity_verified_' + status
            row['sheetshrink_validation_status'] = status
            row['evidence_candidates'] = matched
            row['byte_identity_proof'] = proof
            row['check_performance_status'] = 'pending_variant_and_evidence_inventory'
            for sheet in row.get('worksheets', []):
                observations = [r.get('sheet_observations', {}).get(sheet['name'], {}) for r in current]
                pixel_count = sum(r.get('pixel_comparisons', 0) for r in observations)
                different = any(r.get('differences', 0) for r in observations)
                extent_unproved = any(r.get('unproved_capture_extent_exclusions', 0) for r in observations)
                if sheet.get('issue'):
                    sheet_status = 'sheet_declaration_requires_investigation'
                elif native_identity and not current:
                    sheet_status = 'identity_verified_native_original_rebuilt_no_paired_pixels'
                elif current:
                    sheet_status = ('current_method_visual_review_required' if different else
                        'current_method_capture_extent_review_required' if extent_unproved else
                        'current_method_captures_no_differences' if pixel_count else
                        'current_method_no_pixel_observation')
                else:
                    sheet_status = status
                sheet['capture_extent_review_required'] = extent_unproved
                sheet['pixel_comparisons_recorded'] = pixel_count
                sheet['validation_status'] = sheet_status
                sheet_counts[sheet_status] += 1
            counts[status] += 1
            corpus[row['corpus']][status] += 1
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    publish_snapshot(pending, target)
    summary = {'status': 'coverage_reconciliation_snapshot', 'created': time.time(),
        'counts': dict(counts), 'corpora': {k: dict(v) for k,v in corpus.items()},
        'sheet_declarations': dict(sheet_counts), 'sources': [identity_source, archive_source, native_source, recent_source, certificate_source, native_identity_source, native_com_identity_source, attempts_source],
        'output': str(target), 'output_sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'limitations': ['Unfinished source audits mean absence of evidence is provisional.',
            'Byte identity alone is not a native opening result; original-only native controls are not paired pixel comparisons.',
            'Matching archived inputs and intact artifacts do not establish current capture-plan equivalence.',
            'All unresolved findings remain open. No human-review designation was assigned.']}
    summary_path = BASE / 'coverage-matrix-20261201-r2-summary.json'
    pending_summary = summary_path.with_name(summary_path.name + f'.{os.getpid()}.pending')
    pending_summary.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    publish_snapshot(pending_summary, summary_path)
    print(json.dumps(summary, indent=2))

def publish_snapshot(pending, target):
    # Windows readers may briefly hold the existing snapshot open.
    for attempt in range(20):
        try:
            pending.replace(target)
            return
        except PermissionError:
            time.sleep(0.1 * (attempt + 1))
    raise RuntimeError(f'Cannot publish completed snapshot: {target}')


if __name__ == '__main__':
    import msvcrt
    # The live coordinator and a manual refresh must never write simultaneously.
    with (BASE / 'coverage-matrix-build.lock').open('a+b') as lock:
        lock.seek(0, os.SEEK_END)
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        deadline = time.monotonic() + 180
        while True:
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError as error:
                if error.errno not in (13, 36) or time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
        try:
            run()
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
