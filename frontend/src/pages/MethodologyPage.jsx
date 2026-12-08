import React, { useEffect, useState } from 'react';
import { Compass, Lightbulb, Loader2 } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, methodologyAPI } from '../services/api';

export default function MethodologyPage() {
  const { activeProjectId } = useActiveProject();
  const [methodologies, setMethodologies] = useState([]);
  const [topics, setTopics] = useState([]);
  const [focusNote, setFocusNote] = useState('');
  const [loading, setLoading] = useState(false);
  const [generatingMeth, setGeneratingMeth] = useState(false);
  const [generatingTopics, setGeneratingTopics] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    if (!activeProjectId) return;
    setLoading(true);
    try {
      const [mRes, tRes] = await Promise.all([
        methodologyAPI.listByProject(activeProjectId),
        methodologyAPI.listTopics(activeProjectId),
      ]);
      setMethodologies(mRes.data || []);
      setTopics(tRes.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeProjectId]);

  const handleRecommendMethodology = async (e) => {
    e.preventDefault();
    if (!activeProjectId) return;
    setError('');
    setGeneratingMeth(true);
    try {
      const res = await methodologyAPI.recommend({
        project_id: activeProjectId,
        focus_note: focusNote,
      });
      setMethodologies((prev) => [res.data, ...prev]);
      setFocusNote('');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGeneratingMeth(false);
    }
  };

  const handleRecommendTopics = async () => {
    if (!activeProjectId) return;
    setError('');
    setGeneratingTopics(true);
    try {
      const res = await methodologyAPI.recommendTopics({ project_id: activeProjectId });
      setTopics((prev) => [...(res.data || []), ...prev]);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGeneratingTopics(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Methodology & Topic Recommendations</h1>
          <p className="page-subtitle">
            AI-recommended research designs, datasets, models, evaluation metrics, and topic ideas.
          </p>
        </div>
        {activeProjectId && (
          <button
            type="button"
            className="btn btn-accent"
            disabled={generatingTopics}
            onClick={handleRecommendTopics}
          >
            {generatingTopics ? <Loader2 size={16} className="spin" /> : <Lightbulb size={16} />}
            {generatingTopics ? 'Suggesting Topics...' : 'Suggest Research Topics'}
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 24 }}>
          <form onSubmit={handleRecommendMethodology}>
            <div className="row-gap">
              <input
                className="form-input"
                style={{ flex: 1, minWidth: 260 }}
                placeholder="Optional focus (e.g., prioritize low-resource clinical datasets or mixed-method evaluation)..."
                value={focusNote}
                onChange={(e) => setFocusNote(e.target.value)}
              />
              <button type="submit" className="btn btn-primary" disabled={generatingMeth}>
                {generatingMeth ? <Loader2 size={16} className="spin" /> : <Compass size={16} />}
                {generatingMeth ? 'Designing Methodology...' : 'Recommend Methodology'}
              </button>
            </div>
          </form>
        </div>
      )}

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading recommendations...
        </div>
      ) : (
        <div className="stack-md">
          {methodologies.map((m) => (
            <div key={m.id} className="card">
              <div className="row-between" style={{ marginBottom: 10 }}>
                <h3 style={{ fontSize: '1.2rem' }}>{m.recommended_methodology}</h3>
                <span className="badge badge-primary">{m.approach_type} (AI Recommendation)</span>
              </div>
              {m.rationale && (
                <p style={{ fontSize: '0.92rem', color: 'var(--text-muted)', marginBottom: 14 }}>
                  {m.rationale}
                </p>
              )}

              <div className="grid-2" style={{ gap: 14, marginBottom: 14 }}>
                <div className="card" style={{ padding: 14, background: 'var(--bg)' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--primary)' }}>
                    RESEARCH DESIGN
                  </div>
                  <p style={{ fontSize: '0.88rem', marginTop: 4 }}>{m.research_design}</p>
                </div>
                <div className="card" style={{ padding: 14, background: 'var(--bg)' }}>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--primary)' }}>
                    DATA COLLECTION APPROACH
                  </div>
                  <p style={{ fontSize: '0.88rem', marginTop: 4 }}>{m.data_collection_approach}</p>
                </div>
              </div>

              <div className="grid-3" style={{ gap: 14 }}>
                <div>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--accent)' }}>
                    SUGGESTED DATASETS
                  </div>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: '0.86rem' }}>
                    {(m.suggested_datasets || []).map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--accent)' }}>
                    ALGORITHMS & TOOLS
                  </div>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: '0.86rem' }}>
                    {[...(m.algorithms_and_models || []), ...(m.tools_and_technologies || [])].map(
                      (a, i) => (
                        <li key={i}>{a}</li>
                      )
                    )}
                  </ul>
                </div>
                <div>
                  <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--warning)' }}>
                    METRICS & CHALLENGES
                  </div>
                  <ul style={{ paddingLeft: 18, marginTop: 6, fontSize: '0.86rem' }}>
                    {(m.evaluation_metrics || []).map((e, i) => (
                      <li key={`em-${i}`}>Metric: {e}</li>
                    ))}
                    {(m.expected_challenges || []).map((c, i) => (
                      <li key={`ch-${i}`}>Challenge: {c}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          ))}

          {topics.length > 0 && (
            <div className="card">
              <h2 style={{ fontSize: '1.2rem', marginBottom: 14 }}>
                <Lightbulb size={18} style={{ verticalAlign: 'text-bottom', marginRight: 6 }} />
                Recommended Research Topics
              </h2>
              <div className="grid-2">
                {topics.map((t) => (
                  <div
                    key={t.id}
                    style={{
                      padding: 14,
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      background: 'var(--bg)',
                    }}
                  >
                    <h4 style={{ fontSize: '1rem', marginBottom: 6 }}>{t.title}</h4>
                    <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)', marginBottom: 8 }}>
                      {t.relevance_explanation}
                    </p>
                    {(t.research_questions || []).length > 0 && (
                      <div style={{ fontSize: '0.83rem', marginBottom: 6 }}>
                        <strong>Questions:</strong> {t.research_questions.join(' | ')}
                      </div>
                    )}
                    {(t.recommended_methodologies || []).length > 0 && (
                      <div style={{ fontSize: '0.83rem', color: 'var(--primary)' }}>
                        <strong>Suggested Method:</strong> {t.recommended_methodologies.join(', ')}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {methodologies.length === 0 && topics.length === 0 && (
            <div className="card" style={{ textAlign: 'center', padding: 44 }}>
              <Compass size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
              <h3>No Methodology Recommendations Yet</h3>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                Click "Recommend Methodology" or "Suggest Research Topics" above to begin.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
