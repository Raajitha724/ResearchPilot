import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  BookOpen,
  Bot,
  Columns3,
  Compass,
  FileSearch,
  FileText,
  FileUp,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  Moon,
  PlusCircle,
  Quote,
  Sparkles,
  Sun,
  User,
  X,
} from 'lucide-react';
import Logo from '../components/Logo';
import { useAuth } from '../hooks/useAuth';

const NAV_GROUPS = [
  {
    label: 'Workspace',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/research', label: 'Supervisor Agent', icon: Bot },
      { to: '/projects', label: 'Research Projects', icon: FolderKanban },
      { to: '/projects/new', label: 'New Project', icon: PlusCircle },
    ],
  },
  {
    label: 'AI Research Agents',
    items: [
      { to: '/literature', label: 'Literature Discovery', icon: BookOpen },
      { to: '/upload', label: 'PDF Upload & Extract', icon: FileUp },
      { to: '/summarization', label: 'Paper Summarization', icon: FileSearch },
      { to: '/gaps', label: 'Research Gap Analysis', icon: Sparkles },
      { to: '/methodology', label: 'Methodology & Topics', icon: Compass },
    ],
  },
  {
    label: 'Synthesis & Output',
    items: [
      { to: '/comparison', label: 'Paper Comparison', icon: Columns3 },
      { to: '/chat', label: 'Chat With Papers', icon: MessageSquareText },
      { to: '/citations', label: 'Citation Manager', icon: Quote },
      { to: '/reports', label: 'Report Generator', icon: FileText },
    ],
  },
];

export default function SidebarLayout({ children }) {
  const { user, logout, theme, toggleTheme } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="app-shell">
      <div
        className={`sidebar-backdrop ${mobileOpen ? 'open' : ''}`}
        onClick={() => setMobileOpen(false)}
      />

      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`}>
        <div className="sidebar-header">
          <NavLink to="/dashboard" style={{ textDecoration: 'none' }}>
            <Logo size={30} />
          </NavLink>
          <button
            type="button"
            className="mobile-menu-btn"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="nav-section-label">{group.label}</div>
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === '/projects'}
                    className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                    onClick={() => setMobileOpen(false)}
                  >
                    <Icon size={17} />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <NavLink
            to="/profile"
            className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
            onClick={() => setMobileOpen(false)}
          >
            <User size={17} />
            <span>{user?.full_name || 'Profile'}</span>
          </NavLink>
          <div className="row-between" style={{ padding: '4px 6px' }}>
            <button type="button" className="btn btn-sm btn-secondary" onClick={toggleTheme}>
              {theme === 'light' ? <Moon size={14} /> : <Sun size={14} />}
              {theme === 'light' ? 'Dark' : 'Light'}
            </button>
            <button type="button" className="btn btn-sm btn-danger" onClick={handleLogout}>
              <LogOut size={14} /> Logout
            </button>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="row-gap">
            <button
              type="button"
              className="mobile-menu-btn"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <span style={{ fontSize: '0.88rem', color: 'var(--text-muted)', fontWeight: 500 }}>
              Academic Multi-Agent Research Workspace
            </span>
          </div>
          <div className="row-gap">
            <NavLink to="/research" className="btn btn-primary btn-sm">
              <Bot size={15} /> Start New Research
            </NavLink>
          </div>
        </header>

        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
