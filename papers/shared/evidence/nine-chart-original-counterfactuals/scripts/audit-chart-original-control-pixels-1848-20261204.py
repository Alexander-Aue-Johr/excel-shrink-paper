"""Measure recurrence against both actual chart images, preserving all findings."""
import hashlib,json
from pathlib import Path
import numpy as np
from PIL import Image
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
SOURCE=BASE/'chart-original-controls-qualification-1847-20261204.json'
OUT=Path('V:/deltasieve-work/post-icde2027/chart-original-control-pixels-1848-20261204')
OUT.mkdir()
proof=json.loads(SOURCE.read_bytes());results=[]
for record in proof['records']:
 for chart in record['charts']:
  pairs=[]
  for group in chart['actual_and_control_images']:
   pair=[]
   for item in group:
    p=Path(item['path']);assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256']
    with Image.open(p) as image:pair.append(np.array(image.convert('RGBA')))
   pairs.append(pair)
  (actual_left,actual_right),(left,right)=pairs
  assert left.shape==right.shape==actual_left.shape==actual_right.shape
  changed=int(np.any(left!=right,axis=2).sum());assert changed==0
  results.append({'receipt_sha256':record['receipt_sha256'],'actual_receipt_sha256':record['actual_receipt_sha256'],'sheet':chart['sheet'],'chart':chart['chart'],'control_changed_rgba_pixels':changed,'actual_changed_rgba_pixels':int(np.any(actual_left!=actual_right,axis=2).sum()),'control_matches_actual_original':[bool(np.array_equal(item,actual_left)) for item in [left,right]],'control_matches_actual_candidate':[bool(np.array_equal(item,actual_right)) for item in [left,right]]})
result={'status':'all_original_only_chart_pairs_independently_decoded','qualification_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'observations':results,'researcher_reviewed':False,'visual_review_required':True,'scope':'Original-only image recurrence is not a causal verdict or a clearance of actual producer differences.'}
(OUT/'proof.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
