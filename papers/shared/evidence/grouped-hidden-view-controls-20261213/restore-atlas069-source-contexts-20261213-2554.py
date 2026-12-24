"""Restore exact inherited source contexts after a detected metadata-aliasing error."""
from pathlib import Path
import gzip
import json
import os
import time
from worksheet_view_package_evidence_v1 import digest

BASE=Path(__file__).parent
ROOT=Path('V:/deltasieve-work/atlas-v2-current-20261213-069')
OLD=Path('V:/deltasieve-work/atlas-v2-current-20261213-068')
OUTPUT=BASE/'atlas069-source-context-correction-20261213-2554.json'

def main():
 assert not OUTPUT.exists()
 stage=json.loads(Path('I:/deltasieve-work/post-icde2027/atlas069-base-resume-20261213-2537/proof.json').read_bytes())
 assert all(digest(OLD/name)==identity for name,identity in stage['old_metadata_seal'].items())
 assert (ROOT/'.atlas-build-pending').is_file()
 before=json.loads(Path('I:/deltasieve-work/post-icde2027/atlas069-derive-20261213-2550/cache-before.json').read_bytes())
 changed=[]
 for relative,stamp in before.items():
  stat=(ROOT/relative).stat()
  if (stat.st_ino,stat.st_size,stat.st_mtime_ns)!=tuple(stamp):changed.append(relative)
 assert len(changed)==3 and all(name.startswith('atlas-data/') for name in changed)
 manifest=Path('I:/deltasieve-work/post-icde2027/atlas069-finalize-20261213-2551/additional-immutable-files.jsonl.gz')
 with gzip.open(manifest,'rt',encoding='utf-8') as stream:
  expected={row['relative']:row for row in map(json.loads,stream) if row['relative'] in changed}
 assert set(expected)==set(changed)
 old_run=json.loads((OLD/'run.json').read_bytes())
 run=json.loads((ROOT/'run.json').read_bytes())
 before_run_sha=digest(ROOT/'run.json')
 inherited=run['merge']['sources'][0]
 assert inherited['source_run_sha256']==digest(OLD/'run.json')
 assert inherited['run_id']==old_run['run_id'] and inherited['config']==old_run['config']
 assert inherited['previous_merge']==old_run['merge']
 assert inherited['validation_signature']==run['validation_signature']
 assert old_run['validation_signature']!=run['validation_signature']
 top_signature=json.loads(json.dumps(run['validation_signature']))
 inherited['validation_signature']=json.loads(json.dumps(old_run['validation_signature']))
 assert run['validation_signature']==top_signature
 assert inherited['validation_signature']['coverage_matrix_sha256']!=top_signature['coverage_matrix_sha256']
 restored=[]
 for relative in changed:
  source=OLD/relative
  target=ROOT/relative
  assert digest(source)==expected[relative]['sha256']
  with gzip.open(source,'rt',encoding='utf-8') as stream:previous=json.load(stream)
  with gzip.open(target,'rt',encoding='utf-8') as stream:current=json.load(stream)
  original_signature=current['validation_signature']['coverage_matrix_sha256']
  current['validation_signature']['coverage_matrix_sha256']=previous['validation_signature']['coverage_matrix_sha256']
  assert current==previous
  temporary=target.with_name(target.name+'.source-restore-next')
  assert not temporary.exists()
  os.link(source,temporary)
  temporary.replace(target)
  assert os.path.samefile(source,target) and digest(target)==expected[relative]['sha256']
  restored.append(dict(relative=relative,sha256=expected[relative]['sha256'],
    changed_json_path='/validation_signature/coverage_matrix_sha256',
    rejected_signature=original_signature,
    restored_signature=previous['validation_signature']['coverage_matrix_sha256']))
 temporary=ROOT/'run.json.source-context-next'
 assert not temporary.exists()
 temporary.write_text(json.dumps(run,ensure_ascii=False),encoding='utf-8')
 temporary.replace(ROOT/'run.json')
 assert all(digest(OLD/name)==identity for name,identity in stage['old_metadata_seal'].items())
 proof=dict(at=time.time(),status='inherited_contexts_restored_pending_repeat_derivation',
   source_sha256=digest(Path(__file__)),before_run_sha256=before_run_sha,
   after_run_sha256=digest(ROOT/'run.json'),old_run_sha256=digest(OLD/'run.json'),
   restored_files=restored,
   scope='Only the new069 metadata frame and three replaced new-root detail files corrected. Deep copy separates inheritedR194 signature from currentR195 signature. Old068 and raw corpus/native evidence unchanged; full repeat derivation and posthash still required.')
 with OUTPUT.open('x',encoding='utf-8') as stream:json.dump(proof,stream,indent=2)
 print(json.dumps({'status':proof['status'],'restored_files':len(restored),'old_source_unchanged':True}))

if __name__=='__main__':main()
