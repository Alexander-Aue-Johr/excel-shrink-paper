import fs from 'node:fs/promises';
import zlib from 'node:zlib';
import assert from 'node:assert/strict';
import {sheetEvidence, reviewAppearance} from 'file:///C:/Users/Johr/.codex/worktrees/datagov-validation-watch/excel-shrink-rust/excel-shrink-cli/office-capture/sheet-atlas/model.js';

const root = 'G:/deltasieve-work/atlas-v2-minimum50-20261224-085';
const work = 'G:/deltasieve-work/post-icde2027';
const catalog = JSON.parse(zlib.gunzipSync(await fs.readFile(root + '/atlas-data/catalog.json.gz')));
const inventory = JSON.parse(await fs.readFile(work + '/open-review-inventory-20261224.json', 'utf8'));
const books = new Map(catalog.books.map(book => [book.id, book]));
const counts = {};
const rows = [];
for (const row of inventory.rows) {
  const book = books.get(row.bookId);
  assert(book);
  const observations = book.observations.filter(observation => observation.variant === row.variantId);
  const summaries = observations.map(observation => observation.sheets?.[row.sheet]).filter(Boolean);
  const evidence = sheetEvidence(summaries, book, [row.variantId]);
  const appearance = reviewAppearance(book, {name: row.sheet}, evidence);
  const key = row.variant + '/' + appearance.reviewLabel;
  counts[key] = (counts[key] || 0) + row.count;
  rows.push({...row, category: appearance.category, reviewLabel: appearance.reviewLabel});
}
console.log(counts);
console.log(rows.filter(row => row.variant === 'SheetShrink' && row.reviewLabel === 'Visual review required'));
assert.equal(counts['SheetShrink/Researcher reviewed'], 179);
assert.equal(counts['SheetShrink/Controlled revalidation'], 6);
assert.equal(counts['SheetShrink/Visual review required'], 1);
assert.equal(counts['Check Performance/Visual review required'], 22953);
assert.equal(Object.keys(counts).length, 4);
const result = {schema: 1, totalRecordedContexts: inventory.totalContexts, counts,
  rows: rows.filter(row => row.reviewLabel === 'Visual review required'),
  controlledRows: rows.filter(row => row.reviewLabel === 'Controlled revalidation'),
  reviewedRows: rows.filter(row => row.reviewLabel === 'Researcher reviewed')};
await fs.writeFile(work + '/atlas-followup-projection-8573.json', JSON.stringify(result, null, 2));
console.log(counts);
