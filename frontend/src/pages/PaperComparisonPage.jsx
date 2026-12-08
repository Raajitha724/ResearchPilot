import React, { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Calendar, Columns3, Loader2 } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { compareAPI, extractErrorMessage, literatureAPI } from '../services/api';
import {
  filterPapersByPublicationDate,
  formatPublicationDate,
  sortPapersByPublicationDate,
} from '../utils/dateTime';

const PARAMS = [
  ['research_objective', 'Research Objective'],
  ['problem_statement', 'Problem Statement'],
  ['methodology', 'Methodology'],
  ['dataset', 'Dataset'],
  ['algorithms', 'Algorithms'],
  ['key_findings', 'Key Findings'],
  ['results', 'Results'],
  ['limitations', 'Limitations'],
  ['future_scope', 'Future Scope'],
];

export default function PaperComparisonPage() {
  const { activeProjectId } = useActiveProject();
  const [papers, setPapers] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [dateFilter, setDateFilter] = useState('all');
  const [customStartDate, setCustomStartDate] = useState('');
  const [customEndDate, setCustomEndDate] = useState('');
  const [sortOrder, setSortOrder] = useState('newest');
  const [comparison, setComparison] = useState(null);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!activeProjectId) return;
    setComparison(null);
    setSelectedIds([]);
    literatureAPI
      .listByProject(activeProjectId, false, 'newest')
      .then((res) => setPapers(res.data || []))
      .catch((err) => setError(extractErrorMessage(err)));
  }, [activeProjectId]);

  const filteredAndSortedPapers = useMemo(() => {
    const filtered = filterPapersByPublicationDate(papers, {
      preset: dateFilter,
      startDate: customStartDate,
      endDate: customEndDate,
    });
    return sortPapersByPublicationDate(filtered, sortOrder);
  }, [papers, dateFilter, customStartDate, customEndDate, sortOrder]);

  const filteredIdsSet = useMemo(
    () => new Set(filteredAndSortedPapers.map((p) => p.id)),
    [filteredAndSortedPapers]
  );

  const visibleSelectedIds = useMemo(
    () => selectedIds.filter((id) => filteredIdsSet.has(id)),
    [selectedIds, filteredIdsSet]
  );

  const excludedSelectedPapers = useMemo(
    () => papers.filter((p) => selectedIds.includes(p.id) && !filteredIdsSet.has(p.id)),
    [papers, selectedIds, filteredIdsSet]
  );

  const toggleId = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 5 ? [...prev, id] : prev
    );
  };

  const handleCompare = async () => {
    if (!activeProjectId || visibleSelectedIds.length < 2) {
      setError('Please select between 2 and 5 visible papers within the active filter to compare.');
      return;
    }
    setError('');
    setComparing(true);
    try {
      const res = await compareAPI.compare({
        project_id: activeProjectId,
        paper_ids: visibleSelectedIds,
      });

      const paperById = new Map(papers.map((p) => [p.id, p]));
      const mergedPapers = (res.data?.papers || []).map((entry) => {
        const meta = entry.paper_id != null ? paperById.get(entry.paper_id) : null;
        return {
          ...entry,
          title: meta?.title || entry.title,
          authors: entry.authors?.length ? entry.authors : meta?.authors || [],
          publication_date: entry.publication_date ?? meta?.publication_date ?? null,
          publication_year: entry.publication_year ?? meta?.publication_year ?? null,
          source: entry.source || meta?.source || null,
        };
      });

      setComparison({
        ...res.data,
        papers: mergedPapers,
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setComparing(false);
    }
  };

  const customRangeInvalid =
    dateFilter === 'custom' &&
    customStartDate &&
    customEndDate &&
    customStartDate > customEndDate;

  const visibleComparisonPapers = useMemo(() => {
    if (!comparison?.papers) return [];
    const filtered = filterPapersByPublicationDate(comparison.papers, {
      preset: dateFilter,
      startDate: customStartDate,
      endDate: customEndDate,
    });
    return sortPapersByPublicationDate(filtered, sortOrder);
  }, [comparison, dateFilter, customStartDate, customEndDate, sortOrder]);

  const formatAuthors = (authors) => {
    if (!Array.isArray(authors) || authors.length === 0) return 'Authors not listed';
    return authors.slice(0, 6).join(', ') + (authors.length > 6 ? ' et al.' : '');
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Research Paper Comparison</h1>
          <p className="page-subtitle">
            Filter and sort papers by publication date, then select 2 to 5 papers to compare side
            by side.
          </p>
        </div>
        {activeProjectId && (
          <button
            type="button"
            className="btn btn-primary"
            disabled={comparing || visibleSelectedIds.length < 2}
            onClick={handleCompare}
          >
            {comparing ? <Loader2 size={16} className="spin" /> : <Columns3 size={16} />}
            {comparing
              ? 'Comparing Papers...'
              : `Compare Selected (${visibleSelectedIds.length})`}
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div className="row-between" style={{ marginBottom: 14, gap: 12 }}>
            <h2 style={{ fontSize: '1.08rem' }}>
              Select Papers to Compare ({filteredAndSortedPapers.length} shown of {papers.length})
            </h2>

            <div className="row-gap" style={{ fontSize: '0.86rem' }}>
              <label className="row-gap">
                <span style={{ fontWeight: 600 }}>Publication Date:</span>
                <select
                  className="form-select"
                  aria-label="Filter by Publication Date"
                  style={{ width: 'auto', minWidth: 165, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={dateFilter}
                  onChange={(e) => setDateFilter(e.target.value)}
                >
                  <option value="all">All Dates</option>
                  <option value="1y">Last 1 Year</option>
                  <option value="3y">Last 3 Years</option>
                  <option value="5y">Last 5 Years</option>
                  <option value="custom">Custom Date Range</option>
                </select>
              </label>

              <label className="row-gap">
                <span style={{ fontWeight: 600 }}>Sort by Publication Date:</span>
                <select
                  className="form-select"
                  aria-label="Sort by Publication Date"
                  style={{ width: 'auto', minWidth: 170, padding: '6px 10px', fontSize: '0.85rem' }}
                  value={sortOrder}
                  onChange={(e) => setSortOrder(e.target.value)}
                >
                  <option value="newest">Newest to Oldest</option>
                  <option value="oldest">Oldest to Newest</option>
                </select>
              </label>
            </div>
          </div>

          {dateFilter === 'custom' && (
            <div
              className="row-gap"
              style={{
                marginBottom: 14,
                padding: '10px 12px',
                borderRadius: 'var(--radius-sm)',
                background: 'var(--bg-subtle)',
                border: '1px solid var(--border)',
                fontSize: '0.85rem',
              }}
            >
              <label className="row-gap">
                <span style={{ fontWeight: 600 }}>From:</span>
                <input
                  type="date"
                  className="form-input"
                  aria-label="Custom start date"
                  style={{ width: 'auto', padding: '5px 8px', fontSize: '0.85rem' }}
                  value={customStartDate}
                  onChange={(e) => setCustomStartDate(e.target.value)}
                />
              </label>
              <label className="row-gap">
                <span style={{ fontWeight: 600 }}>To:</span>
                <input
                  type="date"
                  className="form-input"
                  aria-label="Custom end date"
                  style={{ width: 'auto', padding: '5px 8px', fontSize: '0.85rem' }}
                  value={customEndDate}
                  onChange={(e) => setCustomEndDate(e.target.value)}
                />
              </label>
              {(customStartDate || customEndDate) && (
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() => {
                    setCustomStartDate('');
                    setCustomEndDate('');
                  }}
                >
                  Clear Range
                </button>
              )}
            </div>
          )}

          {customRangeInvalid && (
            <div className="alert alert-warning" style={{ marginBottom: 14 }}>
              Start date is after end date. Adjust the custom date range to view matching papers.
            </div>
          )}

          {excludedSelectedPapers.length > 0 && (
            <div className="alert alert-warning" style={{ marginBottom: 14 }}>
              <div className="row-gap" style={{ alignItems: 'flex-start' }}>
                <AlertTriangle size={17} style={{ flexShrink: 0, marginTop: 2 }} />
                <div>
                  <strong>
                    {excludedSelectedPapers.length} selected paper(s) excluded by the active date
                    filter (selection preserved):
                  </strong>
                  <ul style={{ paddingLeft: 18, marginTop: 4, fontSize: '0.84rem' }}>
                    {excludedSelectedPapers.map((p) => (
                      <li key={p.id}>
                        {p.title} (Published:{' '}
                        {formatPublicationDate(p.publication_date, p.publication_year)})
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
              <div className="row-gap" style={{ flexShrink: 0 }}>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => setDateFilter('all')}
                >
                  Show All Dates
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() =>
                    setSelectedIds((prev) => prev.filter((id) => filteredIdsSet.has(id)))
                  }
                >
                  Remove Excluded
                </button>
              </div>
            </div>
          )}

          {papers.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              No papers in this project yet. Discover papers or upload PDFs first.
            </p>
          ) : filteredAndSortedPapers.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              No papers match the selected publication date filter.
            </p>
          ) : (
            <div className="grid-2" style={{ gap: 10 }}>
              {filteredAndSortedPapers.map((p) => {
                const checked = selectedIds.includes(p.id);
                const pubLabel = formatPublicationDate(p.publication_date, p.publication_year);
                return (
                  <label
                    key={p.id}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: 10,
                      padding: 12,
                      borderRadius: 'var(--radius-sm)',
                      border: checked ? '1px solid var(--primary)' : '1px solid var(--border)',
                      background: checked ? 'var(--primary-soft)' : 'var(--bg)',
                      cursor: 'pointer',
                    }}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleId(p.id)}
                      style={{ marginTop: 4 }}
                    />
                    <div style={{ minWidth: 0 }}>
                      <div className="row-gap" style={{ marginBottom: 3 }}>
                        <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>{p.title}</span>
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: 3 }}>
                        {formatAuthors(p.authors)}
                      </div>
                      <div
                        className="row-gap"
                        style={{ fontSize: '0.78rem', color: 'var(--text-light)', gap: 6 }}
                      >
                        <Calendar size={12} color="var(--primary)" />
                        <span>Published: {pubLabel}</span>
                        <span>• {p.source === 'semantic_scholar' ? 'Semantic Scholar' : p.source === 'uploaded' ? 'Uploaded PDF' : 'arXiv'}</span>
                      </div>
                    </div>
                  </label>
                );
              })}
            </div>
          )}
        </div>
      )}

      {comparison && (
        <div className="stack-md">
          {comparison.synthesis && (
            <div className="alert alert-info">
              <div>
                <strong>Comparative Synthesis:</strong> {comparison.synthesis}
              </div>
            </div>
          )}

          {visibleComparisonPapers.length === 0 ? (
            <div className="card" style={{ textAlign: 'center', padding: 32 }}>
              <p style={{ color: 'var(--text-muted)' }}>
                The compared papers fall outside the active publication date filter. Switch to{' '}
                <strong>All Dates</strong> to view them again.
              </p>
            </div>
          ) : (
            <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
              <div className="table-wrap" style={{ border: 'none' }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th style={{ minWidth: 165 }}>Parameter</th>
                      {visibleComparisonPapers.map((p, idx) => (
                        <th key={p.paper_id ?? idx} style={{ minWidth: 240 }}>
                          <div style={{ marginBottom: 4 }}>{p.title}</div>
                          <div style={{ fontSize: '0.76rem', fontWeight: 500, color: 'var(--text-muted)' }}>
                            Published: {formatPublicationDate(p.publication_date, p.publication_year)}
                          </div>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td style={{ fontWeight: 600 }}>Authors</td>
                      {visibleComparisonPapers.map((p, idx) => (
                        <td key={p.paper_id ?? idx}>{formatAuthors(p.authors)}</td>
                      ))}
                    </tr>
                    <tr>
                      <td style={{ fontWeight: 600 }}>Publication Date</td>
                      {visibleComparisonPapers.map((p, idx) => (
                        <td key={p.paper_id ?? idx}>
                          {formatPublicationDate(p.publication_date, p.publication_year)}
                        </td>
                      ))}
                    </tr>
                    {PARAMS.map(([key, label]) => (
                      <tr key={key}>
                        <td style={{ fontWeight: 600 }}>{label}</td>
                        {visibleComparisonPapers.map((p, idx) => (
                          <td key={p.paper_id ?? idx}>{p[key] || 'Not specified in source'}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
