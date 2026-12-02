"""Bind native Office.js declaration properties to a closed, exact input pair."""
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from native_officejs_declaration_properties import verify_empty_veryhidden_observations


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def unbound_declarations(path):
    with zipfile.ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
    ns = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    rid = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    sheets = workbook.findall('s:sheets/s:sheet', ns)
    names = [sheet.get('name') for sheet in sheets]
    if None in names or len(set(names)) != len(names):
        raise ValueError('Ambiguous source worksheet declarations')
    return [dict(name=sheet.get('name'), state=sheet.get('state', 'visible'),
                 relationship_id=sheet.get(rid, ''), issue='empty_sheet_relationship_id')
            for sheet in sheets if not sheet.get(rid)]


def qualify(row, receipt_path, admission_path):
    receipt_path = Path(receipt_path)
    receipt = read(receipt_path)
    admission = read(admission_path)
    if (admission['status'] != 'qualified_for_local_production'
            or digest(admission['qualification_proof']) != admission['qualification_proof_sha256']):
        raise ValueError('Native metadata runtime is not qualified')
    if receipt.get('status') not in ('completed_no_differences', 'completed_with_findings'):
        raise ValueError('Native attempt is incomplete')
    for phase in ('native', 'retention'):
        execution = receipt.get(phase, {})
        if (execution.get('returncode') != 0
                or execution.get('job_counters', {}).get('active_processes') != 0):
            raise ValueError('Native/retention job is not closed successfully')
    binaries = receipt.get('binary_hashes', {})
    if not binaries or set(binaries.values()) != {admission['binary_sha256']}:
        raise ValueError('Receipt does not bind the qualified metadata binary')
    if (receipt['corpus'], receipt['name']) != (row['corpus'], row['name']):
        raise ValueError('Receipt belongs to another workbook')
    for field in ('original', 'sheetshrink'):
        expected = row[field + '_sha256']
        if receipt[field + '_sha256'] != expected or digest(row[field]) != expected:
            raise ValueError('Current input bytes differ from native receipt')
    original_issues = unbound_declarations(row['original'])
    candidate_issues = unbound_declarations(row['sheetshrink'])
    if original_issues != candidate_issues:
        raise ValueError('Unbound source and candidate declarations differ')
    expected_issues = [dict(name=s['name'], state=s.get('state'),
                           relationship_id=s.get('relationship_id', ''), issue=s['issue'])
                       for s in row['worksheets'] if s.get('issue')]
    if expected_issues != original_issues:
        raise ValueError('Inventory issues differ from actual input declarations')
    retained = receipt_path.parent / 'retained'
    report_path = retained / 'report.json'
    if Path(receipt['retained_report']).resolve() != report_path.resolve():
        raise ValueError('Receipt points outside its retained bundle')
    bundle = read(retained / 'bundle.json')
    files = {'report.json': bundle['report'], **bundle['images'], **bundle['artifacts']}
    for relative, expected in files.items():
        path = (retained / relative).resolve()
        if not path.is_relative_to(retained.resolve()):
            raise ValueError('Bundle path escapes retained directory')
        if path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
            raise ValueError('Retained bundle does not match its manifest')
    report = read(report_path)
    if report.get('status') != 'completed_with_limitations':
        raise ValueError('Retained native workflow is not complete')
    if report['portable_report']['different_regions'] != receipt['differences']:
        raise ValueError('Raw finding count differs from receipt')
    names = verify_empty_veryhidden_observations(row, report)
    return dict(corpus=row['corpus'], name=row['name'],
                original_sha256=row['original_sha256'], candidate_sha256=row['sheetshrink_sha256'],
                status='paired_native_empty_veryhidden_officejs_properties_verified',
                declaration_names=names, receipt=str(receipt_path), receipt_sha256=digest(receipt_path),
                source_audit=str(report_path), source_audit_sha256=digest(report_path),
                bundle_sha256=digest(retained / 'bundle.json'),
                runtime_admission_sha256=digest(admission_path),
                full_rebuild=False, paired_pixels=False, researcher_reviewed=False,
                scope='Native pre-save worksheet properties only. Existing raw findings remain unchanged; this record creates no missing comparison.')
