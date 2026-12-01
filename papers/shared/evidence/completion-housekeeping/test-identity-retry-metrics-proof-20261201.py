"""Verify retry annotations never hide renderer-metric or failed-attempt mismatches."""
import copy,hashlib,importlib.util,json,tempfile,time
from pathlib import Path
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('qualifier',BASE/'qualify-native-com-identities-20261201.py')
q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)
actual=Path('G:/deltasieve-work/post-icde2027/identity-com-native-batch0036-20261201/rebuild/input-000141')
prepared=json.loads((actual/'prepared.json').read_text())
calculation=next(actual.glob('runtime/*/calculation-state.json'))
response=json.loads((calculation.parent/'response.json').read_text())
failed_path=next(p for p in actual.glob('runtime/*/response.json') if p.parent!=calculation.parent)
failed=json.loads(failed_path.read_text())
checks=[]
with tempfile.TemporaryDirectory(prefix='retry-proof-controls-',dir='G:/deltasieve-work/post-icde2027') as temp:
 root=Path(temp);runtime=root/'runtime';(runtime/'success').mkdir(parents=True);(runtime/'failed').mkdir()
 success_path=runtime/'success/response.json';failure_path=runtime/'failed/response.json';backup=runtime/'excel-open-failure.json';aggregate=runtime/'excel-open-metrics.json'
 def reset():
  success_path.write_text(json.dumps(response));failure_path.write_text(json.dumps(failed));backup.write_text(json.dumps(failed));aggregate.write_text(json.dumps(prepared['measurements']))
 def reject(label,metrics=None):
  try:q.verify_response_metrics(response,metrics or prepared['measurements'],root,success_path)
  except (AssertionError,FileNotFoundError):checks.append(label)
  else:raise AssertionError('Invalid retry evidence accepted: '+label)
 reset();assert len(q.verify_response_metrics(response,prepared['measurements'],root,success_path))==3;checks.append('corroborated_retry')
 assert q.verify_response_metrics(response,response['metrics'],root,success_path)==[];checks.append('unmodified_renderer_metrics')
 for value in [2,True,None]:
  metrics=copy.deepcopy(prepared['measurements']);metrics['startup_retries']=value;reject('invalid_retry_count_'+repr(value),metrics)
 reset();metrics=copy.deepcopy(prepared['measurements']);metrics['phase_seconds']['full calculation rebuild']+=1;reject('changed_renderer_timing',metrics)
 reset();aggregate.write_text('{}');reject('aggregate_mismatch')
 reset();bad=copy.deepcopy(failed);bad['hresult']=0;failure_path.write_text(json.dumps(bad));backup.write_text(json.dumps(bad));reject('unrecognized_failure')
 reset();bad=copy.deepcopy(failed);bad['error_position']='after saving';failure_path.write_text(json.dumps(bad));backup.write_text(json.dumps(bad));reject('failure_after_opening_guard')
 reset();backup.write_text('{}');reject('failure_copy_mismatch')
 reset();failure_path.unlink();reject('missing_failed_attempt')
receipt={'created':time.time(),'qualifier_sha256':hashlib.sha256((BASE/'qualify-native-com-identities-20261201.py').read_bytes()).hexdigest(),'checks':checks,'passed':len(checks),'source_case':str(actual),'scope':'Retry evidence verifier controls; not additional corpus validation or stability duration.'}
(BASE/'identity-retry-metrics-proof-tests-20261201.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
