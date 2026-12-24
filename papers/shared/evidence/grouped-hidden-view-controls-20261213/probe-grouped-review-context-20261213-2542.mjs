import { pathToFileURL } from 'node:url';
const model = await import(pathToFileURL('J:/deltasieve-work/post-icde2027/grouped-atlas-preview-20261213-2514/atlas-assets/model.js'));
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
console.log(JSON.stringify({syntheticCounterexample: true,
  oldAnnotationSource: 'b'.repeat(64),
  newObservationSource: 'c'.repeat(64),
  appearance: model.reviewAppearance(book,sheet,{differences:1,captures:1}),
  scope: 'Synthetic client-model counterexample, not an actual researcher label or new workbook regression.'}));
