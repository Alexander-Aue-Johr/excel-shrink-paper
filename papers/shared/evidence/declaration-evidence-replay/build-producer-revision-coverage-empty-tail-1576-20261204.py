"""Reconcile a producer revision without changing what the native runs observed."""
import argparse
import collections
import gzip
import hashlib
import importlib.util
import json
import time
from pathlib import Path
from producer_revision_evidence import digest, record_digest
from native_direct_declaration_coverage import (
    DECLARATION_METHODS, attach_declaration_evidence, declaration_issue_unresolved,
)
from native_extent_revalidation import revalidate as revalidate_extents

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec = importlib.util.spec_from_file_location('coverage', BASE / 'build-coverage-matrix-v94-1012-20261203.py')
coverage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)


def declaration_admission(record, summary):
    """Bind each native property observation to its own admitted binary."""
    identity = record['runtime_admission_sha256']
    bindings = summary.get('runtime_admissions')
    if bindings is None:
        path = Path(summary['runtime_admission'])
    else:
        if identity not in bindings:
            raise ValueError('Declaration record has no bound runtime admission')
        path = Path(bindings[identity])
    allowed = {BASE / name for name in (
        'runtime-native-worksheet-inventory-v74-admission-20261202.json',
        'runtime-close-deadline-v75-admission-20261202.json',
        'runtime-solid-empty-tail-v80-admission-20261202.json',
        'runtime-overwide-column-v82-admission-320-20261202.json',
        'runtime-stored-print-metadata-v83-admission-482-20261203.json',
        'runtime-atlas-diagnostic-display-v88-admission-20261203.json',
        'runtime-png-partition-v94-admission-1011-20261203.json')}
    if path.resolve() not in {p.resolve() for p in allowed} or digest(path) != identity:
        raise ValueError('Declaration admission path or bytes do not match the record')
    return path


def read_rows(path):
    raw = Path(path).read_bytes()
    return [json.loads(line) for line in gzip.decompress(raw).splitlines()], hashlib.sha256(raw).hexdigest()


def verify_original_identity(row, previous):
    if row.get('original_sha256') == previous.get('original_sha256'):
        return
    # Older unsupported-input entries did not record a source hash. Enrich
    # their identity only; never use this path to rebind an observed report.
    if (previous.get('original_sha256') is not None
            or not row.get('original_sha256')
            or row.get('sheetshrink') or previous.get('sheetshrink')
            or previous.get('sheetshrink_validation_status') != 'no_supported_producer_output'
            or str(Path(row['original'])) != str(Path(previous['original']))
            or previous.get('evidence_candidates')
            or previous.get('native_identity_evidence')
            or previous.get('native_attempt_history')):
        raise ValueError('Producer revision changes the original identity')
    if digest(row['original']) != row['original_sha256']:
        raise ValueError('Unsupported original identity enrichment failed fresh hashing')


def observation_item(record, method, certificate=None):
    item = {key:record.get(key) for key in ['report', 'report_sha256', 'capture_policy', 'different_regions', 'original_sha256', 'candidate_sha256']}
    item.update(methodology_status=method, researcher_reviewed=False,
                sheet_observations=coverage.sheet_observations(json.loads(Path(record['report']).read_bytes())))
    if certificate:
        item.update(effective_candidate_sha256=certificate['current_candidate_sha256'],
                    producer_payload_reuse_certificate_sha256=record_digest(certificate))
    return item


def retain_unqualified_observation_history(result):
    """Preserve historical observations without admitting them as current coverage."""
    history = {record_digest(item): item
               for item in result.get('unqualified_observation_history', [])}
    for item in result.get('evidence_candidates', []):
        if item.get('methodology_status') not in (
                'current_native_verified_workflow', 'native_reused_via_identical_zip_payloads'):
            history.setdefault(record_digest(item), item)
    if history:
        result['unqualified_observation_history'] = list(history.values())


def merge_current_observations(existing, additions, row):
    """Keep every distinct qualified observation of these effective input bytes."""
    merged = {}
    for observation in [*existing, *additions]:
        if observation.get('methodology_status') not in (
                'current_native_verified_workflow', 'native_reused_via_identical_zip_payloads'):
            continue  # Retained separately; never count unqualified history as current coverage.
        effective = observation.get('effective_candidate_sha256', observation['candidate_sha256'])
        if (observation['original_sha256'] != row['original_sha256']
                or effective != row['sheetshrink_sha256']):
            raise ValueError('Qualified observation has foreign effective input identities')
        key = (observation['report_sha256'], observation['candidate_sha256'])
        previous = merged.get(key)
        if (previous and previous['methodology_status'] == 'current_native_verified_workflow'
                and observation['methodology_status'] == 'native_reused_via_identical_zip_payloads'):
            continue
        if (previous and previous['methodology_status'] == 'native_reused_via_identical_zip_payloads'
                and observation['methodology_status'] == 'native_reused_via_identical_zip_payloads'):
            # Refreshing an equivalent certificate does not replace the original
            # observation's established proof binding. Its raw facts must agree.
            facts = lambda item: {name: value for name, value in item.items()
                                  if name != 'producer_payload_reuse_certificate_sha256'}
            if facts(previous) != facts(observation):
                raise ValueError('Equivalent native aliases disagree on observation facts')
            continue
        merged[key] = observation
    return list(merged.values())


def attach_observations(result, observations, reused):
    different = any(item['different_regions'] for item in observations)
    prefix = 'producer_payload_reused_native' if reused else 'native_current_workflow_completed'
    status = prefix + ('_with_findings' if different else '_no_differences')
    revalidation = revalidate_extents(observations, result)
    extent = any(revalidation['remaining_by_sheet'].values())
    if revalidation['historical_by_sheet']:
        result['capture_extent_revalidation'] = revalidation
    declarations = any(declaration_issue_unresolved(sheet, result) for sheet in result.get('worksheets', []))
    if declarations:
        status = 'producer_revision_native_done_sheet_declarations_unresolved'
    elif extent:
        status = 'producer_revision_native_capture_extent_requires_review'
    result.update(sheetshrink_validation_status=status, native_comparison_result=status,
                  evidence_candidates=observations, capture_extent_review_required=extent)
    for sheet in result.get('worksheets', []):
        evidence = [item['sheet_observations'].get(sheet['name'], {}) for item in observations]
        sheet['pixel_comparisons_recorded'] = sum(item.get('pixel_comparisons', 0) for item in evidence)
        sheet['capture_extent_review_required'] = revalidation['remaining_by_sheet'].get(sheet['name'], 0) > 0
        if declaration_issue_unresolved(sheet, result):
            sheet_status = 'sheet_declaration_requires_investigation'
        elif sheet.get('issue'):
            method = result['native_declaration_evidence']['status']
            sheet_status = DECLARATION_METHODS[method][1]
        elif any(item.get('differences', 0) for item in evidence):
            sheet_status = 'visual_review_required'
        elif sheet['capture_extent_review_required']:
            sheet_status = 'capture_extent_review_required'
        elif reused and sheet['pixel_comparisons_recorded']:
            sheet_status = 'payload_reused_native_captures_no_differences'
        elif sheet['pixel_comparisons_recorded']:
            sheet_status = 'current_method_captures_no_differences'
        else:
            sheet_status = 'qualified_native_workflow_no_pixel_observation'
        sheet['validation_status'] = sheet_status



def attach_current_attempts(result, records, row):
    """Record failed attempts without downgrading a qualified completed comparison."""
    if not records:
        return
    history = {}
    for record in [*result.get('native_attempt_history', []), *records]:
        if (record['original_sha256'], record['candidate_sha256']) != (
                row['original_sha256'], row['sheetshrink_sha256']):
            raise ValueError('Native attempt has foreign input identities')
        history[record_digest(record)] = record
    result['native_attempt_history'] = list(history.values())
    pending_statuses = {
        'awaiting_evidence_or_native_comparison',
        'payload_identity_reuse_not_yet_admitted',
        'retained_evidence_requires_scope_qualification',
        'changed_output_requires_native_repeat',
        'native_attempt_requires_investigation',
        'native_opening_requires_investigation',
        'native_infrastructure_requires_investigation',
    }
    if result['sheetshrink_validation_status'] not in pending_statuses:
        return
    statuses = {record['status'] for record in history.values()}
    status = 'native_attempt_requires_investigation'
    if 'native_infrastructure_requires_investigation' in statuses:
        status = 'native_infrastructure_requires_investigation'
    elif 'native_opening_requires_investigation' in statuses:
        status = 'native_opening_requires_investigation'
    result['sheetshrink_validation_status'] = status


def attach_native_identity(result, record):
    """Keep exact-input native controls distinct from paired pixel observations."""
    expected = (result['original_sha256'], result['sheetshrink_sha256'])
    if expected[0] != expected[1] or expected != (record['original_sha256'], record['candidate_sha256']):
        raise ValueError('Native identity control does not bind this exact input pair')
    if (record.get('status') != 'input_identity_and_native_original_rebuild_verified'
            or record.get('paired_pixel_comparison_performed') is not False
            or record.get('native_original_opening_and_rebuild_verified') is not True):
        raise ValueError('Native identity control has an incompatible evidence scope')
    for artifact in ['report', 'receipt']:
        if digest(record[artifact]) != record[artifact + '_sha256']:
            raise ValueError('Native identity artifact changed after qualification')
    report_path = Path(record['report'])
    if digest(report_path.parent / 'bundle.json') != record['bundle_sha256']:
        raise ValueError('Native identity bundle changed after qualification')
    receipt = json.loads(Path(record['receipt']).read_text())
    report = json.loads(report_path.read_text())
    if record.get('native_adapter') == 'paired_workflow_original_full_rebuild':
        from paired_workflow_identity_evidence import verify_paired_identity_facts
        admission_path = BASE / 'runtime-png-partition-v94-admission-1011-20261203.json'
        if (Path(record['runtime_admission']).resolve() != admission_path.resolve()
                or digest(admission_path) != record['runtime_admission_sha256']):
            raise ValueError('Paired identity runtime admission changed')
        admission = json.loads(admission_path.read_bytes())
        if (admission['status'] != 'qualified_for_local_production'
                or digest(admission['qualification_proof']) != admission['qualification_proof_sha256']
                or digest(BASE / 'runtime-png-partition-v94-1005-20261203.json') != admission['build_manifest_sha256']):
            raise ValueError('Paired identity native qualification changed')
        verify_paired_identity_facts(record, receipt, report, admission['binary_sha256'])
    else:
        if receipt['job_counters']['active_processes'] != 0 or receipt['returncode'] not in (0, 1):
            raise ValueError('Native identity batch did not close its owned job')
        if (report['input_identity_sha256'] != expected[0]
                or report['native_original_opening_and_rebuild_verified'] is not True
                or report['paired_pixel_comparison_performed'] is not False):
            raise ValueError('Native identity report contradicts the qualified record')
    for path, fingerprint in record['file_fingerprints'].items():
        info = Path(path).stat()
        if {'bytes':info.st_size, 'mtime_ns':info.st_mtime_ns} != fingerprint:
            raise ValueError('Native identity dependency changed after qualification')
    materialization = report.get('sheet_inventory_resolution')
    if materialization is not None:
        if materialization.get('status') != 'native_identity_unbound_empty_veryhidden_materialization_verified':
            raise ValueError('Unknown native identity sheet-inventory resolution')
        declaration_record = dict(
            corpus=result['corpus'], name=result['name'], original_sha256=expected[0],
            candidate_sha256=expected[1],
            status='native_identity_empty_veryhidden_materialization_verified',
            declaration_names=[sheet['name'] for sheet in materialization['sheets']],
            source_audit=record['report'], source_audit_sha256=record['report_sha256'],
            paired_pixels=False, researcher_reviewed=False)
        attach_declaration_evidence(result, declaration_record)
    status = 'identity_verified_native_original_rebuilt_duplicate_omitted'
    if any(declaration_issue_unresolved(sheet, result) for sheet in result.get('worksheets', [])):
        status = 'native_identity_done_sheet_declarations_unresolved'
    prior_identity = result.get('native_identity_evidence')
    if prior_identity and prior_identity != record:
        history = list(result.get('native_identity_history', []))
        if prior_identity not in history:
            history.append(prior_identity)
        result['native_identity_history'] = history
    result.update(native_identity_evidence=record,
                  byte_identity_proof={'status':'byte_identity_verified',
                                       'original_sha256':expected[0], 'candidate_sha256':expected[1],
                                       'source':'qualified_current_revision_native_identity_control'})
    observations = result.get('evidence_candidates', [])
    qualified_observations = [item for item in observations if item.get('methodology_status') in (
        'current_native_verified_workflow', 'native_reused_via_identical_zip_payloads')]
    if qualified_observations:
        # Identical inputs do not erase renderer or volatile-formula observations.
        # Keep their review state and worksheet pixel counts alongside the identity proof.
        reused = not any(item['methodology_status'] == 'current_native_verified_workflow'
                         for item in qualified_observations)
        attach_observations(result, qualified_observations, reused)
        result['evidence_candidates'] = observations
        return
    result.update(
                  sheetshrink_validation_status=status, native_comparison_result=status,
                  capture_extent_review_required=False)
    for sheet in result.get('worksheets', []):
        sheet.update(pixel_comparisons_recorded=0, capture_extent_review_required=False,
                     validation_status='sheet_declaration_requires_investigation' if declaration_issue_unresolved(sheet, result)
                     else 'identity_verified_native_original_rebuilt_no_paired_pixels')


def verify_certificate_revision(certificate, row):
    """Keep the observed candidate distinct from the immediately preceding revision."""
    lineage = row['producer_revision_lineage']
    if (certificate['original_sha256'] != row['original_sha256']
            or certificate['current_candidate_sha256'] != row['sheetshrink_sha256']
            or certificate['lineage'] != lineage):
        raise ValueError('Producer alias does not bind this revision row')
    if certificate.get('version', 1) == 1:
        if certificate['observed_candidate_sha256'] != row['prior_sheetshrink_sha256']:
            raise ValueError('Legacy producer alias skips a revision without direct payload proof')
        return
    if certificate['version'] != 2:
        raise ValueError('Unknown producer payload certificate version')
    bridge = certificate['direct_observed_payload_bridge']
    if (bridge['status'] != 'actual_observed_and_current_candidate_payloads_identical'
            or bridge['original_sha256'] != row['original_sha256']
            or bridge['observed_candidate_sha256'] != certificate['observed_candidate_sha256']
            or bridge['prior_revision_candidate_sha256'] != row['prior_sheetshrink_sha256']
            or bridge['current_candidate_sha256'] != row['sheetshrink_sha256']
            or bridge['closed_audit_record_sha256'] != lineage['audit_record_sha256']
            or bridge['new_native_execution_performed'] is not False):
        raise ValueError('Direct observed payload proof does not bind this producer revision')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inventory', type=Path, default=BASE / 'all-corpus-validation-inventory-v55-staged-20261201.jsonl.gz')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--prior-coverage', type=Path, default=BASE / 'coverage-matrix-20261201-r2.jsonl.gz')
    parser.add_argument('--certificate-state', type=Path, action='append', default=[])
    parser.add_argument('--native-ledger', type=Path)
    parser.add_argument('--identity-ledger', type=Path)
    parser.add_argument('--declaration-ledger', type=Path)
    parser.add_argument('--attempt-ledger', type=Path)
    args = parser.parse_args()
    assert not args.output.exists()
    prior_rows, prior_sha = read_rows(args.prior_coverage)
    prior = {(row['corpus'], row['name']):row for row in prior_rows}
    rows, inventory_sha = read_rows(args.inventory)
    certificates = []
    certificate_sources = []
    certificate_states = [BASE / (name + '-state.json') for name in [
        'qualified-v55-producer-payload-reuse-20261201',
        'qualified-datagov-producer-payload-reuse-v64-20261201',
    ]] + args.certificate_state
    for state_path in certificate_states:
        if not state_path.exists():
            if state_path in args.certificate_state:
                raise ValueError('Requested producer certificate state is missing')
            continue
        state = json.loads(state_path.read_text())
        if state['status'] != 'closed':
            if state_path in args.certificate_state:
                raise ValueError('Requested producer certificates are not closed')
            continue
        certificates_path = Path(state.get('output', str(state_path).removesuffix('-state.json') + '.jsonl.gz'))
        if digest(certificates_path) != state['output_sha256']:
            raise ValueError('Closed producer payload-reuse certificates changed')
        source_rows, source_sha = read_rows(certificates_path)
        if state_path in args.certificate_state and any(
                certificate.get('inventory_sha256') != inventory_sha
                for certificate in source_rows):
            raise ValueError('Requested producer certificates belong to another inventory')
        certificates.extend(source_rows)
        certificate_sources.append(dict(path=str(certificates_path), sha256=source_sha))
    aliases = collections.defaultdict(list)
    rejected_certificates = []
    for certificate in certificates:
        key = (certificate['corpus'], certificate['name'], certificate['current_candidate_sha256'])
        base = certificate['base_record']
        if (certificate['status'] != 'producer_payload_identity_and_native_base_verified'
                or base['candidate_sha256'] != certificate['observed_candidate_sha256']
                or base['original_sha256'] != certificate['original_sha256']):
            raise ValueError('Producer payload-reuse certificate identity does not bind its native base')
        if not coverage.current_native_method(base):
            rejected_certificates.append(dict(corpus=certificate['corpus'], name=certificate['name'],
                certificate_sha256=record_digest(certificate), reason='Native base does not meet the current method and complete-job-exit requirements'))
            continue
        aliases[key].append(certificate)
    native_path = args.native_ledger or BASE / 'qualified-producer-revision-native-20261201.jsonl.gz'
    attempts_path = args.attempt_ledger or BASE / 'producer-revision-native-attempt-ledger-20261201.jsonl.gz'
    if args.attempt_ledger:
        summary_path = attempts_path.with_name(attempts_path.name.removesuffix('.jsonl.gz') + '-summary.json')
        summary = json.loads(summary_path.read_text())
        if summary['inventory_sha256'] != inventory_sha:
            raise ValueError('Native attempt ledger belongs to a different producer inventory')
    attempts = collections.defaultdict(list)
    attempts_sha = None
    if attempts_path.exists():
        records, attempts_sha = read_rows(attempts_path)
        for record in records:
            if args.attempt_ledger:
                for artifact in ('receipt', 'failure'):
                    if record.get(artifact) and digest(record[artifact]) != record[artifact + '_sha256']:
                        raise ValueError('Native attempt artifact changed after inventory')
            attempts[(record['corpus'], record['name'], record['candidate_sha256'])].append(record)
    native = collections.defaultdict(list)
    native_sha = None
    if native_path.exists():
        records, native_sha = read_rows(native_path)
        for record in records:
            if coverage.current_native_method(record):
                native[(record['corpus'], record['name'], record['candidate_sha256'])].append(record)
    identity_path = args.identity_ledger or BASE / 'qualified-producer-revision-native-identities-20261201.jsonl.gz'
    identity_records = {}
    identity_sha = None
    skipped_identity_ledger = None
    if identity_path.exists():
        identity_summary = json.loads(identity_path.with_name(
            identity_path.name.removesuffix('.jsonl.gz') + '-summary.json').read_text())
        if (identity_summary['producer_revision_inventory'] != str(args.inventory)
                or identity_summary['producer_revision_inventory_sha256'] != inventory_sha):
            if args.identity_ledger:
                raise ValueError('Native identity ledger belongs to a different producer inventory')
            # A default ledger scoped to another revision is not evidence for this one.
            skipped_identity_ledger = str(identity_path)
        else:
            records, identity_sha = read_rows(identity_path)
            identity_records = {(r['corpus'],r['name'],r['candidate_sha256']):r for r in records}
            if len(identity_records) != len(records):
                raise ValueError('Duplicate revision native identity records')
    declaration_records = {}
    declaration_sha = None
    declaration_summary = None
    if args.declaration_ledger:
        declaration_summary = json.loads(args.declaration_ledger.with_name(
            args.declaration_ledger.name.removesuffix('.jsonl.gz') + '-summary.json').read_text())
        if (declaration_summary['status'] != 'exact_input_native_property_snapshot_qualified'
                or declaration_summary['inventory'] != str(args.inventory)
                or declaration_summary['inventory_sha256'] != inventory_sha):
            raise ValueError('Native declaration ledger belongs to another inventory')
        declarations, declaration_sha = read_rows(args.declaration_ledger)
        if declaration_sha != declaration_summary['output_sha256']:
            raise ValueError('Native declaration ledger changed after qualification')
        declaration_records = {(record['corpus'], record['name'], record['candidate_sha256']): record
                               for record in declarations}
        if len(declaration_records) != len(declarations):
            raise ValueError('Duplicate native declaration records')
    counts = collections.Counter()
    with gzip.open(args.output.with_suffix('.pending'), 'wt', encoding='utf-8') as stream:
        for row in rows:
            key = (row['corpus'], row['name'])
            previous = prior[key]
            verify_original_identity(row, previous)
            if row.get('sheetshrink_sha256') == previous.get('sheetshrink_sha256'):
                result = dict(previous)
                result.update({k:v for k,v in row.items() if k != 'worksheets'})
                result['sheetshrink_validation_status'] = previous['sheetshrink_validation_status']
            else:
                lineage = row['producer_revision_lineage']
                if lineage['prior_candidate_sha256'] != previous['sheetshrink_sha256']:
                    raise ValueError('Producer revision does not follow the observed prior candidate')
                result = dict(row)
                result.update(evidence_candidates=[], native_identity_evidence=None, byte_identity_proof=None,
                              native_comparison_result=None,
                              sheetshrink_validation_status='payload_identity_reuse_not_yet_admitted' if lineage['zip_part_payloads_identical'] else 'changed_output_requires_native_repeat')
                # Keep the entire prior observation, including native property proofs.
                # Historical placement does not admit it for the new candidate.
                result['prior_revision_validation'] = dict(previous)
                result['prior_revision_validation']['scope'] = 'Historical candidate evidence only.'
                for sheet in result.get('worksheets', []):
                    sheet.update(validation_status=result['sheetshrink_validation_status'], pixel_comparisons_recorded=0)
            # New aliases also apply to an unchanged producer inventory. Keep
            # prior adverse observations and direct native evidence alongside them.
            retain_unqualified_observation_history(result)
            current_key = (*key, row.get('sheetshrink_sha256'))
            additions = []
            for certificate in aliases.get(current_key, []):
                if certificate['lineage'] != row.get('producer_revision_lineage'):
                    rejected_certificates.append(dict(
                        corpus=row['corpus'], name=row['name'],
                        certificate_sha256=record_digest(certificate),
                        reason='Historical certificate belongs to another producer lineage'))
                    continue
                verify_certificate_revision(certificate, row)
                additions.append(observation_item(certificate['base_record'], 'native_reused_via_identical_zip_payloads', certificate))
            if additions:
                observations = merge_current_observations(result.get('evidence_candidates', []), additions, row)
                direct_native = any(item['methodology_status'] == 'current_native_verified_workflow' for item in observations)
                attach_observations(result, observations, reused=not direct_native)
            # New native evidence also applies when the producer bytes did not change.
            # Keep prior qualified observations, including findings, alongside new repeats.
            actual = native.get((*key, row.get('sheetshrink_sha256')), [])
            if actual:
                if any(record['original_sha256'] != row['original_sha256'] for record in actual):
                    raise ValueError('Native revision record has a foreign original')
                additions = [observation_item(record, 'current_native_verified_workflow') for record in actual]
                observations = merge_current_observations(result.get('evidence_candidates', []), additions, row)
                attach_observations(result, observations, reused=False)
            declaration_record = declaration_records.get((*key, row.get('sheetshrink_sha256')))
            if declaration_record:
                from qualify_officejs_declaration_properties import qualify
                observed = qualify(row, declaration_record['receipt'], declaration_admission(declaration_record, declaration_summary))
                if observed != declaration_record:
                    raise ValueError('Native declaration properties changed after qualification')
                attach_declaration_evidence(result, declaration_record)
            identity_record = identity_records.get((*key, row.get('sheetshrink_sha256')))
            if identity_record:
                attach_native_identity(result, identity_record)
            attach_current_attempts(result, attempts.get((*key, row.get('sheetshrink_sha256')), []), row)
            counts[result['sheetshrink_validation_status']] += 1
            stream.write(json.dumps(result, ensure_ascii=False)+'\n')
    args.output.with_suffix('.pending').replace(args.output)
    proof = dict(created=time.time(), output=str(args.output), output_sha256=digest(args.output), counts=dict(counts),
                 inventory=str(args.inventory), inventory_sha256=inventory_sha,
                 prior_matrix=str(args.prior_coverage), prior_matrix_sha256=prior_sha,
                 payload_reuse_certificate_sources=certificate_sources, revision_native_records_sha256=native_sha,
                 rejected_payload_reuse_certificates=rejected_certificates,
                 revision_native_attempts_sha256=attempts_sha,
                 revision_native_attempts_path=str(attempts_path),
                 revision_native_identity_records_sha256=identity_sha,
                 revision_native_declaration_records_sha256=declaration_sha,
                 skipped_foreign_default_identity_ledger=skipped_identity_ledger,
                 reconciler_sha256=digest(Path(__file__)),
                 scope='Revision reconciliation only. Raw reports retain the observed candidate SHA; payload reuse has a separate effective candidate SHA. Data.gov remains prior revision if the selected inventory says so. No public artifacts changed.')
    args.output.with_name(args.output.name.removesuffix('.jsonl.gz')+'-proof.json').write_text(json.dumps(proof,indent=2))
    print(json.dumps(proof,indent=2))


if __name__ == '__main__':
    main()
