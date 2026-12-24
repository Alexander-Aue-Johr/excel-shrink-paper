"""Validate the explicit raw-to-view boundary and the complete native workflow."""
import json
from pathlib import Path

from chart_dependency_native_evidence_v2 import verify_chart_plan_sources
from pivot_selection_native_evidence_v3 import verify_pivot_selection_sources
from inactive_cache_alias_native_evidence_v16 import verify_alias_preparation_sources
from shared_string_native_evidence_v3 import verify_shared_string_plan_sources
from cache_alias_gates_v4.invalid_pivot_selection_native_method_gate_v3 import matches_pivot_selection_native_method
from worksheet_view_native_evidence_v2 import opening_input_record
from worksheet_view_package_evidence_v1 import digest, require


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def verify_workflow(qualification, stage_path, package_audit, alias_audit, cache_audit):
    require(isinstance(qualification, dict) and set(qualification) ==
            {'version', 'raw_record', 'observation_view_evidence', 'opening_record', 'opening_workflow', 'scope'},
            'Unexpected qualification fields')
    require(type(qualification['version']) is int and qualification['version'] == 1,
            'Unknown qualification version')
    record = qualification['raw_record']
    report_path = Path(record['report'])
    require(digest(report_path) == record['report_sha256'], 'Retained report hash differs')
    require(digest(report_path.parent / 'bundle.json') == record['bundle_sha256'], 'Retained bundle hash differs')
    report = json.loads(report_path.read_bytes())
    root = report_path.parent.parent
    native = json.loads((root / 'native-control.receipt.json').read_bytes())
    opening, view = opening_input_record(record, native, report)
    require(same_json(opening, qualification['opening_record']), 'Opening identity mapping differs')
    require(same_json(view, qualification['observation_view_evidence']), 'View footprint mapping differs')
    stage_path = Path(stage_path)
    stage = json.loads(stage_path.read_bytes())
    adapter = qualification['opening_workflow']
    require(matches_pivot_selection_native_method(
        opening, adapter, report, binary_sha256=stage['binary_sha256'],
        capture_policy=record['capture_policy'], runtime_assets_sha256=digest(stage_path),
        runtime_root=stage['runtime']), 'Complete native workflow contract rejected')
    require(verify_pivot_selection_sources(opening, adapter, report, stage_path, package_audit),
            "Opening source audit rejected")
    require(verify_chart_plan_sources(opening, adapter, report), "Chart source audit rejected")
    require(verify_shared_string_plan_sources(opening, adapter, report), "SST source audit rejected")
    require(verify_alias_preparation_sources(opening, report, alias_audit, digest(alias_audit),
                                             cache_audit, digest(cache_audit)),
            "Alias source audit rejected")
    require(same_json(opening_input_record(record, native, report), (opening, view)),
            'Source identity changed during workflow verification')
    return True
