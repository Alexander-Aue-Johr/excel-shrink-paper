"""Bind historical input bytes to current bytes through all ZIP payloads."""
from pathlib import Path
import hashlib
import zipfile

from worksheet_view_package_evidence_v1 import digest, require


def checked_file(value, expected_sha256):
    path = Path(value)
    require(path.is_file() and not path.is_symlink() and not path.is_junction(),
            'Source is not an ordinary file')
    require(digest(path) == expected_sha256, 'Whole-file source identity differs')
    return path


def verify_payload_binding(observed, observed_sha256, current, current_sha256):
    observed = checked_file(observed, observed_sha256)
    current = checked_file(current, current_sha256)
    parts = {}
    with zipfile.ZipFile(observed) as left, zipfile.ZipFile(current) as right:
        names = left.namelist()
        require(len(names) == len(set(names)), 'Duplicate observed ZIP members')
        require(len(right.namelist()) == len(set(right.namelist())), 'Duplicate current ZIP members')
        require(set(names) == set(right.namelist()), 'ZIP member sets differ')
        for name in names:
            require(left.getinfo(name).file_size == right.getinfo(name).file_size,
                    'ZIP payload length differs: ' + name)
            with left.open(name) as stream:
                before = hashlib.file_digest(stream, 'sha256').hexdigest()
            with right.open(name) as stream:
                after = hashlib.file_digest(stream, 'sha256').hexdigest()
            require(before == after, 'ZIP payload differs: ' + name)
            parts[name] = before
    require(digest(observed) == observed_sha256 and digest(current) == current_sha256,
            'Source identity changed during payload inspection')
    return dict(observed=str(observed), observed_sha256=observed_sha256,
                current=str(current), current_sha256=current_sha256,
                member_sha256=parts, whole_hashes_verified_before_and_after=True,
                scope='Exact member payload equality, not container byte identity or new rendering.')
