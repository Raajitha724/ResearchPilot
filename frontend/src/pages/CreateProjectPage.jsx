import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bot, Loader2, Save } from 'lucide-react';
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

export default function CreateProjectPage() {
  const { loadProjects, selectProject } = useActiveProject();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    title: '',
    topic: '',
    objectives: '',
    keywordsText: '',
    domain: 'Artificial Intelligence & Machine Learning',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleCreate = async (launchSupervisor = false) => {
    setError('');
    setLoading(true);
    try {
      const keywords = form.keywordsText
        .split(',')
        .map((k) => k.trim())
        .filter(Boolean);

      const res = await projectsAPI.create({
        title: form.title,
        topic: form.topic,
        objectives: form.objectives,
        keywords,
        domain: form.domain,
      });
      await loadProjects();
      selectProject(res.data.id);
      navigate(launchSupervisor ? '/research' : '/projects');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 820 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Create Research Project</h1>
          <p className="page-subtitle">
            Define your research topic, objectives, keywords, and domain.
          </p>
        </div>
      </div>

      <ErrorBanner error={error} onDismiss={() => setError('')} />

      <div className="card">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleCreate(false);
          }}
        >
          <div className="grid-2">
            <div className="form-group">
              <label className="form-label">Project Title *</label>
              <input
                className="form-input"
                required
                minLength={2}
                placeholder="e.g., Generative AI in Clinical Diagnostics"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Research Domain *</label>
              <select
                className="form-select"
                value={form.domain}
                onChange={(e) => setForm({ ...form, domain: e.target.value })}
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
            <label className="form-label">Research Topic / Core Question *</label>
            <input
              className="form-input"
              required
              minLength={2}
              placeholder="e.g., Applications and limitations of large language models in medical triage"
              value={form.topic}
              onChange={(e) => setForm({ ...form, topic: e.target.value })}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Research Objectives</label>
            <textarea
              className="form-textarea"
              placeholder="Describe the goals, scope, and specific aspects you want to investigate..."
              value={form.objectives}
              onChange={(e) => setForm({ ...form, objectives: e.target.value })}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Research Keywords (comma-separated)</label>
            <input
              className="form-input"
              placeholder="e.g., generative AI, healthcare, clinical NLP, hallucination, medical imaging"
              value={form.keywordsText}
              onChange={(e) => setForm({ ...form, keywordsText: e.target.value })}
            />
          </div>

          <div className="row-gap" style={{ marginTop: 20 }}>
            <button type="submit" className="btn btn-secondary" disabled={loading}>
              {loading ? <Loader2 size={16} className="spin" /> : <Save size={16} />}
              Save Project
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={loading || !form.title || !form.topic}
              onClick={() => handleCreate(true)}
            >
              <Bot size={16} /> Save & Launch Supervisor Agent
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
