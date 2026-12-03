"""ABBA retention benchmark on native-derived equal captures and real chart changes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time
import psutil

BASE = Path(__file__).parent
spec = importlib.util.spec_from_file_location('bounded_tests', BASE / 'run-uniform-background-diagnostic-tests-568-20261203.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
ROOT = Path('G:/deltasieve-work/post-icde2027/retention-native-derived-benchmark-606-20261203')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(command, label):
    runner.native.require_resources()
    started = time.time()
    with (ROOT / (label + '.log')).open('xb') as log:
        with runner.native.MemoryJob(runner.native.HELPERS, 12 * 1024**3) as job:
            process = job.spawn(command, cwd='D:/DSV2', env=dict(os.environ,
                TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp')), stdout=log, stderr=log)
            psutil.Process(process.pid).nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            next_resource_check = 0
            while process.poll() is None:
                now = time.time()
                if now >= next_resource_check:
                    runner.native.require_resources()
                    next_resource_check = now + 0.5
                if job.memory_events() or now - started > 900:
                    job.terminate()
                    runner.native.wait_for_owned_job_exit(job)
                    raise RuntimeError('Retention benchmark reached resource/time guard')
                time.sleep(0.05)
            counters = runner.native.wait_for_owned_job_exit(job)
    result = {'command':command,'started':started,'finished':time.time(),
              'returncode':process.returncode,'job_counters':counters}
    (ROOT / (label + '-receipt.json')).write_text(json.dumps(result,indent=2))
    assert process.returncode == 0 and counters['active_processes'] == 0
    return result


def main():
    derived_path = BASE / 'retention-native-derived-input-proof-605-20261203.json'
    derived = json.loads(derived_path.read_bytes())
    source = Path(derived['derived_root'])
    assert digest(source / 'report.json') == derived['report_sha256']
    sources = {str(p):digest(p) for p in source.rglob('*') if p.is_file()}
    manifests = {}
    for tag, name in [('83','runtime-stored-print-metadata-v83-20261203.json'),
                      ('85','runtime-bounded-retention-v85-20261203.json')]:
        path = BASE / name
        manifest = json.loads(path.read_bytes())
        binary = Path(manifest['runtime']) / 'deltasieve.exe'
        assert digest(binary) == manifest['binary_sha256']
        assert manifest['build']['returncode'] == 0 and manifest['build']['job_counters']['active_processes'] == 0
        manifests[tag] = {'path':str(path),'sha256':digest(path),'binary':str(binary),'binary_sha256':digest(binary)}
    assert ROOT.exists() and (ROOT / 'serial-first-receipt.json').is_file()
    results = []
    baseline = None
    for label, tag in [('serial-first','83'),('parallel-first','85'),('parallel-second','85'),('serial-second','83')]:
        output = ROOT / label
        command = [manifests[tag]['binary'],'retain-comparison',str(source),str(output)]
        if label == 'serial-first':
            result = json.loads((ROOT / 'serial-first-receipt.json').read_bytes())
            assert result['command'] == command
            assert result['returncode'] == 0 and result['job_counters']['active_processes'] == 0
        else:
            assert not output.exists(), 'Never restart an already executed benchmark step'
            result = run(command,label)
        bundle = json.loads((output / 'bundle.json').read_bytes())
        assert json.loads((output / 'report.json').read_bytes())['portable_report']['different_regions'] == 2
        for name, identity in {'report.json':bundle['report'],**bundle['images'],**bundle.get('artifacts',{})}.items():
            target = (output / name).resolve()
            assert target.is_relative_to(output.resolve())
            assert target.stat().st_size == identity['bytes'] and digest(target) == identity['sha256']
        if baseline is None:
            baseline = bundle
        assert bundle == baseline, 'Parallel preparation changed encoded bytes, report, aliases or artifacts'
        assert sources == {str(p):digest(p) for p in source.rglob('*') if p.is_file()}
        result.update(label=label,runtime=tag,seconds=result['finished']-result['started'],bundle_identical_to_first=True)
        results.append(result)
        (ROOT / 'state.json').write_text(json.dumps({'at':time.time(),'results':results},indent=2))
    for item in manifests.values():
        assert digest(Path(item['path'])) == item['sha256']
        assert digest(Path(item['binary'])) == item['binary_sha256']
    serial = sum(item['seconds'] for item in results if item['runtime']=='83') / 2
    parallel = sum(item['seconds'] for item in results if item['runtime']=='85') / 2
    proof = {'at':time.time(),'status':'native_derived_retention_abba_closed',
        'derived_input_proof':str(derived_path),'derived_input_proof_sha256':digest(derived_path),
        'runtimes':manifests,'results':results,'serial_mean_seconds':serial,
        'parallel_mean_seconds':parallel,'observed_ratio_serial_over_parallel':serial/parallel,
        'resume_note':'First closed serial execution preserved. Initial606 verifier assumed a nonempty artifacts field; empty artifacts are omitted by the manifest schema. Corrected verifier resumes without rerunning that execution.',
        'scope':'16largest equal native-derived PNGs and2actual differing chart captures. All4manifests identical and owned jobs closed. Local retention sample only, not a new native workbook comparison, corpus throughput claim or runtime admission. Concurrent production and OS-cache effects remain possible.'}
    target = BASE / 'retention-native-derived-benchmark-proof-607-20261203.json'
    assert not target.exists()
    target.write_text(json.dumps(proof,indent=2))
    print(json.dumps({key:proof[key] for key in ['status','serial_mean_seconds','parallel_mean_seconds','observed_ratio_serial_over_parallel']}))


if __name__ == '__main__':
    main()
