import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AdminPanelPage } from './pages/AdminPanelPage';
import { ArchitectureAnalysisPage } from './pages/ArchitectureAnalysisPage';
import { ArchitectureDecisionsPage } from './pages/ArchitectureDecisionsPage';
import { ArchitectureDesignerPage } from './pages/ArchitectureDesignerPage';
import { CodebaseAnalyzerPage } from './pages/CodebaseAnalyzerPage';
import { DashboardPage } from './pages/DashboardPage';
import { DependencyExplorerPage } from './pages/DependencyExplorerPage';
import { DocumentationCenterPage } from './pages/DocumentationCenterPage';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/LoginPage';
import { PasskeyAuthPage } from './pages/PasskeyAuthPage';
import { PatternRecommendationsPage } from './pages/PatternRecommendationsPage';
import { ProjectWorkspacePage } from './pages/ProjectWorkspacePage';
import { RegisterPage } from './pages/RegisterPage';
import { ReportsPage } from './pages/ReportsPage';
import { SecuritySettingsPage } from './pages/SecuritySettingsPage';
import { UserProfilePage } from './pages/UserProfilePage';
import { VersionHistoryPage } from './pages/VersionHistoryPage';
import { useAuthStore } from './stores/useAuthStore';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuthStore();
  if (loading) return <div className="min-h-screen flex items-center justify-center text-sm">Loading session...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  const { fetchMe } = useAuthStore();

  useEffect(() => {
    fetchMe();
  }, [fetchMe]);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/passkey-login" element={<PasskeyAuthPage />} />

        <Route
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/projects" element={<ProjectWorkspacePage />} />
          <Route path="/studio" element={<ArchitectureDesignerPage />} />
          <Route path="/analysis" element={<ArchitectureAnalysisPage />} />
          <Route path="/recommendations" element={<PatternRecommendationsPage />} />
          <Route path="/dependencies" element={<DependencyExplorerPage />} />
          <Route path="/codebase" element={<CodebaseAnalyzerPage />} />
          <Route path="/docs" element={<DocumentationCenterPage />} />
          <Route path="/versions" element={<VersionHistoryPage />} />
          <Route path="/decisions" element={<ArchitectureDecisionsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/profile" element={<UserProfilePage />} />
          <Route path="/security" element={<SecuritySettingsPage />} />
          <Route path="/admin" element={<AdminPanelPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
