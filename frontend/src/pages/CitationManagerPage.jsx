import React, { useEffect, useState } from 'react';
import { AlertTriangle, Check, Copy, Loader2, Quote } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { citationsAPI, extractErrorMessage, reportsAPI } from '../services/api';

export default function CitationManagerPage() {
  const { activeProjectId } = useActiveProject();
  const [citations, setCitations] = useState([]);
  const [reports, setReports] = useState([]);
  const [selectedReportId, setSelectedReportId] = useState('');
  const [activeStyle, setActiveStyle] = useState('ieee_text');
  const [consistencyNote, setConsistencyNote] = useState('');
  const [copiedId, setCopiedId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    if (!activeProjectId) return;
    setLoading(true);
    try {
      const [cRes, rRes] = await Promise.all([
        citationsAPI.listByProject(activeProjectId),
        reportsAPI.listByProject(activeProjectId),
      ]);
      setCitations(cRes.data || []);
      const rList = rRes.data || [];
      setReports(rList);
      if (rList.length) setSelectedReportId(String(rList[0].id));
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeProjectId]);

  const handleGenerate = async () => {
    if (!activeProjectId) return;
    setError('');
    setGenerating(true);
    try {
      const res = await citationsAPI.generate({
        project_id: activeProjectId,
        report_id: selectedReportId ? Number(selectedReportId) : null,
      });
      setCitations(res.data.citations || []);
      setConsistencyNote(res.data.consistency_notes || '');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleCopy = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1600);
  };

  const copyAllBibliography = () => {
    const joined = citations.map((c, idx) => `[${idx + 1}] ${c[activeStyle]}`).join('\n\n');
    navigator.clipboard.writeText(joined);
    setCopiedId('all');
    setTimeout(() => setCopiedId(null), 1600);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Citation Management Agent</h1>
          <p className="page-subtitle">
            Generate verified IEEE, APA, MLA, and BibTeX citations, inspect missing metadata, and
            audit consistency.
          </p>
        </div>
        {activeProjectId && (
          <button
            type="button"
            className="btn btn-primary"
            disabled={generating}
            onClick={handleGenerate}
          >
            {generating ? <Loader2 size={16} className="spin" /> : <Quote size={16} />}
            {generating ? 'Formatting Citations...' : 'Generate & Verify Citations'}
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {consistencyNote && (
        <div className="alert alert-info">
          <div>
            <strong>Consistency Audit:</strong> {consistencyNote}
          </div>
        </div>
      )}

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="row-between">
            <div className="tabs-bar" style={{ marginBottom: 0, borderBottom: 'none' }}>
              {[
                ['ieee_text', 'IEEE'],
                ['apa_text', 'APA'],
                ['mla_text', 'MLA'],
                ['bibtex_text', 'BibTeX'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  className={`tab-btn ${activeStyle === key ? 'active' : ''}`}
                  onClick={() => setActiveStyle(key)}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="row-gap">
              {reports.length > 0 && (
                <select
                  className="form-select"
                  style={{ width: 220, padding: '6px 10px' }}
                  value={selectedReportId}
                  onChange={(e) => setSelectedReportId(e.target.value)}
                >
                  <option value="">No report audit</option>
                  {reports.map((r) => (
                    <option key={r.id} value={r.id}>
                      Audit vs: {r.title}
                    </option>
                  ))}
                </select>
              )}
              {citations.length > 0 && (
                <button type="button" className="btn btn-sm btn-secondary" onClick={copyAllBibliography}>
                  {copiedId === 'all' ? <Check size={14} /> : <Copy size={14} />}
                  {copiedId === 'all' ? 'Copied All' : 'Copy Bibliography'}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading citations...
        </div>
      ) : citations.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <Quote size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>No Citations Formatted Yet</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Discover papers in your project and click "Generate & Verify Citations" above.
          </p>
        </div>
      ) : (
        <div className="stack-sm">
          {citations.map((c, idx) => (
            <div key={c.id} className="card">
              <div className="row-between" style={{ marginBottom: 8 }}>
                <span style={{ fontWeight: 600, fontSize: '0.92rem' }}>
                  [{idx + 1}] {c.paper_title}
                </span>
                <div className="row-gap">
                  {(c.missing_fields || []).length > 0 && (
                    <span className="badge badge-warning">
                      <AlertTriangle size={12} /> Missing: {c.missing_fields.join(', ')}
                    </span>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={() => handleCopy(c[activeStyle], c.id)}
                  >
                    {copiedId === c.id ? <Check size={13} /> : <Copy size={13} />}
                    {copiedId === c.id ? 'Copied' : 'Copy'}
                  </button>
                </div>
              </div>
              <pre
                style={{
                  whiteSpace: 'pre-wrap',
                  fontFamily: activeStyle === 'bibtex_text' ? 'monospace' : 'inherit',
                  fontSize: '0.88rem',
                  background: 'var(--bg)',
                  padding: 12,
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border)',
                }}
              >
                {c[activeStyle]}
              </pre>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
