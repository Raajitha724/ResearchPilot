import React, { useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Bot,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Play,
  RefreshCw,
} from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import StatusBadge from '../components/StatusBadge';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, researchAPI } from '../services/api';
import { formatToIST } from '../utils/dateTime';

export default function ResearchWorkflowPage() {
  const { sessionId } = useParams();
  const { activeProject, activeProjectId } = useActiveProject();

  const [query, setQuery] = useState('');
  const [maxPapers, setMaxPapers] = useState(8);
  const [sessions, setSessions] = useState([]);
  const [activeSession, setActiveSession] = useState(null);
  const [starting, setStarting] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState('');
  const pollRef = useRef(null);

  useEffect(() => {
    if (activeProject && !query) {
      setQuery(activeProject.topic || '');
    }
  }, [activeProject?.id]);

  const stopPolling = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const fetchSessionDetail = async (id) => {
    try {
      const res = await researchAPI.status(id);
      setActiveSession(res.data);
      if (res.data.status === 'completed' || res.data.status === 'failed') {
        stopPolling();
        if (activeProjectId) {
          researchAPI.listByProject(activeProjectId).then((r) => setSessions(r.data || []));
        }
      }
    } catch (err) {
      stopPolling();
      setError(extractErrorMessage(err));
    }
  };

  const startPolling = (id) => {
    stopPolling();
    fetchSessionDetail(id);
    pollRef.current = setInterval(() => fetchSessionDetail(id), 1800);
  };

  useEffect(() => {
    return () => stopPolling();
  }, []);

  useEffect(() => {
    if (sessionId) {
      startPolling(sessionId);
    }
  }, [sessionId]);

  useEffect(() => {
    if (!activeProjectId) return;
    researchAPI
      .listByProject(activeProjectId)
      .then((res) => {
        const list = res.data || [];
        setSessions(list);
        if (!sessionId && list.length > 0) {
          setActiveSession(list[0]);
          if (list[0].status === 'running' || list[0].status === 'pending') {
            startPolling(list[0].id);
          }
        }
      })
      .catch(() => {});
  }, [activeProjectId]);

  const handleStartWorkflow = async (e) => {
    e.preventDefault();
    if (!activeProjectId) return;
    setError('');
    setStarting(true);
    try {
      const res = await researchAPI.start({
        project_id: activeProjectId,
        query: query.trim(),
        max_papers: Number(maxPapers),
        include_sources: ['arxiv', 'semantic_scholar'],
      });
      setActiveSession(res.data);
      setSessions((prev) => [res.data, ...prev]);
      startPolling(res.data.id);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setStarting(false);
    }
  };

  const handleRetry = async () => {
    if (!activeSession) return;
    setError('');
    setRetrying(true);
    try {
      const res = await researchAPI.retry(activeSession.id);
      setActiveSession(res.data);
      startPolling(res.data.id);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRetrying(false);
    }
  };

  const state = activeSession?.shared_state || {};
  const validation = state.validation || {};

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Supervisor Agent Orchestrator</h1>
          <p className="page-subtitle">
            Enter a research query and let the Supervisor Agent decompose, delegate, monitor, and
            synthesize across all 6 specialized agents.
          </p>
        </div>
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 24 }}>
          <form onSubmit={handleStartWorkflow}>
            <div className="form-group">
              <label className="form-label">Research Query / Investigation Prompt *</label>
              <textarea
                className="form-textarea"
                style={{ minHeight: 82 }}
                required
                minLength={3}
                placeholder="e.g., Research the applications and clinical safety challenges of Generative AI in healthcare diagnostics."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>

            <div className="row-between">
              <div className="row-gap">
                <label className="form-label" style={{ margin: 0 }}>
                  Papers to Discover:
                </label>
                <select
                  className="form-select"
                  style={{ width: 90, padding: '6px 10px' }}
                  value={maxPapers}
                  onChange={(e) => setMaxPapers(e.target.value)}
                >
                  <option value={5}>5</option>
                  <option value={8}>8</option>
                  <option value={10}>10</option>
                  <option value={12}>12</option>
                </select>
              </div>
              <button
                type="submit"
                className="btn btn-primary btn-lg"
                disabled={starting || !query.trim()}
              >
                {starting ? <Loader2 size={17} className="spin" /> : <Play size={17} />}
                {starting ? 'Launching Supervisor...' : 'Run Supervisor Agent'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="grid-2" style={{ alignItems: 'start' }}>
        {/* Live Progress Pipeline */}
        <div className="card">
          <div className="row-between" style={{ marginBottom: 16 }}>
            <h2 style={{ fontSize: '1.15rem' }}>
              <Bot size={18} style={{ verticalAlign: 'text-bottom', marginRight: 6 }} />
              Agent Execution Pipeline
            </h2>
            {activeSession && <StatusBadge status={activeSession.status} />}
          </div>

          {!activeSession ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              Launch a research run above or select a previous session to inspect agent execution.
            </p>
          ) : (
            <div className="stack-sm">
              <div
                style={{
                  padding: '10px 12px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-subtle)',
                  fontSize: '0.86rem',
                }}
              >
                <strong>Current Stage:</strong> {activeSession.current_step}
              </div>

              {activeSession.error_message && (
                <div className="alert alert-error" style={{ marginBottom: 6 }}>
                  <div>
                    <strong>Workflow Error:</strong> {activeSession.error_message}
                  </div>
                  <button
                    type="button"
                    className="btn btn-sm btn-outline"
                    onClick={handleRetry}
                    disabled={retrying}
                  >
                    <RefreshCw size={13} /> Retry
                  </button>
                </div>
              )}

              {(activeSession.agent_logs || []).map((log) => (
                <div
                  key={log.id}
                  style={{
                    padding: 12,
                    borderRadius: 'var(--radius-sm)',
                    border: '1px solid var(--border)',
                    background:
                      log.status === 'running' ? 'var(--primary-soft)' : 'var(--bg-elevated)',
                  }}
                >
                  <div className="row-between" style={{ marginBottom: 4 }}>
                    <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>
                      Step {log.step_number}: {log.agent_name}
                    </span>
                    <StatusBadge status={log.status} />
                  </div>
                  <div style={{ fontSize: '0.83rem', color: 'var(--text-muted)' }}>
                    {log.task_description}
                  </div>
                  {log.output_summary && (
                    <div
                      style={{
                        marginTop: 6,
                        fontSize: '0.82rem',
                        color: 'var(--success)',
                        fontWeight: 500,
                      }}
                    >
                      {log.output_summary}
                    </div>
                  )}
                  {log.error_message && (
                    <div style={{ marginTop: 6, fontSize: '0.82rem', color: 'var(--danger)' }}>
                      Error: {log.error_message}
                    </div>
                  )}
                  {log.duration_ms != null && (
                    <div style={{ marginTop: 4, fontSize: '0.75rem', color: 'var(--text-light)' }}>
                      Duration: {(log.duration_ms / 1000).toFixed(2)}s • Attempts:{' '}
                      {log.attempt_count}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Shared State & Session History */}
        <div className="stack-md">
          {activeSession && (
            <div className="card">
              <h2 style={{ fontSize: '1.15rem', marginBottom: 12 }}>
                Shared Research State & Results
              </h2>

              {state.refined_objective && (
                <div style={{ marginBottom: 12 }}>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-light)', fontWeight: 600 }}>
                    REFINED OBJECTIVE
                  </div>
                  <div style={{ fontSize: '0.9rem', marginTop: 2 }}>{state.refined_objective}</div>
                </div>
              )}

              <div className="grid-2" style={{ gap: 10, marginBottom: 16 }}>
                <div className="card" style={{ padding: 12 }}>
                  <div style={{ fontSize: '1.25rem', fontWeight: 700 }}>
                    {(state.paper_ids || []).length}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Papers Discovered
                  </div>
                </div>
                <div className="card" style={{ padding: 12 }}>
                  <div style={{ fontSize: '1.25rem', fontWeight: 700 }}>
                    {(state.summary_ids || []).length}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Summaries Created
                  </div>
                </div>
                <div className="card" style={{ padding: 12 }}>
                  <div style={{ fontSize: '1.25rem', fontWeight: 700 }}>
                    {(state.gap_ids || []).length}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Potential Gaps
                  </div>
                </div>
                <div className="card" style={{ padding: 12 }}>
                  <div style={{ fontSize: '1.25rem', fontWeight: 700 }}>
                    {(state.citation_ids || []).length}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    Citations Verified
                  </div>
                </div>
              </div>

              {validation.all_checks_passed && (
                <div className="alert alert-success" style={{ marginBottom: 14 }}>
                  <div className="row-gap">
                    <CheckCircle2 size={17} />
                    <span>
                      Supervisor Validation Passed ({validation.report_sections_present}/13 report
                      sections generated).
                    </span>
                  </div>
                </div>
              )}

              <div className="row-gap">
                <Link to="/literature" className="btn btn-sm btn-secondary">
                  View Papers <ExternalLink size={13} />
                </Link>
                <Link to="/summarization" className="btn btn-sm btn-secondary">
                  View Summaries <ExternalLink size={13} />
                </Link>
                <Link to="/gaps" className="btn btn-sm btn-secondary">
                  View Gaps <ExternalLink size={13} />
                </Link>
                <Link to="/methodology" className="btn btn-sm btn-secondary">
                  View Methodology <ExternalLink size={13} />
                </Link>
                <Link to="/citations" className="btn btn-sm btn-secondary">
                  View Citations <ExternalLink size={13} />
                </Link>
                <Link to="/reports" className="btn btn-sm btn-primary">
                  Open Final Report <ExternalLink size={13} />
                </Link>
              </div>
            </div>
          )}

          <div className="card">
            <h2 style={{ fontSize: '1.1rem', marginBottom: 12 }}>Previous Supervisor Sessions</h2>
            {sessions.length === 0 ? (
              <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
                No sessions recorded for this project yet.
              </p>
            ) : (
              <div className="stack-sm">
                {sessions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setActiveSession(s);
                      if (s.status === 'running' || s.status === 'pending') {
                        startPolling(s.id);
                      } else {
                        stopPolling();
                      }
                    }}
                    style={{
                      textAlign: 'left',
                      padding: 10,
                      borderRadius: 'var(--radius-sm)',
                      border:
                        activeSession?.id === s.id
                          ? '1px solid var(--primary)'
                          : '1px solid var(--border)',
                      background:
                        activeSession?.id === s.id ? 'var(--primary-soft)' : 'var(--bg)',
                      cursor: 'pointer',
                      fontFamily: 'inherit',
                      color: 'var(--text)',
                    }}
                  >
                    <div className="row-between">
                      <span style={{ fontWeight: 600, fontSize: '0.86rem' }}>{s.query}</span>
                      <StatusBadge status={s.status} />
                    </div>
                    <div style={{ fontSize: '0.76rem', color: 'var(--text-light)', marginTop: 4 }}>
                      {formatToIST(s.created_at)}
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
