import assert from 'node:assert/strict';
import {writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

const root = 'V:/deltasieve-work/atlas-v2-current-20261213-069/';
const model = await import(pathToFileURL(root + 'atlas-assets/model.js'));
const originalFetch = globalThis.fetch;
let requests = 0;
globalThis.fetch = async (input, options) => {
  const url = new URL(input);
  assert.ok(url.href.startsWith(model.atlasRoot.href));
  requests++;
  return originalFetch(new URL(url.href.slice(model.atlasRoot.href.length),
    'http://127.0.0.1:24972/'), options);
};
const catalog = await model.readCatalog();
assert.equal(catalog.books.length, 40600);
assert.equal(catalog.variants.length, 1);
const reviews = [];
let observations = 0;
let explicit = 0;
let targets = 0;
let emptyTargets = 0;
let capturedTargets = 0;
let reviewCounterexamples = 0;
for (const book of catalog.books) {
  observations += book.observations.length;
  for (const annotation of Object.values(book.review?.sheets || {})) {
    reviews.push(annotation.review_status);
  }
  for (const observation of book.observations) {
    assert.match(observation.report_sha256, /^[a-f0-9]{64}$/);
    if (!observation.observation_view) continue;
    explicit++;
    const detail = await model.loadDetail(observation);
    const view = detail.report.observation_view;
    assert.deepEqual(observation.observation_view, view);
    assert.ok(!model.observationContextLabel(view).startsWith('Unrecognized'));
    const names = view.version === 1 ? [view.worksheet] : view.worksheets.map(t => t.name);
    for (const name of names) {
      targets++;
      const sheet = book.sheets.find(value => value.name === name);
      assert.ok(sheet);
      const findings = detail.report.comparisons.filter(model.candidatePair)
        .flatMap(pair => [...(pair.findings || []), ...(pair.charts || [])])
        .filter(finding => finding.sheet === name);
      if (findings.some(finding => finding.left_png || finding.left_image)) {
        capturedTargets++;
      } else {
        const scopedBook = {...book, observations: [observation]};
        const loaded = await model.loadSheet(scopedBook, sheet, new Set([observation.variant]));
        assert.equal(loaded.captures.length, 0);
        assert.equal(loaded.previewImage, undefined);
        assert.deepEqual(loaded.observationContexts[0].view, view);
        emptyTargets++;
      }
      const candidate = view.default.source_sha256;
      const fakeReviewBook = {
        ...book, reduction: {...book.reduction, candidate_sha256: candidate},
        review: {candidate_sha256: candidate, sheets: {[name]: {
          review_status: 'researcher_reviewed', category: 'rendering',
          source_report_sha256: 'f'.repeat(64),
        }}},
        observations: [observation],
      };
      assert.notEqual(observation.report_sha256, 'f'.repeat(64));
      const evidence = {differences: 1, captures: 1, selectedVariantIds: [observation.variant]};
      const rejected = model.reviewAppearance(fakeReviewBook, sheet, evidence);
      assert.equal(rejected.category, 'review_required');
      assert.equal(rejected.reviewLabel, 'Visual review required');
      fakeReviewBook.review.sheets[name].source_report_sha256 = observation.report_sha256;
      assert.equal(model.reviewAppearance(fakeReviewBook, sheet, evidence).reviewLabel, 'Researcher reviewed');
      reviewCounterexamples++;
    }
  }
}
assert.equal(observations, 27369);
assert.equal(explicit, 281);
assert.equal(targets, 371);
assert.equal(reviews.filter(status => status === 'researcher_reviewed').length, 0);
const proof = {
  at: Date.now() / 1000, books: catalog.books.length, observations, explicit,
  targets, emptyTargets, capturedTargets, reviewCounterexamples, httpRequests: requests,
  actualResearcherReviewedAnnotations: 0,
  actualReviewAnnotations: reviews.length, memoryUsage: process.memoryUsage(),
  browser_click_verified: false,
  source_sha256: createHash('sha256').update(await (await import('node:fs/promises')).readFile(new URL(import.meta.url))).digest('hex'),
  scope: 'Actual shipped model over real HTTP for full catalogue and all281 explicit detail contexts. Observation-only zero-capture loading preserves context without fabricated equality. Synthetic review counterexamples stay in memory and do not write actual reviews. Captured images separately HTTP/PIL audited; no browser Image/WebGL/click claim.',
};
await writeFile('J:/deltasieve-work/post-icde2027/paper-aligned/atlas069-client-http-20261213-2572.json', JSON.stringify(proof, null, 2));
console.log(JSON.stringify(proof));
