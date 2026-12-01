"""Render the abbreviated, source-checked PFAS font-use XML comparison."""
from pathlib import Path
import hashlib,json,re,sys,zipfile,xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).parent))
import render
from reportlab.graphics.shapes import Drawing,Group
ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=ROOT/'papers/shared/evidence/font-usage-preservation';EVIDENCE.mkdir(parents=True,exist_ok=True)
original=Path('G:/deltasieve-work/post-icde2027/pfas-font-normalization-controls-20261201/inputs/00-original.xlsx')
prior=Path('G:/deltasieve-work/post-icde2027/all-corpus-escaped-sheet-name-fix-528/datagov/optimized/PFAS Universe Supplemental A Data_final_e0b539a99ca4.xlsx')
current=Path('G:/deltasieve-work/post-icde2027/pfas-actual-font-usage-producer-v53-20261201/optimized/PFAS Universe Supplemental A Data_final_e0b539a99ca4.xlsx')
part='xl/worksheets/sheet8.xml';parts={}
for label,path in [('original',original),('prior',prior),('current',current)]:
    with zipfile.ZipFile(path) as archive:
        raw=archive.read(part);styles=archive.read('xl/styles.xml')
    parts[label]={'path':str(path),'file_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'worksheet_sha256':hashlib.sha256(raw).hexdigest(),'styles_sha256':hashlib.sha256(styles).hexdigest()}
    cell=re.search(rb'<c r="B7"[^>]*/>',raw)
    if label=='prior':assert cell is None
    else:assert cell and cell.group()==b'<c r="B7" s="82"/>'
assert parts['original']['styles_sha256']==parts['current']['styles_sha256']
ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};style_root=ET.fromstring(styles)
assert style_root.find('s:cellXfs',ns)[82].get('fontId')=='37'
font=style_root.find('s:fonts',ns)[37];assert font.find('s:name',ns).get('val')=='BlinkMacSystemFont'
before=['<sheetData>',' <!-- rows 1--6 omitted -->','</sheetData>']
after=['<sheetData>',' <!-- rows 1--6 omitted -->',' <row r="7">','  <c r="B7" s="82"/>','  <!-- F7 omitted -->',' </row>','</sheetData>']
(EVIDENCE/'xml-excerpt.json').write_text(json.dumps({'parts':parts,'before':before,'after':after,'notation':'Abbreviated producer-output excerpts. Row attributes and other retained cells are omitted. B7 is an original cell, not newly invented data.'},indent=2))
render.register_fonts();drawing=Drawing(render.COLUMN,400)
removed,added,_=render.changed_lines(before,after)
y=render.panel(drawing,0,0,render.COLUMN,'Earlier output',before,removed,False)
height=render.panel(drawing,0,y+12,render.COLUMN,'Original font use preserved',after,added,True)+1
contents=Group(*drawing.contents);contents.translate(0,height-drawing.height)
result=Drawing(render.COLUMN,height);result.add(contents)
render.OUTPUT=ROOT/'papers/shared/figures/font-usage';render.OUTPUT.mkdir(parents=True,exist_ok=True)
render.save_figure(result,'font-usage')
print(render.OUTPUT/'font-usage.pdf')
