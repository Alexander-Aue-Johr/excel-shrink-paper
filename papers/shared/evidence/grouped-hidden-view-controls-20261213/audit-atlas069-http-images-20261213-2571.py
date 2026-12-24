"""Audit actual loopback bytes, decoded retained images and all newly linked XML archives."""
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time
from urllib.parse import quote
from urllib.request import urlopen

from PIL import Image
import psutil
from worksheet_view_package_evidence_v1 import digest

BASE=Path(__file__).parent
ROOT=Path('V:/deltasieve-work/atlas-v2-current-20261213-069')
URL='http://127.0.0.1:24972/'
OUTPUT=BASE/'atlas069-http-image-audit-20261213-2571.json'

def fetch(relative,expected,decode=False):
    hasher=hashlib.sha256()
    pieces=[] if decode else None
    size=0
    with urlopen(URL+quote(relative,safe='/'),timeout=30) as response:
        assert response.status==200
        while data:=response.read(1024*1024):
            hasher.update(data)
            size+=len(data)
            if pieces is not None:
                assert size<=64*2**20
                pieces.append(data)
    assert hasher.hexdigest()==expected,relative
    if decode:
        with Image.open(BytesIO(b''.join(pieces))) as image:
            assert 0<image.width*image.height<=32_000_000,relative
            image.load()
            return dict(bytes=size,sha256=expected,width=image.width,height=image.height,
                        decoded_rgba_sha256=hashlib.sha256(image.convert('RGBA').tobytes()).hexdigest())
    return dict(bytes=size,sha256=expected)

def main():
    assert not OUTPUT.exists()
    post=Path('I:/deltasieve-work/post-icde2027/atlas069-posthash-20261213-2564/proof.json')
    proof=json.loads(post.read_bytes())
    assert proof['status']=='immutable_payloads_and_new_details_verified' and proof['files']==360526
    derived_path=BASE/'atlas069-derived-20261213-2563.json'
    derived=json.loads(derived_path.read_bytes())
    assert digest(ROOT/'index.html')==derived['index_sha256']
    assert digest(ROOT/'atlas-data/catalog.json.gz')==derived['catalog_sha256']
    listeners=[c for c in psutil.net_connections(kind='tcp') if c.status=='LISTEN'
       and c.laddr.ip=='127.0.0.1' and c.laddr.port==24972]
    assert len(listeners)==1
    process=psutil.Process(listeners[0].pid)
    command=process.cmdline()
    assert process.pid==22484 and abs(process.create_time()-1797197467.9430885)<.01
    assert str(ROOT).lower() in ' '.join(command).lower()
    files={}
    for relative in ['index.html','atlas-data/catalog.json.gz','run.json','atlas-reviews.json',
                     'source-provenance.json','hidden-scope-proof.json','hidden-contexts.jsonl.gz']:
        files[relative]=(digest(ROOT/relative),False)
    for name,identity in derived['ui_assets'].items():
        files['atlas-assets/'+name]=(identity,False)
    with gzip.open(ROOT/'atlas-data/catalog.json.gz','rt',encoding='utf-8') as stream:
        catalog=json.load(stream)
    observations={o['page'].split('/')[1]:o for book in catalog['books'] for o in book['observations']}
    assert len(catalog['books'])==40600 and len(observations)==27369
    delta=json.loads((BASE/'atlas069-combined-context-delta-20261213-2560.json').read_bytes())
    archives={}
    for row in delta['records']:
        observation=observations[row['pair_id']]
        for relative in (observation['detail'],observation['page']):
            files[relative]=(digest(ROOT/relative),False)
        bundle=json.loads((Path(row['source_package'])/'bundle.json').read_bytes())
        for name in row['local_files']:
            relative='pairs/'+row['pair_id']+'/'+name
            files[relative]=(digest(ROOT/relative),Path(name).suffix.lower() in ('.png','.webp','.jpg','.jpeg'))
        for name in row['shared_archives']:
            entry=bundle['artifacts'][name]
            archives['pairs/'+row['pair_id']+'/'+name]=entry['sha256']
    responses={}
    images={}
    for relative,(identity,decode) in sorted(files.items()):
        result=fetch(relative,identity,decode)
        responses[relative]=result
        if decode:images[relative]=result
    xml_responses={relative:fetch(relative,identity) for relative,identity in sorted(archives.items())}
    assert process.is_running() and abs(process.create_time()-1797197467.9430885)<.01
    result=dict(at=time.time(),status='actual_http_bytes_and_new_retained_images_verified',
        url=URL,root=str(ROOT),server_pid=process.pid,server_birth=process.create_time(),
        server_command=command,source_sha256=digest(Path(__file__)),
        posthash_proof_sha256=digest(post),derived_proof_sha256=digest(derived_path),
        responses=responses,decoded_images=images,shared_xml_responses=xml_responses,
        browser_click_verified=False,
        scope='Actual HTTP bytes for overview/current scope/UI and all282new observations/pages/details/retained files. Every newly linked XML archive fetched through the verified allowlist; images decoded within browser32MP bound. Not a browser/WebGL interaction test or new scientific/human verdict.')
    with OUTPUT.open('x',encoding='utf-8') as stream:json.dump(result,stream,indent=2)
    print(json.dumps({'status':result['status'],'http_files':len(responses),
        'decoded_images':len(images),'shared_xml_files':len(xml_responses),'url':URL}))

if __name__=='__main__':main()
