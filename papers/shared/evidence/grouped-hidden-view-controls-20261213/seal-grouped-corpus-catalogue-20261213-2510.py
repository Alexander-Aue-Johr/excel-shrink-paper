"""Seal actual source-qualified corpus views without changing primary coverage."""
import gzip
import json
from pathlib import Path
import time

from grouped_full_workflow_evidence_v1 import verify_workflow
from grouped_view_full_workflow_evidence_v1 import ALIAS_AUDIT, CACHE_AUDIT
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
QUEUE = Path('I:/deltasieve-work/post-icde2027/grouped-view-work-queue-20261213-2477/cases.jsonl.gz')
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-corpus-context-catalogue-20261213-2510')


def key(original, candidate, targets):
    return original, candidate, tuple((target['name'], target['stored_visibility'], target['index'])
                                      for target in targets)


def main():
    with gzip.open(QUEUE, 'rt', encoding='utf-8') as stream:
        plans = [json.loads(line) for line in stream]
    by_context = {key(row['original_sha256'], row['candidate_sha256'], row['worksheets']): row
                  for row in plans}
    assert len(by_context) == len(plans) == 1442
    stage_path = BASE / 'grouped-release-runtime-candidate-20261213-2470.json'
    seal_path = BASE / 'runtime-grouped-view-v176-admission-20261213-2478.json'
    assert digest(seal_path) == 'a0ebb604ed1fc36a4ec3a434bfe9e7a8e9e91daf319c9e21c6e637819b57cd4d'
    seal = json.loads(seal_path.read_bytes())
    assert seal['stage_manifest_sha256'] == digest(stage_path)
    stage = json.loads(stage_path.read_bytes())
    assert all(digest(Path(stage['runtime']) / name) == identity
               for name, identity in stage['files'].items())
    cache_audit = BASE / 'grouped-alias-source-witnesses-20261213-2508.json'
    sources = [Path('I:/deltasieve-work/post-icde2027/grouped-release-full-source-qualification-20261213-2476/proof.json'),
               Path('I:/deltasieve-work/post-icde2027/grouped-first-corpus-full-source-20261213-2485/proof.json'),
               Path('I:/deltasieve-work/post-icde2027/grouped-next32-full-source-20261213-2499/proof.json'),
               Path('I:/deltasieve-work/post-icde2027/grouped-alias-context-qualification-20261213-2509/proof.json')]
    resolved_ids = {row['id'] for row in json.loads(sources[-1].read_bytes())['records']}
    assert len(resolved_ids) == 2
    entries = []
    bindings = {str(path): digest(path) for path in (Path(__file__), QUEUE, stage_path, seal_path, cache_audit, *sources)}
    for source in sources:
        proof = json.loads(source.read_bytes())
        if source == sources[2]:
            assert {row['id'] for row in proof['unqualified']} == resolved_ids
        else:
            assert not proof['unqualified']
        for result in proof['records']:
            path = Path(result['qualification'])
            assert digest(path) == result['qualification_sha256']
            qualification = json.loads(path.read_bytes())
            raw = qualification['raw_record']
            report_path = Path(raw['report'])
            assert digest(report_path) == raw['report_sha256']
            report = json.loads(report_path.read_bytes())
            view = report['observation_view']
            context = key(raw['original_sha256'], raw['candidate_sha256'], view['worksheets'])
            if context not in by_context:
                # Deliberate synthetic/regression controls are not corpus members.
                continue
            case = by_context[context]
            audit = Path(result.get('package_audit', source.parent / (result['id'] + '-opening-audit.json')))
            assert verify_workflow(qualification, stage_path, audit, ALIAS_AUDIT, cache_audit) is True
            for role in ('original', 'candidate'):
                assert digest(Path(case[role])) == case[role + '_sha256']
            native_command = qualification['opening_workflow']['native']['command']
            actual_request = Path(native_command[native_command.index('-WorksheetView') + 1])
            planned_request = Path(case['request'])
            assert digest(actual_request) == view['request_sha256']
            assert digest(planned_request) == case['request_sha256']
            assert json.loads(actual_request.read_bytes()) == json.loads(planned_request.read_bytes())
            entries.append(dict(id=case['id'], corpus=case['corpus'], name=case['name'],
                                original_sha256=case['original_sha256'], candidate_sha256=case['candidate_sha256'],
                                targets=view['worksheets'], request_sha256=view['request_sha256'],
                                planned_request_sha256=case['request_sha256'], request_values_match=True,
                                qualification=str(path), qualification_sha256=digest(path),
                                package_audit=str(audit), package_audit_sha256=digest(audit),
                                alias_cache_audit=str(cache_audit), alias_cache_audit_sha256=digest(cache_audit),
                                report=str(report_path), report_sha256=raw['report_sha256'],
                                different_regions=raw['different_regions'], researcher_reviewed=False,
                                primary_workbook_credit=False))
            bindings[str(path)] = digest(path)
            bindings[str(audit)] = digest(audit)
    assert len(entries) == len({row['id'] for row in entries}) == 41
    ROOT.mkdir()
    catalogue = ROOT / 'contexts.jsonl.gz'
    with gzip.open(catalogue, 'wt', encoding='utf-8') as stream:
        for entry in entries:
            stream.write(json.dumps(entry, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), status='sealed_source_qualified_group_contexts',
                 workbooks=len(entries), worksheet_views=sum(len(row['targets']) for row in entries),
                 catalogue=str(catalogue), catalogue_sha256=digest(catalogue), bindings=bindings,
                 primary_workbook_credit=False,
                 scope='Exact explicit group contexts only. Request encodings may differ but parsed values are identical. No default-view, all-visibility-combinations or researcher-review claim.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('workbooks', 'worksheet_views', 'status')}))


if __name__ == '__main__':
    main()
