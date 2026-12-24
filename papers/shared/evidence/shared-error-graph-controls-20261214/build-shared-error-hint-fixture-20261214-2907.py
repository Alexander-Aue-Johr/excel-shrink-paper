"""Build a macro-free minimal shared-error-hint fixture and one native control plan."""
import hashlib
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import zipfile

BASE = Path(__file__).parent
ROOT = Path('G:/deltasieve-work/post-icde2027/shared-error-hint-fixture-20261214-2907')
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
ET.register_namespace('', NS)
ET.register_namespace('r', REL)

def xml(element):
    return ET.tostring(element, encoding='utf-8', xml_declaration=True)

def sheet(baseline=None, second_curve=False):
    root = ET.Element('{'+NS+'}worksheet')
    ET.SubElement(root, '{'+NS+'}dimension', ref='A1' if baseline else 'A1:N43')
    views = ET.SubElement(root, '{'+NS+'}sheetViews')
    ET.SubElement(views, '{'+NS+'}sheetView', workbookViewId='0')
    ET.SubElement(root, '{'+NS+'}sheetFormatPr', defaultRowHeight='15')
    data = ET.SubElement(root, '{'+NS+'}sheetData')
    if baseline:
        row = ET.SubElement(data, '{'+NS+'}row', r='1')
        cell = ET.SubElement(row, '{'+NS+'}c', r='A1', t='inlineStr')
        ET.SubElement(ET.SubElement(cell, '{'+NS+'}is'), '{'+NS+'}t').text = baseline
        return xml(root)
    cells = {}
    for number in range(1, 44):
        for column in ['D', 'F', 'H']:
            cells[(number, column)] = ('n', str(number))
    spans = [('K',25,41),('L',25,41),('M',25,41)] if second_curve else [('E',18,35),('G',18,35),('N',35,42)]
    header = 24 if second_curve else 17
    for index, (column, first, last) in enumerate(spans):
        cells[(header,column)] = ('n','4')
        for number in range(first,last+1):
            cells[(number,column)] = ('formula',dict(si=str(index), first=first, last=last, header=header, master=number==first, function='quadratic2' if second_curve else 'quadratic'))
    for number in range(1,44):
        row = ET.SubElement(data,'{'+NS+'}row',r=str(number))
        for (cell_row,column),(kind,value) in sorted(cells.items()):
            if cell_row != number: continue
            address = column+str(number)
            cell = ET.SubElement(row,'{'+NS+'}c',r=address,t='e' if kind=='formula' else 'n')
            if kind=='formula':
                attributes=dict(t='shared',si=value['si'],ca='1')
                if value['master']: attributes['ref']=column+str(value['first'])+':'+column+str(value['last'])
                formula=ET.SubElement(cell,'{'+NS+'}f',**attributes)
                if value['master']: formula.text=value['function']+'(1,2,3,D'+str(number)+',F'+str(number)+',H'+str(number)+','+column+'$'+str(value['header'])+')'
                ET.SubElement(cell,'{'+NS+'}v').text='#NAME?'
            else: ET.SubElement(cell,'{'+NS+'}v').text=value
    return xml(root)

def write(path, baseline):
    content=ET.Element('{http://schemas.openxmlformats.org/package/2006/content-types}Types')
    ET.SubElement(content,'{http://schemas.openxmlformats.org/package/2006/content-types}Default',Extension='rels',ContentType='application/vnd.openxmlformats-package.relationships+xml')
    ET.SubElement(content,'{http://schemas.openxmlformats.org/package/2006/content-types}Default',Extension='xml',ContentType='application/xml')
    for part,kind in [('workbook.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml'),('styles.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml'),*[(f'worksheets/sheet{i}.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml') for i in [1,2,3]]]:
        ET.SubElement(content,'{http://schemas.openxmlformats.org/package/2006/content-types}Override',PartName='/xl/'+part,ContentType=kind)
    workbook=ET.Element('{'+NS+'}workbook')
    ET.SubElement(ET.SubElement(workbook,'{'+NS+'}bookViews'),'{'+NS+'}workbookView',activeTab='0')
    tabs=ET.SubElement(workbook,'{'+NS+'}sheets')
    for index,(name,state) in enumerate([('Baseline','visible'),('CDS_curves','hidden'),('BS_curves','veryHidden')],1):
        ET.SubElement(tabs,'{'+NS+'}sheet',{'name':name,'sheetId':str(index),'state':state,'{'+REL+'}id':'rId'+str(index)})
    ET.SubElement(workbook,'{'+NS+'}calcPr',calcId='0',calcMode='auto',fullCalcOnLoad='1',forceFullCalc='1')
    relationships=ET.Element('{http://schemas.openxmlformats.org/package/2006/relationships}Relationships')
    for index in [1,2,3]:ET.SubElement(relationships,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',Id='rId'+str(index),Type=REL+'/worksheet',Target='worksheets/sheet'+str(index)+'.xml')
    ET.SubElement(relationships,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',Id='rId4',Type=REL+'/styles',Target='styles.xml')
    package_rels=ET.Element('{http://schemas.openxmlformats.org/package/2006/relationships}Relationships')
    ET.SubElement(package_rels,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',Id='rId1',Type=REL+'/officeDocument',Target='xl/workbook.xml')
    styles=ET.fromstring('<styleSheet xmlns="'+NS+'"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    members={'[Content_Types].xml':xml(content),'_rels/.rels':xml(package_rels),'xl/workbook.xml':xml(workbook),'xl/_rels/workbook.xml.rels':xml(relationships),'xl/styles.xml':xml(styles),'xl/worksheets/sheet1.xml':sheet(baseline),'xl/worksheets/sheet2.xml':sheet(),'xl/worksheets/sheet3.xml':sheet(second_curve=True)}
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,payload in members.items():
            ET.fromstring(payload)
            info=zipfile.ZipInfo(name,date_time=(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;archive.writestr(info,payload)
    with zipfile.ZipFile(path) as archive: assert archive.testzip() is None
    return members

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    ROOT.mkdir()
    original=ROOT/'original.xlsx';candidate=ROOT/'candidate.xlsx'
    left=write(original,'Original baseline outside the target set');right=write(candidate,'Changed baseline outside the target set')
    assert {name for name in left if left[name]!=right[name]}=={'xl/worksheets/sheet1.xml'}
    masters=followers=0
    for name in ['xl/worksheets/sheet2.xml','xl/worksheets/sheet3.xml']:
        for formula in ET.fromstring(left[name]).iter('{'+NS+'}f'):
            assert formula.get('t')=='shared' and formula.get('ca')=='1'
            if formula.text: masters+=1
            else: followers+=1
    assert masters==6 and followers==89
    request=ROOT/'request.json'
    request.write_text(json.dumps(dict(version=2,worksheets=[dict(name='CDS_curves',stored_visibility='hidden'),dict(name='BS_curves',stored_visibility='veryHidden')],original_sha256=digest(original),default_sha256=digest(candidate)),indent=2),encoding='utf-8')
    case=dict(id='shared-error-hints',name='shared-error-hints.xlsx',corpus='synthetic',original=str(original),candidate=str(candidate),original_sha256=digest(original),candidate_sha256=digest(candidate),worksheets=[dict(name='CDS_curves',stored_visibility='hidden',index=1),dict(name='BS_curves',stored_visibility='veryHidden',index=2)],request=str(request),request_sha256=digest(request),expect_difference=False,changed_part='xl/worksheets/sheet1.xml')
    with (BASE/'shared-error-hint-fixture-plan-20261214-2908.json').open('x',encoding='utf-8') as stream:json.dump(dict(at=time.time(),status='grouped_native_pilot_plan',pilot=[case],expected_workbooks=1,coverage_credit=False,fixture_source_sha256=digest(Path(__file__)),shared_masters=masters,shared_followers=followers,scope='Macro-free synthetic6-master/95-shared-node cached#NAME?+ca1 control. Not a complete reproduction of any corpus workbook or causal proof; baseline-only delta outside target set.'),stream,indent=2)
    print('Minimal synthetic fixture built:6 shared masters,89 followers,95 cached#NAME? cells, no macros/external links.')

if __name__=='__main__':main()
