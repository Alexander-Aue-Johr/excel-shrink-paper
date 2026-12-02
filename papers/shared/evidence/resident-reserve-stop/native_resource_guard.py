"""Recognize the resident's explicit resource-reserve exit without retrying it."""

import re


RESIDENT_RESERVE_EXIT = re.compile(
    r"Resident RAM guard: physical available \d+ MiB; "
    r"system commit headroom \d+ MiB; required reserve \d+ MiB\."
)


def resident_hit_resource_reserve(failure):
    if failure.get('kind') != 'comparison_failed':
        return False
    error = failure.get('error')
    return isinstance(error, str) and RESIDENT_RESERVE_EXIT.search(error) is not None
