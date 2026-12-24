"""Recognize bounded rectangular arrays of primitive literals without evaluation."""

import re

NUMBER = r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?"
PRIMITIVE = re.compile(
    r'(?:"(?:[^"]|"")*"|#(?:N/A|REF!|VALUE!|DIV/0!|NAME\?|NUM!|NULL!)'
    r'|TRUE|FALSE|' + NUMBER + r')',
    re.DOTALL,
)


def independent_constant_array(expression):
    if not isinstance(expression, str) or not 3 <= len(expression) <= 65536:
        return False
    if not expression.startswith("{") or not expression.endswith("}"):
        return False

    rows = [[]]
    quoted = False
    start = position = 1
    end = len(expression) - 1
    while position < end:
        symbol = expression[position]
        if symbol == '"':
            if quoted and position + 1 < end and expression[position + 1] == '"':
                position += 2
                continue
            quoted = not quoted
        elif not quoted and symbol in ",;":
            rows[-1].append(expression[start:position].strip(" \t\r\n"))
            if len(rows[-1]) > 1024:
                return False
            if symbol == ";":
                rows.append([])
                if len(rows) > 1024:
                    return False
            start = position + 1
        position += 1

    if quoted:
        return False
    rows[-1].append(expression[start:end].strip(" \t\r\n"))
    width = len(rows[0])
    if not 1 <= width <= 1024 or len(rows) * width > 4096:
        return False
    return all(
        len(row) == width and all(PRIMITIVE.fullmatch(token) for token in row)
        for row in rows
    )
