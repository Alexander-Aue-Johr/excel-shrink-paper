import assert from 'node:assert/strict';
import { writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const root = 'J:/deltasieve-work/post-icde2027/grouped-atlas-preview-20261213-2514/';
const model = await import(pathToFileURL(root + 'atlas-assets/model.js'));
const originalFetch = globalThis.fetch;
let requests = 0;
globalThis.fetch = async (input, options) => {
  const url = new URL(input);
  assert.ok(url.href.startsWith(model.atlasRoot.href));
  const relative = url.href.slice(model.atlasRoot.href.length);
  requests++;
  return originalFetch(new URL(relative, 'http://127.0.0.1:24971/'), options);
};
const catalog = await model.readCatalog();
assert.equal(catalog.books.length, 4);
assert.equal(catalog.variants.length, 1);
let targets = 0;
let emptyTargets = 0;
let capturedTargets = 0;
for (const book of catalog.books) {
  assert.equal(book.observations.length, 1);
  const observation = book.observations[0];
  const detail = await model.loadDetail(observation);
  const view = detail.report.observation_view;
  assert.deepEqual(observation.observation_view, view);
  assert.equal(view.version, 2);
  assert.ok(model.observationContextLabel(view).startsWith('Explicit grouped worksheet view:'));
  for (const target of view.worksheets) {
    targets++;
    const sheet = book.sheets.find(item => item.name === target.name);
    assert.ok(sheet);
    const findings = detail.report.comparisons.filter(model.candidatePair)
      .flatMap(pair => [...(pair.findings || []), ...(pair.charts || [])])
      .filter(finding => finding.sheet === target.name);
    if (findings.length) {
      capturedTargets++;
      continue;
    }
    const loaded = await model.loadSheet(book, sheet, new Set([observation.variant]));
    assert.equal(loaded.captures.length, 0);
    assert.equal(loaded.changes.length, 0);
    assert.equal(loaded.previewImage, undefined);
    assert.deepEqual(loaded.observationContexts[0].view, view);
    emptyTargets++;
  }
  const capture = {range: 'A1', state: 'OR -> SDR', original: 'same.webp',
    finding: {left_geometry: {}}, signature: 'same', observationContext: view};
  assert.notEqual(model.contextKey(capture),
    model.contextKey({...capture, observationContext: null}));
  const otherView = {...view, request_sha256: 'f'.repeat(64)};
  assert.notEqual(model.contextKey(capture),
    model.contextKey({...capture, observationContext: otherView}));
}
assert.equal(targets, 9);
assert.equal(emptyTargets, 6);
assert.equal(capturedTargets, 3);
const result = {at: Date.now() / 1000, books: catalog.books.length, targets,
  emptyTargets, capturedTargets, httpRequests: requests,
  browser_click_verified: false,
  scope: 'Real HTTP catalog/detail transport through shipped model; six zero-capture sheets preserve grouped context. Three captured sheets separately HTTP/PIL decoded, not simulated browser Image objects.'};
await writeFile('J:/deltasieve-work/post-icde2027/paper-aligned/grouped-atlas-client-http-20261213-2524.json', JSON.stringify(result, null, 2));
console.log(JSON.stringify(result));
