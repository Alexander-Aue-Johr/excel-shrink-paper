"""Check literal cached-value structure without evaluating or changing its text."""

import xml.etree.ElementTree as ET

VALUE_TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def independent_literal_cache_value(node):
    if not isinstance(node, ET.Element) or node.tag != VALUE_TAG or len(node):
        return False
    if set(node.attrib) - {XML_SPACE}:
        return False
    if XML_SPACE in node.attrib and node.attrib[XML_SPACE] not in {"preserve", "default"}:
        return False
    return True
