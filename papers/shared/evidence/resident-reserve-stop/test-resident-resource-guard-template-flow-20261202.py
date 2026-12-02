import ast, json, time
from pathlib import Path
b = Path('J:\\deltasieve-work\\post-icde2027\\paper-aligned')
tree = ast.parse((b / 'native-production-template-20261201.py').read_text())
classification = next((n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Call) and isinstance(n.test.func, ast.Name) and (n.test.func.id == 'resident_hit_resource_reserve')))
stop = next((n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Call) and isinstance(n.test.func, ast.Attribute) and isinstance(n.test.func.value, ast.Name) and (n.test.func.value.id == 'record') and any((isinstance(a, ast.Constant) and a.value == 'resource_stopped' for a in n.test.args))))
from native_resource_guard import resident_hit_resource_reserve
p = Path('G:\\deltasieve-work\\post-icde2027\\production-v74-worker1-batch0003-next200-20261201\\case-014599\\receipt.json')
receipt = json.loads(p.read_text())
states = []

class Exit:

    def exit(self, status):
        raise SystemExit(status)
ns = {'record': {'failure': receipt['failure']}, 'resident_hit_resource_reserve': resident_hit_resource_reserve, 'save_state': states.append, 'index': 14599, 'sys': Exit()}
exec(compile(ast.Module(body=[classification], type_ignores=[]), 'actual-template-classification', 'exec'), ns)
try:
    exec(compile(ast.Module(body=[stop], type_ignores=[]), 'actual-template-stop', 'exec'), ns)
except SystemExit as e:
    assert e.code == 1
else:
    raise AssertionError('Actual runner stop branch did not exit')
assert states == [{'status': 'resource_stopped', 'last_queue_index': 14599}]
proof = {'created': time.time(), 'status': 'passed', 'first_actual_resource_failure_index': 14599, 'observed_stop_state': states[0], 'scope': 'Executes the actual template classification and stop AST with a real failure receipt and an intercepted exit. No native run or new validation result.'}
(b / 'resident-resource-guard-template-flow-checks-20261202.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof))
