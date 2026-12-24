"""Bind startup inspection to the actual, source-verified grouped worksheet view.

The immutable v1 checker expects its metadata arguments to identify the
pre-open workbook. Explicit views have an extra, independently checked step:
the native command identifies raw corpus bytes, while Excel receives the
visibility-adjusted copy. Keep both identities, rather than comparing them as
though the command input and the prepared view were the same file.
"""

from pathlib import Path

import startup_worksheet_source_evidence_v1 as previous
import startup_worksheet_source_evidence_v2 as single_view
from inactive_cache_full_workflow_evidence_v20 import same_json
from worksheet_group_native_evidence_v1 import opening_input_record


def verify_startup_sources(root, report, opening_record, native_command):
    view = report.get('observation_view')
    if view is None or view.get('version') != 2:
        return single_view.verify_startup_sources(root, report, opening_record, native_command)

    raw_identities = opening_record.get('raw_input_identity')
    previous.require(isinstance(raw_identities, dict)
                     and set(raw_identities) == {'original_sha256', 'candidate_sha256'},
                     'Explicit view lost its raw source identities')
    raw_record = {key: value for key, value in opening_record.items() if key != 'raw_input_identity'}
    raw_record.update(raw_identities)
    checked_opening, checked_view = opening_input_record(
        raw_record, {'command': native_command}, report)
    previous.require(same_json(checked_opening, opening_record), 'View opening identity differs')
    previous.require(checked_view is not None, 'Explicit view proof missing')

    # These are metadata-audit arguments, not a command that was issued. The
    # actual command and every raw-to-view payload change were checked above.
    metadata_arguments = list(native_command)
    raw_sources = {}
    for lane, flag, filename in [('O', '-Original', 'original.before-save.xlsx'),
                                 ('SD', '-Default', 'default.before-save.xlsx')]:
        previous.require(metadata_arguments.count(flag) == 1, 'Ambiguous raw native input')
        index = metadata_arguments.index(flag) + 1
        raw_source = Path(metadata_arguments[index])
        raw_sources[lane] = dict(path=str(raw_source), sha256=previous.digest(raw_source))
        metadata_arguments[index] = str(Path(root) / 'comparison' / filename)

    witnesses = previous.verify_startup_sources(root, report, opening_record, metadata_arguments)
    for witness in witnesses:
        witness['raw_native_source'] = raw_sources[witness['lane']]
        witness['view_request_sha256'] = checked_view['request_sha256']
        witness['input_binding'] = (
            'Actual native command raw source verified through the exact explicit-view package footprint; '
            'startup invariants inspected on the preserved pre-open view, not on final saved bytes. '
            'Metadata-audit arguments are not represented as an issued native command.')
    return witnesses
