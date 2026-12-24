"""Independently verify a declared view against the actual pre-save packages.

This verifies the observation preparation only. It never grants corpus coverage
or bypasses the separate native-method and later opening-preparation gates.
"""
import hashlib
from pathlib import Path
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
SHEET_TAG = re.compile(rb'<(?:[A-Za-z_][A-Za-z0-9_.-]*:)?sheet\b[^<>]*>')
STATE_ATTRIBUTE = re.compile(rb'\sstate\s*=\s*([\'"])(hidden|veryHidden)\1')
MAX_METADATA = 8 * 1024**2
MAX_PAYLOAD = 256 * 1024**2


def read_metadata(package, name):
    require(package.getinfo(name).file_size <= MAX_METADATA, 'Metadata exceeds audit budget')
    value = package.read(name)
    require(b'<!DOCTYPE' not in value and b'<!ENTITY' not in value, 'DTD metadata is unsupported')
    return value


def verify_worksheet_part(package, relationship_id, expected_part):
    relationship_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    root = ET.fromstring(read_metadata(package, 'xl/_rels/workbook.xml.rels'))
    require(root.tag == '{' + relationship_ns + '}Relationships', 'Foreign relationship owner')
    children = list(root)
    require(all(child.tag == '{' + relationship_ns + '}Relationship' for child in children),
            'Foreign relationship child')
    ids = [child.get('Id') for child in children]
    require(None not in ids and len(ids) == len(set(ids)), 'Ambiguous relationship identities')
    selected = [child for child in children if child.get('Id') == relationship_id]
    require(len(selected) == 1, 'Worksheet relationship missing')
    rel = selected[0]
    require(rel.get('Type') == 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet'
            and rel.get('TargetMode') in [None, 'Internal'], 'Non-worksheet or external relationship')
    target = rel.get('Target', '')
    require(target and not any(c in target for c in '%\\:?#'), 'Encoded/external target')
    part = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/' + target)
    require(not part.startswith('../') and part == expected_part, 'Worksheet part differs')
    types_ns = 'http://schemas.openxmlformats.org/package/2006/content-types'
    types = ET.fromstring(read_metadata(package, '[Content_Types].xml'))
    require(types.tag == '{' + types_ns + '}Types', 'Foreign content-type owner')
    overrides = types.findall('{' + types_ns + '}Override')
    parts = [entry.get('PartName') for entry in overrides]
    require(None not in parts and len(parts) == len(set(parts)), 'Ambiguous content-type parts')
    selected = [entry for entry in overrides if entry.get('PartName') == '/' + part]
    require(len(selected) == 1 and selected[0].get('ContentType') ==
            'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml',
            'Requested part is not an ordinary worksheet content type')
    require(ET.fromstring(read_metadata(package, part)).tag == '{' + NS + '}worksheet',
            'Requested part has a foreign XML owner')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect_workbook(source, prepared, worksheet, visibility, index):
    require(len(source) <= MAX_METADATA and len(prepared) <= MAX_METADATA,
            'Workbook metadata exceeds audit budget')
    require(b'<!DOCTYPE' not in source and b'<!ENTITY' not in source,
            'DTD metadata is unsupported')
    root = ET.fromstring(source)
    require(root.tag == '{' + NS + '}workbook', 'Foreign workbook owner')
    sheets = root.findall('./{' + NS + '}sheets/{' + NS + '}sheet')
    matches = [i for i, sheet in enumerate(sheets) if sheet.get('name') == worksheet]
    require(matches == [index - 1], 'Requested worksheet ownership/order differs')
    require(sheets[index - 1].get('state') == visibility, 'Stored visibility differs')
    tags = list(SHEET_TAG.finditer(source))
    require(len(tags) == len(sheets), 'Ambiguous lexical worksheet ownership')
    tag = tags[index - 1]
    attributes = list(STATE_ATTRIBUTE.finditer(tag.group()))
    require(len(attributes) == 1, 'Visibility attribute is not uniquely auditable')
    state = attributes[0]
    require(state.group(2).decode() == visibility, 'Lexical visibility differs')
    start, end = tag.start() + state.start(2), tag.start() + state.end(2)
    require(source[:start] + b'visible' + source[end:] == prepared,
            'View changed bytes beyond the one visibility value')
    return sheets[index - 1]


def verify_input(source, prepared, evidence, *, worksheet, visibility, index):
    require(visibility in ['hidden', 'veryHidden'], 'Unsupported stored visibility')
    require(type(index) is int and index > 0, 'Invalid worksheet index')
    require(digest(source) == evidence['source_sha256'], 'Raw source hash differs')
    require(digest(prepared) == evidence['prepared_sha256'], 'Prepared package hash differs')
    require(evidence['changed_parts'] == ['xl/workbook.xml'], 'Unexpected changed parts')
    with zipfile.ZipFile(source) as raw, zipfile.ZipFile(prepared) as view:
        names = raw.namelist()
        require(len(names) == len(set(names)), 'Duplicate raw ZIP members')
        require(len(view.namelist()) == len(set(view.namelist())), 'Duplicate prepared ZIP members')
        require(set(names) == set(view.namelist()), 'ZIP member set differs')
        require(sum(x.file_size for x in raw.infolist()) <= MAX_PAYLOAD
                and sum(x.file_size for x in view.infolist()) <= MAX_PAYLOAD,
                'Package exceeds independent audit budget')
        before = raw.read('xl/workbook.xml')
        after = view.read('xl/workbook.xml')
        sheet = inspect_workbook(before, after, worksheet, visibility, index)
        require(hashlib.sha256(before).hexdigest() == evidence['workbook_xml_before_sha256'],
                'Raw workbook XML hash differs')
        require(hashlib.sha256(after).hexdigest() == evidence['workbook_xml_after_sha256'],
                'Prepared workbook XML hash differs')
        relationship_id = sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        require(relationship_id == evidence['worksheet_relationship_id'], 'Relationship identity differs')
        verify_worksheet_part(raw, relationship_id, evidence['worksheet_part'])
        preserved = 0
        for name in names:
            if name == 'xl/workbook.xml':
                continue
            require(raw.read(name) == view.read(name), 'Unrelated ZIP payload changed: ' + name)
            preserved += 1
        require(type(evidence['preserved_member_payloads']) is int
                and evidence['preserved_member_payloads'] == preserved,
                'Preserved member count differs')
    return {'source_sha256': evidence['source_sha256'],
            'prepared_sha256': evidence['prepared_sha256'],
            'preserved_member_payloads': preserved, 'changed_parts': ['xl/workbook.xml']}
