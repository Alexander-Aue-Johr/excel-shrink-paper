"""Remove a closed, verified comparison scratch tree without Windows MAX_PATH truncation.

The caller must first verify native and retention job exit and the complete retained bundle.
A cleanup error is housekeeping state, never a reversal of a verified comparison outcome.
"""
import os
import shutil
import stat
from pathlib import Path


def remove_verified_scratch(raw, case_directory, run_root):
    root = Path(run_root).resolve(strict=True)
    case = Path(case_directory).resolve(strict=True)
    target = Path(raw).resolve(strict=True)
    if target.name != 'comparison' or target.parent != case or case.parent != root:
        raise ValueError('Scratch target must be the exact comparison child of this run case')
    if not case.name.startswith('case-') or not case.name[5:].isdigit():
        raise ValueError('Scratch case has no bounded case identity')
    for path in [Path(run_root), Path(case_directory), Path(raw)]:
        if path.is_symlink() or path.is_junction():
            raise ValueError('Scratch ownership cannot pass through a reparse point')
    absolute = str(target)
    if os.name == 'nt' and not absolute.startswith('\\\\?\\'):
        absolute = '\\\\?\\' + absolute
    for directory, children, files in os.walk(absolute, followlinks=False):
        for name in children + files:
            info = os.stat(os.path.join(directory, name), follow_symlinks=False)
            if getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError('Scratch tree contains a reparse point; preserve it for inspection')
    shutil.rmtree(absolute)
    if os.path.exists(absolute):
        raise RuntimeError('Scratch removal did not finish')
