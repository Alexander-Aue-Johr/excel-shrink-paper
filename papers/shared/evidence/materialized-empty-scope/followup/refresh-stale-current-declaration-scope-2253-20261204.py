"""Refresh stale declaration evidence from already-qualified exact current native pairs."""
import collections
import copy
import gzip
import json
from pathlib import Path
from native_direct_declaration_coverage import attach_declaration_evidence, declaration_issue_unresolved
from producer_revision_evidence import digest
from qualify_officejs_declaration_properties import qualify

BASE = Path(__file__).parent
SOURCE = BASE/'coverage-matrix-border-padding-1919-20261204-r9.jsonl.gz'
OUTPUT = BASE/'coverage-matrix-border-padding-1919-20261204-r10.jsonl.gz'
PROOF = BASE/'stale-declaration-scope-refresh-2253-20261204.json'


def rows(path):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        yield from map(json.loads,stream)


def refresh(row, record):
    result = copy.deepcopy(row)
    previous = result.get('native_declaration_evidence')
    if previous and previous != record:
        history = list(result.get('native_declaration_history',[]))
        if previous not in history:
            history.append(previous)
        result['native_declaration_history'] = history
    attach_declaration_evidence(result,record)
    return result


def audit(before, after):
    allowed = {'native_declaration_evidence','native_declaration_history','native_comparison_result',
               'sheetshrink_validation_status','worksheets'}
    for key,value in before.items():
        if key not in allowed:
            assert after[key]==value, key
    assert not(set(after)-set(before)-allowed)
    prior_history = before.get('native_declaration_history',[])
    assert after.get('native_declaration_history',[])[:len(prior_history)]==prior_history
    old = before.get('native_declaration_evidence')
    if old and old!=after.get('native_declaration_evidence'):
        assert old in after['native_declaration_history']
    assert len(before['worksheets'])==len(after['worksheets'])
    allowed_sheet = {'validation_status','declaration_issue_resolution','declaration_evidence_source_sha256'}
    for a,b in zip(before['worksheets'],after['worksheets']):
        assert a['name']==b['name']
        for key,value in a.items():
            if key not in allowed_sheet:
                assert b[key]==value, (a['name'],key)


def main():
    assert not OUTPUT.exists() and not PROOF.exists()
    prior_proof_path = BASE/'current-native-property-integration-2245-20261204.json'
    prior_proof = json.loads(prior_proof_path.read_bytes())
    assert digest(SOURCE)==prior_proof['output_sha256']
    native_path = BASE/'qualified-current-runtime108-snapshot-2242-20261204.jsonl.gz'
    assert digest(native_path)==prior_proof['native_snapshot_sha256']
    records = collections.defaultdict(list)
    for record in rows(native_path):
        if record['rebuilt_comparison_present']:
            records[(record['corpus'],record['name'],record['candidate_sha256'],record['report_sha256'])].append(record)
    admission = BASE/'runtime-column-v108-admission-2105-20261204.json'
    changed = []
    rejected = []
    counts = collections.Counter()
    negatives = 0
    examined = 0
    with gzip.open(OUTPUT.with_suffix('.partial'),'xt',encoding='utf-8') as stream:
        for row in rows(SOURCE):
            examined += 1
            before = copy.deepcopy(row)
            if row['sheetshrink_validation_status']=='producer_revision_native_done_sheet_declarations_unresolved':
                assert any(declaration_issue_unresolved(sheet,row) for sheet in row.get('worksheets',[]))
                for evidence in row['evidence_candidates']:
                    key = row['corpus'],row['name'],row['sheetshrink_sha256'],evidence['report_sha256']
                    for record in records.get(key,[]):
                        assert evidence['candidate_sha256']==record['candidate_sha256']==row['sheetshrink_sha256']
                        current = qualify(row,Path(record['receipt']),admission)
                        for field in ('original_sha256','candidate_sha256'):
                            bad = copy.deepcopy(current)
                            bad[field]='0'*64
                            try:
                                refresh(row,bad)
                            except ValueError:
                                negatives += 1
                            else:
                                raise AssertionError(field)
                        bad = copy.deepcopy(current)
                        bad['declaration_names']=[]
                        try:
                            refresh(row,bad)
                        except ValueError:
                            negatives += 1
                        else:
                            raise AssertionError('missing declaration names')
                        row = refresh(row,current)
                        assert refresh(row,current)==row, 'Repeated attachment changed history'
                        assert not any(declaration_issue_unresolved(sheet,row) for sheet in row['worksheets'])
                        audit(before,row)
                        changed.append(dict(corpus=row['corpus'],name=row['name'],before=before['sheetshrink_validation_status'],
                                            after=row['sheetshrink_validation_status'],current_record=current,
                                            old_evidence_preserved_in_history=True,idempotent=True))
                        break
                    if row!=before:
                        break
                if row==before:
                    rejected.append(dict(corpus=row['corpus'],name=row['name'],reason='No direct current native property source in the frozen snapshot'))
            else:
                assert row==before
            counts[row['sheetshrink_validation_status']] += 1
            stream.write(json.dumps(row,ensure_ascii=False)+'\n')
    assert examined==40600 and len(changed)==1 and not rejected
    OUTPUT.with_suffix('.partial').replace(OUTPUT)
    proof = dict(status='stale_scope_refreshed_from_actual_current_native_properties',rows=examined,
                 source_sha256=digest(SOURCE),output=str(OUTPUT),output_sha256=digest(OUTPUT),
                 changed=changed,rejected=rejected,counts=dict(counts),negative_binding_controls=negatives,
                 prior_integration_sha256=digest(prior_proof_path),native_snapshot_sha256=digest(native_path),
                 qualifier_sha256=digest(BASE/'qualify_officejs_declaration_properties.py'),
                 new_native_executions=0,researcher_reviewed=False,
                 scope='One stale producer-audit binding is replaced by an exact current native property record; its complete old evidence remains in history. All pixel findings, other observations and failures remain unchanged. No completed corpus, stability or researcher-review claim.')
    with PROOF.open('x',encoding='utf-8') as stream:
        json.dump(proof,stream,indent=2)
    print(json.dumps({key:value for key,value in proof.items() if key not in ('changed','counts')}))


if __name__=='__main__':
    main()
