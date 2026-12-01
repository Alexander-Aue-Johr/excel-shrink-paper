"""Bind the v58 lifecycle-only change to real fault/concurrency controls and unchanged capture code."""
from pathlib import Path
import collections,hashlib,json,time,winreg
from PIL import Image
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
def digest(path):
 return hashlib.sha256(Path(path).read_bytes()).hexdigest()
manifest_path=BASE/'runtime-profile-capacity-v58-20261201.json'
manifest=json.loads(manifest_path.read_text())
old=json.loads((BASE/'runtime-empty-consolidation-v56-20261201.json').read_text())
changed=sorted(k for k in old['source_hashes'].keys()|manifest['source_hashes'].keys() if old['source_hashes'].get(k)!=manifest['source_hashes'].get(k))
assert set(changed)=={r'excel-shrink-cli\src\regression\targeted_comparison\profile_pool.rs',r'excel-shrink-cli\src\validation_study\configuration.rs'}
assert manifest['capture_policy']==old['capture_policy']=='targeted-content-grid-v56'
assert manifest['tests_and_build'][0]['passed']==262 and manifest['tests_and_build'][1]['passed']==9
assert all(x['returncode']==0 and x['job_counters']['active_processes']==0 for x in manifest['tests_and_build'])
assert digest(Path(manifest['runtime'])/'deltasieve.exe')==manifest['binary_sha256']
for relative,sha in manifest['source_hashes'].items():
 if 'office-capture' in relative:
  assert old['source_hashes'][relative]==sha
fault_path=BASE/'profile-capacity-v58-independent-native-fault-proof-20261201.json'
fault=json.loads(fault_path.read_text());assert fault['status']=='independently_verified_fault_and_profile_recovery'
twin_path=BASE/'profile-capacity-v58-concurrent-native-proof-20261201.json'
twin=json.loads(twin_path.read_text());assert twin['manifest_sha256']==digest(manifest_path)
assert twin['binary_sha256']==manifest['binary_sha256']
markers=twin['overlap'][0]['markers'];assert len(markers)==4
assert sorted(collections.Counter(m['owner_pid'] for m in markers).values())==[2,2]
assert len({m['profile'] for m in markers})==len({m['lease_id'] for m in markers})==4
verified=[]
for record in twin['records']:
 receipt_path=Path(record['receipt']);assert digest(receipt_path)==record['receipt_sha256']
 receipt=json.loads(receipt_path.read_text(encoding='utf-8'));root=receipt_path.parent/'retained'
 assert receipt['status']=='completed_no_differences'
 assert all(receipt[p]['returncode']==0 and receipt[p]['job_counters']['active_processes']==0 for p in ('native','retention'))
 bundle=json.loads((root/'bundle.json').read_text());report_path=root/'report.json'
 assert digest(report_path)==record['report_sha256']==bundle['report']['sha256']
 for name,identity in {**bundle['images'],**bundle.get('artifacts',{})}.items():
  path=root/name;assert path.resolve().is_relative_to(root.resolve())
  assert path.stat().st_size==identity['bytes'] and digest(path)==identity['sha256']
 report=json.loads(report_path.read_text(encoding='utf-8'));findings=[f for c in report['comparisons'] for f in c['findings']]
 assert len(findings)==6
 for f in findings:
  assert f['pixels_compared'] and not any(f.get(k,False) for k in ('pixels_differ','geometry_differs','rendering_differs','blank_margin_ignored','capture_extent_ignored','empty_geometry_ignored'))
  paths=[root/f[k] for k in ('left_png','right_png')]
  assert all(p.resolve().is_relative_to(root.resolve()) for p in paths)
  with Image.open(paths[0]) as left,Image.open(paths[1]) as right:
   assert left.size==right.size and left.convert('RGBA').tobytes()==right.convert('RGBA').tobytes()
 verified.append(dict(receipt_sha256=digest(receipt_path),bundle_sha256=digest(root/'bundle.json'),regions=6))
key=winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Office\16.0\WEF\Developer',0,winreg.KEY_READ)
registry_checks=[]
fault_root=Path('G:/deltasieve-work/post-icde2027/profile-capacity-v58-native-fault-20261201-r3')
for path in fault_root.glob('*/resident-*/session/addin-registration-*.json'):
 journal=json.loads(path.read_text(encoding='utf-8-sig'))
 try:value,_=winreg.QueryValueEx(key,journal['id']);exists=True
 except FileNotFoundError:value=None;exists=False
 assert value!=journal['manifest']
 assert (exists and value==journal['previous_value']) if journal['previous_exists'] else not exists
 registry_checks.append(dict(journal=str(path),sha256=digest(path),restored=True))
assert len(registry_checks)==4
for i in range(winreg.QueryInfoKey(key)[1]):
 try:_,value,_=winreg.EnumValue(key,i)
 except OSError:continue
 assert not (isinstance(value,str) and any(x['name'] in value for x in twin['records'])),'Concurrent control registration remains installed'
key.Close()
qualification=dict(status='v58_lifecycle_controls_verified',verified=time.time(),build_manifest_sha256=digest(manifest_path),binary_sha256=manifest['binary_sha256'],capture_policy='targeted-content-grid-v56',only_changed_build_inputs=changed,fault_proof_sha256=digest(fault_path),concurrency_proof_sha256=digest(twin_path),independent_concurrent_bundle_checks=verified,registry_readback=registry_checks,prior_capture_qualification_sha256=digest(BASE/'empty-consolidation-v56-native-qualification-proof-20261201.json'),limitations=['Targeted fault/recovery and two-process controls, not a 48-hour stability proof.','Killing the outer launcher without a durable exit receipt still quarantines profiles and stops at capacity.','No corpus-output replacement or human-review label.'])
proof_path=BASE/'profile-capacity-v58-native-qualification-proof-20261201.json';assert not proof_path.exists();proof_path.write_text(json.dumps(qualification,indent=2))
admission=dict(status='qualified_for_local_production',created=time.time(),capture_policy='targeted-content-grid-v56',build_manifest_sha256=digest(manifest_path),binary_sha256=manifest['binary_sha256'],qualification_proof_sha256=digest(proof_path),scope='Lifecycle and capacity change only; capture implementation unchanged from qualified v56. No submitted or published artifacts changed.')
admission_path=BASE/'runtime-profile-capacity-v58-admission-20261201.json';assert not admission_path.exists();admission_path.write_text(json.dumps(admission,indent=2))
print(json.dumps(admission),flush=True)
