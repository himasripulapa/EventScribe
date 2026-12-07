import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import { ErrorAlert } from "../components/StateViews";
import { useAuth } from "../context/AuthContext";

export default function LoginPage({ inputRef = null, staggerActive = false }) {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTarget = location.state?.from?.pathname || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate(redirectTarget, { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Unable to sign in. Please check your credentials."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className={staggerActive ? "auth-stagger-active" : undefined}>
      <h1 className="auth-heading">Sign in</h1>
      <p className="page-subtitle" style={{ marginBottom: "1.5rem" }}>
        Manage workshops, speakers, schedules, and post-event reports.
      </p>

      <ErrorAlert message={error} />

      <form onSubmit={handleSubmit}>
        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 0 }}>
          <label className="form-label" htmlFor="login-email">
            Email address
          </label>
          <input
            ref={inputRef}
            id="login-email"
            type="email"
            className="form-input"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            required
          />
        </div>

        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 1 }}>
          <label className="form-label" htmlFor="login-password">
            Password
          </label>
          <input
            id="login-password"
            type="password"
            className="form-input"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </div>

        <div className="auth-stagger-item" style={{ "--stagger-index": 2 }}>
          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%" }}
            disabled={submitting}
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </div>
      </form>

      <p className="auth-switch-text auth-stagger-item" style={{ "--stagger-index": 3 }}>
        New organizer?{" "}
        <Link to="/register" className="auth-switch-link">
          Create an account
        </Link>
      </p>
    </div>
  );
}
