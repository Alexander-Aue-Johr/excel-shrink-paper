"""Test a private static-chart-sheet candidate under the existing owned build guard."""
import importlib.util
import json
from pathlib import Path
import shutil
from producer_revision_evidence import digest

BASE = Path(__file__).parent
ROOT = Path('I:/deltasieve-work/post-icde2027/inactive-error-cf-tests-2375-20261204')
STAGE = BASE / 'inactive-error-cf-source-stage-2374-20261204.json'
OUT = BASE / 'inactive-error-cf-test-proof-2375-20261204.json'
assert not ROOT.exists() and not OUT.exists()
stage = json.loads(STAGE.read_bytes())
source = Path(stage['source'])
assert all(digest(source/name)==identity for name,identity in stage['source_hashes'].items())
helper = BASE / 'owned-column-proof-build-runner-2076-20261204.py'
assert digest(helper)=='ceda966c07e7a9e094445306aa93a763426294013a3537a3bf6ee1e1bad59531'
spec = importlib.util.spec_from_file_location('owned_build',helper)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.ROOT = ROOT
original_require = runner.native.require_resources

def require_resources():
    original_require()
    for drive,gib in [('V',32),('I',16),('D',32),('G',100),('J',16),('C',3)]:
        assert shutil.disk_usage(drive+':/').free>=gib*2**30,drive

runner.native.require_resources = require_resources
require_resources()
ROOT.mkdir()
(ROOT/'temp').mkdir()
results = []
for label,selection in [('conditional-formatting','regression::targeted_comparison::conditional_formatting'),('xml-selection','regression::targeted_comparison::xml_changes::tests'),('content-bounds','regression::targeted_comparison::content_bounds')]:
    results.append(runner.run([str(Path.home()/'.cargo/bin/cargo.exe'),'test','--offline','--locked','--manifest-path',str(source/'Cargo.toml'),'-p','excel-shrink-cli','--lib','--jobs','2',selection,'--','--nocapture'],label))
assert all(digest(source/name)==identity for name,identity in stage['source_hashes'].items())
OUT.write_text(json.dumps(dict(status='private_inactive_error_cf_candidate_focused_tests_passed_pending_native_controls',stage_sha256=digest(STAGE),results=results,scope='No production runtime replacement or chart capture omission. Native controls and real saved-pair replay remain required.'),indent=2),encoding='utf-8')
print('Private candidate focused tests passed')
