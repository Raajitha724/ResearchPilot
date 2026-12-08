import axios from 'axios';

const API_BASE_URL = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('rp_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname;
      if (path !== '/login' && path !== '/register' && path !== '/') {
        localStorage.removeItem('rp_token');
        localStorage.removeItem('rp_user');
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err) {
  if (err?.response?.data?.detail) {
    const detail = err.response.data.detail;
    return typeof detail === 'string' ? detail : JSON.stringify(detail);
  }
  if (err?.message) return err.message;
  return 'An unexpected error occurred.';
}

export const authAPI = {
  register: (data) => api.post('/api/auth/register', data),
  login: (data) => api.post('/api/auth/login', data),
  me: () => api.get('/api/auth/me'),
  updateMe: (data) => api.put('/api/auth/me', data),
  health: () => api.get('/api/health'),
};

export const projectsAPI = {
  dashboardStats: () => api.get('/api/projects/dashboard/stats'),
  list: () => api.get('/api/projects'),
  get: (id) => api.get(`/api/projects/${id}`),
  create: (data) => api.post('/api/projects', data),
  update: (id, data) => api.put(`/api/projects/${id}`, data),
  remove: (id) => api.delete(`/api/projects/${id}`),
};

export const researchAPI = {
  start: (data) => api.post('/api/research/start', data),
  listByProject: (projectId) => api.get(`/api/research/project/${projectId}`),
  get: (sessionId) => api.get(`/api/research/${sessionId}`),
  status: (sessionId) => api.get(`/api/research/${sessionId}/status`),
  retry: (sessionId) => api.post(`/api/research/${sessionId}/retry`),
};

export const literatureAPI = {
  search: (data) => api.post('/api/literature/search', data),
  listByProject: (projectId, savedOnly = false, sortBy = 'newest') =>
    api.get(`/api/literature/${projectId}`, {
      params: { saved_only: savedOnly, sort_by: sortBy },
    }),
  toggleSave: (paperId) => api.patch(`/api/literature/${paperId}/save`),
  remove: (paperId) => api.delete(`/api/literature/${paperId}`),
};


export const summarizationAPI = {
  summarize: (data) =>
    api.post('/api/summarization/summarize', data, {
      timeout: 300000,
    }),

  uploadPdf: (projectId, file) => {
    const formData = new FormData();
    formData.append('project_id', projectId);
    formData.append('file', file);

    return api.post('/api/summarization/upload', formData, {
      timeout: 300000,
    });
  },

  listDocuments: (projectId) =>
    api.get(`/api/summarization/documents/${projectId}`),

  deleteDocument: (documentId) =>
    api.delete(`/api/summarization/documents/${documentId}`),

  listSummaries: (projectId) =>
    api.get(`/api/summarization/project/${projectId}`),
};


export const gapsAPI = {
  analyze: (data) => api.post('/api/gaps/analyze', data),
  listByProject: (projectId) => api.get(`/api/gaps/${projectId}`),
};

export const methodologyAPI = {
  recommend: (data) => api.post('/api/methodology/recommend', data),
  listByProject: (projectId) => api.get(`/api/methodology/${projectId}`),
  recommendTopics: (data) => api.post('/api/methodology/topics/recommend', data),
  listTopics: (projectId) => api.get(`/api/methodology/topics/${projectId}`),
};

export const chatAPI = {
  ask: (data) => api.post('/api/chat/ask', data),
  history: (projectId) => api.get(`/api/chat/${projectId}`),
  clear: (projectId) => api.delete(`/api/chat/${projectId}`),
};

export const compareAPI = {
  compare: (data) => api.post('/api/papers/compare', data),
};

export const citationsAPI = {
  generate: (data) => api.post('/api/citations/generate', data),
  listByProject: (projectId) => api.get(`/api/citations/${projectId}`),
};

export const reportsAPI = {
  generate: (data) => api.post('/api/reports/generate', data),
  listByProject: (projectId) => api.get(`/api/reports/${projectId}`),
  update: (reportId, data) => api.put(`/api/reports/${reportId}`, data),
  regenerateSection: (reportId, data) =>
    api.post(`/api/reports/${reportId}/regenerate-section`, data),
  download: (reportId, format = 'pdf') =>
    api.get(`/api/reports/download/${reportId}`, {
      params: { format },
      responseType: 'blob',
    }),
};

export default api;
