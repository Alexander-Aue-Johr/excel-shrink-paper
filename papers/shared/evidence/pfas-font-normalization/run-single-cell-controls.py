"""Test the single empty BlinkMacSystemFont cell independently of other cleanup."""
import importlib.util
import json
import re
import sys
import time
import zipfile
from pathlib import Path

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
sys.path.insert(0, str(BASE))
spec = importlib.util.spec_from_file_location('native_identity', BASE / 'run-native-com-identity-batch-20261201.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
import psutil

ROOT = Path('G:/deltasieve-work/post-icde2027/pfas-single-font-cell-controls-20261201')
CURRENT = Path('G:/deltasieve-work/post-icde2027/production-v45-worker3-next200-20261201/case-000553/comparison')
PART = 'xl/worksheets/sheet8.xml'


def insert_row_seven(sheet, row):
    assert re.search(rb'<row\b[^>]*\br="7"', sheet) is None
    following = next((match for match in re.finditer(rb'<row\b[^>]*\br="([0-9]+)"', sheet)
                      if int(match.group(1)) > 7), None)
    offset = following.start() if following else sheet.index(b'</sheetData>')
    return sheet[:offset] + row + sheet[offset:]


def write_control(source, target, replacement):
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(target, 'w') as after:
        for entry in before.infolist():
            native.require_resources()
            after.writestr(entry, replacement if entry.filename == PART else before.read(entry.filename))
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(target) as after:
        assert before.namelist() == after.namelist()
        for name in before.namelist():
            assert after.read(name) == (replacement if name == PART else before.read(name))


def main():
    assert not ROOT.exists()
    native.require_resources()
    ROOT.mkdir()
    (ROOT / 'inputs').mkdir()
    (ROOT / 'temp').mkdir()
    original = CURRENT / 'original.before-save.xlsx'
    candidate = CURRENT / 'default.before-save.xlsx'
    identities = {str(path):native.digest(path) for path in [original, candidate]}
    with zipfile.ZipFile(original) as before, zipfile.ZipFile(candidate) as after:
        original_sheet = before.read(PART)
        candidate_sheet = after.read(PART)
    row = re.search(rb'<row\b[^>]*\br="7"[^>]*>.*?</row>', original_sheet).group()
    cell = b'<c r="B7" s="82"/>'
    assert row.count(cell) == 1 and original_sheet.count(cell) == 1
    without_font_cell = row.replace(cell, b'')
    controls = [
        ('00-sheetshrink-add-row7-with-B7', candidate, insert_row_seven(candidate_sheet, row)),
        ('01-sheetshrink-add-same-row7-without-B7', candidate, insert_row_seven(candidate_sheet, without_font_cell)),
        ('02-original-remove-only-B7', original, original_sheet.replace(cell, b'')),
    ]
    manifest = []
    for label, source, replacement in controls:
        target = ROOT / 'inputs' / (label + '.xlsx')
        write_control(source, target, replacement)
        manifest.append({'name':target.name, 'sha256':native.digest(target),
                         'modified_part':PART, 'description':label})
    (ROOT / 'controls.json').write_text(json.dumps(manifest, indent=2))

    # Do not add a second simultaneous diagnostic Excel worker.
    previous = Path('G:/deltasieve-work/post-icde2027/pfas-font-normalization-controls-20261201')
    state = json.loads((previous / 'state.json').read_text())
    while True:
        try:
            owner = psutil.Process(state['controller_pid'])
            if abs(owner.create_time() - state['controller_started']) > 0.01:
                break
            time.sleep(2)
        except psutil.NoSuchProcess:
            break
    receipt = json.loads((previous / 'receipt.json').read_text())
    assert receipt['returncode'] == 0 and receipt['job_counters']['active_processes'] == 0
    binary = Path('D:/DSV2/runtime-identity-opening-monitor-v2-20261201/excel-rebuild.exe')
    assert native.digest(binary) == 'cfcf804719c3c9944ba5e05d5920c8f581c16b9a363526621e96600520bb7213'
    started = time.time()
    code, counters = native.run_native(ROOT, binary, manifest, ROOT / 'state.json', started)
    assert identities == {str(path):native.digest(path) for path in [original, candidate]}
    result = {'started':started, 'finished':time.time(), 'returncode':code,
              'job_counters':counters, 'source_identities':identities,
              'controls':manifest, 'paired_pixel_comparison_performed':False,
              'scope':'Counterfactual single-cell cause controls; no corpus validation or visual verdict.'}
    (ROOT / 'receipt.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result), flush=True)
    assert code == 0


if __name__ == '__main__':
    main()
