"""Independent closure of complete bounded one-dimensional shared groups.

No expression is evaluated or rewritten. This establishes that these formulas
cannot consume renamed defined names; native rebuild and capture remain needed.
"""

from collections import Counter
import re

from singleton_shared_formula_evidence_v1 import position, S
from error_local_formula_evidence_v1 import independent_error_local_expression as independent_local_expression


def linear_shared_nodes(root):
    if root.tag != S + "worksheet":
        return set()
    parents = {child: parent for parent in root.iter() for child in parent}
    cell_counts = Counter(cell.get("r") for cell in root.iter(S + "c"))
    groups = {}
    for formula in root.iter(S + "f"):
        if formula.get("t") != "shared":
            continue
        identifier = formula.get("si", "")
        if (not identifier.isascii() or not identifier.isdigit()
                or len(identifier) > 10 or int(identifier) > 4294967295):
            raise ValueError("Invalid shared-group identifier")
        groups.setdefault(int(identifier), []).append(formula)
    if sum(map(len, groups.values())) > 4096:
        raise ValueError("Shared-group budget exceeded")
    accepted = set()
    for members in groups.values():
        masters = [node for node in members if node.text]
        if len(masters) != 1:
            raise ValueError("Shared group requires exactly one master")
        master = masters[0]
        if set(master.attrib) != {"t", "si", "ref"}:
            raise ValueError("Unknown master attributes")
        if not independent_local_expression(master.text):
            raise ValueError("Master expression needs another dependency proof")
        endpoints = master.get("ref", "").split(":")
        if len(endpoints) == 1:
            endpoints *= 2
        if len(endpoints) != 2:
            raise ValueError("Malformed shared range")
        first, last = map(position, endpoints)
        if (first is None or last is None or first[0] > last[0]
                or first[1] > last[1]
                or (first[0] != last[0] and first[1] != last[1])):
            raise ValueError("Unqualified shared range")
        expected = (last[0] - first[0] + 1) * (last[1] - first[1] + 1)
        if expected < len(members) or expected > 4096:
            raise ValueError("Incomplete shared group")
        seen = set()
        for formula in members:
            if len(formula):
                raise ValueError("Nested shared formula")
            if formula is not master and (set(formula.attrib) != {"t", "si"} or formula.text):
                raise ValueError("Unknown follower attributes or expression")
            cell = parents.get(formula)
            row = parents.get(cell)
            data = parents.get(row)
            if (cell is None or cell.tag != S + "c"
                    or row is None or row.tag != S + "row"
                    or data is None or data.tag != S + "sheetData"
                    or parents.get(data) is not root):
                raise ValueError("Unresolved shared-formula owner")
            address = cell.get("r", "")
            point = position(address)
            if (point is None or row.get("r") != str(point[1])
                    or cell_counts[address] != 1
                    or sum(child.tag == S + "f" for child in cell) != 1
                    or point in seen
                    or not first[0] <= point[0] <= last[0]
                    or not first[1] <= point[1] <= last[1]):
                raise ValueError("Ambiguous or out-of-range shared owner")
            if formula is master and point != first:
                raise ValueError("Master does not own first range position")
            seen.add(point)
            accepted.add(formula)
        # Missing members are not implicit formulas. Qualify only coordinates
        # that are absent or have one structurally empty ordinary cell.
        for cell in root.iter(S + "c"):
            point = position(cell.get("r", ""))
            if point is None or point in seen:
                continue
            if not (first[0] <= point[0] <= last[0] and first[1] <= point[1] <= last[1]):
                continue
            row = parents.get(cell)
            data = parents.get(row)
            if (cell_counts[cell.get("r")] != 1 or len(cell)
                    or row is None or row.tag != S + "row"
                    or row.get("r") != str(point[1])
                    or data is None or data.tag != S + "sheetData"
                    or parents.get(data) is not root
                    or (cell.text or "")
                    or not set(cell.attrib) <= {"r", "s"}
                    or ("s" in cell.attrib and (re.fullmatch(r"[0-9]{1,10}", cell.get("s")) is None or int(cell.get("s")) > 4294967295))):
                raise ValueError("Shared-group gap is not an unambiguous empty cell")
    return accepted
