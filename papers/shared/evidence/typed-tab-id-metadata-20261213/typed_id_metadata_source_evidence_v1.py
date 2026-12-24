"""Independently check the two ID-independent extension vocabularies, without I/O to targets."""
import hashlib
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
CHART = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
URLS = 'http://schemas.microsoft.com/office/spreadsheetml/2021/extlinks2021'
LEADER = 'http://schemas.microsoft.com/office/drawing/2012/chart'
EXTENSION = '{CE6537A1-D6FC-4f65-9D91-7224C49458BB}'

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def require(condition, message):
    if condition is not True:
        raise ValueError(message)

def verify_typed_metadata(path, expected_sha256):
    require(digest(path) == expected_sha256, 'Source identity differs')
    counts = dict(url_containers=0, url_entries=0, leader_line_switches=0)
    inspected_bytes = 0
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) <= 4096 and len(names) == len(set(names)), 'Ambiguous package inventory')
        for part in names:
            if not part.endswith(('.xml', '.rels', '.vml')):
                continue
            payload = archive.read(part)
            inspected_bytes += len(payload)
            require(len(payload) <= 128 * 1024**2 and inspected_bytes <= 128 * 1024**2, 'XML budget exceeded')
            require(b'<!DOCTYPE' not in payload and b'<!ENTITY' not in payload, 'DTD not permitted')
            root = ET.fromstring(payload)
            parents = {child: parent for parent in root.iter() for child in parent}
            for node in root.iter():
                require(not any(key.startswith(('{'+URLS+'}', '{'+LEADER+'}')) for key in node.attrib),
                        'Extension vocabulary used as an attribute')
                if node.tag.startswith('{'+URLS+'}'):
                    require(re.fullmatch(r'xl/externalLinks/externalLink[0-9]+\.xml', part) is not None,
                            'External URL metadata has a different owner part')
                    container = node if node.tag == '{'+URLS+'}alternateUrls' else parents.get(node)
                    require(container is not None and container.tag == '{'+URLS+'}alternateUrls', 'Unknown URL element')
                    book = parents.get(container)
                    require(root.tag == '{'+MAIN+'}externalLink' and book is not None
                            and book.tag == '{'+MAIN+'}externalBook' and parents.get(book) is root,
                            'External URL context differs')
                    require(set(container.attrib) <= {'driveId', 'itemId'}, 'Unknown URL container attribute')
                    require(not (container.text or '').strip(), 'Unexpected URL container text')
                    order = []
                    for entry in container:
                        require(entry.tag in {'{'+URLS+'}absoluteUrl', '{'+URLS+'}relativeUrl'}, 'Unknown URL child')
                        order.append(0 if entry.tag.endswith('}absoluteUrl') else 1)
                        require(set(entry.attrib) == {'{'+REL+'}id'} and bool(entry.attrib['{'+REL+'}id'].strip())
                                and len(entry) == 0 and not (entry.text or '').strip() and not (entry.tail or '').strip(),
                                'Malformed URL relationship entry')
                    require(order == sorted(set(order)), 'Repeated or out-of-order URL entry')
                    # These identifiers bind external-resource relationships, not our workbook tab IDs.
                    rel_part = part.rsplit('/',1)[0]+'/_rels/'+part.rsplit('/',1)[1]+'.rels'
                    relations = ET.fromstring(archive.read(rel_part))
                    require(relations.tag == '{'+PACKAGE_REL+'}Relationships', 'Unknown relationship catalogue')
                    for entry in container:
                        matches = [r for r in relations if r.get('Id') == entry.attrib['{'+REL+'}id']]
                        require(len(matches) == 1 and matches[0].get('Type') == REL+'/externalLinkPath'
                                and matches[0].get('TargetMode') == 'External' and bool(matches[0].get('Target')),
                                'URL does not bind an external workbook path')
                    counts['url_containers' if node is container else 'url_entries'] += 1
                elif node.tag.startswith('{'+LEADER+'}'):
                    require(re.fullmatch(r'xl/charts/chart[0-9]+\.xml', part) is not None
                            and root.tag == '{'+CHART+'}chartSpace', 'Leader-line switch has a different owner part')
                    require(node.tag == '{'+LEADER+'}showLeaderLines' and set(node.attrib) == {'val'}
                            and node.get('val') in {'0','1','false','true'} and len(node) == 0
                            and not (node.text or '').strip(), 'Unknown chart extension or nonboolean value')
                    extension = parents.get(node)
                    extensions = parents.get(extension)
                    labels = parents.get(extensions)
                    require(extension is not None and extension.tag == '{'+CHART+'}ext'
                            and extension.attrib == {'uri':EXTENSION}
                            and extensions is not None and extensions.tag == '{'+CHART+'}extLst'
                            and labels is not None and labels.tag in {'{'+CHART+'}dLbls','{'+CHART+'}dLbl'},
                            'Leader-line extension context differs')
                    counts['leader_line_switches'] += 1
    require(digest(path) == expected_sha256, 'Source changed during inspection')
    require(counts['url_containers'] > 0, 'No qualified extension metadata witnessed')
    return dict(source=str(path), source_sha256=expected_sha256, inspected_xml_bytes=inspected_bytes,
                counts=counts, external_targets_opened=False)
