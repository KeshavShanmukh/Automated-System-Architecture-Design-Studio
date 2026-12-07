import { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { useAuthStore } from './stores/useAuthStore';

const Layout = lazy(() => import('./components/Layout').then((m) => ({ default: m.Layout })));

const AdminPanelPage = lazy(() => import('./pages/AdminPanelPage').then((m) => ({ default: m.AdminPanelPage })));
const ArchitectureAnalysisPage = lazy(() => import('./pages/ArchitectureAnalysisPage').then((m) => ({ default: m.ArchitectureAnalysisPage })));
const ArchitectureDecisionsPage = lazy(() => import('./pages/ArchitectureDecisionsPage').then((m) => ({ default: m.ArchitectureDecisionsPage })));
const ArchitectureDesignerPage = lazy(() => import('./pages/ArchitectureDesignerPage').then((m) => ({ default: m.ArchitectureDesignerPage })));
const CodebaseAnalyzerPage = lazy(() => import('./pages/CodebaseAnalyzerPage').then((m) => ({ default: m.CodebaseAnalyzerPage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const DependencyExplorerPage = lazy(() => import('./pages/DependencyExplorerPage').then((m) => ({ default: m.DependencyExplorerPage })));
const DocumentationCenterPage = lazy(() => import('./pages/DocumentationCenterPage').then((m) => ({ default: m.DocumentationCenterPage })));
const LandingPage = lazy(() => import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })));
const LoginPage = lazy(() => import('./pages/LoginPage').then((m) => ({ default: m.LoginPage })));
const PasskeyAuthPage = lazy(() => import('./pages/PasskeyAuthPage').then((m) => ({ default: m.PasskeyAuthPage })));
const PatternRecommendationsPage = lazy(() => import('./pages/PatternRecommendationsPage').then((m) => ({ default: m.PatternRecommendationsPage })));
const ProjectWorkspacePage = lazy(() => import('./pages/ProjectWorkspacePage').then((m) => ({ default: m.ProjectWorkspacePage })));
const RegisterPage = lazy(() => import('./pages/RegisterPage').then((m) => ({ default: m.RegisterPage })));
const ReportsPage = lazy(() => import('./pages/ReportsPage').then((m) => ({ default: m.ReportsPage })));
const SecuritySettingsPage = lazy(() => import('./pages/SecuritySettingsPage').then((m) => ({ default: m.SecuritySettingsPage })));
const UserProfilePage = lazy(() => import('./pages/UserProfilePage').then((m) => ({ default: m.UserProfilePage })));
const VersionHistoryPage = lazy(() => import('./pages/VersionHistoryPage').then((m) => ({ default: m.VersionHistoryPage })));

function PageLoading() {
  return (
    <div
      className="min-h-screen flex items-center justify-center text-sm"
      role="status"
      aria-live="polite"
    >
      Loading page...
    </div>
  );
}

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuthStore();

  if (loading) {
    return <PageLoading />;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

export function App() {
  const { fetchMe } = useAuthStore();

  useEffect(() => {
    fetchMe();
  }, [fetchMe]);

  return (
    <BrowserRouter>
      <Suspense fallback={<PageLoading />}>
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
      </Suspense>
    </BrowserRouter>
  );
}

export default App;
