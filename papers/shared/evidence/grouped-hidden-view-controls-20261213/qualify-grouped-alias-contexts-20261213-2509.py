"""Recheck only the two pending contexts using new data and unchanged gates."""
import json
from pathlib import Path
import time

import grouped_view_full_workflow_evidence_v1 as workflow
from grouped_full_workflow_evidence_v1 import verify_workflow
from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
OLD = Path('I:/deltasieve-work/post-icde2027/grouped-next32-full-source-20261213-2499')
ROOT = Path('I:/deltasieve-work/post-icde2027/grouped-alias-context-qualification-20261213-2509')


def main():
    pending = json.loads((OLD / 'proof.json').read_bytes())['unqualified']
    assert len(pending) == 2
    native_path = BASE / 'grouped-next32-corpus-native-20261213-2490.json'
    results = {row['id']: row for row in json.loads(native_path.read_bytes())['results']}
    workflow.STAGE = BASE / 'grouped-release-runtime-candidate-20261213-2470.json'
    workflow.CACHE_AUDIT = BASE / 'grouped-alias-source-witnesses-20261213-2508.json'
    workflow.ROOT = ROOT
    stage = json.loads(workflow.STAGE.read_bytes())
    assert all(digest(Path(stage['runtime']) / name) == identity
               for name, identity in stage['files'].items())
    ROOT.mkdir()
    qualified = []
    for row in pending:
        workflow.AUDIT = OLD / (row['id'] + '-opening-audit.json')
        result = workflow.qualify(results[row['id']], stage)
        path = Path(result['qualification'])
        assert verify_workflow(json.loads(path.read_bytes()), workflow.STAGE, workflow.AUDIT,
                               workflow.ALIAS_AUDIT, workflow.CACHE_AUDIT) is True
        result.update(package_audit=str(workflow.AUDIT), package_audit_sha256=digest(workflow.AUDIT),
                      alias_cache_audit=str(workflow.CACHE_AUDIT), alias_cache_audit_sha256=digest(workflow.CACHE_AUDIT))
        qualified.append(result)
    proof = dict(at=time.time(), records=qualified, unqualified=[], new_native_runs=0,
                 bindings={str(path): digest(path) for path in (Path(__file__), native_path, OLD / 'proof.json',
                           workflow.STAGE, workflow.CACHE_AUDIT)}, primary_workbook_credit=False,
                 scope='Exact opening-context witness data added; alias grammar, source gates and native runtime unchanged.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({'qualified': len(qualified), 'new_native_runs': 0}))


if __name__ == '__main__':
    main()
