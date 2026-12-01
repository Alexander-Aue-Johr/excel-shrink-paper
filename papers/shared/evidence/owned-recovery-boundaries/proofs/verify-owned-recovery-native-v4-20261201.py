"""Verify native v4 lifecycle controls without adding corpus coverage."""
from pathlib import Path
import hashlib,json,sys,time,uuid,importlib.util
sys.path.insert(0,'G:/deltasieve-work/bounded-open-save-gotham-20261111/software/packages')
import psutil
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
WORK=Path('G:/deltasieve-work/post-icde2027')
REPO=Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
spec=importlib.util.spec_from_file_location('identity_qualifier',BASE/'qualify-native-com-identities-20261201.py')
qualifier=importlib.util.module_from_spec(spec);spec.loader.exec_module(qualifier)
manifest_path=BASE/'identity-owned-recovery-runtime-v4-20261201.json'
manifest=read(manifest_path)
assert manifest['admission_status']=='isolated_native_qualification_pending'
assert digest(Path(manifest['runtime'])/'excel-rebuild.exe')==manifest['binary_sha256']
controls=[]
for suffix,prepared_count,failed_count in [('normal',6,0),('open-failure',1,1)]:
    root=WORK/f'owned-recovery-native-{suffix}-v4-20261201'
    receipt=read(root/'receipt.json');batch=read(root/'rebuild/preparation.json')
    assert receipt['returncode']==(1 if failed_count else 0)
    assert receipt['job_counters']['active_processes']==0
    assert receipt['binary_sha256']==manifest['binary_sha256']
    assert batch['manager_error'] is None and batch['telemetry_error'] is None
    assert batch['failed']==failed_count and len(batch['inputs'])==prepared_count+failed_count
    status=read(root/'rebuild/workers/status.json')
    assert status['stopped'] is True and status['processes']==0
    artifacts={str(root/'receipt.json'):digest(root/'receipt.json'),str(root/'rebuild/preparation.json'):digest(root/'rebuild/preparation.json')}
    for row in batch['inputs']:
        directory=Path(row['directory'])
        if row['status']=='failed':
            assert row['name']=='00-known-opening-failure.xlsx' and 'Open' in row['error']
            continue
        assert row['status']=='prepared'
        p=read(directory/'prepared.json')
        expected=next(r for r in receipt['inputs'] if r['name']==p['name'])
        assert p['source_sha256']==expected['original_sha256']==digest(directory/'source.xlsx')
        assert p['producer_sha256']==manifest['binary_sha256'] and p['full_rebuild'] is True
        assert digest(directory/p['baseline']['file'])==p['baseline']['sha256']
        states=list(directory.glob('runtime/*/calculation-state.json'));assert len(states)==1
        state=read(states[0]);response=read(states[0].parent/'response.json')
        assert state['state']==0 and response['success'] is True
        assert qualifier.metrics_agree(response['metrics'],p['measurements'])
        for path in [directory/'prepared.json',directory/'source.xlsx',directory/p['baseline']['file'],states[0],states[0].parent/'response.json']:
            artifacts[str(path)]=digest(path)
    workers=[]
    for directory in (root/'rebuild/workers').iterdir():
        if not directory.is_dir():continue
        try:uuid.UUID(directory.name)
        except ValueError:continue
        identity=read(directory/'identity.json');cleanup=read(directory/'recovery-cleanup.json')
        assert (directory/'stopped').is_file() and cleanup['status']=='completed'
        try:assert abs(psutil.Process(identity['pid']).create_time()-identity['started_ms']/1000)>.01
        except psutil.NoSuchProcess:pass
        workers.append({'directory':str(directory),'identity':identity,'cleanup':cleanup})
        for path in [directory/'identity.json',directory/'recovery-cleanup.json',directory/'stopped']:artifacts[str(path)]=digest(path)
    assert len(workers)==(2 if failed_count else 1)
    controls.append({'name':root.name,'prepared':prepared_count,'expected_source_opening_failures':failed_count,'workers':workers,'artifacts':artifacts})
# The builder's extra CLI directory spelling did not enumerate these external files.
# Independently verify all twelve native-expanded helpers, rather than claiming
# they were part of the before/after build snapshot.
helpers=[]
for previous in read(BASE/'owned-recovery-v3-native-expanded-helper-proof-20261201.json')['helpers']:
    source=REPO/previous['source'];raw=source.read_bytes()
    expected=(b'\xef\xbb\xbf'+raw) if previous['added_utf8_bom'] else raw
    actual=WORK/'owned-recovery-native-normal-v4-20261201/rebuild/workers'/previous['name']
    assert actual.read_bytes()==expected
    helpers.append({'source':str(source),'source_sha256':digest(source),'expanded':str(actual),'expanded_sha256':digest(actual)})
proof={'observed':time.time(),'binary_sha256':manifest['binary_sha256'],'controls':controls,'expanded_helpers':helpers,'scope':'Original-only lifecycle controls. No paired pixel coverage. Recovery deletion branch tested in isolated HKCU tests; live controls did not require a matching record deletion. External helper equality supplements the Rust/Cargo build snapshot.'}
proof_path=BASE/'owned-recovery-native-qualification-v4-proof-20261201.json'
proof_path.write_text(json.dumps(proof,indent=2))
manifest.update(admission_status='qualified_for_original_only_exact_identity_controls',qualified_at=time.time(),qualification_proof=str(proof_path),qualification_proof_sha256=digest(proof_path))
manifest_path.write_text(json.dumps(manifest,indent=2))
print(json.dumps({'qualified':True,'controls':len(controls),'prepared':7,'expected_open_failures':1,'helpers':len(helpers)}))
