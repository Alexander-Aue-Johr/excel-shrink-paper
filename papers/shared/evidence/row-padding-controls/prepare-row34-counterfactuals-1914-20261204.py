"""Prepare private row34 counterfactuals without changing corpus inputs."""
import copy
import gzip
import hashlib
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from native_attempt_inputs import validate_assignment

BASE = Path(__file__).parent
SOURCE_ROOT = Path('V:/deltasieve-work/post-icde2027/production-v106-worker2-batch0004-resume-20261204/case-029321')
ROOT = Path('V:/deltasieve-work/post-icde2027/row34-counterfactual-inputs-1914-20261204')
TEMPLATE = 'production-v106-worker1-batch0002-next4-20261204'
NEW = 'production-v106-worker1-batch0007-next3-20261204'
NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
RID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    assert not ROOT.exists()
    receipt = json.loads((SOURCE_ROOT / 'receipt.json').read_bytes())
    matrix = BASE / 'coverage-matrix-empty-tail-height-1232-20261204-r29.jsonl.gz'
    with gzip.open(matrix, 'rt', encoding='utf-8') as stream:
        matches = [r for r in map(json.loads, stream) if r['name'] == receipt['name']]
    assert len(matches) == 1
    target = matches[0]
    for role in ('original', 'sheetshrink'):
        assert digest(Path(target[role])) == target[role + '_sha256'] == receipt[role + '_sha256']
    report = json.loads(Path(receipt['retained_report']).read_bytes())
    affected = {r['sheet'] for r in report['comparisons'][0]['findings']}
    assert len(affected) == 19
    ROOT.mkdir()
    variants = {'full_header': {}, 'height_only': {}, 'padding_only': {}}
    changes = []
    with zipfile.ZipFile(target['original']) as original, zipfile.ZipFile(target['sheetshrink']) as candidate:
        wb = ET.fromstring(candidate.read('xl/workbook.xml'))
        rels = {n.get('Id'): n.get('Target') for n in ET.fromstring(candidate.read('xl/_rels/workbook.xml.rels'))}
        for sheet in wb.find('s:sheets', NS):
            if sheet.get('name') not in affected:
                continue
            rel = rels[sheet.get(RID)]
            part = rel.lstrip('/') if rel.startswith('/') else posixpath.normpath('xl/' + rel)
            before = candidate.read(part)
            rows = ET.fromstring(before).findall('s:sheetData/s:row', NS)
            assert all(int(r.get('r')) < 34 for r in rows)
            source = original.read(part)
            headers = re.findall(rb'<row\b[^>]*\br="34"[^>]*>', source)
            assert len(headers) == 1
            header = headers[0].removesuffix(b'>').removesuffix(b'/') + b'/>'
            parsed = ET.fromstring(header.replace(b'x14ac:dyDescent', b'dyDescent'))
            assert parsed.get('ht') == '13.5' and parsed.get('thickTop') == '1'
            assert before.count(b'</sheetData>') == 1
            for name, row in [('full_header', header), ('height_only', b'<row r="34" ht="13.5"/>'), ('padding_only', b'<row r="34" thickTop="1"/>')]:
                variants[name][part] = before.replace(b'</sheetData>', row + b'</sheetData>')
            changes.append(dict(sheet=sheet.get('name'), part=part, original_row_header=header.decode('ascii')))
        assert len(changes) == 19
        assignments = []
        for index, (name, replacements) in enumerate(variants.items()):
            output = ROOT / (name + '.xlsx')
            with zipfile.ZipFile(output, 'x') as out:
                for info in candidate.infolist():
                    out.writestr(copy.copy(info), replacements.get(info.filename, candidate.read(info.filename)))
                out.comment = candidate.comment
            with zipfile.ZipFile(output) as out:
                assert set(out.namelist()) == set(candidate.namelist())
                changed_parts = [p for p in out.namelist() if out.read(p) != candidate.read(p)]
                assert set(changed_parts) == set(replacements)
            assignment = dict(queue_index=866000+index, corpus='diagnostic', name=name+'.xlsx',
                              original=target['original'], original_sha256=target['original_sha256'],
                              sheetshrink=str(output), sheetshrink_sha256=digest(output),
                              diagnostic_provenance=dict(control_type='row34_metadata_restoration',
                                  source_corpus=target['corpus'], source_name=target['name'],
                                  source_candidate_sha256=target['sheetshrink_sha256'],
                                  matrix_sha256=digest(matrix), variant=name, changed_parts=changed_parts,
                                  scope='Private counterfactual only; not a new producer output or corpus coverage.'))
            validate_assignment(assignment)
            assignments.append(assignment)
    summary = json.loads((BASE / (TEMPLATE+'-summary.json')).read_bytes())
    template = BASE / ('run-'+TEMPLATE+'.py')
    assert digest(template) == summary['launcher_template_sha256']
    launcher = BASE / ('run-'+NEW+'.py')
    queue = BASE / (NEW+'-queue.jsonl.gz')
    output = BASE / (NEW+'-summary.json')
    work_root = Path('V:/deltasieve-work/post-icde2027') / NEW
    assert not any(p.exists() for p in (launcher, queue, output, work_root))
    launcher.write_text(template.read_text().replace(TEMPLATE,NEW), encoding='utf-8')
    with gzip.open(queue,'xt',encoding='utf-8') as stream:
        for assignment in assignments:
            stream.write(json.dumps(assignment)+'\n')
    summary.update(total=3, corpora={'diagnostic':3}, queue_sha256=digest(queue),
                   launcher_template_sha256=digest(launcher), physical_work_root=str(work_root),
                   original_path_link=str(Path('G:/deltasieve-work/post-icde2027')/NEW),
                   scope='Three private row34 metadata counterfactuals; no corpus credit or producer admission.')
    output.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    work_root.mkdir()
    proof=dict(status='prepared_not_run', changes=changes, assignments=assignments,
               source_receipt_sha256=digest(SOURCE_ROOT/'receipt.json'))
    (ROOT/'preparation.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps(dict(package=NEW,variants=len(assignments),affected_sheets=len(changes))))


if __name__ == '__main__':
    main()
