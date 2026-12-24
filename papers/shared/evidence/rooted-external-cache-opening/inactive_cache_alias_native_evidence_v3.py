"""Require independent source witnesses for every new v5 alias envelope."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from inactive_cache_alias_source_evidence_v5 import inspect, digest, require, S
from shared_local_alias_evidence_v1 import verify_alias_preparation_sources as verify_legacy_sources


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def verify_prepared_footprint(witness, evidence):
    source = Path(witness["source"])
    prepared = Path(witness["prepared"])
    require(digest(source) == evidence["source_sha256"], "Source differs")
    require(digest(prepared) == evidence["prepared_sha256"], "Prepared source differs")
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(prepared) as after:
        require(before.namelist() == after.namelist(), "Package member inventory differs")
        changed = [name for name in before.namelist() if before.read(name) != after.read(name)]
        require(changed == ["xl/workbook.xml"], "Preparation changes other package payloads")
        left = ET.fromstring(before.read("xl/workbook.xml"))
        right = ET.fromstring(after.read("xl/workbook.xml"))
        old_names = left.find("{" + S + "}definedNames")
        new_names = right.find("{" + S + "}definedNames")
        require(old_names is not None and new_names is not None and len(old_names) == len(new_names),
                "Defined-name inventory differs")
        actual_renames = []
        from hashlib import sha256
        for original, transformed in zip(old_names, new_names):
            if original.attrib == transformed.attrib:
                continue
            name = original.attrib.get("name")
            scope = int(original.attrib["localSheetId"])
            expression = original.text or ""
            suffix = sha256((name + "|" + expression + "|" + str(scope)).encode("utf-8")).hexdigest()[:12]
            replacement = "_DSV_unused_" + name + "_S" + str(scope) + "_" + suffix
            require(transformed.attrib.get("name") == replacement, "Unexpected replacement name")
            actual_renames.append(dict(original_name=name, replacement=replacement,
                                       local_sheet_index=scope,
                                       expression_sha256=sha256(expression.encode("utf-8")).hexdigest()))
            transformed.set("name", name)
        require(ET.tostring(left) == ET.tostring(right), "Workbook changed beyond alias names")
        require(actual_renames == evidence["renames"], "Reported rename list differs")
        return len(before.read("[Content_Types].xml")) + len(before.read("xl/_rels/workbook.xml.rels"))


def verify_alias_preparation_sources(record, report, legacy_audit, legacy_sha256,
                                     cache_audit, cache_sha256):
    if not verify_legacy_sources(record, report, legacy_audit, legacy_sha256):
        return False
    require(digest(cache_audit) == cache_sha256, "Cache source audit identity differs")
    audit = json.loads(Path(cache_audit).read_bytes())
    require(audit["status"] == "fifteen_independently_audited_v5_alias_sources_pending_workflow_admission",
            "Unknown cache source audit")
    for path, identity in audit["bindings"].items():
        require(digest(path) == identity, "Bound source-audit evidence changed")
    witnesses = {row["source_sha256"]: row for row in audit["records"]}
    require(len(witnesses) == len(audit["records"]) == 15, "Ambiguous cache source witnesses")
    for lane, field in [("O", "original_sha256"), ("SD", "candidate_sha256")]:
        evidence = report["capture_preparation"][lane]["unused_print_alias_preparation"]
        version = evidence.get("version")
        if type(version) is not int or version not in {1, 2, 3, 4, 5}:
            return False
        witness = witnesses.get(record.get(field))
        if version != 5:
            if witness is not None:
                return False
            continue
        if witness is None or not same_json(witness["native_alias_evidence"], evidence):
            return False
        independent = inspect(witness["source"], evidence["source_sha256"])
        require(same_json(independent, witness["source_audit"]), "Independent dependency audit differs")
        require(evidence["independent_external_cache_parts"] == len(independent["cache_parts"]),
                "External-cache count differs")
        require(evidence["renamed_names"] == len(independent["renamed_aliases"]), "Alias count differs")
        extra_bytes = verify_prepared_footprint(witness, evidence)
        require(evidence["inspected_xml_parts"] == independent["formula_absence"]["inspected_parts"] + 2,
                "Inspected part count differs")
        require(evidence["inspected_xml_bytes"] == independent["formula_absence"]["inspected_bytes"] + extra_bytes,
                "Inspected byte count differs")
    return True
