"""Localize Excel's font/descent normalization with explicit counterfactual copies."""
import importlib.util
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location('native_identity', BASE / 'run-native-com-identity-batch-20261201.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

ROOT = Path('G:/deltasieve-work/post-icde2027/pfas-font-normalization-controls-20261201')
CURRENT = Path('G:/deltasieve-work/post-icde2027/production-v45-worker3-next200-20261201/case-000553/comparison')


def restored_parts(original, candidate, destination, replacements):
    with zipfile.ZipFile(original) as before, zipfile.ZipFile(candidate) as after:
        with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED) as output:
            for entry in after.infolist():
                native.require_resources()
                content = before.read(entry.filename) if entry.filename in replacements else after.read(entry.filename)
                output.writestr(entry, content)
    with zipfile.ZipFile(original) as before, zipfile.ZipFile(candidate) as after, zipfile.ZipFile(destination) as output:
        assert output.namelist() == after.namelist()
        for name in output.namelist():
            expected = before.read(name) if name in replacements else after.read(name)
            assert output.read(name) == expected


def main():
    assert not ROOT.exists()
    native.require_resources()
    ROOT.mkdir()
    (ROOT / 'inputs').mkdir()
    (ROOT / 'temp').mkdir()
    original = CURRENT / 'original.before-save.xlsx'
    candidate = CURRENT / 'default.before-save.xlsx'
    identities = {str(path): native.digest(path) for path in [original, candidate]}
    controls = [('00-original', original, []), ('01-sheetshrink', candidate, []),
                ('02-restore-sheet7', candidate, ['xl/worksheets/sheet7.xml']),
                ('03-restore-sheet8', candidate, ['xl/worksheets/sheet8.xml']),
                ('04-restore-both', candidate, ['xl/worksheets/sheet7.xml', 'xl/worksheets/sheet8.xml'])]
    manifest = []
    for label, source, replacements in controls:
        target = ROOT / 'inputs' / (label + '.xlsx')
        if replacements:
            restored_parts(original, candidate, target, replacements)
        else:
            shutil.copyfile(source, target)
        manifest.append({'name':target.name, 'sha256':native.digest(target),
                         'original_parts_restored':replacements})
    (ROOT / 'controls.json').write_text(json.dumps(manifest, indent=2))
    binary = Path('D:/DSV2/runtime-identity-opening-monitor-v2-20261201/excel-rebuild.exe')
    assert native.digest(binary) == 'cfcf804719c3c9944ba5e05d5920c8f581c16b9a363526621e96600520bb7213'
    started = time.time()
    code, counters = native.run_native(ROOT, binary, manifest, ROOT / 'state.json', started)
    assert identities == {str(path):native.digest(path) for path in [original, candidate]}
    receipt = {'started':started, 'finished':time.time(), 'returncode':code,
               'job_counters':counters, 'source_identities':identities,
               'controls':manifest, 'paired_pixel_comparison_performed':False,
               'scope':'Counterfactual localization of native font metadata, not corpus validation or a visual verdict.'}
    (ROOT / 'receipt.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt), flush=True)
    assert code == 0


if __name__ == '__main__':
    main()
