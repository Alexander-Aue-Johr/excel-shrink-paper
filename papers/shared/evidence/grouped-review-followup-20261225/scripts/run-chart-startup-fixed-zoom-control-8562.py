"""Isolate worksheet startup selection from add-in installation and image export."""
import copy
import importlib.util
from pathlib import Path
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

WORK = Path('G:/deltasieve-work/post-icde2027')
spec = importlib.util.spec_from_file_location('chart_raw_control', WORK / 'run-six-chart-readonly-control-8543.py')
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
control.ROOT = WORK / 'sheetshrink-chart-startup-fixed-zoom-control-8562'
control.REBUILD = True
# Shared main copies its module's __file__ as the worker entry point.
control.__file__ = __file__
original_prepare = control.prepare_manual


def prepare_with_worksheet_startup(source, destination):
    original_prepare(source, destination)
    with zipfile.ZipFile(destination) as archive:
        parts = {item.filename: (copy.copy(item), archive.read(item)) for item in archive.infolist()}
    main = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    rel = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    workbook = ET.fromstring(parts['xl/workbook.xml'][1])
    relationships = {node.get('Id'): node for node in ET.fromstring(parts['xl/_rels/workbook.xml.rels'][1])}
    sheets = workbook.findall(main + 'sheets/' + main + 'sheet')
    first_worksheet = next(index for index, sheet in enumerate(sheets)
                           if relationships[sheet.get(rel + 'id')].get('Type').endswith('/worksheet')
                           and sheet.get('state', 'visible') == 'visible')
    def replace_attributes(match, attributes):
        tag = match.group()
        for name, value in attributes.items():
            tag = re.sub(rb'\s+' + name.encode() + rb'="[^"]*"', b'', tag)
        ending = b'/>' if tag.endswith(b'/>') else b'>'
        return tag[:-len(ending)] + b''.join(
            b' ' + name.encode() + b'="' + str(value).encode() + b'"'
            for name, value in attributes.items()) + ending

    changed = {'xl/workbook.xml': re.sub(rb'<workbookView\b[^>]*>',
        lambda match: replace_attributes(match, {'activeTab': first_worksheet, 'firstSheet': 0}),
        parts['xl/workbook.xml'][1])}
    for index, sheet in enumerate(sheets):
        target = relationships[sheet.get(rel + 'id')].get('Target')
        part = target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/' + target)
        changed[part] = re.sub(rb'<sheetView\b[^>]*>',
            lambda match: replace_attributes(match, ({'tabSelected': int(index == first_worksheet), 'zoomToFit': 0} if '/chartsheets/' in part else {'tabSelected': int(index == first_worksheet)})),
            parts[part][1])
    temporary = destination.with_suffix('.startup.xlsx')
    with zipfile.ZipFile(temporary, 'w') as archive:
        for name, (info, data) in parts.items():
            archive.writestr(info, changed.get(name, data))
    temporary.replace(destination)


control.prepare_manual = prepare_with_worksheet_startup
if __name__ == '__main__':
    # The copied script is this entry point, so --worker reinstalls the exact
    # diagnostic configuration before invoking the shared worker implementation.
    control.main()
    if '--worker' not in sys.argv:
        assert control.read_health(control.ROOT / 'native-control.receipt.json')['returncode'] == 0
