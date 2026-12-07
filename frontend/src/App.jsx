import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider, useAuth } from "./context/AuthContext";
import AuthLayout from "./pages/AuthLayout";
import DashboardPage from "./pages/DashboardPage";
import PublicFeedbackPage from "./pages/PublicFeedbackPage";
import WorkshopDetailPage from "./pages/WorkshopDetailPage";

function HomeRedirect() {
  const { isAuthenticated, initializing } = useAuth();
  if (initializing) return null;
  return <Navigate to={isAuthenticated ? "/dashboard" : "/login"} replace />;
}

function AppShell() {
  const location = useLocation();
  const isAuthRoute =
    location.pathname === "/login" || location.pathname === "/register";

  return (
    <>
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      {!isAuthRoute ? <Navbar /> : null}
      <main id="main-content" className={isAuthRoute ? undefined : "main-container"}>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route element={<AuthLayout />}>
            <Route path="/login" element={null} />
            <Route path="/register" element={null} />
          </Route>
          <Route path="/feedback/:token" element={<PublicFeedbackPage />} />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/workshops/:id"
            element={
              <ProtectedRoute>
                <WorkshopDetailPage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </main>
    </>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppShell />
      </BrowserRouter>
    </AuthProvider>
  );
}
