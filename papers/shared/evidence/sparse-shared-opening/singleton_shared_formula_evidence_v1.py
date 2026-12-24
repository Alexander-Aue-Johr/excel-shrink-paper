"""Bounded dependency proof for singleton shared formulas using local operands.

This establishes absence of defined-name/external consumers, not value equality.
Only cell operands, numbers and SUM of one local rectangular range are supported.
"""

import re

CELL = re.compile(r"[A-Z]{1,3}[1-9][0-9]{0,6}")
NUMBER = r"[0-9]+(?:\.[0-9]+)?"
OPERAND = re.compile(r"(?:SUM\(([A-Z]{1,3}[1-9][0-9]{0,6}):([A-Z]{1,3}[1-9][0-9]{0,6})\)|[A-Z]{1,3}[1-9][0-9]{0,6}|" + NUMBER + r")")
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def position(address):
    if CELL.fullmatch(address) is None:
        return None
    letters = address.rstrip("0123456789")
    column = 0
    for letter in letters:
        column = column * 26 + ord(letter) - ord("A") + 1
    row = int(address[len(letters):])
    if column > 16384 or row > 1048576:
        return None
    return column, row


def independent_local_expression(text):
    if not text or len(text) > 65536:
        return False
    offset = 1 if text[0] in "+-" else 0
    terms = 0
    while offset < len(text):
        match = OPERAND.match(text, offset)
        if match is None or terms >= 4096:
            return False
        token = match[0]
        if match[1] is not None:
            first, last = position(match[1]), position(match[2])
            if first is None or last is None or first[0] > last[0] or first[1] > last[1]:
                return False
        elif CELL.fullmatch(token) and position(token) is None:
            return False
        terms += 1
        offset = match.end()
        if offset == len(text):
            return True
        if text[offset] not in "+-*/":
            return False
        offset += 1
    return False


def singleton_shared_nodes(root):
    """Return only groups with one master, exact owner and no followers."""
    if root.tag != S + "worksheet":
        return set()
    parents = {child: parent for parent in root.iter() for child in parent}
    groups = {}
    for formula in root.iter(S + "f"):
        if formula.get("t") != "shared":
            continue
        identifier = formula.get("si", "")
        if not identifier.isascii() or not identifier.isdigit() or int(identifier) > 4294967295:
            raise ValueError("Invalid shared-group identifier")
        groups.setdefault(int(identifier), []).append(formula)
    if sum(map(len, groups.values())) > 4096:
        raise ValueError("Shared-group budget exceeded")
    accepted = set()
    for members in groups.values():
        if len(members) != 1:
            raise ValueError("Non-singleton shared group needs a separate proof")
        formula = members[0]
        cell = parents.get(formula)
        row = parents.get(cell)
        data = parents.get(row)
        if (set(formula.attrib) != {"t", "si", "ref"} or len(formula)
                or cell is None or cell.tag != S + "c"
                or row is None or row.tag != S + "row"
                or data is None or data.tag != S + "sheetData"
                or parents.get(data) is not root):
            raise ValueError("Unresolved shared-formula owner")
        address = cell.get("r", "")
        bounds = formula.get("ref", "").split(":")
        if bounds not in [[address], [address, address]]:
            raise ValueError("Shared singleton range differs from its owner")
        point = position(address)
        if point is None or row.get("r") != str(point[1]):
            raise ValueError("Shared singleton row/address mismatch")
        if sum(child.tag == S + "f" for child in cell) != 1:
            raise ValueError("Ambiguous formula owner")
        if sum(item.get("r") == address for item in root.iter(S + "c")) != 1:
            raise ValueError("Duplicate cell address")
        if not independent_local_expression(formula.text or ""):
            raise ValueError("Shared expression needs a further dependency proof")
        accepted.add(formula)
    return accepted
