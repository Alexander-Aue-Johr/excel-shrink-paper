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

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec = importlib.util.spec_from_file_location('coverage', BASE / 'build-coverage-matrix-20261201.py')
coverage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)


def read_rows(path):
    raw = Path(path).read_bytes()
    return [json.loads(line) for line in gzip.decompress(raw).splitlines()], hashlib.sha256(raw).hexdigest()


def observation_item(record, method, certificate=None):
    item = {key:record.get(key) for key in ['report', 'report_sha256', 'capture_policy', 'different_regions', 'original_sha256', 'candidate_sha256']}
    item.update(methodology_status=method, researcher_reviewed=False,
                sheet_observations=coverage.sheet_observations(json.loads(Path(record['report']).read_bytes())))
    if certificate:
        item.update(effective_candidate_sha256=certificate['current_candidate_sha256'],
                    producer_payload_reuse_certificate_sha256=record_digest(certificate))
    return item


def attach_observations(result, observations, reused):
    different = any(item['different_regions'] for item in observations)
    prefix = 'producer_payload_reused_native' if reused else 'native_current_workflow_completed'
    status = prefix + ('_with_findings' if different else '_no_differences')
    extent = any(sheet.get('unproved_capture_extent_exclusions', 0)
                 for item in observations for sheet in item['sheet_observations'].values())
    declarations = any(sheet.get('issue') for sheet in result.get('worksheets', []))
    if declarations:
        status = 'producer_revision_native_done_sheet_declarations_unresolved'
    elif extent:
        status = 'producer_revision_native_capture_extent_requires_review'
    result.update(sheetshrink_validation_status=status, native_comparison_result=status,
                  evidence_candidates=observations, capture_extent_review_required=extent)
    for sheet in result.get('worksheets', []):
        evidence = [item['sheet_observations'].get(sheet['name'], {}) for item in observations]
        sheet['pixel_comparisons_recorded'] = sum(item.get('pixel_comparisons', 0) for item in evidence)
        sheet['capture_extent_review_required'] = any(item.get('unproved_capture_extent_exclusions', 0) for item in evidence)
        if sheet.get('issue'):
            sheet_status = 'sheet_declaration_requires_investigation'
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inventory', type=Path, default=BASE / 'all-corpus-validation-inventory-v55-staged-20261201.jsonl.gz')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert not args.output.exists()
    prior_rows, prior_sha = read_rows(BASE / 'coverage-matrix-20261201-r2.jsonl.gz')
    prior = {(row['corpus'], row['name']):row for row in prior_rows}
    rows, inventory_sha = read_rows(args.inventory)
    certificates = []
    certificate_sources = []
    for name in ['qualified-v55-producer-payload-reuse-20261201', 'qualified-datagov-producer-payload-reuse-v64-20261201']:
        state_path = BASE / (name + '-state.json')
        if not state_path.exists():
            continue
        state = json.loads(state_path.read_text())
        if state['status'] != 'closed':
            continue
        certificates_path = BASE / (name + '.jsonl.gz')
        if digest(certificates_path) != state['output_sha256']:
            raise ValueError('Closed producer payload-reuse certificates changed')
        source_rows, source_sha = read_rows(certificates_path)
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
    native_path = BASE / 'qualified-producer-revision-native-20261201.jsonl.gz'
    native = collections.defaultdict(list)
    native_sha = None
    if native_path.exists():
        records, native_sha = read_rows(native_path)
        for record in records:
            if coverage.current_native_method(record):
                native[(record['corpus'], record['name'], record['candidate_sha256'])].append(record)
    counts = collections.Counter()
    with gzip.open(args.output.with_suffix('.pending'), 'wt', encoding='utf-8') as stream:
        for row in rows:
            key = (row['corpus'], row['name'])
            previous = prior[key]
            if row.get('original_sha256') != previous.get('original_sha256'):
                raise ValueError('Producer revision changes the original identity')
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
                result['prior_revision_validation'] = {k:previous.get(k) for k in ['sheetshrink_sha256', 'sheetshrink_validation_status', 'evidence_candidates', 'native_identity_evidence', 'native_attempt_history']}
                result['prior_revision_validation']['scope'] = 'Historical candidate evidence only.'
                for sheet in result.get('worksheets', []):
                    sheet.update(validation_status=result['sheetshrink_validation_status'], pixel_comparisons_recorded=0)
                current_key = (*key, row['sheetshrink_sha256'])
                matching_aliases = aliases.get(current_key, [])
                observations = []
                for certificate in matching_aliases:
                    if (certificate['original_sha256'] != row['original_sha256']
                            or certificate['observed_candidate_sha256'] != row['prior_sheetshrink_sha256']
                            or certificate['lineage'] != lineage):
                        raise ValueError('Producer alias does not bind this revision row')
                    observations.append(observation_item(certificate['base_record'], 'native_reused_via_identical_zip_payloads', certificate))
                if observations:
                    attach_observations(result, observations, reused=True)
                actual = native.get(current_key, [])
                if actual:
                    if any(record['original_sha256'] != row['original_sha256'] for record in actual):
                        raise ValueError('Native revision record has a foreign original')
                    attach_observations(result, [observation_item(record, 'current_native_verified_workflow') for record in actual], reused=False)
            counts[result['sheetshrink_validation_status']] += 1
            stream.write(json.dumps(result, ensure_ascii=False)+'\n')
    args.output.with_suffix('.pending').replace(args.output)
    proof = dict(created=time.time(), output=str(args.output), output_sha256=digest(args.output), counts=dict(counts),
                 inventory=str(args.inventory), inventory_sha256=inventory_sha, prior_matrix_sha256=prior_sha,
                 payload_reuse_certificate_sources=certificate_sources, revision_native_records_sha256=native_sha,
                 rejected_payload_reuse_certificates=rejected_certificates,
                 scope='Revision reconciliation only. Raw reports retain the observed candidate SHA; payload reuse has a separate effective candidate SHA. Data.gov remains prior revision if the selected inventory says so. No public artifacts changed.')
    args.output.with_name(args.output.name.removesuffix('.jsonl.gz')+'-proof.json').write_text(json.dumps(proof,indent=2))
    print(json.dumps(proof,indent=2))


if __name__ == '__main__':
    main()
