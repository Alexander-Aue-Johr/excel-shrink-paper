"""Resolve only matching, natively materialized empty worksheet declarations.

This returns a worksheet-scope proof, never a workbook validation verdict.
The caller must retain native qualification, findings and prior failures.
"""
import hashlib
import json
from pathlib import Path
import posixpath
import xml.etree.ElementTree as ET
import zipfile

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
RID = '{' + REL + '}id'
NS = {'s': MAIN}
METHOD = 'matching_native_materialized_empty_declarations_v1'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(node):
    return ET.canonicalize(ET.tostring(node, encoding='unicode'))


def default_environment(archive):
    styles = ET.fromstring(archive.read('xl/styles.xml'))
    require(styles.tag == '{' + MAIN + '}styleSheet', 'Unknown stylesheet root')
    allowed_sections = {'numFmts','fonts','fills','borders','cellStyleXfs','cellXfs',
                        'cellStyles','dxfs','tableStyles','colors','extLst'}
    require(all(node.tag.startswith('{' + MAIN + '}') and node.tag.split('}', 1)[1] in allowed_sections
                for node in styles), 'Unknown global stylesheet section')
    formats = styles.findall('s:numFmts', NS)
    require(len(formats) <= 1, 'Repeated number-format table')
    format_ids = [int(node.get('numFmtId', '-1')) for table in formats for node in table]
    require(all(value >= 164 for value in format_ids) and len(format_ids) == len(set(format_ids)),
            'Builtin or repeated number-format override')
    names = ('fonts', 'fills', 'borders', 'cellStyleXfs', 'cellXfs')
    tables = {}
    for name in names:
        matches = styles.findall('s:' + name, NS)
        require(len(matches) == 1 and len(matches[0]) > 0, 'Missing or repeated style table')
        table = matches[0]
        require(table.get('count') is None or int(table.get('count')) == len(table), 'Inconsistent style-table count')
        tables[name] = table
    for name in ('cellXfs', 'cellStyleXfs'):
        first = tables[name][0]
        require(all(first.get(key, '0') == '0' for key in ('fontId', 'fillId', 'borderId', 'numFmtId', 'xfId')),
                'Default format references a nonzero component')
    normals = [node for node in styles.findall('s:cellStyles/s:cellStyle', NS) if node.get('builtinId') == '0']
    require(len(normals) == 1 and normals[0].get('xfId') == '0', 'Normal style is not the first base style')
    # Only the first components are reachable from the admitted zero-reference
    # default styles. Other cells/tables are outside this empty-sheet proof.
    return dict(root_attributes=styles.attrib,
                components={name:canonical(tables[name][0]) for name in names},
                table_attributes={name:{key:value for key,value in tables[name].attrib.items() if key != 'count'} for name in names},
                normal=canonical(normals[0]),
                other_style_metadata={name:[canonical(node) for node in styles.findall('s:' + name, NS)]
                                      for name in ('colors', 'extLst')},
                themes={name:hashlib.sha256(archive.read(name)).hexdigest()
                        for name in archive.namelist() if name.startswith('xl/theme/')})


def empty_sheet(xml):
    require(xml.tag == '{' + MAIN + '}worksheet', 'Materialized part is not a worksheet')
    allowed_root = {'{http://schemas.openxmlformats.org/markup-compatibility/2006}Ignorable',
                    '{http://schemas.microsoft.com/office/spreadsheetml/2014/revision}uid'}
    require(set(xml.attrib) <= allowed_root, 'Unknown worksheet root attribute')
    allowed = {'dimension', 'sheetViews', 'sheetFormatPr', 'sheetData', 'pageMargins'}
    children = [node.tag for node in xml]
    require(all(tag.startswith('{' + MAIN + '}') and tag.split('}', 1)[1] in allowed for tag in children),
            'Worksheet has content or metadata outside the empty family')
    require(len(children) == len(set(children)), 'Repeated worksheet section')
    data = xml.find('s:sheetData', NS)
    require(data is not None and not data.attrib and len(data) == 0 and not (data.text or '').strip(),
            'Worksheet contains rows or data')
    dimension = xml.find('s:dimension', NS)
    require(dimension is not None and dimension.attrib == {'ref':'A1'} and len(dimension) == 0,
            'Nontrivial worksheet extent')
    views = xml.find('s:sheetViews', NS)
    require(views is not None and not views.attrib and len(views) == 1, 'Unknown sheet views')
    view = views[0]
    require(view.tag == '{' + MAIN + '}sheetView' and view.attrib == {'workbookViewId':'0'} and len(view) == 0,
            'Nondefault worksheet view')
    fmt = xml.find('s:sheetFormatPr', NS)
    allowed_format = {'defaultRowHeight', '{http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac}dyDescent'}
    require(fmt is not None and set(fmt.attrib) <= allowed_format and fmt.get('defaultRowHeight') == '15' and len(fmt) == 0,
            'Nondefault worksheet geometry')
    margins = xml.find('s:pageMargins', NS)
    if margins is not None:
        require(set(margins.attrib) <= {'left','right','top','bottom','header','footer'} and len(margins) == 0,
                'Unknown page margins')


def inspect_state(path, requested, materialized):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), 'Repeated ZIP part')
        workbook = ET.fromstring(archive.read('xl/workbook.xml'))
        declarations = list(workbook.findall('s:sheets/s:sheet', NS))
        sheet_names = [node.get('name') for node in declarations]
        require(len(sheet_names) == len(set(sheet_names)), 'Repeated sheet name')
        relations = list(ET.fromstring(archive.read('xl/_rels/workbook.xml.rels')))
        identifiers = [node.get('Id') for node in relations]
        require(len(identifiers) == len(set(identifiers)), 'Repeated relationship identifier')
        by_id = {node.get('Id'):node for node in relations}
        records = {}
        for declaration in declarations:
            name = declaration.get('name')
            if name not in requested:
                continue
            require(declaration.get('state') == 'veryHidden', 'Declaration is not very hidden')
            if not materialized:
                require(declaration.get(RID) == '', 'Input declaration has a relationship')
                require('' not in by_id, 'Empty identifier resolves to a relationship')
                records[name] = dict(declaration=declaration.attrib)
                continue
            relationship = by_id.get(declaration.get(RID))
            require(relationship is not None and relationship.get('Type') == REL + '/worksheet', 'No materialized worksheet relationship')
            require(relationship.get('TargetMode', 'Internal') == 'Internal', 'External materialized relationship')
            target = relationship.get('Target', '')
            part = target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join('xl', target))
            require(part.startswith('xl/worksheets/') and '..' not in part.split('/'), 'Materialized part outside worksheets')
            rel_part = posixpath.join(posixpath.dirname(part), '_rels', posixpath.basename(part) + '.rels')
            require(rel_part not in names, 'Materialized worksheet has relationships')
            raw = archive.read(part)
            empty_sheet(ET.fromstring(raw))
            records[name] = dict(declaration=declaration.attrib, part=part,
                                 xml_sha256=hashlib.sha256(raw).hexdigest())
        require(set(records) == requested, 'Missing requested declaration')
        return dict(sha256=digest(path), sheet_names=sheet_names, records=records,
                    default_environment=default_environment(archive) if materialized else None)


def qualify(row, evidence):
    try:
        require(row['sheetshrink_validation_status'] == 'producer_revision_native_done_sheet_declarations_unresolved',
                'Workbook has a different unresolved obligation')
        require(evidence['methodology_status'] in ('current_native_verified_workflow','native_reused_via_identical_zip_payloads'),
                'Native method not qualified')
        declarations = [sheet for sheet in row['output_sheet_declarations'] if sheet.get('kind') == 'unresolved' or sheet.get('issue')]
        require(declarations and all(sheet.get('issue') == 'empty_sheet_relationship_id' for sheet in declarations),
                'Unsupported declaration issue')
        requested = {sheet['name'] for sheet in declarations}
        require(len(requested) == len(declarations), 'Repeated unresolved declaration')
        report_path = Path(evidence['report'])
        require(digest(report_path) == evidence['report_sha256'], 'Report identity changed')
        report = json.loads(report_path.read_bytes())
        require(report['workbook_inventory']['complete'], 'Incomplete original inventory')
        require(report['workbook_inventory']['original_sha256'] == evidence['original_sha256'] == row['original_sha256'],
                'Original input identity mismatch')
        inventories = report['native_worksheet_inventories']
        require(set(inventories) == {'O','SD'}, 'Unexpected native inventory lanes')
        expected = [sheet['name'] for sheet in row['output_sheet_declarations']]
        for entry in inventories.values():
            inventory = entry['inventory']
            names = [sheet['name'] for sheet in inventory['items']]
            require(inventory.get('complete') is True and inventory.get('count') == len(names), 'Incomplete native inventory')
            require(names == expected and len(names) == len(set(names)), 'Native sheet order or names differ')
        comparison = report_path.parent.parent / 'comparison'
        states = {name:inspect_state(comparison / name, requested, materialized)
                  for name, materialized in (('original.before-save.xlsx',False), ('default.before-save.xlsx',False),
                                             ('OR-rebuilt.xlsx',True), ('SDR-rebuilt.xlsx',True))}
        require(states['original.before-save.xlsx']['sha256'] == evidence['original_sha256'], 'Original before-save identity mismatch')
        require(states['default.before-save.xlsx']['sha256'] == evidence['candidate_sha256'], 'Candidate before-save identity mismatch')
        require(all(state['sheet_names'] == expected for state in states.values()), 'Saved declaration order differs')
        require(states['original.before-save.xlsx']['records'] == states['default.before-save.xlsx']['records'],
                'Input unresolved declarations differ')
        left, right = states['OR-rebuilt.xlsx'], states['SDR-rebuilt.xlsx']
        require(left['records'] == right['records'], 'Materialized worksheet bytes or declarations differ')
        require(left['default_environment'] == right['default_environment'], 'Default rendering environment differs')
        return dict(scope_resolved=True, method=METHOD, report_sha256=digest(report_path),
                    names=sorted(requested), states=states, researcher_reviewed=False,
                    scope='Matching empty materialization only. Existing native qualification, pixel findings, other worksheet obligations and prior failures remain authoritative.')
    except (ValueError, KeyError, IndexError, ET.ParseError, zipfile.BadZipFile) as failure:
        return dict(scope_resolved=False, method=METHOD, reason=str(failure))
