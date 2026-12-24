"""Keep declared tabs, Office.js worksheets and native chart-sheet exports distinct."""
import importlib.util
import math
from pathlib import Path

from worksheet_view_package_evidence_v1 import digest

BASE = Path(__file__).parent
VISIBILITY = {'visible': 'Visible', 'hidden': 'Hidden', 'veryHidden': 'VeryHidden'}
NATIVE_VISIBILITY = {'visible': -1, 'hidden': 0, 'veryHidden': 2}


def require(condition, message):
    if condition is not True:
        raise ValueError(message)


def verify_worksheet_inventory(report, expected):
    """Office.js omits chart/dialog sheets but preserves workbook tab positions."""
    worksheets = [sheet for sheet in expected if sheet['kind'] in {'worksheet', 'unresolved'}]
    for lane in ('O', 'SD'):
        native = report['native_worksheet_inventories'][lane]['inventory']
        require(native['complete'] is True, 'Incomplete native worksheet inventory')
        require(native['collection'] == 'Excel.Workbook.worksheets', 'Unexpected native collection')
        require(type(native['count']) is int and native['count'] == len(native['items']) == len(worksheets), 'Native worksheet count differs')
        observed = [(item['name'], item['position'], item['visibility']) for item in native['items']]
        declared = [(sheet['name'], sheet['order'], VISIBILITY[sheet['state']]) for sheet in worksheets]
        require(observed == declared, 'Native worksheet names, tab positions or visibility differ')


def verify_chart_exports(report, expected):
    """Visible chart sheets need actual paired exports; hidden scope stays separate."""
    sheets = {sheet['name']: sheet for sheet in expected if sheet['kind'] == 'chartsheet'}
    pairs = [pair for pair in report['comparisons'] if (pair['left'], pair['right']) == ('OR', 'SDR')]
    require(len(pairs) == 1, 'Expected exactly one rebuilt comparison')
    chart_items = {}
    for item in pairs[0]['charts']:
        if item.get('kind') != 'chart_sheet':
            continue
        name = item['sheet']
        require(name in sheets and name not in chart_items, 'Unknown or duplicate chart-sheet export')
        require(item['chart'] == name, 'Chart-sheet identity differs')
        chart_items[name] = item
    observed = []
    for name, sheet in sheets.items():
        item = chart_items.get(name)
        if sheet['state'] != 'visible':
            # A hidden native export may be recorded, but a normal view never
            # substitutes for its separately admitted supplemental context.
            continue
        require(item is not None, 'Visible chart-sheet observation missing')
        require(item['pixels_compared'] is True, 'Visible chart sheet has no paired pixels')
        for side in ('left', 'right'):
            require(item[side + '_rendering'] == 'captured' and bool(item.get(side + '_image')), 'Visible native chart export unavailable')
            geometry = item[side + '_geometry']
            require(geometry['export_method'] == 'native-unactivated-chart-sheet-v1', 'Unexpected chart export method')
            require(type(geometry['visibility']) is int and geometry['visibility'] == NATIVE_VISIBILITY[sheet['state']], 'Native chart visibility differs')
            for key in ('width', 'height'):
                value = geometry[key]
                require(type(value) in (int, float) and math.isfinite(value) and value > 0, 'Invalid native chart dimensions')
        observed.append(dict(name=name, order=sheet['order'], state=sheet['state'], pixels_compared=True,
            pixels_differ=item['pixels_differ'], method='native-unactivated-chart-sheet-v1', supplemental_scope_credit=False))
    return observed


def verify_typed_scope(report, original_inventory, candidate_inventory, original_sha256):
    """Verify the complete declared inventory and each applicable native channel."""
    require(report.get('observation_view') is None, 'Explicit view cannot stand in for normal scope')
    require(original_inventory == candidate_inventory, 'Raw source tab inventories differ')
    expected = original_inventory
    require(len({sheet['name'] for sheet in expected}) == len(expected), 'Duplicate declared tab name')
    require([sheet['order'] for sheet in expected] == list(range(len(expected))), 'Noncontiguous tab order')
    for sheet in expected:
        require(sheet['kind'] in {'worksheet', 'chartsheet', 'dialogsheet', 'unresolved'}, 'Unknown tab family')
        require(sheet['state'] in VISIBILITY, 'Unknown stored visibility')
        if sheet['kind'] == 'unresolved':
            require(sheet.get('relationship') in (None, {}) and sheet['state'] == 'veryHidden', 'Unresolved tab needs a separate binding audit')
    declared = report['workbook_inventory']
    require(declared['complete'] is True and declared['original_sha256'] == original_sha256, 'Declared source identity/inventory differs')
    projection = [{key: sheet[key] for key in ('name', 'state', 'order')} for sheet in expected]
    require([{key: sheet[key] for key in ('name', 'state', 'order')} for sheet in declared['sheets']] == projection, 'Declared report tabs differ')
    verify_worksheet_inventory(report, expected)
    chart_exports = verify_chart_exports(report, expected)
    exclusions = report.get('observation_scope_exclusions')
    if exclusions is not None:
        require(isinstance(exclusions, dict) and set(exclusions) <= {'charts', 'worksheet_candidate_visits'}, 'Unknown observation exclusions')
        require(not exclusions.get('worksheet_candidate_visits', {}), 'Worksheet visits excluded')
        require(all(not counts for counts in exclusions.get('charts', {}).values()), 'Chart scope excluded')
    by_name = {sheet['name']: sheet for sheet in expected}
    captures = []
    for pair in report['comparisons']:
        for kind in ('findings', 'charts'):
            for finding in pair[kind]:
                require(finding['sheet'] in by_name, 'Capture refers to unknown declared tab')
                sheet = by_name[finding['sheet']]
                if kind == 'findings' or finding.get('kind') != 'chart_sheet':
                    require(sheet['kind'] in {'worksheet', 'unresolved'}, 'Ordinary capture has wrong tab family')
                captures.append(dict(sheet=sheet['name'], kind=kind, pixels_compared=finding['pixels_compared'], pixels_differ=finding['pixels_differ']))
    return dict(inventory=projection, typed_inventory=expected, captures=captures, exclusions=exclusions,
        normal_visible_targets=[sheet['name'] for sheet in expected if sheet['kind'] == 'worksheet' and sheet['state'] == 'visible'],
        native_visible_chartsheet_exports=chart_exports,
        supplemental_contexts_not_admitted=[dict(name=sheet['name'], kind=sheet['kind'], state=sheet['state'], order=sheet['order']) for sheet in expected if sheet['state'] != 'visible' or sheet['kind'] in {'dialogsheet', 'unresolved'}],
        scope='Complete typed tab inventory; Office.js worksheet subset and paired visible native chart exports checked separately. Hidden/dialog/unresolved contexts remain separately pending; no emptiness, hidden-context or unrecorded-image equality credit inferred.')


def verify_capture_scope(report, original, candidate):
    source = BASE / 'inventory-prior157-pending-sources-20261216-3800.py'
    spec = importlib.util.spec_from_file_location('typed_scope_inventory', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_inventory = module.inventory(Path(original))
    candidate_inventory = module.inventory(Path(candidate))
    for path, inventory in ((original, original_inventory), (candidate, candidate_inventory)):
        verify_unbound_declarations(path, inventory)
    return verify_typed_scope(report, original_inventory, candidate_inventory, digest(original))


def verify_unbound_declarations(path, inventory):
    """An unbound declaration may have no ID or an explicitly empty ID."""
    import zipfile
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as archive:
        raw = archive.read('xl/workbook.xml')
    root = ET.fromstring(raw)
    sheets = root.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}sheets')
    require(sheets is not None and len(sheets) == len(inventory), 'Raw declaration count differs')
    relationship_key = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    for declaration, sheet in zip(sheets, inventory, strict=True):
        if sheet['kind'] == 'unresolved':
            require(declaration.get(relationship_key) in (None, ''), 'Dangling unresolved relationship ID needs investigation')
            require(declaration.get('name') == sheet['name'] and declaration.get('state') == 'veryHidden', 'Raw unbound declaration differs')
