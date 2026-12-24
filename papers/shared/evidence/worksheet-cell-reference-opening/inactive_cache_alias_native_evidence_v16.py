"""Require independent source witnesses for every new v5 alias envelope."""

import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from inactive_cache_alias_source_evidence_v7 import inspect as inspect_prior, digest, require, S
from inactive_cache_alias_source_evidence_v9 import inspect as inspect_filter
from inactive_cache_alias_source_evidence_v20 import inspect as inspect_composed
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
            scope = int(original.attrib["localSheetId"]) if "localSheetId" in original.attrib else None
            expression = original.text or ""
            if scope is None:
                require(evidence["version"] in {6, 7, 8} and expression == "#REF!", "Unqualified global alias")
                suffix = sha256((name + "|#REF!|workbook").encode("utf-8")).hexdigest()[:12]
                replacement = "_DSV_unused_" + name + "_G_" + suffix
            else:
                suffix = sha256((name + "|" + expression + "|" + str(scope)).encode("utf-8")).hexdigest()[:12]
                replacement = "_DSV_unused_" + name + "_S" + str(scope) + "_" + suffix
            require(transformed.attrib.get("name") == replacement, "Unexpected replacement name")
            actual_renames.append(dict(original_name=name, replacement=replacement,
                                       local_sheet_index=scope,
                                       expression_sha256=sha256(expression.encode("utf-8")).hexdigest()))
            if evidence["version"] in {6, 7, 8}:
                actual_renames[-1]["scope"] = "workbook" if scope is None else "worksheet"
            if evidence["version"] in {7, 8}:
                actual_renames[-1]["original_hidden"] = original.attrib.get("hidden")
            transformed.set("name", name)
        require(ET.tostring(left) == ET.tostring(right), "Workbook changed beyond alias names")
        require(actual_renames == evidence["renames"], "Reported rename list differs")
        return len(before.read("[Content_Types].xml")) + len(before.read("xl/_rels/workbook.xml.rels"))


def verify_no_alias_companion(witness, record, report):
    require(witness.get("no_edit_verified") is True, "Companion no-edit witness is incomplete")
    require(witness["side"] == "candidate", "Unsupported no-alias companion role")
    require(record["original_sha256"] == witness["companion_original_sha256"], "Companion original differs")
    require(record["candidate_sha256"] == witness["source_sha256"], "Companion candidate differs")
    source = Path(witness["source"])
    require(digest(source) == witness["source_sha256"] == witness["prepared_sha256"], "Companion identity differs")
    require(digest(witness["prepared"]) == witness["source_sha256"], "No-op preparation changed the companion")
    with zipfile.ZipFile(source) as archive:
        names = archive.namelist()
        require(len(names) == len(set(name.casefold() for name in names)), "Ambiguous companion package")
        payload = archive.read("xl/workbook.xml")
        from hashlib import sha256
        require(sha256(payload).hexdigest() == witness["workbook_xml_sha256"], "Companion workbook XML differs")
        require(len(payload) == witness["inspected_workbook_bytes"] <= 8 * 1024**2, "Companion workbook budget differs")
        workbook = ET.fromstring(payload)
        require(workbook.tag == "{" + S + "}workbook", "Unknown companion workbook namespace")
        declarations = workbook.findall("{" + S + "}definedNames/{" + S + "}definedName")
        require(not any(node.attrib.get("name", "").casefold() in {"print_area", "print_titles"}
                        for node in declarations), "Companion contains a plain reserved alias")
    evidence = report["capture_preparation"]["SD"]["unused_print_alias_preparation"]
    require(same_json(evidence, witness["native_alias_evidence"]), "Companion native evidence differs")
    require(evidence["version"] == 1 and evidence["status"] == "not_applicable"
            and evidence["reason"] == "no_plain_reserved_alias", "Companion is not a no-alias no-op")
    require(evidence["inspected_xml_parts"] == 1 and evidence["inspected_xml_bytes"] == len(payload),
            "Companion inspection count differs")


def verify_alias_preparation_sources(record, report, legacy_audit, legacy_sha256,
                                     cache_audit, cache_sha256):
    if not verify_legacy_sources(record, report, legacy_audit, legacy_sha256):
        return False
    require(digest(cache_audit) == cache_sha256, "Cache source audit identity differs")
    audit = json.loads(Path(cache_audit).read_bytes())
    require(type(audit.get("version")) is int and audit.get("version") == 5 and audit["status"] == "independently_audited_v5_v6_v7_v8_sources_with_no_alias_companions_v5",
            "Unknown cache source audit")
    for path, identity in audit["bindings"].items():
        require(digest(path) == identity, "Bound source-audit evidence changed")
    witnesses = {row["source_sha256"]: row for row in audit["records"]}
    require(len(witnesses) == len(audit["records"]) and 0 < len(witnesses) <= 4096, "Ambiguous cache source witnesses")
    companions = audit["no_alias_records"]
    require(isinstance(companions, list) and 0 < len(companions) <= 4096, "Missing or excessive companion witnesses")
    require(len({item["source_sha256"] for item in companions}) == len(companions), "Ambiguous companion witnesses")
    for witness in companions:
        require(witness["source_sha256"] not in witnesses, "Source cannot be both an alias edit and a no-op")
        require(witness["companion_original_sha256"] in witnesses, "Companion has no audited original")
        if (record.get("original_sha256") == witness["companion_original_sha256"]
                or record.get("candidate_sha256") == witness["source_sha256"]):
            verify_no_alias_companion(witness, record, report)
    for lane, field in [("O", "original_sha256"), ("SD", "candidate_sha256")]:
        evidence = report["capture_preparation"][lane]["unused_print_alias_preparation"]
        version = evidence.get("version")
        if type(version) is not int or version not in {1, 2, 3, 4, 5, 6, 7, 8}:
            return False
        witness = witnesses.get(record.get(field))
        if version not in {5, 6, 7, 8}:
            if witness is not None:
                return False
            continue
        if witness is None or not same_json(witness["native_alias_evidence"], evidence):
            return False
        expected_policy = {5: "closed-inactive-external-cache-name-dependencies-v5",
                           6: "closed-global-error-aliases-v6",
                           7: "closed-filter-database-aliases-v7",
                           8: "closed-cache-local-name-dependencies-v8"}[version]
        require(evidence["policy"] == expected_policy and evidence["reason"] == expected_policy,
                "Cache alias policy/reason mismatch")
        inspect = inspect_composed if version == 8 else (inspect_filter if version == 7 else inspect_prior)
        independent = inspect(witness["source"], evidence["source_sha256"])
        has_global = any(scope is None for name, scope in independent["renamed_aliases"])
        has_filter = any(name == "_filterdatabase" for name, scope in independent["renamed_aliases"])
        if version != 8:
            require(has_filter == (version == 7), "Filter source/policy mismatch")
        if version not in {7, 8}:
            require(has_global == (version == 6), "Global source/policy mismatch")
        require(same_json(independent, witness["source_audit"]), "Independent dependency audit differs")
        require(evidence["independent_external_cache_parts"] == len(independent["cache_parts"]),
                "External-cache count differs")
        require(evidence["renamed_names"] == len(independent["renamed_aliases"]), "Alias count differs")
        if version == 8:
            inventory = independent["formula_composition"]
            for key, count in inventory["counts"].items():
                require(type(evidence.get(key)) is int and evidence[key] == count,
                        "Composed formula count differs: " + key)
        else:
            inventory = independent["formula_absence"]
        extra_bytes = verify_prepared_footprint(witness, evidence)
        require(evidence["inspected_xml_parts"] == inventory["inspected_parts"] + 2,
                "Inspected part count differs")
        require(evidence["inspected_xml_bytes"] == inventory["inspected_bytes"] + extra_bytes,
                "Inspected byte count differs")
    return True
