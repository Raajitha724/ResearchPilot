import React, { createContext, useContext, useEffect, useState } from 'react';
import { projectsAPI } from '../services/api';
import { useAuth } from './useAuth';

const ProjectContext = createContext(null);

export function ActiveProjectProvider({ children }) {
  const { user } = useAuth();
  const [projects, setProjects] = useState([]);
  const [activeProjectId, setActiveProjectId] = useState(() => {
    const saved = localStorage.getItem('rp_active_project');
    return saved ? Number(saved) : null;
  });
  const [loadingProjects, setLoadingProjects] = useState(false);

  const loadProjects = async () => {
    if (!user) return;
    setLoadingProjects(true);
    try {
      const res = await projectsAPI.list();
      const list = res.data || [];
      setProjects(list);
      if (list.length > 0 && (!activeProjectId || !list.some((p) => p.id === activeProjectId))) {
        setActiveProjectId(list[0].id);
        localStorage.setItem('rp_active_project', String(list[0].id));
      } else if (list.length === 0) {
        setActiveProjectId(null);
        localStorage.removeItem('rp_active_project');
      }
    } catch {
      // handled by callers
    } finally {
      setLoadingProjects(false);
    }
  };

  useEffect(() => {
    if (user) {
      loadProjects();
    } else {
      setProjects([]);
      setActiveProjectId(null);
    }
  }, [user?.id]);

  const selectProject = (id) => {
    const numId = id ? Number(id) : null;
    setActiveProjectId(numId);
    if (numId) {
      localStorage.setItem('rp_active_project', String(numId));
    } else {
      localStorage.removeItem('rp_active_project');
    }
  };

  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  return (
    <ProjectContext.Provider
      value={{
        projects,
        activeProject,
        activeProjectId,
        selectProject,
        loadProjects,
        loadingProjects,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useActiveProject() {
  return useContext(ProjectContext);
}
