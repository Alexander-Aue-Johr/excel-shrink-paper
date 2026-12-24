"""Check that retained captures and exclusion counters respect the declared view."""
from worksheet_view_package_evidence_v1 import require


def verify_capture_scope(report):
    view = report.get('observation_view')
    require(isinstance(view, dict) and view.get('version') == 2
            and view.get('capture_scope') == 'requested_worksheets', 'Grouped scope missing')
    targets = {target['name'] for target in view['worksheets']}
    require(targets, 'Empty grouped scope')
    captures = []
    for comparison in report['comparisons']:
        for kind in ('findings', 'charts'):
            for finding in comparison[kind]:
                require(finding['sheet'] in targets, 'Capture escaped the declared target set')
                captures.append(dict(kind=kind, sheet=finding['sheet'],
                                     pixels_compared=finding['pixels_compared'],
                                     pixels_differ=finding['pixels_differ']))
    exclusions = report.get('observation_scope_exclusions', {})
    require(isinstance(exclusions, dict) and set(exclusions) <= {'charts', 'worksheet_candidate_visits'},
            'Unexpected exclusion schema')

    def check_counts(counts):
        require(isinstance(counts, dict), 'Exclusion counter map missing')
        for name, count in counts.items():
            require(isinstance(name, str) and name and name not in targets,
                    'Excluded sheet is part of the target set')
            require(type(count) is int and count > 0, 'Invalid exclusion count')

    check_counts(exclusions.get('worksheet_candidate_visits', {}))
    charts = exclusions.get('charts', {})
    require(isinstance(charts, dict), 'Chart exclusion map missing')
    for lane, counts in charts.items():
        require(lane in ('O', 'OR', 'SD', 'SDR'), 'Unknown chart exclusion lane')
        check_counts(counts)
    return dict(targets=sorted(targets), captures=captures, exclusions=exclusions,
                scope='Excluded candidates are outside this observation, never measured equal.')
