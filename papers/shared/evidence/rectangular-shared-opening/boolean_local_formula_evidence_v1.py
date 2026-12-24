"""Exact Boolean literals compose with the prior narrow local-expression proof.

No evaluation, defined-name resolution, or visual-equality claim is made.
"""
from error_local_formula_evidence_v1 import independent_error_local_expression


def independent_boolean_local_expression(text):
    return text in {"TRUE", "FALSE"} or independent_error_local_expression(text)
