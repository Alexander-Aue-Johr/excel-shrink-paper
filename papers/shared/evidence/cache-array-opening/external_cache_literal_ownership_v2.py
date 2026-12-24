"""Read-only cache ownership checks with explicitly typed literal whitespace metadata."""
import hashlib,posixpath,re,sys,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from literal_cache_value_evidence_v1 import independent_literal_cache_value

if sys.flags.optimize:
    raise RuntimeError("The source audit requires assertions enabled")
S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
MC='http://schemas.openxmlformats.org/markup-compatibility/2006'
def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def elements(node,name):
    return [x for x in node if x.tag=='{'+S+'}'+name]
def inspect(path,identity):
    assert digest(path)==identity
    with zipfile.ZipFile(path) as z:
        names=z.namelist();assert len(names)==len(set(names))
        wb=ET.fromstring(z.read('xl/workbook.xml'));wr=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        rels={x.attrib['Id']:x for x in wr};assert len(rels)==len(wr)
        content=ET.fromstring(z.read('[Content_Types].xml'))
        overrides={x.attrib['PartName'].lstrip('/'):x.attrib['ContentType'] for x in content if x.tag=='{'+CT+'}Override'}
        refs=wb.find('{'+S+'}externalReferences');assert refs is not None
        owned=[];seen=set()
        for ref in refs:
            assert ref.tag=='{'+S+'}externalReference' and set(ref.attrib)=={'{'+R+'}id'}
            rel=rels[ref.attrib['{'+R+'}id']];assert rel.tag=='{'+P+'}Relationship' and rel.attrib['Type']==R+'/externalLink' and 'TargetMode' not in rel.attrib
            target=rel.attrib['Target'];assert not any(c in target for c in ['\\','?','#','%'])
            part=posixpath.normpath(posixpath.join('xl',target)) if not target.startswith('/') else target[1:]
            assert re.fullmatch(r'xl/externalLinks/externalLink[1-9][0-9]*\.xml',part) and part not in seen;seen.add(part)
            assert overrides[part]=='application/vnd.openxmlformats-officedocument.spreadsheetml.externalLink+xml'
            tree=ET.fromstring(z.read(part));assert tree.tag=='{'+S+'}externalLink'
            assert set(tree.attrib)<= {'{'+MC+'}Ignorable'}
            assert tree.attrib.get('{'+MC+'}Ignorable','x14')=='x14'
            assert len(tree)==1 and tree[0].tag=='{'+S+'}externalBook'
            book=tree[0];assert set(book.attrib)=={'{'+R+'}id'} and len(book)==2
            sheet_names=elements(book,'sheetNames');datasets=elements(book,'sheetDataSet');assert len(sheet_names)==len(datasets)==1
            sn=sheet_names[0];ds=datasets[0];assert not sn.attrib and not ds.attrib
            labels=[]
            for node in sn:
                assert node.tag=='{'+S+'}sheetName' and set(node.attrib)=={'val'} and node.attrib['val'] and not len(node)
                labels.append(node.attrib['val'])
            assert len(labels)==len(set(x.casefold() for x in labels)) and len(ds)==len(labels)
            ids=[];cells=0
            for data in ds:
                assert data.tag=='{'+S+'}sheetData' and set(data.attrib)<= {'sheetId','refreshError'}
                index=int(data.attrib['sheetId']);assert str(index)==data.attrib['sheetId'] and 0<=index<len(labels);ids.append(index)
                if 'refreshError' in data.attrib:assert data.attrib['refreshError'] in ['0','1','true','false']
                previous=0
                for row in data:
                    assert row.tag=='{'+S+'}row' and set(row.attrib)=={'r'}
                    n=int(row.attrib['r']);assert str(n)==row.attrib['r'] and previous<n<=1048576;previous=n;coordinates=set()
                    for cell in row:
                        assert cell.tag=='{'+S+'}cell' and set(cell.attrib)<= {'r','t'} and len(cell)==1
                        match=re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]*)',cell.attrib['r']);assert match and int(match[2])==n
                        column=0
                        for char in match[1]:column=column*26+ord(char)-64
                        assert column<=16384 and column not in coordinates;coordinates.add(column)
                        assert cell.attrib.get('t','n') in ['n','b','s','str','e']
                        value = cell[0]
                        assert independent_literal_cache_value(value)
                        cells+=1
            assert sorted(ids)==list(range(len(labels)))
            rp=posixpath.dirname(part)+'/_rels/'+posixpath.basename(part)+'.rels';relationship=ET.fromstring(z.read(rp));assert relationship.tag=='{'+P+'}Relationships' and len(relationship)==1
            link=relationship[0];assert link.tag=='{'+P+'}Relationship' and set(link.attrib)=={'Id','Type','Target','TargetMode'} and link.attrib['Id']==book.attrib['{'+R+'}id'] and link.attrib['Type']==R+'/externalLinkPath' and link.attrib['TargetMode']=='External'
            owned.append({'part':part,'sha256':hashlib.sha256(z.read(part)).hexdigest(),'relationships_part':rp,'relationships_sha256':hashlib.sha256(z.read(rp)).hexdigest(),'cached_literal_cells':cells,'remote_sheet_names':len(labels),'target_sha256':hashlib.sha256(link.attrib['Target'].encode()).hexdigest()})
        actual={n for n in names if n.startswith('xl/externalLinks/') and n.endswith('.xml')};assert seen==actual
        return owned
