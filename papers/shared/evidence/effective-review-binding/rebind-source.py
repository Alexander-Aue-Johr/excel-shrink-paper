"""Rebind only hash-matched suspicions; no researcher review is inferred."""
import hashlib, json, shutil, time
from pathlib import Path
b = Path('J:\\deltasieve-work\\post-icde2027\\paper-aligned')
old = Path('G:\\deltasieve-atlas\\post-icde2027\\atlas-v2-current-20261202-021')
root = Path('G:\\deltasieve-atlas\\post-icde2027\\atlas-v2-current-20261202-022')

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
current = json.loads((root / 'source-provenance.json').read_text())['observations']
previous = json.loads((old / 'source-provenance.json').read_text())['observations']
reductions = json.loads((root / 'atlas-reductions.json').read_text())
run = json.loads((root / 'run.json').read_text())
result = {'schema': 1, 'run_id': run['run_id'], 'workbooks': {}}
bindings = []
held = []

def bind(observation, sheet, annotation, evidence):
    assert digest(observation['source_report']) == observation['report_sha256']
    effective = observation['effective_candidate_sha256']
    original = observation['original_sha256']
    assert reductions[original]['candidate_sha256'] == effective
    if observation['candidate_sha256'] != effective:
        assert observation['evidence_reuse'] == 'identical_zip_part_payloads'
        assert observation['producer_reuse_certificate_sha256']
    rel = Path('review-evidence') / evidence.name
    target = root / rel
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        assert digest(target) == digest(evidence)
    else:
        shutil.copyfile(evidence, target)
    annotation = dict(annotation, review_status='visual_review_required', researcher_reviewed=False, evidence=rel.as_posix(), evidence_sha256=digest(target), observed_candidate_sha256=observation['candidate_sha256'], source_report_sha256=observation['report_sha256'], producer_reuse_certificate_sha256=observation['producer_reuse_certificate_sha256'])
    book = result['workbooks'].setdefault(original, {'candidate_sha256': effective, 'sheets': {}})
    assert book['candidate_sha256'] == effective
    book['sheets'][sheet] = annotation
    bindings.append({'original_sha256': original, 'observed_candidate_sha256': observation['candidate_sha256'], 'effective_candidate_sha256': effective, 'report_sha256': observation['report_sha256'], 'pair_id': observation['pair_id'], 'sheet': sheet, 'evidence_sha256': digest(target), 'category': annotation['category']})
old_reviews = json.loads((old / 'atlas-reviews.json').read_text())
for identity, book in old_reviews['workbooks'].items():
    candidates = [o for o in previous if o['original_sha256'] == identity and o['effective_candidate_sha256'] == book['candidate_sha256']]
    for sheet, annotation in book['sheets'].items():
        matches = [o for o in current if any((o['original_sha256'] == p['original_sha256'] and o['candidate_sha256'] == p['candidate_sha256'] and (o['report_sha256'] == p['report_sha256']) for p in candidates))]
        if len(matches) != 1:
            held.append({'original_sha256': identity, 'sheet': sheet, 'reason': 'No unique exact old observation in current snapshot'})
            continue
        evidence = old / annotation['evidence']
        assert digest(evidence) == annotation['evidence_sha256']
        bind(matches[0], sheet, annotation, evidence)
for case, sheet, category, evidence_name, note in [(7449, 'source', 'rendering_suspected', 'case7449-placeholder-native-control-proof-20261201.json', 'Identical placeholder pixel states reproduced by an unchanged-original control. Exclusive cause remains unproven; visual review required.'), (7810, 'Rig Expenses', 'formula_suspected', 'case7810-filename-footer-investigation-20261201.json', 'Filename footer difference and CELL filename dependency support environment/formula suspicion; exclusive pixel cause remains unproven. Visual review required.')]:
    matches = [o for o in current if 'case-' + str(case).zfill(6) in o['source_report']]
    assert len(matches) == 1
    observation = matches[0]
    evidence = b / evidence_name
    proof = json.loads(evidence.read_text())
    receipt = Path(observation['source_report']).parent.parent / 'receipt.json'
    if case == 7449:
        control = next((c for c in proof['observations'] if c['case'] == case))
        assert digest(receipt) == control['receipt_sha256']
    else:
        assert digest(receipt) == proof['receipt_sha256']
        assert observation['report_sha256'] == proof['report_sha256']
        assert observation['original_sha256'] == proof['original_sha256'] and observation['candidate_sha256'] == proof['candidate_sha256']
    bind(observation, sheet, {'category': category, 'assessment_method': 'input_bound_automated_control_and_assistant_inspection', 'note': note}, evidence)
worksheet_evidence = b / 'v61-batch2-four-worksheet-finding-investigations-20261201.json'
worksheet_proof = json.loads(worksheet_evidence.read_text())
new_categories = {'case-009014': ('regression', 'Controlled XML restoration and actual v66 producer output remove the row-176 visibility regression. This snapshot still displays the old observed candidate. Corrected corpus outputs are being prepared separately; no researcher review is asserted.'), 'case-009841': ('formula_suspected', 'CELL filename and environment-dependent changed values support a filename-footer explanation. Exclusive pixel cause is not yet proven; visual review required.'), 'case-009856': ('empty_clip_suspected', 'Shared pixels are identical but the unequal exterior includes 704 yellow pixels. Empty-column width changes are a candidate explanation, not a harmless-white-margin proof. Visual review required.'), 'case-009857': ('empty_clip_suspected', 'Shared pixels are identical but the unequal exterior includes 704 yellow pixels. Empty-column width changes are a candidate explanation, not a harmless-white-margin proof. Visual review required.')}
for finding in worksheet_proof['observations']:
    case = finding['case']
    category, note = new_categories[case]
    matches = [observation for observation in current if observation['original_sha256'] == finding['original_sha256'] and observation['candidate_sha256'] == finding['candidate_sha256'] and (observation['report_sha256'] == finding['report_sha256'])]
    if len(matches) != 1:
        held.append({'case': case, 'reason': 'No unique exact investigated observation in this snapshot'})
        continue
    observation = matches[0]
    assert digest(finding['report']) == finding['report_sha256']
    bind(observation, finding['sheet'], {'category': category, 'assessment_method': 'input_bound_automated_measurement_and_assistant_investigation', 'note': note}, worksheet_evidence)
    if case == 'case-009014':
        causal = b / 'default-row-visibility-v66-native-qualification-proof-20261201.json'
        assert digest(causal) == '79040ec48b54274bd33e4e97e949a729f80821cb7dc62be86e57d1c754fc04e5'
        destination = root / 'review-evidence' / causal.name
        shutil.copyfile(causal, destination)
        annotation = result['workbooks'][finding['original_sha256']]['sheets'][finding['sheet']]
        annotation['causal_control_evidence'] = 'review-evidence/' + causal.name
        annotation['causal_control_evidence_sha256'] = digest(causal)
for evidence_name, sheet, category, note in [('case10824-time-formula-pixel-investigation-20261202.json', 'Sheet1', 'formula_suspected', 'Native saved-value diagnostics locate a NOW() change at A2; RGB differences occupy a9x12rectangle. Formula suspicion only; exclusive visual cause unproven, visual review required.'), ('case10622-pixel-investigation-20261202.json', 'MDP', 'rendering_suspected', 'Both captures inspected; changed pixels lie inside the lower chart. Chart/drawing/media payloads match and native saved values are unchanged. Dependent formatting and exclusive rendering cause remain unproven; visual review required.')]:
    evidence = b / evidence_name
    proof = json.loads(evidence.read_text())
    matches = [observation for observation in current if observation['report_sha256'] == proof['report_sha256'] and Path(observation['source_report']) == Path(proof['report'])]
    if len(matches) != 1:
        held.append({'evidence': evidence_name, 'sheet': sheet, 'reason': 'No unique exact investigated observation in this snapshot'})
        continue
    observation = matches[0]
    if 'source_versions' in proof:
        assert observation['original_sha256'] == proof['source_versions']['original']['source_sha256']
        assert observation['candidate_sha256'] == proof['source_versions']['sheetshrink']['source_sha256']
    else:
        assert observation['original_sha256'] == proof['source_package_check']['original_sha256']
        assert observation['candidate_sha256'] == proof['source_package_check']['candidate_sha256']
    bind(observation, sheet, {'category': category, 'assessment_method': 'input_bound_automated_measurement_and_assistant_investigation', 'note': note}, evidence)
# Preserve suspicions as review-required annotations, bound to the exact observation.
solar_evidence = b / 'solar-chart-text-findings-15558-15561-20261202.json'
solar_proof = json.loads(solar_evidence.read_text())
for investigated in solar_proof['observations']:
    matches = [observation for observation in current
               if observation['report_sha256'] == investigated['report_sha256']
               and Path(observation['source_report']) == Path(investigated['report'])]
    if len(matches) != 1:
        held.append({'case': investigated['case'], 'reason': 'Solar investigation has no unique exact observation in this snapshot'})
        continue
    observation = matches[0]
    assert observation['original_sha256'] == investigated['original_sha256']
    assert observation['candidate_sha256'] == investigated['candidate_sha256']
    assert digest(Path(investigated['receipt'])) == investigated['receipt_sha256']
    for context in investigated['contexts']:
        bind(observation, context['sheet'], {
            'category': 'rendering_suspected',
            'assessment_method': 'input_bound_automated_measurement_and_assistant_investigation',
            'note': 'Small achromatic chart-text pixel differences with equal image geometry. Chart, drawing, theme and styles package payloads match. Exclusive rendering cause remains unproven; visual review required. No image or finding suppressed.'
        }, solar_evidence)

# Import new measured suspicions only from a matching raw report and input pair.
for additions_name in ['atlas-next-review-additions-148-20261202.json', 'atlas-next-review-additions-154-20261202.json']:
    additions = json.loads((b / additions_name).read_text(encoding='utf-8'))
    for item in additions['items']:
        evidence = Path(item['evidence'])
        assert digest(evidence) == item['evidence_sha256']
        matches = [observation for observation in current
                   if observation['original_sha256'] == item['original_sha256']
                   and observation['candidate_sha256'] == item['candidate_sha256']
                   and observation['report_sha256'] == item['report_sha256']]
        if len(matches) != 1:
            held.append({'evidence': evidence.name, 'reason': 'No unique exact investigated observation in this snapshot'})
            continue
        for sheet in item['sheets']:
            bind(matches[0], sheet, {'category': item['category'], 'assessment_method': 'input_bound_automated_measurement_and_assistant_investigation', 'note': item['note']}, evidence)

target = root / 'atlas-reviews.json'
assert not target.exists()
target.write_text(json.dumps(result, indent=2), encoding='utf-8')
proof = {'created': time.time(), 'run_id': run['run_id'], 'bindings': bindings, 'held': held, 'annotations_sha256': digest(target), 'pending_derived_refresh': True, 'scope': 'Local annotations only. All entries remain Visual review required; no raw finding or image suppressed.'}
(b / 'atlas022-review-rebinding-20261201.json').write_text(json.dumps(proof, indent=2))
print(json.dumps(proof, indent=2))
