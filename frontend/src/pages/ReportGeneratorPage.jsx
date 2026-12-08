import React, { useEffect, useState } from 'react';
import {
  Download,
  Edit3,
  FileText,
  Loader2,
  RefreshCw,
  Save,
  X,
} from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, reportsAPI } from '../services/api';

const REPORT_SECTIONS = [
  ['title', '1. Title'],
  ['abstract', '2. Abstract'],
  ['introduction', '3. Introduction'],
  ['problem_statement', '4. Problem Statement'],
  ['research_objectives', '5. Research Objectives'],
  ['literature_review', '6. Literature Review'],
  ['comparative_analysis', '7. Comparative Analysis'],
  ['identified_research_gaps', '8. Identified Research Gaps'],
  ['proposed_methodology', '9. Proposed Methodology (AI-Recommended)'],
  ['expected_outcomes', '10. Expected Outcomes (AI-Projected)'],
  ['limitations', '11. Limitations'],
  ['conclusion', '12. Conclusion'],
  ['references', '13. References'],
];

export default function ReportGeneratorPage() {
  const { activeProjectId } = useActiveProject();
  const [reports, setReports] = useState([]);
  const [activeReport, setActiveReport] = useState(null);
  const [editingSection, setEditingSection] = useState(null);
  const [editBuffer, setEditBuffer] = useState('');
  const [regenInstructions, setRegenInstructions] = useState('');
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [regenKey, setRegenKey] = useState('');
  const [downloading, setDownloading] = useState('');
  const [error, setError] = useState('');

  const loadReports = async () => {
    if (!activeProjectId) return;
    setLoading(true);
    try {
      const res = await reportsAPI.listByProject(activeProjectId);
      const list = res.data || [];
      setReports(list);
      setActiveReport(list[0] || null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setEditingSection(null);
    loadReports();
  }, [activeProjectId]);

  const handleGenerateReport = async () => {
    if (!activeProjectId) return;
    setError('');
    setGenerating(true);
    try {
      const res = await reportsAPI.generate({ project_id: activeProjectId });
      setReports((prev) => [res.data, ...prev]);
      setActiveReport(res.data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveSection = async (key) => {
    if (!activeReport) return;
    setSaving(true);
    setError('');
    try {
      const updatedSections = {
        ...(activeReport.sections_json || {}),
        [key]: editBuffer,
      };
      const payload =
        key === 'title'
          ? { title: editBuffer, sections_json: updatedSections }
          : { sections_json: updatedSections };
      const res = await reportsAPI.update(activeReport.id, payload);
      setActiveReport(res.data);
      setReports((prev) => prev.map((r) => (r.id === res.data.id ? res.data : r)));
      setEditingSection(null);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleRegenerateSection = async (key) => {
    if (!activeReport) return;
    setRegenKey(key);
    setError('');
    try {
      const res = await reportsAPI.regenerateSection(activeReport.id, {
        section_key: key,
        instructions: regenInstructions,
      });
      setActiveReport(res.data);
      setReports((prev) => prev.map((r) => (r.id === res.data.id ? res.data : r)));
      setRegenInstructions('');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setRegenKey('');
    }
  };

  const handleDownload = async (format) => {
    if (!activeReport) return;
    setDownloading(format);
    setError('');
    try {
      const res = await reportsAPI.download(activeReport.id, format);
      const blob = new Blob([res.data], {
        type:
          format === 'pdf'
            ? 'application/pdf'
            : 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const slug = (activeReport.title || 'research_report')
        .replace(/[^a-zA-Z0-9_-]+/g, '_')
        .slice(0, 50);
      a.download = `${slug}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setDownloading('');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Academic Report Generator</h1>
          <p className="page-subtitle">
            Preview, edit, regenerate individual sections, and export 13-section reports as PDF or
            DOCX.
          </p>
        </div>
        {activeProjectId && (
          <button
            type="button"
            className="btn btn-primary"
            disabled={generating}
            onClick={handleGenerateReport}
          >
            {generating ? <Loader2 size={16} className="spin" /> : <FileText size={16} />}
            {generating ? 'Synthesizing Report...' : 'Generate New Report'}
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading reports...
        </div>
      ) : !activeReport ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <FileText size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>No Academic Reports Generated Yet</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Click "Generate New Report" or run the Supervisor Agent to synthesize a full 13-section
            report.
          </p>
        </div>
      ) : (
        <div className="stack-md">
          {/* Toolbar */}
          <div className="card">
            <div className="row-between">
              <div className="row-gap">
                <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>Report Version:</span>
                <select
                  className="form-select"
                  style={{ width: 'auto', minWidth: 260, padding: '6px 10px' }}
                  value={activeReport.id}
                  onChange={(e) => {
                    const found = reports.find((r) => r.id === Number(e.target.value));
                    setActiveReport(found || null);
                    setEditingSection(null);
                  }}
                >
                  {reports.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.title} ({new Date(r.created_at).toLocaleDateString()})
                    </option>
                  ))}
                </select>
              </div>

              <div className="row-gap">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={Boolean(downloading)}
                  onClick={() => handleDownload('pdf')}
                >
                  {downloading === 'pdf' ? (
                    <Loader2 size={14} className="spin" />
                  ) : (
                    <Download size={14} />
                  )}
                  Download PDF
                </button>
                <button
                  type="button"
                  className="btn btn-accent btn-sm"
                  disabled={Boolean(downloading)}
                  onClick={() => handleDownload('docx')}
                >
                  {downloading === 'docx' ? (
                    <Loader2 size={14} className="spin" />
                  ) : (
                    <Download size={14} />
                  )}
                  Download DOCX
                </button>
              </div>
            </div>

            <div className="row-gap" style={{ marginTop: 12 }}>
              <input
                className="form-input"
                style={{ flex: 1, padding: '7px 10px', fontSize: '0.85rem' }}
                placeholder="Optional instructions for regenerating any section (e.g., 'make more concise' or 'add more methodological detail')..."
                value={regenInstructions}
                onChange={(e) => setRegenInstructions(e.target.value)}
              />
            </div>
          </div>

          {/* 13 Sections */}
          <div className="card" style={{ padding: 30 }}>
            <div style={{ marginBottom: 22, paddingBottom: 14, borderBottom: '1px solid var(--border)' }}>
              <h2 style={{ fontSize: '1.55rem' }}>{activeReport.title}</h2>
              <span style={{ fontSize: '0.82rem', color: 'var(--text-light)' }}>
                Last updated {new Date(activeReport.updated_at).toLocaleString()}
              </span>
            </div>

            <div className="stack-md">
              {REPORT_SECTIONS.map(([key, label]) => {
                const value = activeReport.sections_json?.[key] || '';
                const isEditing = editingSection === key;
                const isRegen = regenKey === key;

                return (
                  <div
                    key={key}
                    style={{
                      padding: 16,
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--border)',
                      background: 'var(--bg)',
                    }}
                  >
                    <div className="row-between" style={{ marginBottom: 10 }}>
                      <h3 style={{ fontSize: '1.08rem', color: 'var(--primary)' }}>{label}</h3>
                      <div className="row-gap">
                        <button
                          type="button"
                          className="btn btn-sm btn-outline"
                          disabled={isRegen}
                          onClick={() => handleRegenerateSection(key)}
                        >
                          {isRegen ? (
                            <Loader2 size={13} className="spin" />
                          ) : (
                            <RefreshCw size={13} />
                          )}
                          {isRegen ? 'Regenerating...' : 'Regenerate'}
                        </button>
                        {!isEditing ? (
                          <button
                            type="button"
                            className="btn btn-sm btn-secondary"
                            onClick={() => {
                              setEditingSection(key);
                              setEditBuffer(value);
                            }}
                          >
                            <Edit3 size={13} /> Edit
                          </button>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-sm btn-secondary"
                            onClick={() => setEditingSection(null)}
                          >
                            <X size={13} /> Cancel
                          </button>
                        )}
                      </div>
                    </div>

                    {isEditing ? (
                      <div>
                        <textarea
                          className="form-textarea"
                          style={{ minHeight: 150, marginBottom: 10 }}
                          value={editBuffer}
                          onChange={(e) => setEditBuffer(e.target.value)}
                        />
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          disabled={saving}
                          onClick={() => handleSaveSection(key)}
                        >
                          {saving ? <Loader2 size={13} className="spin" /> : <Save size={13} />}
                          Save Section
                        </button>
                      </div>
                    ) : (
                      <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.93rem', lineHeight: 1.65 }}>
                        {value || (
                          <span style={{ color: 'var(--text-light)' }}>
                            No content in this section.
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
