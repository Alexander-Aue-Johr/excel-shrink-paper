"""Check startup-choice invariants independently of the C# selector's search order.

This never grants a capture exclusion. Conservative choices retain the exact
preferred index from the actual resident request; changed choices additionally
require visible worksheet parts and an independently checked pivot/no-pivot pair.
"""
import collections
import hashlib
import json
from pathlib import Path
import posixpath
from urllib.parse import urljoin, urlsplit, unquote
import xml.etree.ElementTree as ET
import zipfile

PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE_RELS = ["http://schemas.openxmlformats.org/officeDocument/2006/relationships",
               "http://purl.oclc.org/ooxml/officeDocument/relationships"]
WORKSHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
FALLBACKS = {"inspection_limit", "ambiguous_metadata", "unsupported_metadata", "no_alternative_without_pivot"}


def require(condition, message):
    if condition is not True:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_startup_sources(root, report, opening_record, native_command):
    results = []
    for lane, identity_field in [("O", "original_sha256"), ("SD", "candidate_sha256")]:
        choice = report["capture_preparation"][lane]["startup_worksheet_selection"]
        require(set(choice) == {"version", "policy", "preferred_index", "selected_index", "preferred_part",
                                "selected_part", "reason", "inspected_metadata_parts", "inspected_metadata_bytes"},
                "Unexpected startup evidence fields")
        require(choice.get("version") == 1 and type(choice.get("version")) is int
                and choice.get("policy") == "visible-nonpivot-startup-v1", "Unknown startup policy")
        for field in ["preferred_index", "selected_index", "inspected_metadata_parts", "inspected_metadata_bytes"]:
            require(type(choice.get(field)) is int and choice[field] >= 0, "Noninteger startup evidence")
        require(choice["preferred_index"] > 0 and choice["selected_index"] > 0, "Invalid startup index")
        require(choice["inspected_metadata_parts"] <= 128 and choice["inspected_metadata_bytes"] <= 8 * 1024**2,
                "Startup metadata envelope exceeded")
        candidates = list((Path(root) / "comparison").glob("resident-" + lane + "-*/session/clients/one.json"))
        require(len(candidates) == 1, "Ambiguous actual resident request")
        request_path = candidates[0]
        request = json.loads(request_path.read_bytes())
        metrics_path = request_path.parent.parent / "metrics.json"
        metrics = json.loads(metrics_path.read_bytes())
        client = metrics["clients"]["one"]
        require(client["pid"] == report["excel_pids"][lane], "Startup telemetry belongs to another Excel lane")
        require(json.dumps(client.get("startup_worksheet_selection"), sort_keys=True, separators=(",", ":"))
                == json.dumps(choice, sort_keys=True, separators=(",", ":")), "Startup report differs from actual resident telemetry")
        require(request.get("client_id") == "one" and request.get("workbook") == "one.xlsx",
                "Unexpected resident client identity")
        require(type(request["sheets"][0]["index"]) is int
                and request["sheets"][0]["index"] == choice["preferred_index"], "Preferred startup differs from request")
        # Workbooks::prepare copies these command inputs into original/default.xlsx.
        # The ordinary native Save later replaces those routed copies in place;
        # their final bytes are not evidence of their pre-open identities.
        argument = "-Original" if lane == "O" else "-Default"
        require(native_command.count(argument) == 1, "Ambiguous native input argument")
        source = Path(native_command[native_command.index(argument) + 1])
        identity = digest(source)
        require(identity == opening_record[identity_field], "Bound pre-open input identity differs")
        routed_source = Path(request["source_path"])
        expected_route = Path(root) / "comparison" / ("original.xlsx" if lane == "O" else "default.xlsx")
        require(routed_source.resolve() == expected_route.resolve(), "Unexpected resident input route")
        reason = choice["reason"]
        witness = dict(lane=lane, source=str(source), source_sha256=identity,
                       request=str(request_path), request_sha256=digest(request_path),
                       metrics=str(metrics_path), metrics_sha256=digest(metrics_path), choice=choice,
                       post_save_route=str(routed_source), post_save_sha256=digest(routed_source),
                       input_binding="Native command input identity and resident copy route; final saved copy is not claimed byte-identical to the pre-open input.",
                       capture_exclusion=False, inspected_parts={})
        if reason in FALLBACKS:
            require(choice["selected_index"] == choice["preferred_index"], "Fallback changed startup")
            witness["scope"] = "Exact preferred request retained; no absence, complete-inspection or capture-waiver claim follows from the reported fallback reason."
            results.append(witness)
            continue
        require(reason in {"preferred_without_pivot", "alternative_without_pivot"}, "Unknown startup reason")
        with zipfile.ZipFile(source) as archive:
            entries = collections.Counter(entry.filename.casefold() for entry in archive.infolist())
            cached = {}
            total = 0

            def metadata(part):
                nonlocal total
                if part in cached:
                    return cached[part]
                require(entries[part.casefold()] == 1, "Ambiguous startup metadata part")
                entry = archive.getinfo(part)
                require(entry.file_size <= 1024**2 and total + entry.file_size <= 8 * 1024**2,
                        "Independent metadata inspection limit")
                payload = archive.read(entry)
                total += len(payload)
                witness["inspected_parts"][part] = hashlib.sha256(payload).hexdigest()
                document = ET.fromstring(payload)
                cached[part] = document
                return document

            workbook = metadata("xl/workbook.xml")
            namespace = workbook.tag.removesuffix("workbook")
            require(namespace in {"{http://schemas.openxmlformats.org/spreadsheetml/2006/main}",
                                  "{http://purl.oclc.org/ooxml/spreadsheetml/main}"}, "Unknown workbook namespace")
            sheets = list(workbook.find(namespace + "sheets"))
            relationships = metadata("xl/_rels/workbook.xml.rels")
            require(relationships.tag == "{" + PACKAGE_REL + "}Relationships", "Unknown relationship root")
            by_id = {node.attrib["Id"]: node for node in relationships}
            require(len(by_id) == len(relationships), "Duplicate workbook relationship id")
            types = metadata("[Content_Types].xml")
            content_types = {node.attrib["PartName"].lstrip("/"): node.attrib["ContentType"]
                             for node in types if node.tag.endswith("}Override")}

            def worksheet(index):
                require(1 <= index <= len(sheets), "Startup index outside workbook")
                sheet = sheets[index - 1]
                require(sheet.attrib.get("state", "visible") == "visible", "Startup worksheet hidden")
                identifiers = [sheet.attrib.get("{" + ns + "}id") for ns in OFFICE_RELS]
                identifiers = [value for value in identifiers if value]
                require(len(identifiers) == 1, "Ambiguous sheet relationship")
                relation = by_id[identifiers[0]]
                require(relation.attrib.get("Type") in {ns + "/worksheet" for ns in OFFICE_RELS}
                        and relation.attrib.get("TargetMode", "Internal") == "Internal", "Startup is not an internal worksheet")
                target = urlsplit(urljoin("http://capture.invalid/xl/workbook.xml", relation.attrib["Target"]))
                require(target.scheme == "http" and target.netloc == "capture.invalid" and not target.query and not target.fragment,
                        "Startup target leaves package")
                part = unquote(target.path).lstrip("/")
                require(content_types.get(part) == WORKSHEET_TYPE and entries[part.casefold()] == 1,
                        "Startup worksheet part is missing or has the wrong type")
                return part

            def has_pivot(part):
                relationship_part = posixpath.dirname(part) + "/_rels/" + posixpath.basename(part) + ".rels"
                if entries[relationship_part.casefold()] == 0:
                    return False
                relations = metadata(relationship_part)
                require(relations.tag == "{" + PACKAGE_REL + "}Relationships", "Unknown worksheet relationship root")
                identifiers = [node.attrib["Id"] for node in relations]
                require(len(set(identifiers)) == len(identifiers), "Duplicate worksheet relationship id")
                return any(node.attrib.get("Type") in {ns + "/pivotTable" for ns in OFFICE_RELS} for node in relations)

            preferred = worksheet(choice["preferred_index"])
            selected = worksheet(choice["selected_index"])
            require(preferred == choice["preferred_part"] and selected == choice["selected_part"],
                    "Reported startup parts differ from source graph")
            require(not has_pivot(selected), "Selected startup worksheet contains a PivotTable relationship")
            if reason == "alternative_without_pivot":
                require(preferred != selected and has_pivot(preferred), "Unmotivated alternative startup")
            else:
                require(preferred == selected, "Unreported startup change")
        require(digest(source) == identity, "Read-only startup audit changed input")
        witness["scope"] = "Independent visibility/type/pivot invariants, not a duplicate implementation of first-candidate search order or a capture waiver."
        results.append(witness)
    return results
