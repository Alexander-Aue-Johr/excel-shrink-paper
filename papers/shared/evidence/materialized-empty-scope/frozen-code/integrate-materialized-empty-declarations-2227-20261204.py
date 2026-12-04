"""Attach tested empty-sheet scope evidence through the existing declaration adapter."""
import collections
import copy
import gzip
import hashlib
import json
from pathlib import Path
import zipfile
import materialized_empty_sheet_scope_2220 as scope
from native_direct_declaration_coverage import attach_declaration_evidence, declaration_pair_matches
from producer_revision_evidence import record_digest

BASE = Path(__file__).parent
SOURCE = BASE / 'coverage-matrix-border-padding-1919-20261204-r7.jsonl.gz'
OUTPUT = BASE / 'coverage-matrix-border-padding-1919-20261204-r8.jsonl.gz'
LEDGER = BASE / 'qualified-materialized-empty-declarations-2227-20261204.jsonl.gz'
PROOF = BASE / 'materialized-empty-declaration-integration-2227-20261204.json'


def rows(path):
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        yield from map(json.loads, stream)


def payloads(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        return {name:hashlib.sha256(archive.read(name)).hexdigest() for name in names}


def main():
    assert not any(path.exists() for path in (OUTPUT, LEDGER, PROOF, OUTPUT.with_suffix('.partial')))
    replay_path = BASE / 'materialized-empty-sheet-scope-replay-2225-20261204.json'
    replay = json.loads(replay_path.read_bytes())
    assert replay['matrix_sha256'] == scope.digest(SOURCE)
    assert replay['helper_sha256'] == scope.digest(BASE / 'materialized_empty_sheet_scope_2220.py')
    controls_path = BASE / 'materialized-empty-scope-controls-2221-20261204.json'
    controls = json.loads(controls_path.read_bytes())
    assert scope.digest(controls_path) == replay['controls_sha256']
    assert controls['baseline']['scope_resolved'] and len(controls['negative_controls']) == 29
    assert all(not item['result']['scope_resolved'] for item in controls['negative_controls'])
    selected = {(item['corpus'],item['name']):(index,item) for index,item in enumerate(replay['records'])
                if item['result']['scope_resolved']}
    assert len(selected) == replay['accepted_workbooks'] == 35
    native_ledger = BASE / 'atlas043-completion-records-2203-20261204.jsonl.gz'
    preparation = json.loads((BASE / 'atlas043-preparation-2203-20261204.json').read_bytes())
    assert scope.digest(native_ledger) == preparation['completion_ledger_sha256']
    native = collections.defaultdict(list)
    for record in rows(native_ledger):
        native[(record['original_sha256'],record['candidate_sha256'],record['report_sha256'])].append(record)
    state_path = BASE / 'qualified-recovered-border-padding-payload-reuse-2173-20261204-state.json'
    assert scope.digest(state_path) == 'a14c7beae92e37e6c9e916d477630ccf7f72358cb56fd6ea34e79b7be152a272'
    state = json.loads(state_path.read_bytes())
    certificate_path = Path(state['output'])
    assert state['status'] == 'closed' and scope.digest(certificate_path) == state['output_sha256']
    certificates = collections.defaultdict(list)
    for certificate in rows(certificate_path):
        base = certificate['base_record']
        certificates[(certificate['corpus'],certificate['name'],base['candidate_sha256'],base['report_sha256'])].append(certificate)
    changed = []
    qualified = []
    negatives = 0
    counts = collections.Counter()
    examined = 0
    with gzip.open(OUTPUT.with_suffix('.partial'), 'xt', encoding='utf-8') as target:
        for row in rows(SOURCE):
            examined += 1
            before = copy.deepcopy(row)
            key = row['corpus'], row['name']
            if key in selected:
                index, observation = selected[key]
                evidence = observation['original_evidence']
                assert evidence in row['evidence_candidates']
                fresh = scope.qualify(row, evidence)
                assert fresh == observation['result'] and fresh['scope_resolved']
                for role in ('original','sheetshrink'):
                    assert scope.digest(Path(row[role])) == row[role + '_sha256']
                bases = native[(evidence['original_sha256'],evidence['candidate_sha256'],evidence['report_sha256'])]
                assert bases
                base = bases[0]
                receipt_path = Path(base['receipt'])
                assert scope.digest(receipt_path) == base['receipt_sha256']
                receipt = json.loads(receipt_path.read_bytes())
                assert all(receipt[phase]['returncode'] == 0 and receipt[phase]['job_counters']['active_processes'] == 0
                           for phase in ('native','retention'))
                record = dict(corpus=row['corpus'], name=row['name'], original_sha256=row['original_sha256'],
                              candidate_sha256=evidence['candidate_sha256'],
                              effective_candidate_sha256=row['sheetshrink_sha256'],
                              status='paired_native_empty_veryhidden_declarations_verified',
                              declaration_names=fresh['names'], receipt=str(receipt_path), receipt_sha256=base['receipt_sha256'],
                              source_audit=str(replay_path), source_audit_sha256=scope.digest(replay_path),
                              source_report=evidence['report'], source_report_sha256=evidence['report_sha256'],
                              source_record_index=index, scope_rule=scope.METHOD,
                              scope_rule_sha256=replay['helper_sha256'], paired_pixels=False,
                              new_native_execution_performed=False, researcher_reviewed=False)
                if evidence['candidate_sha256'] != row['sheetshrink_sha256']:
                    matches = [item for item in certificates[(*key,evidence['candidate_sha256'],evidence['report_sha256'])]
                               if item['lineage'] == row['producer_revision_lineage']
                               and item['base_record']['receipt_sha256'] == base['receipt_sha256']]
                    assert len(matches) == 1
                    certificate = matches[0]
                    observed = Path(evidence['report']).parent.parent / 'comparison/default.before-save.xlsx'
                    assert scope.digest(observed) == evidence['candidate_sha256']
                    left, right = payloads(observed), payloads(Path(row['sheetshrink']))
                    assert left == right
                    lineage = row['producer_revision_lineage']
                    record['producer_payload_identity_bridge'] = dict(
                        status='observed_declaration_candidate_and_current_payloads_identical',version=2,
                        observed_candidate_sha256=evidence['candidate_sha256'], current_candidate_sha256=row['sheetshrink_sha256'],
                        closed_audit_record_sha256=lineage['audit_record_sha256'], closed_audit_binding=lineage['closed_audit'],
                        source_native_payload_certificate_sha256=record_digest(certificate),
                        direct_observed_payload_bridge=certificate['direct_observed_payload_bridge'],
                        fresh_payload_map_sha256=record_digest(left), new_native_execution_performed=False)
                    for field in ('observed_candidate_sha256','current_candidate_sha256','prior_revision_candidate_sha256',
                                  'closed_audit_record_sha256','receipt_sha256','original_sha256'):
                        bad = copy.deepcopy(record)
                        bad['producer_payload_identity_bridge']['direct_observed_payload_bridge'][field] = '0'*64
                        assert not declaration_pair_matches(row, bad), field
                        negatives += 1
                assert declaration_pair_matches(row, record)
                for field in ('original_sha256','candidate_sha256','effective_candidate_sha256'):
                    bad = copy.deepcopy(record)
                    bad[field] = '0'*64
                    assert not declaration_pair_matches(row, bad), field
                    negatives += 1
                attach_declaration_evidence(row, record)
                assert row['evidence_candidates'] == before['evidence_candidates']
                # Audit every old top-level field and every worksheet field;
                # only declaration resolution and its derived statuses may change.
                allowed = {'sheetshrink_validation_status','native_comparison_result','native_declaration_evidence','worksheets'}
                for field, value in before.items():
                    if field not in allowed:
                        assert row[field] == value, (key,field)
                assert len(row['worksheets']) == len(before['worksheets'])
                sheet_allowed = {'validation_status','declaration_issue_resolution','declaration_evidence_source_sha256'}
                for a, b in zip(before['worksheets'],row['worksheets']):
                    assert a['name'] == b['name']
                    for field, value in a.items():
                        if field not in sheet_allowed:
                            assert b[field] == value, (key,a['name'],field)
                qualified.append(record)
                changed.append(dict(corpus=row['corpus'],name=row['name'],before=before['sheetshrink_validation_status'],
                                    after=row['sheetshrink_validation_status']))
            else:
                assert row == before
            counts[row['sheetshrink_validation_status']] += 1
            target.write(json.dumps(row,ensure_ascii=False)+'\n')
    assert examined == 40600 and len(changed) == len(qualified) == 35
    OUTPUT.with_suffix('.partial').replace(OUTPUT)
    with gzip.open(LEDGER, 'xt', encoding='utf-8') as stream:
        for record in qualified:
            stream.write(json.dumps(record)+'\n')
    proof = dict(status='tested_saved_empty_scopes_integrated_history_preserved', source_sha256=scope.digest(SOURCE),
                 output=str(OUTPUT), output_sha256=scope.digest(OUTPUT), rows=examined,
                 changed=changed, counts=dict(counts), ledger_sha256=scope.digest(LEDGER),
                 scope_replay_sha256=scope.digest(replay_path), helper_sha256=replay['helper_sha256'],
                 existing_declaration_adapter_sha256=scope.digest(BASE/'native_direct_declaration_coverage.py'),
                 completion_ledger_sha256=scope.digest(native_ledger), certificate_ledger_sha256=scope.digest(certificate_path),
                 negative_input_binding_controls=negatives, new_native_executions=0, researcher_reviewed=False,
                 scope='Existing native method and full-ZIP reuse qualifications remain unchanged. Only the exact empty materialized worksheet declarations receive scope evidence. All pixel findings, old failures, input identities and other obligations are preserved; no researcher or corpus-completion claim.')
    with PROOF.open('x',encoding='utf-8') as stream:
        json.dump(proof,stream,indent=2)
    print(json.dumps({key:value for key,value in proof.items() if key != 'changed'}))


if __name__ == '__main__':
    main()
