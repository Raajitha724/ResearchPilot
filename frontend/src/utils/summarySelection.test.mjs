import assert from 'node:assert/strict';
import {
  findSummaryForSelection,
  getSelectionKey,
  mergeSummaryIntoList,
} from './summarySelection.js';

const summaries = [
  { id: 101, paper_id: 1, document_id: null, title: 'Shared Title Paper', research_objective: 'Paper 1 obj' },
  { id: 102, paper_id: 2, document_id: null, title: 'Shared Title Paper', research_objective: 'Paper 2 obj' },
  { id: 103, paper_id: 10, document_id: 5, title: 'Shared Title Paper', research_objective: 'PDF 5 obj' },
  { id: 104, paper_id: 11, document_id: 6, title: 'PDF B', research_objective: 'PDF 6 obj' },
];

// 1 & 2. Uploaded PDF A vs Uploaded PDF B
const pdfA = findSummaryForSelection('document', '5', summaries);
assert.equal(pdfA.id, 103);
assert.equal(pdfA.research_objective, 'PDF 5 obj');

const pdfB = findSummaryForSelection('document', '6', summaries);
assert.equal(pdfB.id, 104);
assert.equal(pdfB.research_objective, 'PDF 6 obj');

// 3 & 4. Discovered Paper A vs Discovered Paper B (even with identical titles!)
const paperA = findSummaryForSelection('paper', '1', summaries);
assert.equal(paperA.id, 101);
assert.equal(paperA.research_objective, 'Paper 1 obj');

const paperB = findSummaryForSelection('paper', '2', summaries);
assert.equal(paperB.id, 102);
assert.equal(paperB.research_objective, 'Paper 2 obj');

// 5. Switching between Uploaded PDFs and Discovered Papers resolves strictly by document_id vs paper_id
assert.equal(findSummaryForSelection('document', '1', summaries), null);
assert.equal(findSummaryForSelection('paper', '5', summaries), null);

// 6. No selection returns null
assert.equal(findSummaryForSelection('paper', '', summaries), null);
assert.equal(findSummaryForSelection('document', null, summaries), null);

// 7. Paper without summary returns null
assert.equal(findSummaryForSelection('paper', '999', summaries), null);

// 8. Selection keys separate types and prevent race-condition bleed
assert.notEqual(getSelectionKey('paper', '5'), getSelectionKey('document', '5'));

// Merging a completed async summary keeps it associated without duplicating IDs
const updated = mergeSummaryIntoList(summaries, {
  id: 105,
  paper_id: 3,
  document_id: null,
  title: 'Paper 3',
  research_objective: 'Paper 3 obj',
});
assert.equal(updated.length, 5);
assert.equal(findSummaryForSelection('paper', '3', updated).id, 105);
// Active selection still on paper 2 still only gets paper 2's summary
assert.equal(findSummaryForSelection('paper', '2', updated).id, 102);

console.log('ALL SUMMARY SELECTION TESTS PASSED!');
