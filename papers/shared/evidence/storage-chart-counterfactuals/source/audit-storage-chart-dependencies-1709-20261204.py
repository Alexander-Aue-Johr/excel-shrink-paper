"""Inspect chart-source cell and style dependencies without assigning a visual verdict."""
import copy
import hashlib
import json
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

CASE=Path('V:/deltasieve-work/post-icde2027/production-v97-worker2-batch0005-next300-20261204/case-002640')
OUTPUT=Path('V:/deltasieve-work/post-icde2027/storage-chart-dependencies-1709-20261204')
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
CHART='xl/charts/chart10.xml'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def canonical(element):
    return ET.canonicalize(ET.tostring(element,encoding='unicode'))

def number(column):
    value=0
    for letter in column:
        value=value*26+ord(letter)-64
    return value

def letters(value):
    result=''
    while value:
        value,remainder=divmod(value-1,26)
        result=chr(65+remainder)+result
    return result

def inspect(path):
    with zipfile.ZipFile(path) as archive:
        raw=archive.read(CHART)
        chart=ET.fromstring(raw)
        formulas=[element.text for element in chart.iter() if element.tag.endswith('}f')]
        formats=[dict(element.attrib) for element in chart.iter() if element.tag.endswith('}numFmt')]
        workbook=ET.fromstring(archive.read('xl/workbook.xml'))
        worksheet=next(element for element in workbook.find('s:sheets',NS) if element.get('name')=='AGA Storage')
        relationship=worksheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']
        target=next(element.attrib['Target'] for element in ET.fromstring(archive.read('xl/_rels/workbook.xml.rels')) if element.get('Id')==relationship)
        part=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
        sheet=ET.fromstring(archive.read(part))
        cells={element.attrib['r']:element for element in sheet.findall('s:sheetData/s:row/s:c',NS)}
        styles=ET.fromstring(archive.read('xl/styles.xml'))
        xfs=list(styles.find('s:cellXfs',NS))
        tables={name:list(styles.find('s:'+name,NS)) for name in ('fonts','fills','borders','cellStyleXfs')}
        custom={element.get('numFmtId'):canonical(element) for element in styles.findall('s:numFmts/s:numFmt',NS)}
        addresses=set()
        for formula in formulas:
            match=re.fullmatch(r"'AGA Storage'!\$([A-Z]+)\$([0-9]+)(?::\$([A-Z]+)\$([0-9]+))?",formula)
            if not match:
                raise ValueError('Unrecognized dependency formula: '+str(formula))
            c1,r1,c2,r2=match.groups()
            for row in range(int(r1),int(r2 or r1)+1):
                for column in range(number(c1),number(c2 or c1)+1):
                    addresses.add(letters(column)+str(row))
        dependencies={}
        for address in sorted(addresses):
            cell=cells.get(address)
            if cell is None:
                dependencies[address]={'status':'missing_explicit_cell_inheritance_unresolved'}
                continue
            style=xfs[int(cell.get('s','0'))]
            payload=copy.deepcopy(cell)
            payload.attrib.pop('s',None)
            resolved={}
            for attribute,table in (('fontId','fonts'),('fillId','fills'),('borderId','borders'),('xfId','cellStyleXfs')):
                index=int(style.get(attribute,'0'))
                resolved[attribute]=canonical(tables[table][index])
            xf=copy.deepcopy(style)
            for attribute in resolved:
                xf.attrib.pop(attribute,None)
            resolved['xf_properties']=canonical(xf)
            numfmt=style.get('numFmtId','0')
            resolved['number_format']=custom.get(numfmt,'builtin:'+numfmt)
            dependencies[address]={'status':'explicit_cell_inspected','payload':canonical(payload),'format_dependencies':resolved}
        return dict(path=str(path),sha256=digest(path),chart_sha256=sha(raw),formulas=formulas,chart_number_formats=formats,
            worksheet_part=part,dependencies=dependencies,
            complete_stylesheet_sha256=sha(archive.read('xl/styles.xml')),theme_parts={name:sha(archive.read(name)) for name in archive.namelist() if name.startswith('xl/theme/')})

def main():
    OUTPUT.mkdir()
    receipt_path=CASE/'receipt.json'
    receipt=json.loads(receipt_path.read_bytes())
    for phase in ('native','retention'):
        assert receipt[phase]['returncode']==0 and receipt[phase]['job_counters']['active_processes']==0
    names=('original.before-save.xlsx','default.before-save.xlsx','OR-rebuilt.xlsx','SDR-rebuilt.xlsx')
    states={name:inspect(CASE/'comparison'/name) for name in names}
    left,right=states['OR-rebuilt.xlsx'],states['SDR-rebuilt.xlsx']
    differences=[address for address in set(left['dependencies'])|set(right['dependencies']) if left['dependencies'].get(address)!=right['dependencies'].get(address)]
    unresolved=[address for address,value in left['dependencies'].items() if value['status']!='explicit_cell_inspected']
    proof=dict(status='chart_dependency_diagnostic_closed_no_verdict_changed',receipt=str(receipt_path),receipt_sha256=digest(receipt_path),
        states=states,all_four_chart_payloads_equal=len({state['chart_sha256'] for state in states.values()})==1,
        saved_dependency_differences=differences,unresolved_explicit_source_cells=unresolved,
        researcher_reviewed=False,exclusive_cause_proven=False,
        scope='Direct referenced cells, resolved format components and complete chart payload only. Does not prove complete rendering-context equivalence, deterministic Excel rendering or harmless pixel changes. Requires independent controls and visual review; raw finding retained.')
    (OUTPUT/'proof.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps({key:proof[key] for key in ('status','all_four_chart_payloads_equal','saved_dependency_differences','unresolved_explicit_source_cells')}))

if __name__=='__main__':
    main()
