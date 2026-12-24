"""Recognize a bounded cached-icon structure, not an embedded-consumer waiver.

No embedded application is activated. The binary remains opaque. A successful
result describes package ownership and declared activation flags only.
"""
import hashlib
import io
import posixpath
import re
import xml.etree.ElementTree as ET

S = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P = 'http://schemas.openxmlformats.org/package/2006/relationships'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
V = 'urn:schemas-microsoft-com:vml'
O = 'urn:schemas-microsoft-com:office:office'
X = 'urn:schemas-microsoft-com:office:excel'
PDF_PROGIDS = {'AcroExch.Document.2015', 'AcroExch.Document.DC', 'AcroExch.Document.7'}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def xml(parts, name, limit=8 * 1024**2):
    raw = parts[name]
    require(len(raw) <= limit, 'metadata_part_limit')
    require(b'<!DOCTYPE' not in raw.upper() and b'<!ENTITY' not in raw.upper(), 'xml_dtd_or_entity')
    scopes = [{}]
    pending = {}
    root = None
    for event, node in ET.iterparse(io.BytesIO(raw), events=('start-ns', 'start', 'end')):
        if event == 'start-ns':
            pending[node[0]] = node[1]
        elif event == 'start':
            scope = dict(scopes[-1], **pending)
            pending = {}
            scopes.append(scope)
            if root is None:
                root = node
            for prefix in node.attrib.get(f'{{{MC}}}Ignorable', '').split():
                require(prefix in scope, 'undeclared_ignorable_prefix')
            if node.tag == f'{{{MC}}}Choice':
                for prefix in node.attrib.get('Requires', '').split():
                    require(prefix in scope, 'undeclared_choice_prefix')
                    if prefix == 'x14':
                        require(scope[prefix] == 'http://schemas.microsoft.com/office/spreadsheetml/2009/9/main',
                                'unexpected_choice_namespace')
        else:
            scopes.pop()
    return root


def target_part(owner, target):
    require(not any(c in target for c in ('\\', '%', '?', '#', ':')), 'ambiguous_relationship_target')
    result = posixpath.normpath(posixpath.join(posixpath.dirname(owner), target))
    require(not result.startswith('../') and not result.startswith('/'), 'escaping_relationship_target')
    return result


def relationships(parts, owner):
    folder, filename = posixpath.split(owner)
    path = posixpath.join(folder, '_rels', filename + '.rels')
    root = xml(parts, path)
    require(root.tag == f'{{{P}}}Relationships', 'relationship_namespace')
    result = {}
    for node in root:
        require(node.tag == f'{{{P}}}Relationship', 'unknown_relationship_node')
        require(set(node.attrib) <= {'Id', 'Type', 'Target', 'TargetMode'}, 'unknown_relationship_attribute')
        key = node.attrib['Id']
        require(key not in result, 'duplicate_relationship_id')
        result[key] = node
    return result


def owned_part(parts, owner, rels, identity, kind):
    relation = rels[identity]
    require(relation.attrib['Type'] == R + '/' + kind, 'relationship_type')
    require(relation.attrib.get('TargetMode', 'Internal') == 'Internal', 'external_object_or_preview')
    target = target_part(owner, relation.attrib['Target'])
    require(target in parts, 'missing_relationship_target')
    return target


def inspect(parts, worksheet):
    require(len(parts) <= 4096 and sum(map(len, parts.values())) <= 512 * 1024**2, 'package_limit')
    require(len({p.casefold() for p in parts}) == len(parts), 'ambiguous_package_paths')
    require(not any('/activex/' in p.lower() or '/ctrlprops/' in p.lower() or
                    'vbaproject' in p.lower() or '/macrosheets/' in p.lower() for p in parts),
            'active_control_or_macro_package')
    sheet = xml(parts, worksheet, 64 * 1024**2)
    require(sheet.tag == f'{{{S}}}worksheet', 'worksheet_namespace')
    owners = sheet.findall(f'{{{S}}}oleObjects')
    require(len(owners) == 1 and not owners[0].attrib, 'ole_object_owner')
    rels = relationships(parts, worksheet)
    legacy = sheet.findall(f'{{{S}}}legacyDrawing')
    require(len(legacy) == 1 and set(legacy[0].attrib) == {f'{{{R}}}id'}, 'legacy_drawing_owner')
    vml_part = owned_part(parts, worksheet, rels, legacy[0].attrib[f'{{{R}}}id'], 'vmlDrawing')
    vml = xml(parts, vml_part)
    vml_rels = relationships(parts, vml_part)
    records = []
    for alternate in owners[0]:
        require(alternate.tag == f'{{{MC}}}AlternateContent' and not alternate.attrib, 'unsupported_object_branch')
        branches = list(alternate)
        require([b.tag for b in branches] == [f'{{{MC}}}Choice', f'{{{MC}}}Fallback'], 'object_branch_order')
        require(branches[0].attrib == {'Requires': 'x14'} and not branches[1].attrib, 'object_branch_capability')
        require(all(len(b) == 1 and b[0].tag == f'{{{S}}}oleObject' for b in branches), 'object_branch_payload')
        primary, fallback = (b[0] for b in branches)
        allowed = {'progId', 'dvAspect', 'shapeId', 'autoLoad', f'{{{R}}}id'}
        require(set(primary.attrib) <= allowed and primary.attrib == fallback.attrib, 'different_or_unknown_object_flags')
        require(primary.attrib['progId'] in PDF_PROGIDS, 'unsupported_object_progid')
        require(primary.attrib.get('autoLoad', 'false') in ('false', '0'), 'object_auto_load_enabled_or_invalid')
        require(primary.attrib.get('dvAspect') == 'DVASPECT_ICON', 'object_not_icon')
        require(re.fullmatch(r'[1-9][0-9]*', primary.attrib['shapeId']) is not None, 'shape_identity')
        require(len(fallback) == 0 and len(primary) == 1, 'object_property_structure')
        props = primary[0]
        require(props.tag == f'{{{S}}}objectPr', 'object_properties_namespace')
        require(set(props.attrib) <= {'defaultSize', 'autoPict', f'{{{R}}}id'}, 'unknown_object_property')
        require(props.attrib.get('autoPict') == '0', 'automatic_object_picture')
        binary = owned_part(parts, worksheet, rels, primary.attrib[f'{{{R}}}id'], 'oleObject')
        require(binary.startswith('xl/embeddings/') and binary.endswith('.bin'), 'object_persistence_scope')
        require(parts[binary].startswith(bytes.fromhex('d0cf11e0a1b11ae1')), 'object_not_compound_header')
        preview = owned_part(parts, worksheet, rels, props.attrib[f'{{{R}}}id'], 'image')
        require(preview.startswith('xl/media/'), 'preview_scope')
        shape_id = '_x0000_s' + primary.attrib['shapeId']
        shapes = [n for n in vml.iter(f'{{{V}}}shape') if n.attrib.get('id') == shape_id]
        require(len(shapes) == 1, 'ambiguous_vml_shape')
        shape = shapes[0]
        data = shape.findall(f'{{{X}}}ClientData')
        require(len(data) == 1 and data[0].attrib == {'ObjectType': 'Pict'}, 'vml_object_not_picture')
        require(not any(n.tag.rsplit('}', 1)[-1] in {'FmlaMacro', 'FmlaLink', 'FmlaRange', 'FmlaTxbx', 'Macro'}
                        for n in shape.iter()), 'vml_formula_or_macro_binding')
        images = shape.findall(f'{{{V}}}imagedata')
        require(len(images) == 1, 'vml_image_owner')
        vml_preview = owned_part(parts, vml_part, vml_rels, images[0].attrib[f'{{{O}}}relid'], 'image')
        require(vml_preview == preview, 'different_vml_and_primary_previews')
        records.append(dict(worksheet=worksheet, shape_id=shape_id, prog_id=primary.attrib['progId'],
                            auto_load_declared=primary.attrib.get('autoLoad', '<schema-default-false>'),
                            persistence_part=binary, persistence_sha256=hashlib.sha256(parts[binary]).hexdigest(),
                            preview_part=preview, preview_sha256=hashlib.sha256(parts[preview]).hexdigest(),
                            vml_part=vml_part))
    require(records and len({r['shape_id'] for r in records}) == len(records), 'empty_or_duplicate_object_set')
    return dict(status='cached_pdf_icon_structure_observed_not_consumer_closure', records=records,
                embedded_bytes_opaque=True, consumer_closure_proven=False,
                runtime_activation_observation='not_performed', runtime_nonactivation_proven=False,
                capture_waiver=False, coverage_credit=False)
