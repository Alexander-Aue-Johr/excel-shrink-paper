"""Audit all raw cell contents for the actual new PFAS producer output."""
from pathlib import Path
import importlib.util,json,time
BASE=Path('J:/deltasieve-work/post-icde2027/paper-aligned')
spec=importlib.util.spec_from_file_location('bounded',BASE/'run-pfas-resave-before-shrink-20261201.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.ROOT=Path('G:/deltasieve-work/post-icde2027/pfas-original-font-usage-v53-cell-audit-20261201');assert not m.ROOT.exists();m.ROOT.mkdir();(m.ROOT/'temp').mkdir()
result=json.loads(Path('G:/deltasieve-work/post-icde2027/pfas-actual-font-usage-producer-v53-20261201/result.json').read_text());candidate=Path(result['candidate'])
source=Path('G:/deltasieve-work/post-icde2027/pfas-font-normalization-controls-20261201/inputs/00-original.xlsx')
prior=Path('G:/deltasieve-work/post-icde2027/all-corpus-escaped-sheet-name-fix-528/datagov/optimized')/candidate.name
pairs=[{'label':'Original vs actual v53 producer output','left':str(source),'right':str(candidate)},{'label':'Prior producer output vs actual v53 output','left':str(prior),'right':str(candidate)}]
manifest=m.ROOT/'pairs.json';manifest.write_text(json.dumps(pairs,indent=2))
identities={str(p):m.native.digest(p) for p in [source,prior,candidate]}
(m.ROOT/'input-identities.json').write_text(json.dumps(identities,indent=2))
m.run_bounded(['D:/DSV2/runtime-single-visible-window-v52-20261201/deltasieve.exe','regression','cell-audit','--manifest',str(manifest),'--output',str(m.ROOT/'audit')],m.ROOT/'audit.log')
assert all(m.native.digest(Path(p))==sha for p,sha in identities.items())
print(json.dumps({'status':'audit_finished','root':str(m.ROOT),'scope':'Raw cell contents only; no additional visual comparison.'}))
