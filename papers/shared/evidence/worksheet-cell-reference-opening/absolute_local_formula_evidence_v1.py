"""Recognize absolute markers only on complete bounded local A1 operands.

This normalizes reference syntax for a dependency proof, never workbook bytes
or values. Names, external references, and unrecognized syntax remain blocked.
"""
import re
from boolean_local_formula_evidence_v1 import independent_boolean_local_expression
from singleton_shared_formula_evidence_v1 import position

ABSOLUTE_CELL = re.compile(r"(?<![A-Za-z0-9_.])\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}(?![A-Za-z0-9_.$])")


def independent_absolute_local_expression(text):
    if independent_boolean_local_expression(text):
        return True
    if not text or len(text) > 65536:
        return False
    invalid = False

    def normalize(match):
        nonlocal invalid
        address = match[0].replace('$', '')
        if position(address) is None:
            invalid = True
        return address

    normalized = ABSOLUTE_CELL.sub(normalize, text)
    return not invalid and independent_boolean_local_expression(normalized)
