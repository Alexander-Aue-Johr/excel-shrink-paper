"""Recognize empty very-hidden declarations materialized by an identity control.

This applies only after the caller proves byte-identical input archives and a
successful native original-only rebuild. It is not a paired-pixel result.
"""
import hashlib
import posixpath
import zipfile
import xml.etree.ElementTree as ET

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def workbook(archive):
    root = ET.fromstring(archive.read('xl/workbook.xml'))
    sheets = root.find('{' + MAIN + '}sheets')
    if sheets is None:
        raise ValueError('Missing workbook sheet inventory')
    items = list(sheets)
    names = [item.get('name') for item in items]
    if None in names or len(set(names)) != len(names):
        raise ValueError('Ambiguous sheet names')
    return items


def verify_materialization(source_path, saved_path):
    with zipfile.ZipFile(source_path) as source, zipfile.ZipFile(saved_path) as saved:
        for archive in (source, saved):
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError('Duplicate ZIP member')
        original = workbook(source)
        converted = workbook(saved)
        if len(original) != len(converted):
            raise ValueError('Native save changed sheet count')
        source_relationships = ET.fromstring(source.read('xl/_rels/workbook.xml.rels'))
        source_relations = {item.attrib['Id']: item for item in source_relationships}
        if len(source_relations) != len(source_relationships):
            raise ValueError('Ambiguous source relationships')
        relationships = ET.fromstring(saved.read('xl/_rels/workbook.xml.rels'))
        relation_items = list(relationships)
        relations = {item.attrib['Id']: item for item in relation_items}
        if len(relations) != len(relation_items):
            raise ValueError('Ambiguous saved relationships')
        result = []
        for before, after in zip(original, converted):
            if (before.get('name'), before.get('state', 'visible')) != (after.get('name'), after.get('state', 'visible')):
                raise ValueError('Native save changed sheet names/order/visibility')
            if before.get('{' + REL + '}id'):
                prior_relation = source_relations.get(before.get('{' + REL + '}id'))
                next_relation = relations.get(after.get('{' + REL + '}id'))
                if (prior_relation is None or next_relation is None
                        or prior_relation.get('Type') != next_relation.get('Type')):
                    raise ValueError('A previously bound sheet changed type or lost its relationship')
                continue
            if before.get('state') != 'veryHidden':
                raise ValueError('Unbound source declaration is not very-hidden')
            relation = relations.get(after.get('{' + REL + '}id'))
            if (relation is None or relation.get('Type') != REL + '/worksheet'
                    or relation.get('TargetMode', 'Internal') != 'Internal'):
                raise ValueError('Materialized declaration is not an internal worksheet')
            target = relation.get('Target', '')
            part = posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join('xl', target))
            if not part.startswith('xl/worksheets/') or '..' in part.split('/'):
                raise ValueError('Worksheet relationship escapes its expected location')
            if saved.getinfo(part).file_size > 65536:
                raise ValueError('Materialized sheet exceeds the bounded empty-sheet form')
            raw = saved.read(part)
            sheet = ET.fromstring(raw)
            if sheet.tag != '{' + MAIN + '}worksheet':
                raise ValueError('Materialized part is not worksheet XML')
            allowed = {'dimension', 'sheetViews', 'sheetFormatPr', 'sheetData', 'pageMargins'}
            if any(child.tag not in {'{' + MAIN + '}' + name for name in allowed} for child in sheet):
                raise ValueError('Materialized sheet contains unsupported content')
            data = sheet.findall('{' + MAIN + '}sheetData')
            if len(data) != 1 or len(data[0]) or (data[0].text or '').strip():
                raise ValueError('Materialized sheet has rows, cells or nonempty sheetData')
            for child in sheet:
                if child.tag != '{' + MAIN + '}sheetViews' and len(child):
                    raise ValueError('Unexpected nested sheet content')
            views = sheet.find('{' + MAIN + '}sheetViews')
            if views is not None and any(view.tag != '{' + MAIN + '}sheetView' or len(view) for view in views):
                raise ValueError('Unsupported nested materialized view content')
            rel_part = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
            if rel_part in saved.namelist():
                raise ValueError('Materialized worksheet has additional relationships')
            result.append(dict(name=before.get('name'), part=part,
                               saved_part_sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)))
        if not result:
            raise ValueError('No unbound sheet was materialized')
        return {'status': 'native_identity_unbound_empty_veryhidden_materialization_verified',
                'sheets': result, 'scope': 'Original-only exact-input identity control; saved empty XML, not paired pixels or an Office.js used-range observation.'}
