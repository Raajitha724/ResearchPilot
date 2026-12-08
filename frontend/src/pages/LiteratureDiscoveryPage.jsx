import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BookOpen,
  Bookmark,
  Calendar,
  ExternalLink,
  FileSearch,
  Loader2,
  Search,
} from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, literatureAPI, summarizationAPI } from '../services/api';
import {
  formatPublicationDate,
  sortPapersByPublicationDate,
} from '../utils/dateTime';

const SORT_STORAGE_KEY = 'rp_literature_sort_order';

export default function LiteratureDiscoveryPage() {
  const { activeProject, activeProjectId } = useActiveProject();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [useArxiv, setUseArxiv] = useState(true);
  const [useSemantic, setUseSemantic] = useState(true);
  const [savedOnly, setSavedOnly] = useState(false);
  const [sortOrder, setSortOrder] = useState(() => {
    try {
      const saved = localStorage.getItem(SORT_STORAGE_KEY);
      return saved === 'oldest' ? 'oldest' : 'newest';
    } catch {
      return 'newest';
    }
  });
  const [papers, setPapers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searching, setSearching] = useState(false);
  const [summarizingId, setSummarizingId] = useState(null);
  const [apiWarnings, setApiWarnings] = useState({});
  const [error, setError] = useState('');

  useEffect(() => {
    if (activeProject && !query) {
      setQuery(activeProject.topic || '');
    }
  }, [activeProject?.id]);

  const handleSortChange = (nextOrder) => {
    setSortOrder(nextOrder);
    try {
      localStorage.setItem(SORT_STORAGE_KEY, nextOrder);
    } catch {
      // ignore storage errors
    }
  };

  const loadPapers = async () => {
    if (!activeProjectId) return;
    setLoading(true);
    try {
      const res = await literatureAPI.listByProject(activeProjectId, savedOnly, sortOrder);
      setPapers(res.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPapers();
  }, [activeProjectId, savedOnly]);

  const sortedPapers = useMemo(
    () => sortPapersByPublicationDate(papers, sortOrder),
    [papers, sortOrder]
  );

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!activeProjectId) return;
    const sources = [];
    if (useArxiv) sources.push('arxiv');
    if (useSemantic) sources.push('semantic_scholar');
    if (!sources.length) {
      setError('Select at least one literature source (arXiv or Semantic Scholar).');
      return;
    }

    setError('');
    setApiWarnings({});
    setSearching(true);
    try {
      const res = await literatureAPI.search({
        project_id: activeProjectId,
        query: query.trim(),
        keywords: activeProject?.keywords || [],
        sources,
        max_results: 10,
      });
      setApiWarnings(res.data.errors || {});
      await loadPapers();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSearching(false);
    }
  };

  const handleToggleSave = async (paperId) => {
    try {
      const res = await literatureAPI.toggleSave(paperId);
      setPapers((prev) => prev.map((p) => (p.id === paperId ? res.data : p)));
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleQuickSummarize = async (paperId) => {
    if (!activeProjectId) return;
    setSummarizingId(paperId);
    setError('');
    try {
      await summarizationAPI.summarize({ project_id: activeProjectId, paper_id: paperId });
      navigate('/summarization');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSummarizingId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Literature Discovery Agent</h1>
          <p className="page-subtitle">
            Search verified papers from arXiv and Semantic Scholar, deduplicated and ranked by
            relevance.
          </p>
        </div>
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {Object.keys(apiWarnings).length > 0 && (
        <div className="alert alert-warning">
          <div>
            <strong>Partial API Warning:</strong> {JSON.stringify(apiWarnings)}
          </div>
        </div>
      )}

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 22 }}>
          <form onSubmit={handleSearch}>
            <div className="row-gap" style={{ marginBottom: 12 }}>
              <input
                className="form-input"
                style={{ flex: 1, minWidth: 240 }}
                required
                placeholder="Search academic papers by topic, method, or keywords..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="btn btn-primary" disabled={searching}>
                {searching ? <Loader2 size={16} className="spin" /> : <Search size={16} />}
                {searching ? 'Searching APIs...' : 'Discover Papers'}
              </button>
            </div>
            <div className="row-between">
              <div className="row-gap" style={{ fontSize: '0.86rem' }}>
                <label className="row-gap" style={{ cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={useArxiv}
                    onChange={(e) => setUseArxiv(e.target.checked)}
                  />
                  arXiv API
                </label>
                <label className="row-gap" style={{ cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={useSemantic}
                    onChange={(e) => setUseSemantic(e.target.checked)}
                  />
                  Semantic Scholar API
                </label>
              </div>
              <div className="row-gap" style={{ fontSize: '0.86rem' }}>
                <label className="row-gap" style={{ cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={savedOnly}
                    onChange={(e) => setSavedOnly(e.target.checked)}
                  />
                  Show saved papers only
                </label>
                <label className="row-gap">
                  <span style={{ fontWeight: 600 }}>Sort by Publication Date:</span>
                  <select
                    className="form-select"
                    aria-label="Sort by Publication Date"
                    style={{ width: 'auto', minWidth: 180, padding: '5px 10px', fontSize: '0.85rem' }}
                    value={sortOrder}
                    onChange={(e) => handleSortChange(e.target.value)}
                  >
                    <option value="newest">Newest to Oldest</option>
                    <option value="oldest">Oldest to Newest</option>
                  </select>
                </label>
              </div>
            </div>
          </form>
        </div>
      )}

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading discovered papers...
        </div>
      ) : sortedPapers.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <BookOpen size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3 style={{ marginBottom: 6 }}>No Papers in This Project Yet</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Run a search above or trigger the Supervisor Agent to discover real academic papers.
          </p>
        </div>
      ) : (
        <div className="stack-md">
          {sortedPapers.map((paper) => {
            const publishedLabel = formatPublicationDate(
              paper.publication_date,
              paper.publication_year
            );

            return (
              <div key={paper.id} className="card card-hover">
                <div className="row-between" style={{ marginBottom: 8 }}>
                  <div className="row-gap">
                    <span className="badge badge-primary">
                      {paper.source === 'semantic_scholar'
                        ? 'Semantic Scholar'
                        : paper.source === 'uploaded'
                        ? 'Uploaded PDF'
                        : 'arXiv'}
                    </span>
                    {paper.citation_count != null && (
                      <span className="badge badge-accent">{paper.citation_count} citations</span>
                    )}
                    {paper.relevance_score > 0 && (
                      <span className="badge badge-success">
                        Relevance {(paper.relevance_score * 100).toFixed(0)}%
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    className={`btn btn-sm ${paper.is_saved ? 'btn-primary' : 'btn-outline'}`}
                    onClick={() => handleToggleSave(paper.id)}
                  >
                    <Bookmark size={14} /> {paper.is_saved ? 'Saved' : 'Save Paper'}
                  </button>
                </div>

                <h3 style={{ fontSize: '1.12rem', marginBottom: 6 }}>{paper.title}</h3>
                <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)', marginBottom: 6 }}>
                  {paper.authors?.length
                    ? paper.authors.slice(0, 6).join(', ') +
                      (paper.authors.length > 6 ? ' et al.' : '')
                    : 'Authors not listed'}
                  {paper.doi ? ` • DOI: ${paper.doi}` : ''}
                </div>
                <div
                  className="row-gap"
                  style={{
                    fontSize: '0.83rem',
                    color: 'var(--text-muted)',
                    marginBottom: 10,
                    gap: 6,
                  }}
                >
                  <Calendar size={14} color="var(--primary)" />
                  <span>
                    <strong>Published:</strong> {publishedLabel}
                  </span>
                </div>
                <p style={{ fontSize: '0.9rem', color: 'var(--text)', marginBottom: 14 }}>
                  {paper.abstract || 'No abstract available from source.'}
                </p>

                <div className="row-gap">
                  {paper.url && (
                    <a
                      href={paper.url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-sm btn-outline"
                    >
                      Original Paper <ExternalLink size={13} />
                    </a>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm btn-secondary"
                    disabled={summarizingId === paper.id}
                    onClick={() => handleQuickSummarize(paper.id)}
                  >
                    {summarizingId === paper.id ? (
                      <Loader2 size={14} className="spin" />
                    ) : (
                      <FileSearch size={14} />
                    )}
                    {summarizingId === paper.id ? 'Summarizing...' : 'Summarize Paper'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
