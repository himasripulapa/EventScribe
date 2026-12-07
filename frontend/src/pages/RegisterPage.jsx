import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import { ErrorAlert } from "../components/StateViews";
import { useAuth } from "../context/AuthContext";

export default function RegisterPage({ inputRef = null, staggerActive = false }) {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    organization: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (form.password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    setSubmitting(true);
    try {
      await register({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        organization: form.organization.trim(),
        password: form.password,
      });
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Unable to create your account."));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className={staggerActive ? "auth-stagger-active" : undefined}>
      <h1 className="auth-heading">Create account</h1>
      <p className="page-subtitle" style={{ marginBottom: "1.4rem" }}>
        Start automating formal workshop reports with EventScribe.
      </p>

      <ErrorAlert message={error} />

      <form onSubmit={handleSubmit}>
        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 0 }}>
          <label className="form-label" htmlFor="reg-name">
            Full name
          </label>
          <input
            ref={inputRef}
            id="reg-name"
            type="text"
            className="form-input"
            value={form.full_name}
            onChange={(e) => updateField("full_name", e.target.value)}
            autoComplete="name"
            minLength={2}
            required
          />
        </div>

        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 1 }}>
          <label className="form-label" htmlFor="reg-email">
            Email address
          </label>
          <input
            id="reg-email"
            type="email"
            className="form-input"
            value={form.email}
            onChange={(e) => updateField("email", e.target.value)}
            autoComplete="email"
            required
          />
        </div>

        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 2 }}>
          <label className="form-label" htmlFor="reg-org">
            Organization / Department (optional)
          </label>
          <input
            id="reg-org"
            type="text"
            className="form-input"
            value={form.organization}
            onChange={(e) => updateField("organization", e.target.value)}
            autoComplete="organization"
          />
        </div>

        <div className="form-group auth-stagger-item" style={{ "--stagger-index": 3 }}>
          <label className="form-label" htmlFor="reg-password">
            Password
          </label>
          <input
            id="reg-password"
            type="password"
            className="form-input"
            value={form.password}
            onChange={(e) => updateField("password", e.target.value)}
            autoComplete="new-password"
            minLength={8}
            required
          />
          <span className="form-hint">Minimum 8 characters.</span>
        </div>

        <div className="auth-stagger-item" style={{ "--stagger-index": 4 }}>
          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: "100%" }}
            disabled={submitting}
          >
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </div>
      </form>

      <p className="auth-switch-text auth-stagger-item" style={{ "--stagger-index": 5 }}>
        Already have an account?{" "}
        <Link to="/login" className="auth-switch-link">
          Sign in
        </Link>
      </p>
    </div>
  );
}
