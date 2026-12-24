"""Check private array/whitespace source proofs and preparation footprints."""

import json
from pathlib import Path
import sys

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
from inactive_cache_alias_source_evidence_v12 import inspect
from inactive_cache_alias_native_evidence_v10 import verify_prepared_footprint
from cache_alias_gates_v4.unused_alias_native_method_gate import valid_alias_preparation


def main():
    if sys.flags.optimize:
        raise RuntimeError('Source assertions must be enabled')
    root = Path('I:/deltasieve-work/post-icde2027/singleton-shared-prototype-20261212-1780/package-controls-1784')
    rows = json.loads((root / 'inputs.json').read_text(encoding='utf-8-sig'))
    controls = []
    preparations = json.loads((root / "preparations.json").read_text(encoding="utf-8-sig"))
    prepared_by_name = {item["name"]: item for item in preparations}
    for row in rows:
        try:
            inspect(row['source'], row['source_sha256'])
        except (ValueError, AssertionError) as error:
            accepted = False
            rejection = str(error)
        else:
            accepted = True
            rejection = None
        if accepted is not row['expected']:
            raise ValueError('Unexpected independent package result: ' + row['name'])
        helper = prepared_by_name[row['name']]
        native_accepted = helper['preparation']['Status'] == 'renamed_unused_aliases'
        if native_accepted is not row['expected']:
            raise ValueError('Unexpected helper package result: ' + row['name'])
        if not native_accepted:
            from inactive_cache_alias_source_evidence_v12 import digest
            if digest(helper['private_copy']) != row['source_sha256']:
                raise ValueError('Rejected package was modified')
        controls.append(dict(name=row['name'], accepted=accepted, helper_accepted=native_accepted, rejection=rejection))

    prototype = Path('I:/deltasieve-work/post-icde2027/singleton-shared-prototype-20261212-1780')
    rows = json.loads((prototype / 'preparations.json').read_text(encoding='utf-8-sig'))
    rows += [item for item in preparations if prepared_by_name[item['name']]['preparation']['Status'] == 'renamed_unused_aliases']
    counts = dict(constant_formulas='ConstantFormulas',
                  independent_conditional_formulas='IndependentConditionalFormulas',
                  independent_local_formulas='IndependentLocalFormulas',
                  independent_chart_references='IndependentChartReferences',
                  independent_shared_formulas='IndependentSharedFormulas')
    actual = []
    for row in rows:
        preparation = row['preparation']
        evidence = dict(version=8, policy=preparation['Reason'], reason=preparation['Reason'],
                        status=preparation['Status'], source_sha256=preparation['SourceSha256'],
                        prepared_sha256=preparation['PreparedSha256'],
                        inspected_xml_parts=preparation['InspectedXmlParts'],
                        inspected_xml_bytes=preparation['InspectedXmlBytes'],
                        independent_external_cache_parts=preparation['IndependentExternalCacheParts'],
                        renamed_names=len(preparation['Renames']), renames=[])
        evidence.update({key: preparation[field] for key, field in counts.items()})
        for rename in preparation['Renames']:
            evidence['renames'].append(dict(original_name=rename['OriginalName'],
                replacement=rename['Replacement'], local_sheet_index=rename['LocalSheetIndex'],
                scope='workbook' if rename['LocalSheetIndex'] is None else 'worksheet',
                original_hidden=rename['OriginalHidden'], expression_sha256=rename['ExpressionSha256']))
        if not valid_alias_preparation(evidence, row['source_sha256']):
            raise ValueError('Projected native contract rejected')
        witness = dict(source=row['source'], prepared=row['private_copy'])
        extra_bytes = verify_prepared_footprint(witness, evidence)
        audit = inspect(row['source'], row['source_sha256'])
        inventory = audit['formula_composition']
        if inventory['counts'] != {key: evidence[key] for key in counts}:
            raise ValueError('Formula inventory differs')
        if evidence['inspected_xml_parts'] != inventory['inspected_parts'] + 2:
            raise ValueError('Part inventory differs')
        if evidence['inspected_xml_bytes'] != inventory['inspected_bytes'] + extra_bytes:
            raise ValueError('Byte inventory differs')
        actual.append(dict(name=row['name'], side=row['side'], source=row['source'],
                           prepared=row['private_copy'], projected_preparation=evidence,
                           source_audit=audit))
    result = dict(status='private_source_and_footprint_controls_passed_no_native_admission',
                  controls=controls, actual_sources=actual,
                  scope='No admitted auditor/runtime or Main changed. Native and full workflow controls still required.')
    with (BASE / 'singleton-private-source-controls-20261212-1785.json').open('x') as stream:
        json.dump(result, stream, indent=2)
    print(dict(actual_sources=len(actual), positive_controls=sum(row['accepted'] for row in controls),
               negative_controls=sum(not row['accepted'] for row in controls)))


if __name__ == '__main__':
    main()
