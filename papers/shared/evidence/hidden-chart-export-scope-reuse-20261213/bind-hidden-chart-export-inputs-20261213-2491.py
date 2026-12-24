"""Bind historical hidden-chart pixels through exact current ZIP payloads."""
import gzip
import hashlib
import json
from pathlib import Path
import posixpath
import time
import xml.etree.ElementTree as ET
import zipfile

from worksheet_view_package_evidence_v1 import digest, read_metadata

ROOT = Path('I:/deltasieve-work/post-icde2027/hidden-chart-input-bindings-20261213-2491')
CANDIDATES = Path('I:/deltasieve-work/post-icde2027/hidden-chart-export-candidates-20261213-2487/contexts.jsonl.gz')
MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def fingerprint(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns, info.st_ino


def chart_declaration(path, context):
    with zipfile.ZipFile(path) as package:
        root = ET.fromstring(read_metadata(package, 'xl/workbook.xml'))
        assert root.tag == MAIN + 'workbook'
        sheets = root.findall('./' + MAIN + 'sheets/' + MAIN + 'sheet')
        selected = [(index + 1, sheet) for index, sheet in enumerate(sheets)
                    if sheet.get('name') == context['worksheet']]
        assert len(selected) == 1
        index, sheet = selected[0]
        assert index == context['index'] and sheet.get('state', 'visible') == context['stored_visibility']
        relationships = ET.fromstring(read_metadata(package, 'xl/_rels/workbook.xml.rels'))
        matches = [rel for rel in relationships if rel.get('Id') == sheet.get(REL)]
        assert len(matches) == 1
        relationship = matches[0]
        assert relationship.get('Type') == 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/chartsheet'
        assert relationship.get('TargetMode') in (None, 'Internal')
        target = relationship.get('Target', '')
        assert target and not any(char in target for char in '%\\:?#')
        part = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/' + target)
        assert not part.startswith('../')
        assert ET.fromstring(read_metadata(package, part)).tag == MAIN + 'chartsheet'
        return dict(name=sheet.get('name'), index=index, stored_visibility=sheet.get('state'),
                    relationship_id=sheet.get(REL), part=part)


def main():
    ROOT.mkdir()
    with gzip.open(CANDIDATES, 'rt', encoding='utf-8') as stream:
        candidates = [json.loads(line) for line in stream]
    files, pairs, declarations, results = {}, {}, {}, []

    def checked_file(value, expected):
        path = Path(value)
        assert path.is_file() and not path.is_symlink() and not path.is_junction()
        key = str(path)
        if key not in files:
            before = fingerprint(path)
            actual = digest(path)
            assert fingerprint(path) == before
            files[key] = dict(sha256=actual, fingerprint=before)
        assert files[key]['sha256'] == expected
        return path

    def payload_equivalence(old, current):
        key = str(old), str(current)
        if key in pairs:
            return pairs[key]
        with zipfile.ZipFile(old) as left, zipfile.ZipFile(current) as right:
            names = left.namelist()
            assert len(names) == len(set(names))
            assert len(right.namelist()) == len(set(right.namelist()))
            assert set(names) == set(right.namelist())
            parts = {}
            for name in names:
                assert left.getinfo(name).file_size == right.getinfo(name).file_size
                with left.open(name) as stream:
                    before = hashlib.file_digest(stream, 'sha256').hexdigest()
                with right.open(name) as stream:
                    after = hashlib.file_digest(stream, 'sha256').hexdigest()
                assert before == after, 'Different ZIP payload: ' + name
                parts[name] = before
        result = dict(old=str(old), current=str(current), member_sha256=parts)
        pairs[key] = result
        return result

    for candidate in candidates:
        context = candidate['context']
        witnesses, errors = [], []
        for export in candidate['paired_export_candidates']:
            try:
                original = checked_file(context['original'], context['original_sha256'])
                current = checked_file(context['candidate'], context['candidate_sha256'])
                report_path = checked_file(export['report'], export['report_sha256'])
                receipt_path = report_path.parent.parent / 'receipt.json'
                receipt_before = fingerprint(receipt_path)
                receipt_sha256 = digest(receipt_path)
                receipt = json.loads(receipt_path.read_bytes())
                assert fingerprint(receipt_path) == receipt_before
                assert receipt['status'] in ('completed_no_differences', 'completed_with_findings')
                assert receipt['original_sha256'] == context['original_sha256']
                assert receipt['sheetshrink_sha256'] == export['native_candidate_sha256']
                for field in ('native', 'retention'):
                    assert receipt[field]['returncode'] == 0
                    assert receipt[field]['job_counters']['active_processes'] == 0
                old = checked_file(receipt['sheetshrink'], export['native_candidate_sha256'])
                payloads = payload_equivalence(old, current)
                contexts = {}
                for role, path in [('original', original), ('candidate', current)]:
                    key = str(path), context['worksheet'], context['index']
                    if key not in declarations:
                        declarations[key] = chart_declaration(path, context)
                    contexts[role] = declarations[key]
                report = json.loads(report_path.read_bytes())
                assert report['workbook_inventory']['original_sha256'] == context['original_sha256']
                assert receipt['retained_report'].replace('\\', '/').lower() == str(report_path).replace('\\', '/').lower()
                witnesses.append(dict(export=export, receipt=str(receipt_path), receipt_sha256=receipt_sha256,
                                      declarations=contexts, payload_equivalence=payloads))
            except (OSError, ValueError, AssertionError, KeyError) as error:
                errors.append(repr(error))
        results.append(dict(context=context, input_bound_export_witnesses=witnesses, errors=errors,
                            primary_ledger_scope_reused=True, new_native_runs=0,
                            observation_scope='Recorded native chart-sheet export, not an ordinary worksheet grid or all visibility combinations.',
                            catalogue_admitted=False, researcher_reviewed=False))
    for name, value in files.items():
        assert fingerprint(Path(name)) == tuple(value['fingerprint'])
    output = ROOT / 'contexts.jsonl.gz'
    with gzip.open(output, 'wt', encoding='utf-8') as stream:
        for result in results:
            stream.write(json.dumps(result, ensure_ascii=True) + '\n')
    proof = dict(at=time.time(), contexts=len(results),
                 input_bound=sum(bool(row['input_bound_export_witnesses']) for row in results),
                 pending=sum(not row['input_bound_export_witnesses'] for row in results),
                 candidates_sha256=digest(CANDIDATES), results_sha256=digest(output), checked_files=files,
                 new_native_runs=0, primary_workbook_credit=False,
                 scope='Exact raw/current inputs, historical closed receipts and all ZIP-member payloads checked. Native chart-export observations remain separate from hidden worksheet views; final catalogue admission pending.')
    (ROOT / 'proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps({key: proof[key] for key in ('contexts', 'input_bound', 'pending')}))


if __name__ == '__main__':
    main()
