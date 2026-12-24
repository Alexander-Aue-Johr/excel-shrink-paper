import { pathToFileURL } from 'node:url';
const model = await import(pathToFileURL('I:/deltasieve-work/post-icde2027/grouped-atlas-ui-source-20261213-2544/model.js'));
const candidate = 'a'.repeat(64);
const sheet = {name: 'Target'};
const book = {
  reduction: {candidate_sha256: candidate},
  review: {candidate_sha256: candidate, sheets: {
    Target: {review_status: 'researcher_reviewed', category: 'rendering', source_report_sha256: 'b'.repeat(64)}
  }},
  observations: [{variant: 'SheetShrink', observation_view: {
    version: 2, policy: 'explicit-hidden-worksheet-group-view-v2',
    worksheets: [{name:'Target', stored_visibility:'hidden', index:2}]
  }, report_sha256: 'c'.repeat(64)}]
};
const actual = model.reviewAppearance(book,sheet,{differences:1,captures:1});
if (actual.category !== 'review_required' || actual.reviewLabel !== 'Visual review required') throw new Error('Review context regression');
console.log(JSON.stringify({syntheticCounterexample: true, fixed: true,
  oldAnnotationSource: 'b'.repeat(64),
  newObservationSource: 'c'.repeat(64),
  appearance: model.reviewAppearance(book,sheet,{differences:1,captures:1}),
  scope: 'Synthetic client-model counterexample, not an actual researcher label or new workbook regression.'}));
