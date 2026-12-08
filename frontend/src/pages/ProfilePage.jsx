import React, { useEffect, useState } from 'react';
import { CheckCircle2, Loader2, Moon, Save, Sun, User } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import { useAuth } from '../hooks/useAuth';
import { authAPI, extractErrorMessage } from '../services/api';

export default function ProfilePage() {
  const { user, refreshUser, theme, toggleTheme } = useAuth();
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    institution: user?.institution || '',
    research_interests: user?.research_interests || '',
  });
  const [health, setHealth] = useState(null);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    authAPI
      .health()
      .then((res) => setHealth(res.data))
      .catch(() => {});
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setSavedMsg('');
    try {
      await authAPI.updateMe(form);
      await refreshUser();
      setSavedMsg('Profile updated successfully.');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ maxWidth: 820 }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">Researcher Profile & Settings</h1>
          <p className="page-subtitle">
            Manage your academic profile, appearance, and inspect backend AI configuration.
          </p>
        </div>
      </div>

      <ErrorBanner error={error} onDismiss={() => setError('')} />
      {savedMsg && <div className="alert alert-success">{savedMsg}</div>}

      <div className="stack-md">
        <div className="card">
          <h2 style={{ fontSize: '1.15rem', marginBottom: 16 }}>
            <User size={17} style={{ verticalAlign: 'text-bottom', marginRight: 6 }} />
            Account Information
          </h2>
          <form onSubmit={handleSubmit}>
            <div className="grid-2">
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input
                  className="form-input"
                  required
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Email Address</label>
                <input className="form-input" disabled value={user?.email || ''} />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Institution / Affiliation</label>
              <input
                className="form-input"
                value={form.institution}
                onChange={(e) => setForm({ ...form, institution: e.target.value })}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Research Interests</label>
              <textarea
                className="form-textarea"
                style={{ minHeight: 80 }}
                value={form.research_interests}
                onChange={(e) => setForm({ ...form, research_interests: e.target.value })}
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              Save Profile
            </button>
          </form>
        </div>

        <div className="grid-2">
          <div className="card">
            <h3 style={{ fontSize: '1.05rem', marginBottom: 8 }}>Interface Theme</h3>
            <p style={{ fontSize: '0.88rem', color: 'var(--text-muted)', marginBottom: 14 }}>
              Switch between clean academic light mode and low-glare dark mode.
            </p>
            <button type="button" className="btn btn-secondary" onClick={toggleTheme}>
              {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
              Switch to {theme === 'light' ? 'Dark' : 'Light'} Mode
            </button>
          </div>

          <div className="card">
            <h3 style={{ fontSize: '1.05rem', marginBottom: 8 }}>Backend & Groq AI Status</h3>
            {health ? (
              <div className="stack-sm" style={{ fontSize: '0.86rem' }}>
                <div className="row-gap">
                  <CheckCircle2
                    size={16}
                    color={health.groq_configured ? 'var(--success)' : 'var(--warning)'}
                  />
                  <span>
                    Groq API:{' '}
                    <strong>{health.groq_configured ? 'Configured' : 'Missing Key'}</strong>
                  </span>
                </div>
                <div>
                  Active Model: <span className="mono">{health.groq_model}</span>
                </div>
                <div>
                  Database Mode: <span className="mono">{health.database_mode}</span>
                </div>
              </div>
            ) : (
              <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)' }}>
                Checking backend status...
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
