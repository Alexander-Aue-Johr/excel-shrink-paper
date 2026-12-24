"""One exact local worksheet-qualified A1 operand; no value evaluation."""
import re
from inactive_cache_alias_source_evidence_v9 import LOCAL_REFERENCE, inspect_local_reference

CELL = re.compile(r"\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}")


def independent_worksheet_cell_reference(text, sheet_names):
    if not text or len(text) > 65536 or "[" in text or "]" in text:
        return False
    match = LOCAL_REFERENCE.fullmatch(text)
    if match is None or match['separator'] or CELL.fullmatch(match['area']) is None:
        return False
    try:
        return inspect_local_reference(text, sheet_names)
    except ValueError:
        return False
