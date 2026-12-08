import React, { useEffect, useState } from 'react';
import { Loader2, Sparkles } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, gapsAPI, summarizationAPI } from '../services/api';

export default function ResearchGapAnalysisPage() {
  const { activeProjectId } = useActiveProject();
  const [gaps, setGaps] = useState([]);
  const [summariesCount, setSummariesCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    if (!activeProjectId) return;
    setLoading(true);
    try {
      const [gRes, sRes] = await Promise.all([
        gapsAPI.listByProject(activeProjectId),
        summarizationAPI.listSummaries(activeProjectId),
      ]);
      setGaps(gRes.data || []);
      setSummariesCount((sRes.data || []).length);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeProjectId]);

  const handleAnalyze = async () => {
    if (!activeProjectId) return;
    setError('');
    setAnalyzing(true);
    try {
      const res = await gapsAPI.analyze({ project_id: activeProjectId });
      setGaps((prev) => [...(res.data || []), ...prev]);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Research Gap Analysis Agent</h1>
          <p className="page-subtitle">
            Cross-paper comparison of methodologies and limitations to uncover potential research
            gaps.
          </p>
        </div>
        {activeProjectId && (
          <button
            type="button"
            className="btn btn-primary"
            disabled={analyzing || summariesCount === 0}
            onClick={handleAnalyze}
          >
            {analyzing ? <Loader2 size={16} className="spin" /> : <Sparkles size={16} />}
            {analyzing
              ? 'Analyzing Literature...'
              : `Identify Potential Gaps (${summariesCount} summaries)`}
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      <div className="alert alert-info">
        <span>
          <strong>Methodological Note:</strong> Identified gaps represent <em>potential</em> gaps
          within the analyzed paper set, not absolute claims that no prior work exists elsewhere.
        </span>
      </div>

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading identified gaps...
        </div>
      ) : gaps.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <Sparkles size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>No Research Gaps Analyzed Yet</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            {summariesCount === 0
              ? 'Summarize at least one paper first, then run Gap Analysis.'
              : 'Click "Identify Potential Gaps" above to run the Research Gap Agent.'}
          </p>
        </div>
      ) : (
        <div className="stack-md">
          {gaps.map((gap) => (
            <div key={gap.id} className="card">
              <h3 style={{ fontSize: '1.15rem', marginBottom: 8 }}>{gap.gap_title}</h3>
              <p style={{ fontSize: '0.93rem', marginBottom: 10 }}>{gap.description}</p>
              {gap.why_it_matters && (
                <div
                  style={{
                    padding: 12,
                    borderRadius: 'var(--radius-sm)',
                    background: 'var(--bg-subtle)',
                    marginBottom: 12,
                    fontSize: '0.88rem',
                  }}
                >
                  <strong>Why This Gap Matters:</strong> {gap.why_it_matters}
                </div>
              )}

              <div className="grid-2" style={{ gap: 14 }}>
                <div>
                  <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--primary)' }}>
                    SUGGESTED RESEARCH QUESTIONS
                  </div>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: '0.88rem' }}>
                    {(gap.research_questions || []).map((rq, i) => (
                      <li key={i} style={{ marginBottom: 4 }}>
                        {rq}
                      </li>
                    ))}
                  </ul>
                </div>

                <div>
                  <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--accent)' }}>
                    POTENTIAL FUTURE DIRECTIONS
                  </div>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: '0.88rem' }}>
                    {(gap.future_directions || []).map((fd, i) => (
                      <li key={i} style={{ marginBottom: 4 }}>
                        {fd}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>

              {(gap.supporting_papers || []).length > 0 && (
                <div style={{ marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--border)' }}>
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-light)' }}>
                    Supporting Papers:{' '}
                  </span>
                  <span style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
                    {gap.supporting_papers.join(' • ')}
                  </span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
