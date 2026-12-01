"""Independently verify owned fault cleanup, profile identity and recovered native pixels."""
from pathlib import Path
import hashlib, importlib.util, json, time
from PIL import Image, ImageChops
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=BASE/'profile-capacity-v58-native-fault-20261201-r3-proof.json';proof=json.loads(p.read_text())
assert proof['status']=='fault_and_same_pool_recovery_passed'
assert len(proof['attempts'])==2 and all(a['job_counters']['active_processes']==0 for a in proof['attempts'])
fault=proof['forced_rust_child_exit'];receipt_path=Path(proof['attempts'][0]['durable_exit_receipt'])
assert m.native.digest(receipt_path)==proof['attempts'][0]['durable_exit_sha256']
receipt=json.loads(receipt_path.read_text(encoding='utf-8-sig'))
assert receipt['whole_job_exit_confirmed'] is True
assert receipt['owner_pid']==fault['pid'] and receipt['owner_started_ms']==fault['markers'][0]['owner_started_ms']
for marker,slot in zip(fault['markers'],fault['slots']):
 matches=[x for x in receipt['profile_leases'] if x['lease_id']==marker['lease_id']]
 assert len(matches)==1 and Path(matches[0]['profile_directory']).resolve()==Path(slot).resolve()
 assert Path(matches[0]['session']).resolve()==Path(marker['session']).resolve()
root=receipt_path.parent.parent; recovered=root/'recovery'
report_path=recovered/'report.json';report=json.loads(report_path.read_text(encoding='utf-8'))
assert m.native.digest(report_path)==proof['attempts'][1]['report_sha256']
assert report['capture_counts']['OR']==report['capture_counts']['SDR']==6
assert report['findings']==[]
image_proofs=[]
for comparison in report['comparisons']:
 for f in comparison['findings']:
  assert f['pixels_compared'] and not any(f.get(k,False) for k in ['pixels_differ','geometry_differs','rendering_differs','blank_margin_ignored','capture_extent_ignored','empty_geometry_ignored'])
  paths=[Path(f[k]) for k in ('left_png','right_png')]
  assert all(x.resolve().is_relative_to(recovered.resolve()) for x in paths)
  with Image.open(paths[0]) as left,Image.open(paths[1]) as right:
   a,b=left.convert('RGBA'),right.convert('RGBA')
   assert a.size==b.size and a.tobytes()==b.tobytes()
  image_proofs.append(dict(sheet=f['sheet'],cell=f['cell'],images=[dict(path=str(x),sha256=m.native.digest(x)) for x in paths]))
assert len(image_proofs)==6
metrics_proofs=[];actual_profiles=set();identities=[dict(pid=fault['pid'],birth=fault['birth'])]+fault['owned_excel']
for path in recovered.glob('resident-*/session/metrics.json'):
 metrics=json.loads(path.read_text());assert metrics['profile_job_exit_confirmed'] is True
 for client in metrics['clients'].values():
  assert client['closed'] is True and client['process_alive'] is False
  profile=Path(client['webview2_user_data_folder']).parent.resolve();actual_profiles.add(str(profile))
  identities.append(dict(pid=client['pid'],birth=client['process_started_unix_ms']/1000))
 metrics_proofs.append(dict(path=str(path),sha256=m.native.digest(path)))
assert len(metrics_proofs)==2 and actual_profiles=={str(Path(x).resolve()) for x in fault['slots']}
for identity in identities:
 try:
  process=m.psutil.Process(identity['pid'])
  assert abs(process.create_time()-identity['birth'])>0.02,'Recorded owned process still alive'
 except m.psutil.NoSuchProcess:pass
assert not list((root/'profiles').glob('slot-*/in-use'))
verified=dict(status='independently_verified_fault_and_profile_recovery',verified=time.time(),raw_proof_sha256=m.native.digest(p),receipt_sha256=m.native.digest(receipt_path),native_images=image_proofs,metrics=metrics_proofs,recorded_owned_identities_gone=identities,profiles=list(actual_profiles),limitations=['One injected Rust-child crash under a surviving launcher; not a forced-launcher recovery or 48-hour proof.','v58 remains isolated pending concurrent-pool controls and admission review.'])
(BASE/'profile-capacity-v58-independent-native-fault-proof-20261201.json').write_text(json.dumps(verified,indent=2))
print(json.dumps({'status':verified['status'],'paired_regions':len(image_proofs),'profiles':len(actual_profiles)}))
