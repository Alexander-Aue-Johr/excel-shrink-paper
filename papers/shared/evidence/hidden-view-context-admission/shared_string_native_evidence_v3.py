"""Bind SST layout decisions to closed native output and saved archive identities.

Compose this with the existing workflow, session and preparation gates. This
module alone neither admits a workflow nor proves generic drawing semantics.
"""

import copy
from functools import lru_cache
import json
from pathlib import Path

from producer_revision_evidence import digest
from shared_string_append_proof import inspect_references, inspect_table
import zipfile

from external_range_notice_native_method_gate import command_argument
from worksheet_view_native_evidence_v1 import opening_input_record

POLICY = "closed-plain-sst-append-layout-v1"

MAX_PART_BYTES = 32 * 1024**2
MAX_READ_BYTES = 512 * 1024**2


def inspect_archive_budget(archive):
    """Match the selector's part quota and charged SST reread, not the old prototype total."""
    infos = archive.infolist()
    names = [entry.filename for entry in infos]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate archive member")
    if any(name.startswith("/") or "\\" in name or ".." in name.split("/") for name in names):
        raise ValueError("Unsafe archive member name")
    if any(entry.file_size > MAX_PART_BYTES for entry in infos):
        raise ValueError("Archive member exceeds32MiB quota")
    charged = sum(entry.file_size for entry in infos) + archive.getinfo("xl/sharedStrings.xml").file_size
    if charged > MAX_READ_BYTES:
        raise ValueError("Archive and SST reread exceed512MiB quota")


def qualify_append(before_path, after_path):
    """Independently cross-check catalogue/references under the runtime's budgets."""
    with zipfile.ZipFile(before_path) as before, zipfile.ZipFile(after_path) as after:
        inspect_archive_budget(before)
        inspect_archive_budget(after)
        old, _, old_count, old_hash = inspect_table(before)
        new, plain, new_count, new_hash = inspect_table(after)
        if len(new) <= len(old) or new[:len(old)] != old or not all(plain[len(old):]):
            raise ValueError("Catalogue is not an unchanged prefix plus plain appended entries")
        old_refs, old_parts = inspect_references(before, len(old))
        new_refs, new_parts = inspect_references(after, len(new))
        if old_parts != new_parts or (old_count, new_count) != (old_refs, new_refs):
            raise ValueError("Catalogue/reference inventory or counts disagree")
    return {
        "status": "shared_string_append_reference_obligation_verified",
        "before_entries": len(old), "after_entries": len(new),
        "before_references": old_refs, "after_references": new_refs,
        "before_sst_sha256": old_hash, "after_sst_sha256": new_hash,
        "worksheet_parts": old_parts,
        "scope": "Independent catalogue/reference cross-check only. Compiled selector separately closes styles, package and local consumers.",
    }


def same_json(left, right):
    # Preserve JSON types: Python otherwise equates False with zero.
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def projection(report):
    comparisons = []
    for comparison in report["comparisons"]:
        findings = [
            {key: value for key, value in finding.items()
             if key not in {"left_png", "right_png"}}
            for finding in comparison["findings"]
        ]
        comparisons.append({
            "left": comparison["left"], "right": comparison["right"],
            "selected_region_count": comparison["selected_region_count"],
            "findings": findings,
        })
    return {
        **({"observation_view": copy.deepcopy(report["observation_view"]),
            "native_worksheet_inventories": copy.deepcopy(report["native_worksheet_inventories"]),
            "workbook_inventory": copy.deepcopy(report["workbook_inventory"])}
           if report.get("observation_view") is not None else {}),
        "shared_string_append_checks": copy.deepcopy(report["shared_string_append_checks"]),
        "candidate_count": report["candidate_count"],
        "capture_counts": copy.deepcopy(report["capture_counts"]),
        "comparisons": comparisons,
    }


@lru_cache(maxsize=16)
def catalogue_proof(before_path, before_sha256, after_path, after_sha256):
    """Cache immutable JSON by actual hashes, never expose a mutable cached dict."""
    before, after = Path(before_path), Path(after_path)
    if digest(before) != before_sha256 or digest(after) != after_sha256:
        raise ValueError("Saved catalogue inputs changed before inspection")
    proof = qualify_append(before, after)
    if digest(before) != before_sha256 or digest(after) != after_sha256:
        raise ValueError("Saved catalogue inputs changed during inspection")
    return json.dumps(proof, sort_keys=True)


def visible_worksheet_census(root, report):
    visible = {sheet["name"] for sheet in report["workbook_inventory"]["sheets"]
               if sheet["state"] == "visible"}
    if report.get("observation_view") is None:
        return visible
    native = json.loads((root / "native-control.receipt.json").read_bytes())
    original = command_argument(native["command"], "-Original")
    candidate = command_argument(native["command"], "-Default")
    if original is None or candidate is None:
        raise ValueError("View census has no unique raw input arguments")
    record = dict(report=str(root / "comparison/report.json"),
                  original_sha256=digest(original), candidate_sha256=digest(candidate))
    _, context = opening_input_record(record, native, report)
    if context is None:
        raise ValueError("View census lacks independently verified preparation")
    expected = visible | {context["worksheet"]}
    for lane in ["O", "SD"]:
        inventory = report["native_worksheet_inventories"][lane]["inventory"]
        names = {item["name"] for item in inventory["items"] if item["visibility"] == "Visible"}
        if names != expected:
            raise ValueError("Explicit view census differs from the native visible worksheets")
    return expected


def shared_string_plan_evidence(root):
    root = Path(root)
    source = root / "comparison/report.json"
    if not source.is_file() or source.is_symlink() or source.is_junction():
        raise ValueError("SST plan source is not an ordinary native report")
    source_sha256 = digest(source)
    report = json.loads(source.read_bytes())
    projected = projection(report)
    qualified = []
    for check in projected["shared_string_append_checks"]:
        if check["shared"]["status"] != "qualified":
            if check["worksheets"]:
                raise ValueError("Unqualified shared context cannot waive worksheet layout")
            continue
        if (check["left"], check["right"]) != ("OR", "SDR"):
            raise ValueError("SST source gate requires the qualified rebuilt lane pair")
        before, after = root / "comparison/OR-rebuilt.xlsx", root / "comparison/SDR-rebuilt.xlsx"
        for path in [before, after]:
            if not path.is_file() or path.is_symlink() or path.is_junction():
                raise ValueError("Saved SST source archive is unavailable")
        before_hash, after_hash = digest(before), digest(after)
        proof = json.loads(catalogue_proof(str(before), before_hash, str(after), after_hash))
        expected = {
            "status": "qualified", "before_entries": proof["before_entries"],
            "after_entries": proof["after_entries"],
            "appended_plain_entries": proof["after_entries"] - proof["before_entries"],
            "references": proof["before_references"],
        }
        if not same_json(check["shared"], expected):
            raise ValueError("Native SST counts disagree with the independent catalogue proof")
        if report["workbook_inventory"].get("complete") is not True:
            raise ValueError("SST qualification requires the complete workbook census")
        visible = visible_worksheet_census(root, report)
        names = [decision["sheet"] for decision in check["worksheets"]]
        if len(names) != len(set(names)) or set(names) != visible:
            raise ValueError("SST decisions do not cover the native visible-sheet census")
        if any(decision["source_part"] not in proof["worksheet_parts"]
               for decision in check["worksheets"]):
            raise ValueError("SST decision refers to another worksheet archive member")
        qualified.append({
            "left": "OR", "right": "SDR",
            "before": {"path": str(before), "sha256": before_hash},
            "after": {"path": str(after), "sha256": after_hash},
            "catalogue_reference_proof": proof,
        })
    if digest(source) != source_sha256:
        raise ValueError("Native SST report changed during source inspection")
    return {
        "version": 1, "policy": POLICY,
        "source_report": str(source), "source_report_sha256": source_sha256,
        "projection": projected, "qualified_catalogues": qualified,
    }


def verify_shared_string_plan_sources(record, receipt, report):
    root = Path(record["report"]).parent.parent
    try:
        expected = shared_string_plan_evidence(root)
        if not same_json(receipt.get("shared_string_append_evidence"), expected):
            raise ValueError("SST receipt differs from the native source files")
        if not same_json(projection(report), expected["projection"]):
            raise ValueError("Retained worksheet plans or results differ from native output")
    except (KeyError, TypeError) as error:
        raise ValueError("Malformed SST plan evidence") from error
    return True
