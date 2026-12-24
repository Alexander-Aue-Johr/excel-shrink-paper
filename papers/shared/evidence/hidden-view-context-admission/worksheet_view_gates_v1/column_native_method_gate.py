"""Pure workflow and retained-band receipt checks for column-aware comparisons."""
import re
from .paired_native_method_gate import matches_paired_native_method

METHOD = 'wrap_only_column_change_with_input_and_metadata_band_captures_and_equal_native_heights'


def rectangle(address):
    match = re.fullmatch(r'([A-Z]{1,3})([1-9][0-9]*)(?::([A-Z]{1,3})([1-9][0-9]*))?', address)
    if not match:
        return None
    a, first, z, last = match.groups()
    def column(label):
        value = 0
        for letter in label:
            value = value * 26 + ord(letter) - ord('A') + 1
        return value
    left, right = column(a), column(z or a)
    top, bottom = int(first), int(last or first)
    return (top,bottom,left,right) if 1 <= left <= right <= 16384 and 1 <= top <= bottom <= 1048576 else None


def rows_covered(first, last, intervals):
    cursor = first
    for a,z in sorted(intervals):
        if a > cursor:
            return False
        if z >= cursor:
            cursor = z + 1
        if cursor > last:
            return True
    return cursor > last


def matches_column_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    if not matches_paired_native_method(record,receipt,report,binary_sha256=binary_sha256,capture_policy=capture_policy):
        return False
    pairs = report.get('column_override_checks')
    if not isinstance(pairs,list):
        return False
    for pair in pairs:
        comparisons = [c for c in report.get('comparisons',[]) if c.get('left') == pair.get('left') and c.get('right') == pair.get('right')]
        if len(comparisons) != 1 or not isinstance(pair.get('checks'),list):
            return False
        for proof in pair['checks']:
            if not valid_column_proof(proof,pair,comparisons[0],report):
                return False
    return True


def valid_column_proof(proof,pair,comparison,report):
    through = proof.get('through_row')
    column = proof.get('column')
    if type(through) is not int or not 1 <= through <= 1048576 or type(column) is not int or not 1 <= column <= 16384:
        return False
    if proof.get('method') != METHOD or proof.get('dense_side') not in ['left','right']:
        return False
    if type(proof.get('empty_cells_reconciled')) is not int or proof['empty_cells_reconciled'] < 0:
        return False
    index = proof.get('native_height_check_index')
    heights = report.get('height_checks',[])
    if type(index) is not int or not 0 <= index < len(heights):
        return False
    check = heights[index]
    if check.get('sheet') != proof.get('sheet') or check.get('left') != pair.get('left') or check.get('right') != pair.get('right'):
        return False
    checked = check.get('checked_spans')
    if not isinstance(checked,list) or any(not isinstance(span,list) or len(span)!=2 or any(type(n) is not int for n in span) or not 1<=span[0]<=span[1]<=1048576 for span in checked):
        return False
    if check.get('complete') is not True or check.get('differences') != [] or not any(a==1 and z>=through for a,z in checked):
        return False
    counts = proof.get('metadata_application_areas')
    spans = proof.get('retained_row_spans')
    uncertain = proof.get('inherited_alignment_rows')
    if not isinstance(counts,list) or len(counts)!=2 or any(type(n) is not int or n<0 for n in counts):
        return False
    if not isinstance(spans,list) or not isinstance(uncertain,list):
        return False
    previous = -1
    for span in spans:
        if not isinstance(span,list) or len(span)!=2 or any(type(n) is not int for n in span):
            return False
        a,z = span
        if not 1<=a<=z<=through or a<=previous:
            return False
        previous = z
    if not spans and (any(counts) or uncertain):
        return False
    if any(type(row) is not int or not 1<=row<=through or not rows_covered(row,row,spans) for row in uncertain):
        return False
    coverage = [c for c in report.get('content_coverage',[]) if c.get('sheet')==proof['sheet']]
    if len(coverage)!=1:
        return False
    bounds = coverage[0].get('content_envelope_with_one_cell_margin',{})
    if not all(type(bounds.get(key)) is int for key in ['top','bottom','left','right']):
        return False
    if bounds['top']<1 or bounds['bottom']!=through or not bounds['left']<=column<=bounds['right']:
        return False
    captured=[]
    for finding in comparison.get('findings',[]):
        if finding.get('sheet')!=proof['sheet']:
            continue
        area = rectangle(finding.get('cell',''))
        if area is None:
            return False
        if area[2]<=bounds['left'] and area[3]>=bounds['right']:
            if finding.get('pixels_compared') is not True or finding.get('left_rendering')!='captured' or finding.get('right_rendering')!='captured' or not finding.get('left_png') or not finding.get('right_png'):
                return False
            captured.append(area[:2])
    return all(rows_covered(max(bounds['top'],a-1),min(through,z+1),captured) for a,z in spans)
