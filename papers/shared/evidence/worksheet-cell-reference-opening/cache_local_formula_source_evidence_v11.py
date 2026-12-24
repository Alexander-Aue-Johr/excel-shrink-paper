"""Independent cache/formula composition checks for literal-only expressions.

This gate admits literal/local operand formulas and closed rectangular shared groups.
It neither evaluates formulas nor treats a source proof as visual equality.
"""

import re
import xml.etree.ElementTree as ET
import zipfile

from rectangular_shared_formula_evidence_v2 import linear_shared_nodes
from singleton_shared_formula_evidence_v1 import position
from absolute_local_formula_evidence_v1 import independent_absolute_local_expression as independent_local_expression

from inactive_cache_formula_payload_evidence_v1 import (
    SPREADSHEET, PART_BUDGET, PACKAGE_BUDGET, FORMULA_NAMES,
)
from inactive_cache_alias_source_evidence_v9 import digest, require
from worksheet_cell_reference_evidence_v2 import independent_worksheet_cell_reference

S = "{" + SPREADSHEET + "}"
NUMBER = r"[0-9]+(?:\.[0-9]+)?"
ARITHMETIC = re.compile(r"[+-]?" + NUMBER + r"(?:[+*/-][+-]?" + NUMBER + r")*")
PRODUCT = re.compile(NUMBER + r"(?:\*" + NUMBER + r")*")
STRING = re.compile(r'"(?:[^"\r\n]|"")*"')


def inspect_literal_formula_composition(path, expected_sha256):
    require(digest(path) == expected_sha256, "Formula source identity differs")
    counts = dict(constant_formulas=0, independent_local_formulas=0,
                  independent_conditional_formulas=0, independent_chart_references=0,
                  independent_shared_formulas=0)
    inspected_bytes = inspected_parts = boolean_flags = 0
    expressions = []
    linear_group_present = False
    rectangular_group_present = False
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) <= 4096 and len(names) == len(set(names)), "Ambiguous formula package")
        workbook_entry = archive.getinfo("xl/workbook.xml")
        require(workbook_entry.file_size <= PART_BUDGET,
                "Workbook catalogue inspection budget exceeded")
        workbook_payload = archive.read(workbook_entry)
        workbook_payload.decode("utf-8-sig")
        require(b"\x00" not in workbook_payload
                and b"<!DOCTYPE" not in workbook_payload.upper()
                and b"<!ENTITY" not in workbook_payload.upper(),
                "Unsupported workbook XML encoding/declaration")
        workbook = ET.fromstring(workbook_payload)
        require(workbook.tag == S + "workbook", "Unknown workbook namespace")
        sheets = workbook.find(S + "sheets")
        require(sheets is not None, "Missing worksheet catalogue")
        sheet_names = [node.get("name", "") for node in sheets]
        require(all(node.tag == S + "sheet" for node in sheets)
                and all(sheet_names)
                and all("[" not in name and "]" not in name for name in sheet_names)
                and len(sheet_names) == len({name.casefold() for name in sheet_names}),
                "Ambiguous worksheet catalogue")
        for entry in archive.infolist():
            if not entry.filename.endswith((".xml", ".rels")):
                continue
            inspected_bytes += entry.file_size
            require(entry.file_size <= PART_BUDGET and inspected_bytes <= PACKAGE_BUDGET,
                    "Formula inspection budget exceeded")
            payload = archive.read(entry)
            payload.decode("utf-8-sig")
            require(b"\x00" not in payload and b"<!DOCTYPE" not in payload.upper()
                    and b"<!ENTITY" not in payload.upper(), "Unsupported XML encoding/declaration")
            root = ET.fromstring(payload)
            parents = {child: parent for parent in root.iter() for child in parent}
            inspected_parts += 1
            shared_nodes = linear_shared_nodes(root)
            linear_group_present |= any(node.text and len(node.get("ref", "").split(":")) == 2
                                        and len(set(node.get("ref").split(":"))) == 2
                                        for node in shared_nodes)
            for node in shared_nodes:
                endpoints = node.get("ref", "").split(":")
                if node.text and len(endpoints) == 2:
                    first, last = map(position, endpoints)
                    rectangular_group_present |= first[0] != last[0] and first[1] != last[1]
            for node in root.iter():
                local = node.tag.rsplit("}", 1)[-1]
                for name, value in node.attrib.items():
                    local_attribute = name.rsplit("}", 1)[-1].lower()
                    if node.tag == S + "ignoredError" and name == "formula" and value in {"0", "1", "true", "false"}:
                        boolean_flags += 1
                        continue
                    require(local_attribute not in FORMULA_NAMES and not (
                        local_attribute == "type" and value.lower() == "formula"),
                        "Formula attribute remains outside the closed domain")
                if local not in {"f", "formula", "formula1", "formula2"}:
                    continue
                require((not node.attrib or node in shared_nodes) and len(node) == 0, "Attributed/nested expression is unresolved")
                text = node.text or ""
                require(len(text) <= 65536, "Formula length budget exceeded")
                require(node.tag in {S + "f", S + "formula"}
                        and root.tag == S + "worksheet"
                        and entry.filename.startswith("xl/worksheets/"), "Unknown formula context")
                parent = parents.get(node)
                require(parent is not None, "Missing expression owner")
                if node.tag == S + "f":
                    row = parents.get(parent)
                    data = parents.get(row)
                    require(parent.tag == S + "c" and row is not None and row.tag == S + "row"
                            and data is not None and data.tag == S + "sheetData"
                            and parents.get(data) is root, "Unknown cell formula owner")
                else:
                    formatting = parents.get(parent)
                    require(parent.tag == S + "cfRule"
                            and parent.attrib.get("type") in {"expression", "cellIs", "containsErrors"}
                            and formatting is not None and formatting.tag == S + "conditionalFormatting"
                            and parents.get(formatting) is root, "Unknown conditional formula owner")
                require(ARITHMETIC.fullmatch(text) is not None or STRING.fullmatch(text) is not None
                        or text in {"TRUE", "FALSE"}
                        or node in shared_nodes
                        or (node.tag == S + "f" and (
                            independent_local_expression(text)
                            or independent_worksheet_cell_reference(text, sheet_names))),
                        "Formula requires a further dependency proof")
                category = "constant_formulas" if PRODUCT.fullmatch(text) else "independent_local_formulas"
                if node in shared_nodes:
                    category = "independent_shared_formulas"
                counts[category] += 1
                expressions.append(dict(part=entry.filename, kind=local, expression=text, category=category))
    require(sum(counts.values()) > 0, "No current literal expression to compose")
    require(digest(path) == expected_sha256, "Source changed during formula inspection")
    return dict(source_sha256=expected_sha256, inspected_parts=inspected_parts,
                inspected_bytes=inspected_bytes, boolean_suppression_flags=boolean_flags,
                counts=counts, expressions=expressions,
                scope=("literal/local formulas plus independently closed rectangular shared groups; other formula forms remain unqualified"
                       if rectangular_group_present else
                       "literal/local formulas plus independently closed linear shared groups; other formula forms remain unqualified"
                       if linear_group_present else
                       "literal formulas plus independently closed singleton shared groups; other local/shared/chart forms remain unqualified"
                       if counts["independent_shared_formulas"] else
                       "literal-only independent witness; other local/shared/chart forms remain unqualified"))
