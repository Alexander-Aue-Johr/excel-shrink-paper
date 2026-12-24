"""Independently reject active formula payloads before inactive-cache alias admission."""

import hashlib
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

SPREADSHEET = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
PART_BUDGET = 8 * 1024 * 1024
PACKAGE_BUDGET = 16 * 1024 * 1024
FORMULA_NAMES = {"formula", "formula1", "formula2", "refersto"}


def inspect_formula_payload_absence(path, expected_sha256):
    path = Path(path)
    with path.open("rb") as stream:
        identity = hashlib.file_digest(stream, "sha256").hexdigest()
    if identity != expected_sha256:
        raise ValueError("Source identity does not match")
    inspected_bytes = 0
    inspected_parts = 0
    boolean_suppression_flags = 0
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate package members")
        for entry in archive.infolist():
            if not entry.filename.endswith((".xml", ".rels")):
                continue
            inspected_bytes += entry.file_size
            if entry.file_size > PART_BUDGET or inspected_bytes > PACKAGE_BUDGET:
                raise ValueError("Formula inspection budget exceeded")
            payload = archive.read(entry)
            payload.decode("utf-8-sig")
            if b"\x00" in payload:
                raise ValueError("Only UTF-8 XML is supported by this source gate")
            if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
                raise ValueError("Document type/entity declarations are unsupported")
            root = ET.fromstring(payload)
            inspected_parts += 1
            for element in root.iter():
                local = element.tag.rsplit("}", 1)[-1]
                if local in {"f", "formula", "formula1", "formula2"}:
                    raise ValueError("Formula element in " + entry.filename)
                for name, value in element.attrib.items():
                    local_attribute = name.rsplit("}", 1)[-1].lower()
                    suppression_flag = (
                        element.tag == "{" + SPREADSHEET + "}ignoredError"
                        and name == "formula"
                        and value in {"0", "1", "true", "false"}
                    )
                    if suppression_flag:
                        boolean_suppression_flags += 1
                        continue
                    if local_attribute in FORMULA_NAMES or (
                        local_attribute == "type" and value.lower() == "formula"
                    ):
                        raise ValueError("Formula attribute in " + entry.filename)
    return {
        "source_sha256": identity,
        "inspected_parts": inspected_parts,
        "inspected_bytes": inspected_bytes,
        "boolean_suppression_flags": boolean_suppression_flags,
        "formula_payloads": 0,
    }
