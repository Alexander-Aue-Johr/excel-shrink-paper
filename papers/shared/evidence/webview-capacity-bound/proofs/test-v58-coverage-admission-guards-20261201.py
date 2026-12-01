"""Check admission acceptance and rejection without modifying any live proof or receipt."""
from pathlib import Path
import hashlib,importlib.util,json,shutil,tempfile
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('matrix',BASE/'build-coverage-matrix-20261201.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
receipt_path=Path('G:/deltasieve-work/post-icde2027/profile-capacity-v58-concurrent-1-20261201/case-994001/receipt.json')
report=receipt_path.parent/'retained/report.json'
record=dict(status='input_and_bundle_verified',capture_policy='targeted-content-grid-v56',receipt=str(receipt_path),receipt_sha256=digest(receipt_path),report=str(report),report_sha256=digest(report),rebuilt_comparison_present=True)
assert module.current_native_method(record)
root=Path(tempfile.mkdtemp(prefix='v58-admission-negative-',dir='G:/deltasieve-work/post-icde2027'))
for name in ['runtime-profile-capacity-v58-admission-20261201.json','runtime-profile-capacity-v58-20261201.json','profile-capacity-v58-native-qualification-proof-20261201.json']:
 shutil.copyfile(BASE/name,root/name)
module.BASE=root
proof=root/'profile-capacity-v58-native-qualification-proof-20261201.json';proof.write_bytes(proof.read_bytes()+b' ')
try:module.current_native_method(record)
except ValueError:pass
else:raise AssertionError('Changed qualification proof was accepted')
shutil.copyfile(BASE/proof.name,proof)
receipt=json.loads(receipt_path.read_text(encoding='utf-8'));receipt['native']['job_counters']['active_processes']=1
fake=root/'unclosed-job-receipt.json';fake.write_text(json.dumps(receipt))
assert not module.current_native_method(dict(record,receipt=str(fake),receipt_sha256=digest(fake)))
receipt['native']['job_counters']['active_processes']=0
receipt['binary_hashes']={'unqualified.exe':'0'*64};fake.write_text(json.dumps(receipt))
assert not module.current_native_method(dict(record,receipt=str(fake),receipt_sha256=digest(fake)))
module.BASE=BASE
old_path=Path('G:/deltasieve-work/post-icde2027/production-v56-worker3-batch0002-next96-20261201/case-000554/receipt.json')
old_report=old_path.parent/'retained/report.json'
assert module.current_native_method(dict(record,receipt=str(old_path),receipt_sha256=digest(old_path),report=str(old_report),report_sha256=digest(old_report)))
result=dict(status='admission_guards_passed',checks=['v58 accepted','v56 retained','changed proof rejected','nonempty owned job rejected','unknown binary rejected'],isolated_negative_root=str(root))
(BASE/'v58-coverage-admission-guard-proof-20261201.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
