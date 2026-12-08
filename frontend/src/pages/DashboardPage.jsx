import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BookOpen,
  Bot,
  FileSearch,
  FileText,
  FolderKanban,
  Loader2,
  Plus,
} from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import StatusBadge from '../components/StatusBadge';
import { useActiveProject } from '../hooks/useActiveProject';
import { useAuth } from '../hooks/useAuth';
import { authAPI, extractErrorMessage, projectsAPI } from '../services/api';

export default function DashboardPage() {
  const { user } = useAuth();
  const { selectProject } = useActiveProject();
  const [data, setData] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = async () => {
    setLoading(true);
    setError('');
    try {
      const [statsRes, healthRes] = await Promise.all([
        projectsAPI.dashboardStats(),
        authAPI.health().catch(() => null),
      ]);
      setData(statsRes.data);
      if (healthRes) setHealth(healthRes.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const stats = data?.stats || {
    total_projects: 0,
    total_papers: 0,
    total_summaries: 0,
    total_reports: 0,
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Welcome, {user?.full_name}</h1>
          <p className="page-subtitle">
            Central research dashboard — monitor projects, discovered literature, and Supervisor
            Agent sessions.
          </p>
        </div>
        <div className="row-gap">
          <Link to="/projects/new" className="btn btn-outline">
            <Plus size={16} /> Create Project
          </Link>
          <Link to="/research" className="btn btn-primary btn-lg">
            <Bot size={18} /> Start New Research
          </Link>
        </div>
      </div>

      {health && !health.groq_configured && (
        <div className="alert alert-warning">
          <div>
            <strong>Groq API Key Not Configured:</strong> {health.message} Add{' '}
            <span className="mono">GROQ_API_KEY=...</span> to{' '}
            <span className="mono">backend/.env</span> and restart FastAPI to enable LLM agents.
          </div>
          <Link to="/profile" className="btn btn-sm btn-outline">
            Check Config
          </Link>
        </div>
      )}

      <ErrorBanner error={error} onRetry={loadDashboard} />

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 48 }}>
          <Loader2 size={20} className="spin" /> Loading dashboard metrics...
        </div>
      ) : (
        <>
          <div className="grid-4" style={{ marginBottom: 24 }}>
            <div className="card stat-card">
              <div>
                <div className="stat-value">{stats.total_projects}</div>
                <div className="stat-label">Research Projects</div>
              </div>
              <div className="stat-icon">
                <FolderKanban size={22} />
              </div>
            </div>

            <div className="card stat-card">
              <div>
                <div className="stat-value">{stats.total_papers}</div>
                <div className="stat-label">Papers Discovered</div>
              </div>
              <div className="stat-icon">
                <BookOpen size={22} />
              </div>
            </div>

            <div className="card stat-card">
              <div>
                <div className="stat-value">{stats.total_summaries}</div>
                <div className="stat-label">Papers Summarized</div>
              </div>
              <div className="stat-icon">
                <FileSearch size={22} />
              </div>
            </div>

            <div className="card stat-card">
              <div>
                <div className="stat-value">{stats.total_reports}</div>
                <div className="stat-label">Reports Generated</div>
              </div>
              <div className="stat-icon">
                <FileText size={22} />
              </div>
            </div>
          </div>

          <div className="grid-2">
            {/* Recent Projects */}
            <div className="card">
              <div className="row-between" style={{ marginBottom: 16 }}>
                <h2 style={{ fontSize: '1.15rem' }}>Recent Research Projects</h2>
                <Link to="/projects" style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                  View all <ArrowRight size={13} />
                </Link>
              </div>
              {data?.recent_projects?.length ? (
                <div className="stack-sm">
                  {data.recent_projects.map((p) => (
                    <div
                      key={p.id}
                      style={{
                        padding: 12,
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: 12,
                      }}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.94rem' }}>{p.title}</div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.82rem' }}>
                          {p.domain} • {p.topic}
                        </div>
                      </div>
                      <Link
                        to="/research"
                        className="btn btn-sm btn-secondary"
                        onClick={() => selectProject(p.id)}
                      >
                        Open
                      </Link>
                    </div>
                  ))}
                </div>
              ) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                  No projects yet.{' '}
                  <Link to="/projects/new">Create your first research project</Link>.
                </div>
              )}
            </div>

            {/* Recent Supervisor Sessions & Agent Activities */}
            <div className="card">
              <div className="row-between" style={{ marginBottom: 16 }}>
                <h2 style={{ fontSize: '1.15rem' }}>
                  <Activity size={17} style={{ verticalAlign: 'text-bottom', marginRight: 6 }} />
                  Recent Research Activities
                </h2>
                <Link to="/research" style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                  Supervisor Console <ArrowRight size={13} />
                </Link>
              </div>

              {data?.recent_sessions?.length ? (
                <div className="stack-sm">
                  {data.recent_sessions.map((s) => (
                    <div
                      key={s.id}
                      style={{
                        padding: 12,
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: 12,
                      }}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{s.query}</div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>
                          {s.current_step}
                        </div>
                      </div>
                      <div className="row-gap">
                        <StatusBadge status={s.status} />
                        <Link to={`/research/${s.id}`} className="btn btn-sm btn-outline">
                          Inspect
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
                  No Supervisor Agent runs yet. Click <strong>Start New Research</strong> to begin.
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
