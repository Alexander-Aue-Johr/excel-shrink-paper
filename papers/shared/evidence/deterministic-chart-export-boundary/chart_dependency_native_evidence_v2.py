"""Bind retained chart exclusions to the actual closed native report and mode."""
import hashlib
import json
from pathlib import Path


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def chart_projection(report):
    comparisons = []
    for comparison in report['comparisons']:
        charts = [
            {key: value for key, value in chart.items() if key not in ['left_image', 'right_image']}
            for chart in comparison['charts']
        ]
        comparisons.append(dict(left=comparison['left'], right=comparison['right'], charts=charts))
    return dict(
        chart_capture_mode=report['chart_capture_mode'],
        chart_dependencies=report['chart_dependencies'],
        capture_counts=report['capture_counts'],
        comparisons=comparisons,
    )


def chart_plan_evidence(root):
    path = Path(root) / 'comparison/report.json'
    with path.open('rb') as stream:
        identity = hashlib.file_digest(stream, 'sha256').hexdigest()
    report = json.loads(path.read_bytes())
    return dict(source_report=str(path), source_report_sha256=identity, projection=chart_projection(report))


def verify_chart_plan_sources(record, receipt, report):
    command = receipt['native']['command']
    if not isinstance(command, list) or not all(isinstance(item, str) for item in command):
        raise ValueError('Native chart mode command is malformed')
    switches = [index for index, value in enumerate(command) if value.casefold() == '-chartcapturemode']
    if len(switches) != 1 or switches[0] + 1 >= len(command) or command[switches[0] + 1] != 'deterministic':
        raise ValueError('Exactly one explicit deterministic chart mode is required')
    root = Path(record['report']).parent.parent
    expected = chart_plan_evidence(root)
    if not same_json(receipt.get('chart_dependency_evidence'), expected):
        raise ValueError('Chart evidence differs from the native source report')
    try:
        projection = chart_projection(report)
    except (KeyError, TypeError) as error:
        raise ValueError('Retained chart decision fields are malformed') from error
    if projection['chart_capture_mode'] != 'deterministic' or not same_json(projection, expected['projection']):
        raise ValueError('Retained chart decisions or results differ from the actual native report')
    return True
