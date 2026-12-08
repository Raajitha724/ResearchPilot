import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import ProtectedRoute from './components/ProtectedRoute';
import { ActiveProjectProvider } from './hooks/useActiveProject';
import { AuthProvider } from './hooks/useAuth';
import SidebarLayout from './layouts/SidebarLayout';
import CitationManagerPage from './pages/CitationManagerPage';
import CreateProjectPage from './pages/CreateProjectPage';
import DashboardPage from './pages/DashboardPage';
import LandingPage from './pages/LandingPage';
import LiteratureDiscoveryPage from './pages/LiteratureDiscoveryPage';
import LoginPage from './pages/LoginPage';
import MethodologyPage from './pages/MethodologyPage';
import PaperComparisonPage from './pages/PaperComparisonPage';
import PaperSummarizationPage from './pages/PaperSummarizationPage';
import PdfUploadPage from './pages/PdfUploadPage';
import ProfilePage from './pages/ProfilePage';
import ProjectsPage from './pages/ProjectsPage';
import RegisterPage from './pages/RegisterPage';
import ReportGeneratorPage from './pages/ReportGeneratorPage';
import ResearchChatbotPage from './pages/ResearchChatbotPage';
import ResearchGapAnalysisPage from './pages/ResearchGapAnalysisPage';
import ResearchWorkflowPage from './pages/ResearchWorkflowPage';

function PrivateShell({ children }) {
  return (
    <ProtectedRoute>
      <SidebarLayout>{children}</SidebarLayout>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <ActiveProjectProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/login" element={<LoginPage />} />

            <Route path="/dashboard" element={<PrivateShell><DashboardPage /></PrivateShell>} />
            <Route path="/projects" element={<PrivateShell><ProjectsPage /></PrivateShell>} />
            <Route path="/projects/new" element={<PrivateShell><CreateProjectPage /></PrivateShell>} />
            <Route path="/research" element={<PrivateShell><ResearchWorkflowPage /></PrivateShell>} />
            <Route path="/research/:sessionId" element={<PrivateShell><ResearchWorkflowPage /></PrivateShell>} />
            <Route path="/literature" element={<PrivateShell><LiteratureDiscoveryPage /></PrivateShell>} />
            <Route path="/upload" element={<PrivateShell><PdfUploadPage /></PrivateShell>} />
            <Route path="/summarization" element={<PrivateShell><PaperSummarizationPage /></PrivateShell>} />
            <Route path="/gaps" element={<PrivateShell><ResearchGapAnalysisPage /></PrivateShell>} />
            <Route path="/methodology" element={<PrivateShell><MethodologyPage /></PrivateShell>} />
            <Route path="/comparison" element={<PrivateShell><PaperComparisonPage /></PrivateShell>} />
            <Route path="/chat" element={<PrivateShell><ResearchChatbotPage /></PrivateShell>} />
            <Route path="/citations" element={<PrivateShell><CitationManagerPage /></PrivateShell>} />
            <Route path="/reports" element={<PrivateShell><ReportGeneratorPage /></PrivateShell>} />
            <Route path="/profile" element={<PrivateShell><ProfilePage /></PrivateShell>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ActiveProjectProvider>
    </AuthProvider>
  );
}
