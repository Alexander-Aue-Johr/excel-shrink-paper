"""Recognize only paired, native-materialized empty veryHidden declarations."""

ALLOWED_CHILDREN = {'dimension', 'sheetViews', 'sheetFormatPr', 'sheetData', 'pageMargins'}
WORKSHEET_TAG = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}worksheet'
RELATIONSHIP_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def qualify_pair(original, candidate):
    if any(entry['status'] != 'closed_native_inventory' for entry in [original, candidate]):
        raise ValueError('Both native open-save operations must have closed inventories')
    if original['native_inventory'] != candidate['native_inventory']:
        raise ValueError('Native sheet inventories differ')
    if original['unbound_source_declarations'] != candidate['unbound_source_declarations']:
        raise ValueError('Source declarations differ')
    if original['materialized'] != candidate['materialized']:
        raise ValueError('Saved materialized parts differ')
    names = set()
    native = {item['name']: item for item in original['native_inventory']['sheets']['items']}
    for declaration in original['unbound_source_declarations']:
        name = declaration['name']
        if name in names or declaration.get(RELATIONSHIP_ID) or declaration.get('state') != 'veryHidden':
            raise ValueError('Not a unique unbound veryHidden declaration')
        names.add(name)
        item = native[name]
        if item['native_type_value'] != -4167 or item['native_visibility_value'] != 2:
            raise ValueError('Native object is not a veryHidden worksheet')
        part = original['materialized'][name]
        if (part['root_tag'] != WORKSHEET_TAG or part['stored_cells'] != 0
                or not set(part['child_names']) <= ALLOWED_CHILDREN
                or not part['part_sha256']):
            raise ValueError('Materialized worksheet is not proven empty and bounded')
    if not names or names != set(original['materialized']):
        raise ValueError('Declaration and materialization sets differ')
    return sorted(names)
