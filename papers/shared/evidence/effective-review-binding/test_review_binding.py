"""Exercise the actual binding functions using archived native report bytes."""
import ast
import copy
import gzip
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
ROOT = Path(__file__).parent
source = ROOT / 'rebind-source.py'
tree = ast.parse(source.read_text(encoding='utf-8'))
functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in ('digest', 'bind')]
assert len(functions) == 2
cases = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))
assert len(cases) == 2
rejections = 0
with tempfile.TemporaryDirectory(prefix='binding-control-', dir=ROOT) as directory:
    scratch = Path(directory)
    namespace = {'hashlib':hashlib, 'Path':Path, 'shutil':shutil, 'root':scratch,
                 'reductions':{}, 'result':{'workbooks':{}}, 'bindings':[]}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec'), namespace)
    for index, case in enumerate(cases):
        observation = copy.deepcopy(case['observation'])
        report = scratch / f'report-{index}.json'
        report.write_bytes(gzip.decompress((ROOT / case['report_copy']).read_bytes()))
        assert hashlib.sha256(report.read_bytes()).hexdigest() == observation['report_sha256']
        observation['source_report'] = str(report)
        identity = observation['original_sha256']
        effective = observation['effective_candidate_sha256']
        assert observation['candidate_sha256'] != effective
        namespace['reductions'][identity] = {'candidate_sha256':effective}
        evidence = ROOT / case['evidence_copy']
        namespace['bind'](observation, case['sheet'], case['annotation'], evidence)
        annotation = namespace['result']['workbooks'][identity]['sheets'][case['sheet']]
        assert annotation['review_status'] == 'visual_review_required'
        assert annotation['researcher_reviewed'] is False
        for field, value in [('report_sha256','0'*64), ('effective_candidate_sha256','0'*64), ('producer_reuse_certificate_sha256',None)]:
            mutated = dict(observation)
            mutated[field] = value
            try:
                namespace['bind'](mutated, case['sheet'], case['annotation'], evidence)
            except (AssertionError, KeyError):
                rejections += 1
            else:
                raise AssertionError('Invalid binding accepted: ' + field)
assert rejections == 6
prior = json.loads((ROOT / 'prior-reviews.json').read_text(encoding='utf-8'))
current = json.loads((ROOT / 'current-reviews.json').read_text(encoding='utf-8'))
checked = 0
for identity, book in prior['workbooks'].items():
    actual = current['workbooks'][identity]
    assert actual['candidate_sha256'] == book['candidate_sha256']
    for sheet, annotation in book['sheets'].items():
        present = actual['sheets'][sheet]
        for field in ['category','source_report_sha256','observed_candidate_sha256','evidence_sha256','review_status','researcher_reviewed','producer_reuse_certificate_sha256']:
            assert present.get(field) == annotation.get(field)
        checked += 1
assert checked == 8
print('Passed: two native observation bindings, six rejected mutations, eight retained worksheet annotations. No Excel execution or human review.')
