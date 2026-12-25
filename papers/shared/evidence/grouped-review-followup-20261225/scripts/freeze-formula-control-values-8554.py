"""Freeze only witnessed dependency cells, preserving both lanes' own formatting."""
import copy
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

BASE = Path("J:/deltasieve-work/post-icde2027/paper-aligned")
WORK = Path("G:/deltasieve-work/post-icde2027")
ROOT = WORK / "sheetshrink-formula-frozen-copies-8555"
SOURCE = WORK / "sheetshrink-formula-fixed-value-controls-8551/source-pairs.json"
AUDIT = WORK / "sheetshrink-formula-source-cell-audit-8553/audit"
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
ET.register_namespace("", M[1:-1])
sys.path.insert(0, str(BASE))
from producer_revision_evidence import digest


def read_book(path):
    with zipfile.ZipFile(path) as archive:
        parts = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    workbook = ET.fromstring(parts["xl/workbook.xml"])
    relationships = {item.get("Id"): item for item in ET.fromstring(parts["xl/_rels/workbook.xml.rels"])}
    sheets, cells = {}, {}
    for sheet in workbook.findall(M + "sheets/" + M + "sheet"):
        relationship = relationships[sheet.get(R + "id")]
        if not relationship.get("Type").endswith("/worksheet"):
            continue
        target = relationship.get("Target")
        part = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
        sheets[sheet.get("name")] = part
        for cell in ET.fromstring(parts[part]).findall(M + "sheetData/" + M + "row/" + M + "c"):
            cells[(sheet.get("name"), cell.get("r"))] = cell
    strings = []
    if "xl/sharedStrings.xml" in parts:
        strings = ["".join(node.itertext()) for node in ET.fromstring(parts["xl/sharedStrings.xml"])]
    return {"parts": parts, "sheets": sheets, "cells": cells, "strings": strings}


def literal(book, key):
    cell = book["cells"][key]
    kind = cell.get("t", "n")
    value = cell.find(M + "v")
    if kind == "inlineStr":
        return "string", "".join(cell.find(M + "is").itertext())
    if value is None or value.text is None:
        raise ValueError(f"Witnessed cell has no cached scalar: {key}")
    if kind == "s":
        return "string", book["strings"][int(value.text)]
    return ("string" if kind == "str" else kind), value.text


def frozen_cell(original, value):
    cell = copy.deepcopy(original)
    kind, text = value
    for child in list(cell):
        if child.tag in (M + "f", M + "v", M + "is"):
            cell.remove(child)
    cell.attrib.pop("t", None)
    if kind == "string":
        cell.set("t", "inlineStr")
        node = ET.SubElement(ET.SubElement(cell, M + "is"), M + "t")
        node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        node.text = text
    else:
        if kind != "n":
            cell.set("t", kind)
        ET.SubElement(cell, M + "v").text = text
    return cell


def write_control(source_path, book, target, values):
    changed = {}
    for sheet, part in book["sheets"].items():
        requested = {cell: value for (name, cell), value in values.items() if name == sheet}
        if not requested:
            continue
        seen = set()

        def replace(match):
            address = re.search(rb'\br="([A-Z]+[0-9]+)"', match.group()).group(1).decode("ascii")
            if address not in requested:
                return match.group()
            node = book["cells"][(sheet, address)]
            assert address not in seen
            seen.add(address)
            replacement = frozen_cell(node, requested[address])
            assert replacement.get("s") == node.get("s")
            return ET.tostring(replacement, encoding="utf-8")

        data = re.sub(rb'<c\b[^>]*(?<!/)>.*?</c>', replace, book["parts"][part], flags=re.S)
        assert seen == set(requested), (sheet, set(requested) - seen)
        # All rows, column settings, non-target cells and other worksheet nodes are unchanged.
        before, after = ET.fromstring(book["parts"][part]), ET.fromstring(data)
        for document in (before, after):
            for row in document.findall(M + "sheetData/" + M + "row"):
                for cell in list(row):
                    if cell.tag == M + "c" and cell.get("r") in requested:
                        row.remove(cell)
        assert ET.tostring(before) == ET.tostring(after), sheet
        changed[part] = data
    workbook = book["parts"]["xl/workbook.xml"]
    calc = re.search(rb'<calcPr\b[^>]*/>', workbook)
    assert calc, "Control needs an explicit simple calcPr record"
    tag = calc.group()
    for name in (b"calcMode", b"fullCalcOnLoad", b"forceFullCalc", b"calcOnSave"):
        tag = re.sub(rb'\s+' + name + rb'="[^"]*"', b"", tag)
    tag = tag[:-2] + b' calcMode="manual" fullCalcOnLoad="0" forceFullCalc="0" calcOnSave="0"/>'
    changed["xl/workbook.xml"] = workbook[:calc.start()] + tag + workbook[calc.end():]
    # A calculation chain may legally be omitted. Remove its package records,
    # since selected former formulas are constants in these counterfactual copies.
    removed = {name for name in book["parts"] if name == "xl/calcChain.xml"}
    for name, attribute in (("xl/_rels/workbook.xml.rels", "Type"), ("[Content_Types].xml", "PartName")):
        document = ET.fromstring(book["parts"][name])
        for child in list(document):
            value = child.get(attribute, "")
            if value.endswith("/calcChain") or value == "/xl/calcChain.xml":
                document.remove(child)
                changed[name] = ET.tostring(document, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(source_path) as before, zipfile.ZipFile(target, "w") as after:
        for info in before.infolist():
            if info.filename not in removed:
                after.writestr(copy.copy(info), changed.get(info.filename, before.read(info.filename)))
    observed = read_book(target)
    assert all(literal(observed, key) == value for key, value in values.items())
    assert all(observed["cells"][key].find(M + "f") is None for key in values)
    assert all(observed["parts"][name] == value for name, value in book["parts"].items()
               if name not in changed and name not in removed)
    return {"changed_parts": sorted(changed), "removed_parts": sorted(removed), "sha256": digest(target)}


def main():
    ROOT.mkdir()
    results = []
    for case in json.loads(SOURCE.read_text(encoding="utf-8")):
        index = case["index"]
        audit_path = AUDIT / f"pair-{index:06}.json"
        audit = json.loads(audit_path.read_bytes())
        assert audit["left_sha256"] == case["left_sha256"] == digest(case["left"])
        assert audit["right_sha256"] == case["right_sha256"] == digest(case["right"])
        assert audit["formula_diagnostics"]["all_records_examined"]
        left, right = read_book(case["left"]), read_book(case["right"])
        assert left["sheets"] == right["sheets"]
        selected = set()
        for diagnosis in audit["formula_diagnostics"]["examples"]:
            assert diagnosis["all_changed_values_have_volatile_or_environment_dependency"]
            assert diagnosis["coverage_complete"] and diagnosis["changed_value_cells"] == 1
            for example in diagnosis["examples"]:
                assert example["status"] == "path_found"
                for node in example["path"]:
                    assert node["left_formula"] == node["formula"] and node["left_formula"]
                    selected.add((node["sheet"], node["cell"]))
        # Removing a shared anchor requires materializing every member of that
        # exact shared group; otherwise followers would refer to a missing formula.
        for book in (left, right):
            shared = {(sheet, book["cells"][(sheet, cell)].find(M + "f").get("si"))
                      for sheet, cell in selected
                      if book["cells"][(sheet, cell)].find(M + "f") is not None
                      and book["cells"][(sheet, cell)].find(M + "f").get("t") == "shared"
                      and book["cells"][(sheet, cell)].find(M + "f").text}
            for key, cell in book["cells"].items():
                formula = cell.find(M + "f")
                if formula is not None and (key[0], formula.get("si")) in shared:
                    selected.add(key)
        for key in selected:
            for book in (left, right):
                formula = book["cells"][key].find(M + "f")
                assert formula is not None and formula.get("t", "normal") in ("normal", "shared"), key
        values = {key: literal(left, key) for key in sorted(selected)}
        directory = ROOT / f"case-{index:02}"
        directory.mkdir()
        outputs = {}
        for lane, book in (("left", left), ("right", right)):
            target = directory / (lane + "-fixed-values.xlsx")
            outputs[lane] = {"path": str(target), **write_control(case[lane], book, target, values)}
        manifest = [{"sheet": finding["sheet"], "range": finding["range"]} for finding in case["findings"]]
        (directory / "reference-plan.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        result = {"index": index, "book": case["book"], "source": case, "outputs": outputs,
                  "fixed_cells": [{"sheet": key[0], "cell": key[1], "kind": value[0], "value": value[1]}
                                  for key, value in values.items()],
                  "plan": str(directory / "reference-plan.json"), "cell_audit_sha256": digest(audit_path)}
        results.append(result)
        (ROOT / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Prepared {index + 1}/27: {len(values)} fixed cells", flush=True)
    assert len(results) == 27 and sum(len(case["source"]["findings"]) for case in results) == 55
    (ROOT / "proof.json").write_text(json.dumps({"status": "fixed_value_counterfactual_copies_prepared_pending_native_capture",
        "cases": len(results), "findings": 55, "fixed_cells": sum(len(case["fixed_cells"]) for case in results),
        "researcher_reviews_added": 0, "source_files_changed": False,
        "scope": "Joint changed-cell/dependency intervention; not isolated attribution to each volatile root."}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
