"""Keep functional control oracles distinct from unresolved corpus findings."""


def control_outcome(case, different_regions):
    if type(different_regions) is not int or different_regions < 0:
        raise ValueError("Invalid native finding count")
    if "expect_difference" not in case:
        raise ValueError("Control expectation must be explicit")
    expected = case["expect_difference"]
    if expected is not None and type(expected) is not bool:
        raise ValueError("Unknown functional oracle")
    if expected is True and different_regions == 0:
        raise ValueError("Injected positive control was not detected")
    if expected is False and different_regions != 0:
        raise ValueError("Exact-identity negative control reported a difference")
    return dict(
        oracle="unassigned_corpus_case" if expected is None else "expected_positive" if expected else "exact_identity_negative",
        different_regions=different_regions,
        visual_review_required=expected is None and different_regions > 0,
        finding_label="Visual review required" if expected is None and different_regions > 0 else None,
        researcher_reviewed=False,
        findings_cleared=False,
    )
