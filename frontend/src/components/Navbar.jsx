import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import Logo from "./Logo";

export default function Navbar() {
  const { isAuthenticated, user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const isPublicFeedbackRoute = location.pathname.startsWith("/feedback/");

  function handleLogout() {
    logout();
    navigate("/login", { replace: true });
  }

  return (
    <header className="app-header">
      <div className="header-inner">
        <Link to={isAuthenticated ? "/dashboard" : "/login"} className="brand-link">
          <Logo size={34} />
          <span>
            EventScribe
            <span className="brand-subtitle">Workshop Report Generator</span>
          </span>
        </Link>

        <nav className="header-nav" aria-label="Main navigation">
          {isPublicFeedbackRoute && !isAuthenticated ? (
            <span className="nav-user">Anonymous Workshop Feedback</span>
          ) : isAuthenticated ? (
            <>
              <Link to="/dashboard" className="btn btn-secondary btn-sm">
                Workshops
              </Link>
              <span className="nav-user" aria-label="Signed in organizer">
                {user?.full_name || user?.email}
              </span>
              <button type="button" className="btn btn-secondary btn-sm" onClick={handleLogout}>
                Log out
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn btn-secondary btn-sm">
                Log in
              </Link>
              <Link to="/register" className="btn btn-primary btn-sm">
                Sign up
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
