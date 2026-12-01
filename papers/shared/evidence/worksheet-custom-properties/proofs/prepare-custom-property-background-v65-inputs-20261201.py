"""Prepare controlled real-workbook inputs; finalize against the frozen v65 build."""
import collections,gzip,hashlib,json,re,time,zipfile
from pathlib import Path
b=Path(r'J:\deltasieve-work\post-icde2027\paper-aligned');work=Path(r'G:\deltasieve-work\post-icde2027')
name='custom-property-background-v65-native-20261201'
root=work/(name+'-inputs');root.mkdir(exist_ok=True)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
row=next(json.loads(l) for l in gzip.open(b/'production-v61-worker7-next200-20261201-queue.jsonl.gz','rt') if json.loads(l)['queue_index']==8842)
assert digest(row['original'])==row['original_sha256'] and digest(row['sheetshrink'])==row['sheetshrink_sha256']
rows=[dict(row,queue_index=993001,diagnostic_scope='Exact completed case8842 repeated with closed worksheet custom-property background qualification; no input metadata removed.')]
mutations=[]
for kind in ['cell-value','column-paint']:
 target=root/(kind+'-negative.xlsx');changes=[]
 with zipfile.ZipFile(row['sheetshrink']) as src,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as dst:
  for info in src.infolist():
   raw=src.read(info.filename);new=raw
   if kind=='cell-value' and info.filename=='xl/worksheets/sheet29.xml':
    new,count=re.subn(rb'(<c\b[^>]*\br="A9"[^>]*>\s*<v>)2010(</v>)',rb'\g<1>2099\2',raw)
    assert count==1,count
   if kind=='column-paint' and info.filename=='xl/styles.xml':
    table=re.search(rb'<fills\b[^>]*>(.*?)</fills>',raw,re.S);assert table
    fills=list(re.finditer(rb'<fill>.*?</fill>',table[1],re.S));start=table.start(1)+fills[2].start();end=table.start(1)+fills[2].end()
    fill=raw[start:end];assert fill.count(b'<fgColor indexed="9"/>')==1
    new=raw[:start]+fill.replace(b'<fgColor indexed="9"/>',b'<fgColor rgb="FFFF0000"/>')+raw[end:]
   if new!=raw:changes.append(info.filename)
   dst.writestr(info,new)
 assert len(changes)==1,changes
 mutations.append({'kind':kind,'path':str(target),'sha256':digest(target),'changed_parts':changes})
 rows.append(dict(row,queue_index=993002 if kind=='cell-value' else 993003,corpus='synthetic',name=kind+'-negative.xlsx',sheetshrink=str(target),sheetshrink_sha256=digest(target),diagnostic_scope='Intentional '+kind+' visible negative based on case8842; metadata retained; not a producer output.'))
queue=b/(name+'-queue.jsonl.gz');assert not queue.exists()
with gzip.open(queue,'wt',encoding='utf-8') as stream:
 for r in rows:stream.write(json.dumps(r)+'\n')
(b/(name+'-input-proof.json')).write_text(json.dumps({'created':time.time(),'queue_sha256':digest(queue),'rows':rows,'mutations':mutations,'scope':'Three isolated controls. No scientific review labels or production admission.'},indent=2))
print('Prepared three v65 controls including cell-value and inherited-background visible negatives.')
