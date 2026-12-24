"""Validate complete parent-group captures without waiving chart pixel findings."""
import math

from .unused_alias_native_method_gate import matches_unused_alias_native_method


def finite_number(value):
    if type(value) not in [int, float]:
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def valid_group_geometry(geometry, chart_name, expected_pid, started, finished):
    if not isinstance(geometry, dict):
        return False
    group = geometry.get('group_capture')
    if geometry.get('export_method') != 'officejs-parent-group-v1':
        return group is None
    if not isinstance(group, dict) or type(group.get('version')) is not int or group['version'] != 1:
        return False
    if group.get('chart_name') != chart_name:
        return False
    if type(expected_pid) is not int or expected_pid <= 0:
        return False
    if type(group.get('native_pid')) is not int or group['native_pid'] != expected_pid:
        return False
    birth = group.get('native_started_ms')
    if type(birth) is not int or not started * 1000 <= birth <= finished * 1000:
        return False
    chain = group.get('native_chain')
    if not isinstance(chain, list) or not 2 <= len(chain) <= 16:
        return False
    identities = set()
    for index, shape in enumerate(chain):
        if not isinstance(shape, dict) or not isinstance(shape.get('name'), str) or not shape['name'].strip():
            return False
        identifier = shape.get('id')
        if type(identifier) is not int or identifier <= 0 or identifier in identities:
            return False
        identities.add(identifier)
        expected = dict(type=3 if index == 0 else 6, child=0 if index == len(chain) - 1 else -1, visible=-1)
        if any(type(shape.get(key)) is not int or shape[key] != value for key, value in expected.items()):
            return False
        if not all(finite_number(shape.get(key)) for key in ['top','left','width','height','rotation']):
            return False
        if shape['width'] <= 0 or shape['height'] <= 0 or shape['rotation'] != 0:
            return False
    if chain[0]['name'] != chart_name:
        return False
    root = group.get('observed_root')
    if not isinstance(root, dict) or root.get('name') != chain[-1]['name'] or root.get('type') != 'Group':
        return False
    if not finite_number(root.get('rotation')) or root['rotation'] != 0:
        return False
    for key in ['top','left','width','height']:
        if not finite_number(root.get(key)) or not finite_number(geometry.get(key)):
            return False
        if geometry[key] != root[key] or abs(root[key] - chain[-1][key]) > 0.01:
            return False
    if root['width'] <= 0 or root['height'] <= 0:
        return False
    # Independently require the rounded 96-dpi image to fit the capture budget.
    width = math.ceil(root['width'] * 96 / 72)
    height = math.ceil(root['height'] * 96 / 72)
    return width <= 30000 and height <= 30000 and width * height <= 32000000


def matches_grouped_chart_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_unused_alias_native_method(record, receipt, report,
            binary_sha256=binary_sha256, capture_policy=capture_policy):
        return False
    native = receipt.get('native', {})
    started, finished = native.get('started'), native.get('finished')
    if not finite_number(started) or not finite_number(finished) or finished < started:
        return False
    pids = report.get('excel_pids')
    if not isinstance(pids, dict):
        return False
    births = {}
    for comparison in report.get('comparisons', []):
        for chart in comparison.get('charts', []):
            for side in ['left', 'right']:
                geometry = chart.get(side + '_geometry')
                if geometry is None:
                    continue # Existing workflow gate checks additions/deletions independently.
                pid = pids.get(comparison.get(side))
                if not valid_group_geometry(geometry, chart.get('chart'), pid, started, finished):
                    return False
                if geometry.get('export_method') == 'officejs-parent-group-v1':
                    if chart.get('pixels_compared') is not True or not chart.get(side + '_image'):
                        return False
                    birth = geometry['group_capture']['native_started_ms']
                    if pid in births and births[pid] != birth:
                        return False
                    births[pid] = birth
    return True
