import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Bot,
  Compass,
  FileSearch,
  FileText,
  Moon,
  Quote,
  Sparkles,
  Sun,
} from 'lucide-react';
import Logo from '../components/Logo';
import { useAuth } from '../hooks/useAuth';

const AGENTS = [
  {
    icon: Bot,
    title: 'Supervisor Agent',
    desc: 'Decomposes your research objective into a structured execution plan, coordinates specialized agents in parallel, tracks progress, and validates final completeness.',
  },
  {
    icon: BookOpen,
    title: 'Literature Discovery Agent',
    desc: 'Queries real-time academic databases (arXiv & Semantic Scholar), deduplicates results, scores relevance, and retrieves verified metadata.',
  },
  {
    icon: FileSearch,
    title: 'Paper Summarization Agent',
    desc: 'Extracts text from uploaded PDFs via PyMuPDF using hierarchical chunking to produce 8-section structured academic summaries.',
  },
  {
    icon: Sparkles,
    title: 'Research Gap Agent',
    desc: 'Compares methodologies and limitations across analyzed papers to surface potential research gaps and actionable research questions.',
  },
  {
    icon: Compass,
    title: 'Methodology Agent',
    desc: 'Recommends qualitative, quantitative, or mixed-method research designs, datasets, models, evaluation metrics, and topic ideas.',
  },
  {
    icon: Quote,
    title: 'Citation & Report Agents',
    desc: 'Formats verified IEEE, APA, MLA, and BibTeX references and generates editable 13-section reports exportable as PDF and DOCX.',
  },
];

export default function LandingPage() {
  const { user, theme, toggleTheme } = useAuth();

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      <nav className="landing-nav">
        <Link to="/" style={{ textDecoration: 'none' }}>
          <Logo size={34} />
        </Link>
        <div className="row-gap">
          <button
            type="button"
            className="btn btn-sm btn-secondary"
            onClick={toggleTheme}
            aria-label="Toggle theme"
          >
            {theme === 'light' ? <Moon size={15} /> : <Sun size={15} />}
          </button>
          {user ? (
            <Link to="/dashboard" className="btn btn-primary">
              Go to Dashboard <ArrowRight size={16} />
            </Link>
          ) : (
            <>
              <Link to="/login" className="btn btn-outline">
                Sign In
              </Link>
              <Link to="/register" className="btn btn-primary">
                Get Started
              </Link>
            </>
          )}
        </div>
      </nav>

      <header className="landing-hero">
        <div style={{ marginBottom: 18 }}>
          <span className="badge badge-primary">
            Multi-Agent Academic Research Orchestration
          </span>
        </div>
        <h1
          style={{
            fontSize: 'clamp(2.1rem, 4.5vw, 3.3rem)',
            fontWeight: 700,
            maxWidth: 860,
            margin: '0 auto 18px',
            lineHeight: 1.15,
          }}
        >
          Automate Literature Discovery, Gap Analysis & Academic Synthesis with{' '}
          <span style={{ color: 'var(--primary)' }}>ResearchPilot</span>
        </h1>
        <p
          style={{
            color: 'var(--text-muted)',
            fontSize: '1.1rem',
            maxWidth: 700,
            margin: '0 auto 30px',
          }}
        >
          Powered by a central Supervisor Agent coordinating six specialized AI agents, live arXiv
          and Semantic Scholar APIs, grounded PDF retrieval QA, and export-ready academic reports.
        </p>
        <div className="row-gap" style={{ justifyContent: 'center' }}>
          <Link to={user ? '/research' : '/register'} className="btn btn-primary btn-lg">
            {user ? 'Launch Supervisor Workflow' : 'Start Researching Free'}
            <ArrowRight size={18} />
          </Link>
          <Link to="/login" className="btn btn-outline btn-lg">
            Sign In to Workspace
          </Link>
        </div>
      </header>

      <section className="landing-section">
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <h2 style={{ fontSize: '1.85rem', marginBottom: 8 }}>
            Supervisor Agent Architecture
          </h2>
          <p style={{ color: 'var(--text-muted)' }}>
            Every research query is decomposed, delegated, monitored, and validated end-to-end.
          </p>
        </div>

        <div className="grid-3">
          {AGENTS.map((ag) => {
            const Icon = ag.icon;
            return (
              <div key={ag.title} className="card card-hover">
                <div className="stat-icon" style={{ marginBottom: 14 }}>
                  <Icon size={22} />
                </div>
                <h3 style={{ fontSize: '1.1rem', marginBottom: 8 }}>{ag.title}</h3>
                <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>{ag.desc}</p>
              </div>
            );
          })}
        </div>

        <div
          className="card"
          style={{
            marginTop: 36,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 18,
            background: 'var(--primary-soft)',
            borderColor: 'transparent',
          }}
        >
          <div style={{ maxWidth: 680 }}>
            <h3 style={{ fontSize: '1.25rem', marginBottom: 6 }}>
              Built for Rigorous Academic Workflows
            </h3>
            <p style={{ color: 'var(--text-muted)', fontSize: '0.93rem' }}>
              Upload full PDFs, ask page-cited questions, compare papers side-by-side, verify
              citations in IEEE/APA/MLA/BibTeX, and export formatted PDF or DOCX reports.
            </p>
          </div>
          <Link to={user ? '/dashboard' : '/register'} className="btn btn-primary">
            <FileText size={16} /> Open Research Workspace
          </Link>
        </div>
      </section>
    </div>
  );
}
