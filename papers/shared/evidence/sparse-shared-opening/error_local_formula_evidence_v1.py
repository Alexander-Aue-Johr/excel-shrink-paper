"""Independent narrow local-operand grammar including the #REF! literal.

Supports flat arithmetic and a single outer SUM of such arithmetic. It does
not evaluate the formula or assert that referenced cell values are equal.
"""

import re

from singleton_shared_formula_evidence_v1 import (
    independent_local_expression, position, CELL,
)

OPERAND = re.compile(r"#REF!|[A-Z]{1,3}[1-9][0-9]{0,6}|[0-9]+(?:\.[0-9]+)?")


def independent_error_local_expression(text):
    if independent_local_expression(text):
        return True
    if not text or len(text) > 65536:
        return False
    if text.startswith('SUM(') and text.endswith(')'):
        text = text[4:-1]
    if not text:
        return False
    offset = 1 if text[0] in '+-' else 0
    terms = 0
    while offset < len(text):
        match = OPERAND.match(text, offset)
        if match is None or terms >= 4096:
            return False
        if CELL.fullmatch(match[0]) and position(match[0]) is None:
            return False
        terms += 1
        offset = match.end()
        if offset == len(text):
            return True
        if text[offset] not in '+-*/':
            return False
        offset += 1
    return False
