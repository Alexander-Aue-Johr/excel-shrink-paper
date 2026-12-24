"""Require native-sized, unactivated chart-sheet evidence without waiving pixels."""
import math
from .grouped_chart_native_method_gate import finite_number
from .grouped_chart_native_method_gate_v2 import matches_grouped_chart_native_method

METHOD = 'native-unactivated-chart-sheet-v1'


def valid_chart_sheet_geometry(geometry):
    if not isinstance(geometry, dict) or geometry.get('export_method') != METHOD:
        return False
    if set(geometry) != {'width','height','visibility','page_chart_size','export_method'}:
        return False
    if not all(finite_number(geometry.get(key)) and geometry[key] > 0 for key in ['width','height']):
        return False
    if type(geometry.get('visibility')) is not int or geometry['visibility'] not in [-1,0,2]:
        return False
    if type(geometry.get('page_chart_size')) is not int or geometry['page_chart_size'] not in [1,2,3]:
        return False
    width = math.ceil(geometry['width'] * 96 / 72)
    height = math.ceil(geometry['height'] * 96 / 72)
    return width <= 30000 and height <= 30000 and width * height <= 32000000


def matches_direct_chart_sheet_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_grouped_chart_native_method(record, receipt, report,
            binary_sha256=binary_sha256, capture_policy=capture_policy):
        return False
    for comparison in report.get('comparisons', []):
        for chart in comparison.get('charts', []):
            if chart.get('kind') != 'chart_sheet':
                if any((chart.get(side + '_geometry') or {}).get('export_method') == METHOD for side in ['left','right']):
                    return False
                continue
            images = []
            for side in ['left','right']:
                geometry = chart.get(side + '_geometry')
                image = chart.get(side + '_image')
                if geometry is None:
                    if image is not None or chart.get('presence_differs') is not True:
                        return False
                    continue
                if not valid_chart_sheet_geometry(geometry):
                    return False
                if chart.get(side + '_rendering') != 'captured' or not isinstance(image,str) or not image:
                    return False
                images.append(image)
            if not images:
                return False
            if len(images) == 2 and chart.get('pixels_compared') is not True:
                return False
            if len(images) == 1 and chart.get('presence_differs') is not True:
                return False
    return True
