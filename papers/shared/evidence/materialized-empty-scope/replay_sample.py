"""Replay the shipped scope sample; this does not execute Excel or compare pixels."""
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('scope', root / 'frozen-code/materialized_empty_sheet_scope_2220.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
row = json.loads((root / 'sample/row.json').read_bytes())
evidence = json.loads((root / 'sample/evidence.json').read_bytes())
evidence['report'] = str(root / 'sample/retained/report.json')
result = module.qualify(row, evidence)
assert result['scope_resolved'], result
print(json.dumps({'scope_resolved': True, 'declarations': result['names'],
                  'new_native_executions': 0, 'paired_pixel_comparison_performed': False,
                  'scope': 'Only the shipped empty-declaration example; not a full-corpus replay.'}))
