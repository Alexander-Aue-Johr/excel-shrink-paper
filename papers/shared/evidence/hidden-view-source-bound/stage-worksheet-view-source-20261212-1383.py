"""Freeze only the reviewed worksheet-view delta on the admitted v147 source."""
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import time

BASE = Path(__file__).parent
PARENT = Path('I:/deltasieve-work/post-icde2027/shared-local-policy-20261212-1306')
ROOT = Path('F:/deltasieve-work/post-icde2027/worksheet-view-policy-20261212-1383')
MAIN = Path('C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust')
BACKUP = Path('I:/deltasieve-work/post-icde2027/worksheet-view-main-before-20261212-1372')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply_delta(before, after, parent):
    """Apply each uniquely contextualized edit without importing other Main work."""
    old = before.decode().splitlines(keepends=True)
    new = after.decode().splitlines(keepends=True)
    result = parent.decode()
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    edits = []
    for group in matcher.get_grouped_opcodes(4):
        old_block = ''.join(old[group[0][1]:group[-1][2]])
        new_block = ''.join(new[group[0][3]:group[-1][4]])
        assert old_block and result.count(old_block) == 1, 'Non-unique or missing frozen context'
        edits.append((old_block, new_block))
    for old_block, new_block in edits:
        result = result.replace(old_block, new_block, 1)
    return result.encode()


def main():
    assert not ROOT.exists()
    manifest = json.loads((PARENT / 'source-manifest.json').read_bytes())
    assert all(digest(PARENT / 'source' / name) == sha for name, sha in manifest.items())
    wiring = json.loads((BASE / 'worksheet-view-main-wiring-20261212-1372.json').read_bytes())
    prepared = {}
    for name, record in wiring['files'].items():
        assert digest(BACKUP / name) == record['before']
        prepared[name] = apply_delta((BACKUP / name).read_bytes(), (MAIN / name).read_bytes(),
                                     (PARENT / 'source' / name).read_bytes())
    added = 'excel-shrink-cli/src/regression/targeted_comparison/worksheet_view.rs'
    assert added not in manifest
    prepared[added] = (MAIN / added).read_bytes()
    for name in manifest:
        target = ROOT / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PARENT / 'source' / name, target)
    for name, contents in prepared.items():
        (ROOT / 'source' / name).write_bytes(contents)
    updated = {name: digest(ROOT / 'source' / name) for name in sorted(set(manifest) | {added})}
    assert all(updated[name] == sha for name, sha in manifest.items() if name not in prepared)
    with (ROOT / 'source-manifest.json').open('x') as stream:
        json.dump(updated, stream, indent=2)
    proof = {'at': time.time(), 'status': 'private_worksheet_view_source_not_admitted',
             'root': str(ROOT), 'parent_manifest_sha256': digest(PARENT / 'source-manifest.json'),
             'manifest_sha256': digest(ROOT / 'source-manifest.json'), 'files': len(updated),
             'changed': sorted(prepared), 'main_current_hashes': {name: digest(MAIN / name) for name in prepared}}
    with (BASE / 'worksheet-view-source-stage-20261212-1383.json').open('x') as stream:
        json.dump(proof, stream, indent=2)
    print(json.dumps({'status': proof['status'], 'files': len(updated), 'changed_count': len(prepared)}))


if __name__ == '__main__':
    main()
