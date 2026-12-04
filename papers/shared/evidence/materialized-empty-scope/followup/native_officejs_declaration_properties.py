"""Validate already-qualified Office.js observations for exact unbound declarations.

This decision adds property evidence, never pixels or a human-review verdict.
I/O qualification must verify the input hashes and closed retained bundle first.
"""


def verify_empty_veryhidden_observations(row, report):
    issues = [sheet for sheet in row.get('worksheets', []) if sheet.get('issue')]
    if not issues:
        raise ValueError('No unresolved declarations to qualify')
    names = {sheet['name'] for sheet in issues}
    if len(names) != len(issues):
        raise ValueError('Duplicate unresolved declaration name')
    for sheet in issues:
        if (sheet['issue'] != 'empty_sheet_relationship_id'
                or sheet.get('state') != 'veryHidden'
                or sheet.get('relationship_id')):
            raise ValueError('Unsupported declaration issue')
    if report['workbook_inventory']['original_sha256'] != row['original_sha256']:
        raise ValueError('Report belongs to another original')
    observations = report.get('native_worksheet_inventories', {})
    for lane in ('O', 'SD'):
        record = observations.get(lane)
        if not record or record.get('stage') != 'after_open_before_save':
            raise ValueError('Missing pre-save native observation')
        if record.get('excel_pid') != report['excel_pids'].get(lane):
            raise ValueError('Native observation PID differs from opened lane')
        inventory = record['inventory']
        if (inventory.get('version') != 1 or inventory.get('complete') is not True
                or inventory.get('collection') != 'Excel.Workbook.worksheets'):
            raise ValueError('Incomplete native worksheet inventory')
        items = inventory['items']
        indexed = {item['name']: item for item in items}
        if len(indexed) != len(items) or inventory.get('count') != len(items):
            raise ValueError('Ambiguous native worksheet inventory')
        for name in names:
            item = indexed.get(name)
            if not item or item.get('visibility') != 'VeryHidden':
                raise ValueError('Declaration is not a native very-hidden worksheet')
            if item.get('used_range') != {
                    'address': None, 'includes_formatting': True, 'is_null': True}:
                raise ValueError('Native worksheet is occupied or lacks format-inclusive proof')
            if item.get('drawing_objects') != {'charts': 0, 'shapes': 0}:
                raise ValueError('Native worksheet contains objects or lacks object proof')
    return sorted(names)
