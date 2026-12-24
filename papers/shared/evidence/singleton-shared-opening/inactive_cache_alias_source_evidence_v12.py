"""Independent, bounded source checks for the inactive-cache alias rule.

This inspects dependencies, not rendered equality. A caller must separately bind
native receipts, preparation footprints, runtime assets and the full workflow.
"""

import hashlib
import importlib.util
import io
from pathlib import Path
import re
import urllib.parse
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

from foreign_name_literal_evidence_v2 import independent_foreign_name, endpoint
from constant_array_literal_evidence_v1 import independent_constant_array
from cache_literal_formula_source_evidence_v2 import inspect_literal_formula_composition

BASE = Path(__file__).parent
S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
P = "http://schemas.openxmlformats.org/package/2006/relationships"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
X14 = "http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"
ALIASES = {"print_area", "print_titles", "_filterdatabase"}
ENCODED_CHARACTER = re.compile(r"_x([0-9a-f]{4})_", re.IGNORECASE)
LOCAL_REFERENCE = re.compile(
    r"(?:'(?P<quoted>(?:[^']|'')+)'|(?P<plain>[^'!\[\],\r\n]+))!"
    r"(?P<area>#REF!|\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}"
    r"(?::\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6})?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|"
    r"\$?[1-9][0-9]{0,6}:\$?[1-9][0-9]{0,6})(?P<separator>,|$)"
)
OPAQUE_BINDINGS = (
    "connections.xml", "vbaproject", "/querytables/", "/macrosheets/",
    "/dialogsheets/", "/embeddings/", "customxml/", "/activex/",
    "/ctrlprops/", "customui/", "/webextensions/",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def has_alias_token(text):
    decoded = ENCODED_CHARACTER.sub(lambda match: chr(int(match[1], 16)), text)
    return any(alias in value.lower() for alias in ALIASES for value in (text, decoded))


def inspect_local_reference(expression, sheets, required_scope=None):
    if expression == "#REF!":
        return True
    offset = 0
    while offset < len(expression):
        match = LOCAL_REFERENCE.match(expression, offset)
        if match is None:
            return False
        sheet = (match["quoted"].replace("''", "'")
                 if match["quoted"] is not None else match["plain"])
        matches = [index for index, name in enumerate(sheets) if name.casefold() == sheet.casefold()]
        if len(matches) != 1 or (required_scope is not None and matches[0] != required_scope):
            return False
        if match["area"] != "#REF!":
            values = match["area"].replace("$", "").split(":")
            coordinates = []
            for value in values:
                if value.isascii() and value.isalpha():
                    coordinates.append(endpoint(value + "1")[0])
                elif value.isascii() and value.isdigit():
                    require(1 <= int(value) <= 1048576, "Row range exceeds worksheet bounds")
                    coordinates.append(int(value))
                else:
                    coordinates.append(endpoint(value))
            if len(coordinates) == 2:
                require(coordinates[0] <= coordinates[1], "Reversed local range")
        offset = match.end()
        if offset == len(expression) and match["separator"]:
            return False
    return offset > 0


def inspect_name_expression(expression, sheets, foreign_sheets):
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:\*[0-9]+(?:\.[0-9]+)?)*", expression):
        return "numeric_literal_product"
    if re.fullmatch(r'"(?:[^"]|"")*"', expression):
        return "string_literal"
    if independent_constant_array(expression):
        require(not has_alias_token(expression), "Alias-like array text remains outside the closed domain")
        return "primitive_array_literal"
    if inspect_local_reference(expression, sheets):
        return "local_literal_reference"
    independent_foreign_name(expression, foreign_sheets)
    return "foreign_literal_or_error"


def root_namespace_bindings(payload):
    bindings = {}
    for event, value in ET.iterparse(io.BytesIO(payload), events=("start-ns", "start")):
        if event == "start":
            break
        bindings[value[0]] = value[1]
    return bindings


def static_binary(entry, payload, defaults, overrides):
    content_type = overrides.get(entry.filename.casefold(), defaults.get(entry.filename.rsplit(".", 1)[-1].casefold()))
    if entry.filename.startswith("xl/media/"):
        return content_type in {
            "image/png", "image/jpeg", "image/gif", "image/bmp", "image/tiff",
            "image/x-wmf", "image/x-emf",
        }
    if (entry.filename.startswith("xl/printerSettings/")
            and content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.printerSettings"
            and 72 <= len(payload) <= 8 * 1024 * 1024):
        size = int.from_bytes(payload[68:70], "little")
        extra = int.from_bytes(payload[70:72], "little")
        return size >= 72 and size + extra == len(payload)
    return False


def static_part_title_nodes(tree, part):
    properties = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    variant = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
    if part != "docProps/app.xml" or tree.tag != "{" + properties + "}Properties":
        return set()
    titles = tree.findall("{" + properties + "}TitlesOfParts")
    if len(titles) != 1 or titles[0].attrib or len(titles[0]) != 1:
        return set()
    vector = titles[0][0]
    if (vector.tag != "{" + variant + "}vector" or set(vector.attrib) != {"size", "baseType"}
            or vector.attrib["baseType"] != "lpstr"):
        return set()
    size = vector.attrib["size"]
    if not size.isascii() or not size.isdigit() or int(size) != len(vector):
        return set()
    for node in vector:
        if node.tag != "{" + variant + "}lpstr" or node.attrib or len(node):
            return set()
    return set(vector)


def literal_cache_target(target):
    if not 5 < len(target) <= 32768 or any(unicodedata.category(c) == "Cc" for c in target):
        return False
    if target.lower().startswith("file:"):
        return True
    if target.lower().startswith(("http://", "https://")):
        if any(c in target for c in "?#\\") or any(c.isspace() for c in target):
            return False
        if re.search(r"%(?![0-9A-Fa-f]{2})", target):
            return False
        try:
            parsed = urllib.parse.urlsplit(target)
            port = parsed.port
            decoded = urllib.parse.unquote(target, errors="strict")
        except (ValueError, UnicodeDecodeError):
            return False
        authority = target.split("://", 1)[1].split("/", 1)[0]
        if not parsed.hostname or parsed.username is not None or "@" in authority or "%" in authority:
            return False
        return not any(unicodedata.category(c) == "Cc" for c in decoded)
    if (not target.startswith("/") or target.startswith("//")
            or any(c in target for c in "?#\\:")
            or re.search(r"%(?![0-9A-Fa-f]{2})", target)):
        return False
    try:
        decoded = urllib.parse.unquote(target, errors="strict")
    except UnicodeDecodeError:
        return False
    return not decoded.startswith("//") and not any(unicodedata.category(c) == "Cc" for c in decoded)


def independent_navigation_target(target):
    """Recognize inert navigation syntax without resolving an address or path."""
    if re.fullmatch(r"mailto:[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+",
                    target, flags=re.IGNORECASE | re.ASCII):
        return True
    if ".." not in target and re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9_. -]|%20)*\.xlsx", target,
            flags=re.IGNORECASE | re.ASCII):
        return True
    parsed = urllib.parse.urlsplit(target)
    if parsed.scheme.lower() in {"http", "https"}:
        return True
    return (parsed.scheme.lower() == "file" and target.lower().startswith("file:")
            and "?" not in target and "#" not in target)


def inspect(path, identity):
    formula_composition = inspect_literal_formula_composition(path, identity)
    spec = importlib.util.spec_from_file_location(
        "independent_cache_owner", BASE / "external_cache_literal_ownership_v2.py")
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    caches = owner.inspect(path, identity)
    require(caches, "No owned external cache")
    cache_parts = {part for cache in caches for part in (cache["part"], cache["relationships_part"])}
    name_counts = {}
    renamed_aliases = []
    navigation_relationships = 0
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) <= 4096 and len({name.casefold() for name in names}) == len(names),
                "Ambiguous or excessive package members")
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        sheets = [node.attrib["name"] for node in workbook.find("{" + S + "}sheets")]
        require(len({name.casefold() for name in sheets}) == len(sheets), "Ambiguous worksheet labels")
        foreign_sheets = []
        for cache in caches:
            payload = archive.read(cache["part"])
            tree = ET.fromstring(payload)
            if "{" + MC + "}Ignorable" in tree.attrib:
                require(root_namespace_bindings(payload).get("x14") == X14, "Unknown ignorable namespace")
            foreign_sheets.append([node.attrib["val"] for node in tree.findall(
                "{" + S + "}externalBook/{" + S + "}sheetNames/{" + S + "}sheetName")])
            relationship = ET.fromstring(archive.read(cache["relationships_part"]))[0]
            target = relationship.attrib["Target"]
            require(literal_cache_target(target), "Unclosed cached-link URI")
        types = ET.fromstring(archive.read("[Content_Types].xml"))
        defaults, overrides = {}, {}
        for node in types:
            if node.tag == "{" + CT + "}Default":
                key, table = node.attrib["Extension"].casefold(), defaults
            elif node.tag == "{" + CT + "}Override":
                key, table = node.attrib["PartName"].lstrip("/").casefold(), overrides
            else:
                raise ValueError("Unknown content-type record")
            require(key not in table, "Duplicate content type")
            table[key] = node.attrib["ContentType"]
        for entry in archive.infolist():
            name = entry.filename
            require(not name.startswith("/") and "\\" not in name and ".." not in name.split("/"),
                    "Unsafe package path")
            if name in cache_parts or name.endswith("/"):
                continue
            require(not any(token in name.lower() for token in OPAQUE_BINDINGS), "Opaque dependency")
            payload = archive.read(entry)
            if not name.endswith((".xml", ".rels")):
                require(static_binary(entry, payload, defaults, overrides), "Unsupported binary dependency")
                continue
            tree = ET.fromstring(payload)
            static_titles = static_part_title_nodes(tree, name)
            for node in tree.iter():
                if node in static_titles:
                    continue
                if node.tag == "{" + S + "}definedName":
                    require(not len(node), "Nested defined-name content")
                    expression = node.text or ""
                    kind = inspect_name_expression(expression, sheets, foreign_sheets)
                    name_counts[kind] = name_counts.get(kind, 0) + 1
                    label = node.attrib.get("name", "")
                    if label.lower() in ALIASES:
                        if "localSheetId" not in node.attrib:
                            require(set(node.attrib) == {"name"} and expression == "#REF!",
                                    "Global alias is not a plain reference error")
                            scope = None
                        else:
                            allowed_attributes = {"name", "localSheetId"}
                            if label == "_FilterDatabase" and node.attrib.get("hidden") == "1":
                                allowed_attributes.add("hidden")
                            require(set(node.attrib) == allowed_attributes, "Unsupported alias attributes")
                            scope = int(node.attrib["localSheetId"])
                            require(str(scope) == node.attrib["localSheetId"] and 0 <= scope < len(sheets), "Bad alias scope")
                            require(inspect_local_reference(expression, sheets, scope), "Alias is not scope-local")
                        require((label.lower(), scope) not in renamed_aliases, "Duplicate scoped alias")
                        renamed_aliases.append((label.lower(), scope))
                    # Name declarations have been checked as closed expressions, not consumers.
                    continue
                for value in [node.text or "", node.tail or "", *node.attrib.values()]:
                    require(not has_alias_token(value), "Alias consumer or encoded token")
                if node.tag == "{" + P + "}Relationship" and node.attrib.get("TargetMode") == "External":
                    target = node.attrib.get("Target", "")
                    require(node.attrib.get("Type") == R + "/hyperlink", "Active external dependency")
                    require(independent_navigation_target(target), "Unknown or ambiguous navigation syntax")
                    navigation_relationships += 1
    require(digest(path) == identity, "Source changed while inspecting")
    return {
        "source_sha256": identity, "formula_composition": formula_composition,
        "cache_parts": caches, "defined_name_kinds": name_counts,
        "renamed_aliases": renamed_aliases, "navigation_relationships": navigation_relationships,
    }
