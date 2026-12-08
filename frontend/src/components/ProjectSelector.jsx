import React from 'react';
import { Link } from 'react-router-dom';
import { FolderKanban, Plus } from 'lucide-react';
import { useActiveProject } from '../hooks/useActiveProject';

export default function ProjectSelector() {
  const { projects, activeProjectId, selectProject, loadingProjects } = useActiveProject();

  if (loadingProjects) {
    return (
      <div className="card" style={{ marginBottom: 20, padding: '14px 18px' }}>
        Loading research projects...
      </div>
    );
  }

  if (!projects.length) {
    return (
      <div className="alert alert-info" style={{ alignItems: 'center' }}>
        <div>
          <strong>No Research Projects Found.</strong> Create a research project first to organize
          your papers, summaries, and reports.
        </div>
        <Link to="/projects/new" className="btn btn-primary btn-sm">
          <Plus size={14} /> Create Project
        </Link>
      </div>
    );
  }

  return (
    <div
      className="card"
      style={{
        marginBottom: 20,
        padding: '12px 18px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 14,
        flexWrap: 'wrap',
      }}
    >
      <div className="row-gap">
        <FolderKanban size={18} color="var(--primary)" />
        <span style={{ fontWeight: 600, fontSize: '0.88rem' }}>Active Research Project:</span>
        <select
          className="form-select"
          style={{ width: 'auto', minWidth: 260, padding: '6px 10px' }}
          value={activeProjectId || ''}
          onChange={(e) => selectProject(e.target.value)}
        >
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.title} ({p.domain})
            </option>
          ))}
        </select>
      </div>
      <Link to="/projects/new" className="btn btn-sm btn-secondary">
        <Plus size={14} /> New Project
      </Link>
    </div>
  );
}
