"""Accept both bound receipt encodings without inventing phase timing evidence."""
from .grouped_chart_native_method_gate import finite_number, matches_grouped_chart_native_method as matches_phase_receipt


def matches_grouped_chart_native_method(record, receipt, report, *, binary_sha256, capture_policy):
    native = receipt.get('native', {})
    if not isinstance(native, dict):
        return False
    if 'started' in native or 'finished' in native:
        # A partial or malformed phase interval must not fall back to another bound.
        return matches_phase_receipt(record,receipt,report,
            binary_sha256=binary_sha256,capture_policy=capture_policy)
    started, finished = receipt.get('started'), receipt.get('finished')
    if not finite_number(started) or not finite_number(finished) or started <= 0 or finished < started:
        return False
    # Regular controllers record the enclosing attempt interval, whereas private
    # control jobs record the native phase interval. Either conservatively bounds
    # the Excel process birth. This temporary validation view is never persisted
    # or exposed as measured native-phase timing.
    bounded_view = dict(receipt,native=dict(native,started=started,finished=finished))
    return matches_phase_receipt(record,bounded_view,report,
        binary_sha256=binary_sha256,capture_policy=capture_policy)
