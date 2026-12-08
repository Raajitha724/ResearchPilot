import assert from 'node:assert/strict';
import {
  filterPapersByPublicationDate,
  formatPublicationDate,
  formatToIST,
  sortPapersByPublicationDate,
} from './dateTime.js';

// 1. IST conversion tests
assert.equal(formatToIST('2026-12-08T04:00:00Z'), '08 Dec 2026, 09:30 AM IST');
assert.equal(formatToIST('2026-12-08T04:00:00+00:00'), '08 Dec 2026, 09:30 AM IST');
assert.equal(formatToIST('2026-12-05T05:00:00Z'), '05 Dec 2026, 10:30 AM IST');

// Legacy naive UTC timestamp (stored in SQLite without offset)
assert.equal(formatToIST('2026-12-08 04:00:00'), '08 Dec 2026, 09:30 AM IST');
assert.equal(formatToIST('2026-12-08T04:00:00'), '08 Dec 2026, 09:30 AM IST');

// Already IST-aware timestamp must NOT have +05:30 added again
assert.equal(formatToIST('2026-12-08T09:30:00+05:30'), '08 Dec 2026, 09:30 AM IST');

// Missing or invalid timestamps handled gracefully
assert.equal(formatToIST(null), 'Timestamp unavailable');
assert.equal(formatToIST(''), 'Timestamp unavailable');
assert.equal(formatToIST('not-a-date'), 'Timestamp unavailable');

// 2. Publication date formatting tests
assert.equal(formatPublicationDate('2025-11-15', 2025), '15 November 2025');
assert.equal(formatPublicationDate('2025-11-15T14:22:10Z', 2025), '15 November 2025');
assert.equal(formatPublicationDate('2024-06', 2024), 'June 2024');
assert.equal(formatPublicationDate(null, 2023), '2023');
assert.equal(formatPublicationDate('2023', 2023), '2023');
assert.equal(formatPublicationDate(null, null), 'Publication date unavailable');

// 3. Publication date sorting tests (combined arXiv + Semantic Scholar + year-only + missing)
const samplePapers = [
  { id: 1, title: 'Undated Paper', source: 'semantic_scholar', publication_date: null, publication_year: null },
  { id: 2, title: 'Oldest arXiv', source: 'arxiv', publication_date: '2023-01-20', publication_year: 2023 },
  { id: 3, title: 'Newest arXiv', source: 'arxiv', publication_date: '2025-11-15', publication_year: 2025 },
  { id: 4, title: 'Year Only S2', source: 'semantic_scholar', publication_date: null, publication_year: 2024 },
  { id: 5, title: 'Mid S2', source: 'semantic_scholar', publication_date: '2024-06-03', publication_year: 2024 },
];

const originalIds = samplePapers.map((p) => p.id);

const newest = sortPapersByPublicationDate(samplePapers, 'newest');
assert.deepEqual(
  newest.map((p) => p.title),
  ['Newest arXiv', 'Mid S2', 'Year Only S2', 'Oldest arXiv', 'Undated Paper']
);

const oldest = sortPapersByPublicationDate(samplePapers, 'oldest');
assert.deepEqual(
  oldest.map((p) => p.title),
  ['Oldest arXiv', 'Year Only S2', 'Mid S2', 'Newest arXiv', 'Undated Paper']
);

// Original array must not be mutated
assert.deepEqual(samplePapers.map((p) => p.id), originalIds);

// 4. Publication date filtering tests (All, 1y, 3y, 5y, Custom Range)
const refDate = new Date('2026-12-08T00:00:00Z');
const filterPool = [
  { id: 10, title: 'Recent 2026', publication_date: '2026-03-10', publication_year: 2026 },
  { id: 11, title: 'Late 2025', publication_date: '2025-11-15', publication_year: 2025 },
  { id: 12, title: 'Year Only 2024', publication_date: null, publication_year: 2024 },
  { id: 13, title: 'Old 2022', publication_date: '2022-05-01', publication_year: 2022 },
  { id: 14, title: 'Very Old 2019', publication_date: '2019-08-20', publication_year: 2019 },
  { id: 15, title: 'Unavailable Date', publication_date: null, publication_year: null },
];

// All Dates includes unavailable date
assert.deepEqual(
  filterPapersByPublicationDate(filterPool, { preset: 'all', referenceDate: refDate }).map((p) => p.id),
  [10, 11, 12, 13, 14, 15]
);

// Last 1 Year (cutoff 2025-12-08): only 2026-03-10 passes
assert.deepEqual(
  filterPapersByPublicationDate(filterPool, { preset: '1y', referenceDate: refDate }).map((p) => p.id),
  [10]
);

// Last 3 Years (cutoff 2023-12-08): 2026-03-10, 2025-11-15, and year-only 2024 pass; 2022 and unavailable excluded
assert.deepEqual(
  filterPapersByPublicationDate(filterPool, { preset: '3y', referenceDate: refDate }).map((p) => p.id),
  [10, 11, 12]
);

// Last 5 Years (cutoff 2021-12-08): includes 2022-05-01, excludes 2019 and unavailable
assert.deepEqual(
  filterPapersByPublicationDate(filterPool, { preset: '5y', referenceDate: refDate }).map((p) => p.id),
  [10, 11, 12, 13]
);

// Custom Date Range (2024-01-01 to 2025-12-31): includes Late 2025 & Year Only 2024; excludes 2026, 2022, 2019, unavailable
assert.deepEqual(
  filterPapersByPublicationDate(filterPool, {
    preset: 'custom',
    startDate: '2024-01-01',
    endDate: '2025-12-31',
    referenceDate: refDate,
  }).map((p) => p.id),
  [11, 12]
);

console.log('ALL FRONTEND DATETIME & SORTING TESTS PASSED!');
