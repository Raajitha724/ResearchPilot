import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bot, Edit3, FolderKanban, Loader2, Plus, Save, Trash2, X } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, projectsAPI } from '../services/api';

const DOMAINS = [
  'Computer Science',
  'Artificial Intelligence & Machine Learning',
  'Healthcare & Biomedical Sciences',
  'Data Science & Analytics',
  'Cybersecurity',
  'Social Sciences',
  'Economics & Finance',
  'Engineering',
  'Environmental Science',
  'Other',
];

export default function ProjectsPage() {
  const { projects, loadProjects, selectProject, loadingProjects } = useActiveProject();
  const navigate = useNavigate();
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    loadProjects();
  }, []);

  const handleOpenWorkflow = (projectId) => {
    selectProject(projectId);
    navigate('/research');
  };

  const handleDelete = async (projectId, title) => {
    if (!window.confirm(`Delete project "${title}" and all its papers, summaries, and reports?`)) {
      return;
    }
    setError('');
    try {
      await projectsAPI.remove(projectId);
      await loadProjects();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    setError('');
    try {
      const keywordsArr =
        typeof editing.keywordsText === 'string'
          ? editing.keywordsText
              .split(',')
              .map((k) => k.trim())
              .filter(Boolean)
          : editing.keywords;

      await projectsAPI.update(editing.id, {
        title: editing.title,
        topic: editing.topic,
        objectives: editing.objectives,
        domain: editing.domain,
        keywords: keywordsArr,
      });
      setEditing(null);
      await loadProjects();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Research Projects</h1>
          <p className="page-subtitle">
            Organize your academic investigations, topics, keywords, and saved sessions.
          </p>
        </div>
        <Link to="/projects/new" className="btn btn-primary">
          <Plus size={16} /> Create Research Project
        </Link>
      </div>

      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {editing && (
        <div className="card" style={{ marginBottom: 24, borderColor: 'var(--primary)' }}>
          <div className="row-between" style={{ marginBottom: 14 }}>
            <h2 style={{ fontSize: '1.15rem' }}>Edit Project: {editing.title}</h2>
            <button type="button" className="btn btn-sm btn-secondary" onClick={() => setEditing(null)}>
              <X size={14} /> Cancel
            </button>
          </div>
          <form onSubmit={handleSaveEdit}>
            <div className="grid-2">
              <div className="form-group">
                <label className="form-label">Project Title</label>
                <input
                  className="form-input"
                  required
                  value={editing.title}
                  onChange={(e) => setEditing({ ...editing, title: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Research Domain</label>
                <select
                  className="form-select"
                  value={editing.domain}
                  onChange={(e) => setEditing({ ...editing, domain: e.target.value })}
                >
                  {DOMAINS.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="form-group">
              <label className="form-label">Research Topic</label>
              <input
                className="form-input"
                required
                value={editing.topic}
                onChange={(e) => setEditing({ ...editing, topic: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Research Objectives</label>
              <textarea
                className="form-textarea"
                value={editing.objectives}
                onChange={(e) => setEditing({ ...editing, objectives: e.target.value })}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Keywords (comma-separated)</label>
              <input
                className="form-input"
                value={editing.keywordsText}
                onChange={(e) => setEditing({ ...editing, keywordsText: e.target.value })}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              Save Changes
            </button>
          </form>
        </div>
      )}

      {loadingProjects ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 48 }}>
          <Loader2 size={20} className="spin" /> Loading projects...
        </div>
      ) : projects.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 48 }}>
          <FolderKanban size={36} color="var(--primary)" style={{ marginBottom: 12 }} />
          <h3 style={{ marginBottom: 8 }}>No Research Projects Yet</h3>
          <p style={{ color: 'var(--text-muted)', marginBottom: 18 }}>
            Create your first research project to start discovering papers and running the
            Supervisor Agent.
          </p>
          <Link to="/projects/new" className="btn btn-primary">
            <Plus size={16} /> Create Your First Project
          </Link>
        </div>
      ) : (
        <div className="grid-2">
          {projects.map((p) => (
            <div key={p.id} className="card card-hover">
              <div className="row-between" style={{ marginBottom: 8 }}>
                <span className="badge badge-primary">{p.domain}</span>
                <span style={{ fontSize: '0.78rem', color: 'var(--text-light)' }}>
                  Updated {new Date(p.updated_at).toLocaleDateString()}
                </span>
              </div>
              <h3 style={{ fontSize: '1.15rem', marginBottom: 6 }}>{p.title}</h3>
              <p style={{ fontSize: '0.9rem', fontWeight: 500, marginBottom: 6 }}>{p.topic}</p>
              {p.objectives && (
                <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', marginBottom: 12 }}>
                  {p.objectives.slice(0, 180)}
                  {p.objectives.length > 180 ? '...' : ''}
                </p>
              )}
              {p.keywords?.length > 0 && (
                <div className="row-gap" style={{ marginBottom: 14 }}>
                  {p.keywords.map((kw) => (
                    <span key={kw} className="badge badge-neutral">
                      {kw}
                    </span>
                  ))}
                </div>
              )}
              <div className="row-between" style={{ paddingTop: 12, borderTop: '1px solid var(--border)' }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => handleOpenWorkflow(p.id)}
                >
                  <Bot size={14} /> Run Supervisor
                </button>
                <div className="row-gap">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      setEditing({
                        ...p,
                        keywordsText: (p.keywords || []).join(', '),
                      })
                    }
                  >
                    <Edit3 size={14} /> Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDelete(p.id, p.title)}
                  >
                    <Trash2 size={14} /> Delete
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
