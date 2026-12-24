"""Audit grouped visibility preparation without granting native coverage.

Each target uses the existing single-target lexical ownership check. Only the
declared visibility values may change; all other ZIP payloads must be identical.
"""

import hashlib
import posixpath
import xml.etree.ElementTree as ET
from xml.parsers import expat
import zipfile

import worksheet_view_package_evidence_v1 as single


def verify_worksheet_part(package, relationship_id, expected_part):
    """Check typed ownership with a bounded root probe, not a whole-sheet DOM."""
    require = single.require
    relationship_ns = '{http://schemas.openxmlformats.org/package/2006/relationships}'
    root = ET.fromstring(single.read_metadata(package, 'xl/_rels/workbook.xml.rels'))
    require(root.tag == relationship_ns + 'Relationships', 'Foreign relationship owner')
    children = list(root)
    require(all(child.tag == relationship_ns + 'Relationship' for child in children),
            'Foreign relationship child')
    identifiers = [child.get('Id') for child in children]
    require(None not in identifiers and len(identifiers) == len(set(identifiers)),
            'Ambiguous relationship identities')
    selected = [child for child in children if child.get('Id') == relationship_id]
    require(len(selected) == 1, 'Worksheet relationship missing')
    relationship = selected[0]
    require(relationship.get('Type') ==
            'http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet'
            and relationship.get('TargetMode') in (None, 'Internal'),
            'Non-worksheet or external relationship')
    target = relationship.get('Target', '')
    require(target and not any(char in target for char in '%\\:?#'), 'Encoded/external target')
    part = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/' + target)
    require(not part.startswith('../') and part == expected_part, 'Worksheet part differs')
    content_ns = '{http://schemas.openxmlformats.org/package/2006/content-types}'
    types = ET.fromstring(single.read_metadata(package, '[Content_Types].xml'))
    require(types.tag == content_ns + 'Types', 'Foreign content-type owner')
    overrides = types.findall(content_ns + 'Override')
    parts = [entry.get('PartName') for entry in overrides]
    require(None not in parts and len(parts) == len(set(parts)), 'Ambiguous content-type parts')
    selected = [entry for entry in overrides if entry.get('PartName') == '/' + part]
    require(len(selected) == 1 and selected[0].get('ContentType') ==
            'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml',
            'Requested part is not an ordinary worksheet content type')

    class RootSeen(Exception):
        pass

    def reject_declaration(*args):
        raise ValueError('DTD metadata is unsupported')

    def check_root(name, attributes):
        require(name == single.NS + '}worksheet', 'Requested part has a foreign XML owner')
        raise RootSeen()

    parser = expat.ParserCreate(namespace_separator='}')
    parser.StartElementHandler = check_root
    parser.StartDoctypeDeclHandler = reject_declaration
    parser.EntityDeclHandler = reject_declaration
    with package.open(part) as stream:
        consumed = 0
        try:
            while consumed < single.MAX_METADATA:
                chunk = stream.read(min(4096, single.MAX_METADATA - consumed))
                require(chunk, 'Requested worksheet root missing')
                consumed += len(chunk)
                parser.Parse(chunk, False)
        except RootSeen:
            return
    raise ValueError('Requested worksheet root exceeds metadata budget')


def member_digest(package, name):
    with package.open(name) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_input(source, prepared, evidence, *, worksheets):
    require = single.require
    require(0 < len(worksheets) <= 512, "Invalid grouped target count")
    names = [target["name"] for target in worksheets]
    require(all(names) and len(names) == len(set(names)), "Ambiguous grouped targets")
    require(single.digest(source) == evidence["source_sha256"], "Raw source hash differs")
    require(single.digest(prepared) == evidence["prepared_sha256"],
            "Prepared package hash differs")
    require(evidence["changed_parts"] == ["xl/workbook.xml"], "Unexpected changed parts")
    require(len(evidence["worksheets"]) == len(worksheets), "Target evidence count differs")

    with zipfile.ZipFile(source) as raw, zipfile.ZipFile(prepared) as view:
        members = raw.namelist()
        require(len(members) == len(set(members)), "Duplicate raw ZIP members")
        prepared_members = view.namelist()
        require(len(prepared_members) == len(set(prepared_members)),
                "Duplicate prepared ZIP members")
        require(set(members) == set(prepared_members), "ZIP member set differs")
        before = single.read_metadata(raw, "xl/workbook.xml")
        after = single.read_metadata(view, "xl/workbook.xml")
        expected = before
        for target, binding in zip(worksheets, evidence["worksheets"], strict=True):
            name, visibility, index = (
                target["name"], target["stored_visibility"], target["index"]
            )
            require(visibility in ("hidden", "veryHidden"), "Unsupported stored visibility")
            require(type(index) is int and index > 0, "Invalid target index")
            require(binding["name"] == name and binding["index"] == index,
                    "Target binding differs")
            tags = list(single.SHEET_TAG.finditer(expected))
            require(index <= len(tags), "Target index exceeds declarations")
            tag = tags[index - 1]
            states = list(single.STATE_ATTRIBUTE.finditer(tag.group()))
            require(len(states) == 1, "Target state is not uniquely auditable")
            state = states[0]
            start = tag.start() + state.start(2)
            end = tag.start() + state.end(2)
            changed = expected[:start] + b"visible" + expected[end:]
            sheet = single.inspect_workbook(expected, changed, name, visibility, index)
            relationship_id = sheet.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            require(relationship_id == binding["worksheet_relationship_id"],
                    "Relationship identity differs")
            verify_worksheet_part(raw, relationship_id, binding["worksheet_part"])
            expected = changed
        require(expected == after, "Group changed bytes beyond declared visibility values")
        require(hashlib.sha256(before).hexdigest() == evidence["workbook_xml_before_sha256"],
                "Raw workbook XML hash differs")
        require(hashlib.sha256(after).hexdigest() == evidence["workbook_xml_after_sha256"],
                "Prepared workbook XML hash differs")
        preserved = 0
        for name in members:
            if name == "xl/workbook.xml":
                continue
            require(raw.getinfo(name).file_size == view.getinfo(name).file_size
                    and member_digest(raw, name) == member_digest(view, name),
                    "Unrelated ZIP payload changed: " + name)
            preserved += 1
        require(type(evidence["preserved_member_payloads"]) is int
                and evidence["preserved_member_payloads"] == preserved,
                "Preserved member count differs")
    return {
        "source_sha256": evidence["source_sha256"],
        "prepared_sha256": evidence["prepared_sha256"],
        "target_count": len(worksheets),
        "preserved_member_payloads": preserved,
        "changed_parts": ["xl/workbook.xml"],
        "native_coverage_credit": False,
    }
