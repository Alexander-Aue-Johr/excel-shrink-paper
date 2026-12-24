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
let unrenderedFindingRecords = 0;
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
        // A report can retain dependency-excluded chart records without images.
        // Preserve those actual records while rejecting invented retained captures.
        assert.deepEqual(loaded.captures.map(capture => capture.finding), findings);
        for (const capture of loaded.captures) {
          assert.equal(capture.original, null);
          assert.equal(capture.candidate, null);
          assert.notEqual(capture.finding.pixels_compared, true);
          unrenderedFindingRecords++;
        }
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
          note: 'Synthetic wrong-report explanation', secondary_categories: ['formula_suspected'],
        }}},
        observations: [observation],
      };
      assert.notEqual(observation.report_sha256, 'f'.repeat(64));
      const evidence = {differences: 1, captures: 1, selectedVariantIds: [observation.variant]};
      const rejected = model.reviewAppearance(fakeReviewBook, sheet, evidence);
      assert.equal(rejected.category, 'review_required');
      assert.equal(rejected.reviewLabel, 'Visual review required');
      assert.equal(rejected.note, '');
      assert.deepEqual(rejected.secondaryIndicators, []);
      fakeReviewBook.review.sheets[name].source_report_sha256 = observation.report_sha256;
      assert.equal(model.reviewAppearance(fakeReviewBook, sheet, evidence).reviewLabel, 'Researcher reviewed');
      reviewCounterexamples++;
    }
  }
}
assert.equal(observations, 28131);
assert.equal(explicit, 1043);
assert.equal(targets, 5084);
assert.equal(reviews.filter(status => status === 'researcher_reviewed').length, 0);
assert.equal(reviews.length, 487);
const overlay = JSON.parse(await (await import('node:fs/promises')).readFile(
  'C:/deltasieve-work/post-icde2027/atlas069-C5first64-review-overlay-20261214-2848/proof.json', 'utf8'));
const finalOverlay = JSON.parse(await (await import('node:fs/promises')).readFile(
  'G:/deltasieve-work/post-icde2027/atlas069-C5final51-review-overlay-20261214-2922/proof.json', 'utf8'));
overlay.changes.push(...finalOverlay.changes);
const c6Overlay = JSON.parse(await (await import('node:fs/promises')).readFile(
  'R:/deltasieve-work/post-icde2027/atlas069-C6all128-review-overlay-20261214-2988/proof.json', 'utf8'));
overlay.changes.push(...c6Overlay.changes);
let actualAggregateUnreviewedSourcesRetained = 0;
let actualNewSourceLabels = 0;
let actualMixedSourceLabels = 0;
let actualExplanationNotes = 0;
for (const change of overlay.changes) {
  const book = catalog.books.find(value => value.observations.some(
    observation => observation.report_sha256 === change.new.source_report_sha256));
  assert.ok(book);
  const sheet = book.sheets.find(value => value.name === change.sheet);
  assert.ok(sheet);
  const observation = book.observations.find(value => value.report_sha256 === change.new.source_report_sha256);
  const aggregate = model.reviewAppearance(book, sheet, {
    differences: 1, captures: 1, selectedVariantIds: [observation.variant],
  });
  const appearance = model.reviewForComparison(book, sheet, {
    variants: ['original', observation.variant], sourceReportSha256s: [change.new.source_report_sha256],
  });
  if (aggregate.category === 'review_required') {
    assert.equal(aggregate.note, '');
    actualAggregateUnreviewedSourcesRetained++;
  } else {
    assert.equal(aggregate.category, change.new.category);
    assert.equal(aggregate.note, change.new.note);
  }
  assert.equal(appearance.category, change.new.category);
  assert.equal(appearance.reviewLabel, 'Visual review required');
  assert.deepEqual(book.review.sheets[change.sheet].supporting_findings, change.new.supporting_findings);
  assert.equal(appearance.note, change.new.note);
  assert.ok(appearance.note);
  assert.deepEqual(appearance.secondaryIndicators.map(indicator => indicator.category), change.new.secondary_categories);
  if (appearance.secondaryIndicators.length) actualMixedSourceLabels++;
  actualExplanationNotes++;
  actualNewSourceLabels++;
}
assert.equal(actualNewSourceLabels, 48);
assert.equal(actualMixedSourceLabels, 2);
assert.equal(actualExplanationNotes, 48);

let actualDefaultExplanationControls = 0;
for (const book of catalog.books) {
  const candidate = book.reduction?.candidate_sha256;
  if (!candidate) continue;
  const observation = book.observations.find(value => !value.observation_view
    && value.report_sha256 && Object.keys(value.sheets || {}).length);
  if (!observation) continue;
  const name = Object.keys(observation.sheets)[0];
  const sheet = book.sheets.find(value => value.name === name);
  if (!sheet) continue;
  assert.notEqual(observation.report_sha256, 'f'.repeat(64));
  const annotation = {category: 'empty_clip_suspected', review_status: 'visual_review_required',
    source_report_sha256: 'f'.repeat(64), note: 'Synthetic source-bound default explanation',
    secondary_categories: ['formula_suspected']};
  const controlBook = {...book, observations: [observation],
    review: {candidate_sha256: candidate, sheets: {[name]: annotation}}};
  const evidence = {differences: 1, captures: 1, selectedVariantIds: [observation.variant]};
  const appearance = () => model.reviewAppearance(controlBook, sheet, evidence);
  assert.equal(appearance().note, '');
  assert.deepEqual(appearance().secondaryIndicators, []);
  actualDefaultExplanationControls++;
  annotation.source_report_sha256 = observation.report_sha256;
  assert.equal(appearance().note, annotation.note);
  assert.equal(appearance().secondaryIndicators[0].category, 'formula_suspected');
  actualDefaultExplanationControls++;
  controlBook.observations.push({...observation, variant: 'synthetic-other', report_sha256: 'f'.repeat(64)});
  evidence.selectedVariantIds = [observation.variant, 'synthetic-other'];
  assert.equal(appearance().note, '');
  assert.deepEqual(appearance().secondaryIndicators, []);
  actualDefaultExplanationControls++;
  evidence.selectedVariantIds = [observation.variant];
  evidence.differences = 0;
  assert.equal(appearance().note, '');
  assert.deepEqual(appearance().secondaryIndicators, []);
  actualDefaultExplanationControls++;
  break;
}
assert.equal(actualDefaultExplanationControls, 4);

const decodedAudit = JSON.parse(await (await import('node:fs/promises')).readFile(
  'J:/deltasieve-work/post-icde2027/paper-aligned/atlas069-C6all128-http-image-audit-20261214-3035.json', 'utf8'));
const previousImage = globalThis.Image;
let actualCaptureFrameSourceBindings = 0;
globalThis.Image = class {
  set src(value) {
    const relative = decodeURIComponent(new URL(value).href.slice(model.atlasRoot.href.length));
    const dimensions = decodedAudit.decoded_images[relative];
    assert.ok(dimensions, `Missing independent HTTP/PIL image audit: ${relative}`);
    this.naturalWidth = dimensions.width;
    this.naturalHeight = dimensions.height;
    queueMicrotask(() => this.onload());
  }
};
try {
  for (const change of c6Overlay.changes) {
    const source = change.new.source_report_sha256;
    const book = catalog.books.find(book => book.observations.some(observation => observation.report_sha256 === source));
    const sheet = book.sheets.find(sheet => sheet.name === change.sheet);
    const observation = book.observations.find(observation => observation.report_sha256 === source);
    const detail = await model.loadSheet({...book, observations: [observation]}, sheet, new Set([observation.variant]));
    for (const finding of detail.changes) {
      assert.equal(finding.sourceReportSha256, source);
      const context = await model.comparisonContext(detail, finding, {});
      assert.deepEqual(context.sourceReportSha256s, [source]);
      const appearance = model.reviewForComparison(book, sheet, context);
      assert.equal(appearance.category, change.new.category);
      assert.equal(appearance.note, change.new.note);
      assert.equal(appearance.reviewLabel, 'Visual review required');
      actualCaptureFrameSourceBindings++;
    }
  }
} finally {
  globalThis.Image = previousImage;
}
assert.equal(actualCaptureFrameSourceBindings, 9);
assert.equal(actualAggregateUnreviewedSourcesRetained, 2);

const proof = {
  at: Date.now() / 1000, books: catalog.books.length, observations, explicit,
  targets, emptyTargets, capturedTargets, unrenderedFindingRecords, reviewCounterexamples, httpRequests: requests,
  actualResearcherReviewedAnnotations: 0, actualCaptureFrameSourceBindings, actualAggregateUnreviewedSourcesRetained,
  imageLifecycleMockedFromIndependentHttpPilDimensions: true,
  actualReviewAnnotations: reviews.length, actualNewSourceLabels, actualMixedSourceLabels, actualExplanationNotes, actualDefaultExplanationControls, memoryUsage: process.memoryUsage(),
  browser_click_verified: false,
  source_sha256: createHash('sha256').update(await (await import('node:fs/promises')).readFile(new URL(import.meta.url))).digest('hex'),
  scope: 'Actual shipped model over real HTTP for full catalogue and all1043 explicit detail contexts. No-image target loading preserves exact dependency-excluded findings and context, with no fabricated image or measured equality. Synthetic review counterexamples stay in memory and do not write actual reviews. Captured images separately HTTP/PIL audited. Nine real C6 source-to-frame bindings checked using a mocked Image lifecycle with independently decoded dimensions, not browser Image/WebGL/click execution. Overview retains two other differing sources as unreviewed.',
};
await writeFile('J:/deltasieve-work/post-icde2027/paper-aligned/atlas069-C6all128-client-http-20261214-3036.json', JSON.stringify(proof, null, 2));
console.log(JSON.stringify(proof));
